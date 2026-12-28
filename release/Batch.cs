using System.Security.Cryptography;
using System.Text.Json;
using static System.Security.Cryptography.DSASignatureFormat;

internal static partial class Program
{
    static void Batch(string input,string target,Dictionary<string,Version> baseline,string? previous,ECDsa key,ECDsa pub)
    {
        Check(!Under(input,target) && !Path.Exists(target) && (previous==null || !Under(previous,target)),
            "需要独立且不存在的输出目录");
        var past=previous==null?null:Catalog(previous,pub);
        var plan=Rows(Json(ReadSmall(LocalPath(Path.Combine(input,"batch.json")))),2,true);
        var temp=Path.Combine(Path.GetDirectoryName(target)!,".batch-"+Guid.NewGuid().ToString("N"));
        var dir=Directory.CreateDirectory(Path.Combine(temp,"assets")).FullName;
        try {
            var mods=new List<Dictionary<string,object>>();
            var draft=new List<string>{"# OpenWT 地勤站 · 社区模组目录 v2","","离线审核稿。目录和签名须成对保留。",""};
            foreach(var row in plan.Values) {
                var item=row.Doc.EnumerateObject().ToDictionary(p=>p.Name,p=>(object)p.Value);
                if(row.IsPatch) {
                    draft.Add($"## 【{PatchTitle}】 {S(row.Doc,"name")} · {row.Tag}");
                    draft.Add($"**{row.PatchNotice}**");
                } else draft.Add($"## 社区模组 · {S(row.Doc,"name")} · {row.Tag}");
                draft.Add($"{row.Kind} · {row.Game}\n\n{S(row.Doc,"notes")}\n");
                foreach(var file in row.Files) {
                    var source=Path.Combine(input,file);
                    Regular(source);
                    Check(new FileInfo(source).Length is >0 and <=268435456,"附件大小无效");
                    var dest=Path.Combine(dir,file);
                    CopyPayload(source,dest);
                    var size=new FileInfo(dest).Length;
                    var sha256=Digest(dest);
                    item.Add(file==row.Files[0]?"mod":"adapter",new {file,url=row.Url(file),size,sha256});
                    draft.Add($"- {file} · {size} 字节 · {sha256}");
                }
                mods.Add(item);
                draft.Add("");
            }
            var raw=JsonSerializer.SerializeToUtf8Bytes(new {schema=2,product=Product+"-Updates",mods},Format);
            Check(raw.Length<=65536,"清单超过 65536 字节");
            var rows=Rows(Json(raw),2,false);
            CheckVersions(rows,baseline,past);
            foreach(var item in rows.Values) CheckAssets(dir,item);
            var sig=key.SignData(raw,HashAlgorithmName.SHA256,IeeeP1363FixedFieldConcatenation);
            File.WriteAllBytes(Path.Combine(dir,Index),raw);
            File.WriteAllText(Path.Combine(dir,Index+".sig"),Convert.ToBase64String(sig),Utf8);
            draft.Add("catalog.json · "+Hash(raw));
            File.WriteAllLines(Path.Combine(temp,"draft.md"),draft,Utf8);
            var verified=Catalog(dir,pub);
            Check(verified.Raw.AsSpan().SequenceEqual(raw),"批量目录发生变化");
            Directory.Move(temp,target);
        } finally { if(Directory.Exists(temp)) Directory.Delete(temp,true); }
    }

    static void SelectMod(string folder,string id,Version current,string build,Dictionary<string,Version> installed,
        string? target,string? confirmation,ECDsa pub,bool receipt)
    {
        var snapshot=Catalog(folder,pub);
        if(!snapshot.Rows.TryGetValue(Id(id),out var row)) throw new InvalidDataException("目录中无此 ID");
        Check(row.Game==build,"游戏构建不兼容");
        Check(!installed.TryGetValue(id,out var found) || found==current,"已装版本与当前基线冲突");
        Check(Parse(row.Version)>current,"禁止降级或重复版本");
        var required=new SortedDictionary<string,string>(StringComparer.Ordinal);
        void Need(Item item) {
            foreach(var dep in item.Dependencies) {
                if(required.ContainsKey(dep)) continue;
                if(!installed.TryGetValue(dep,out var version) || version==new Version(0,0,0))
                    throw new InvalidDataException("依赖尚未安装 "+dep);
                required.Add(dep,version.ToString());
                Need(snapshot.Rows[dep]);
            }
        }
        Need(row);
        var preview=new {schema=snapshot.Schema,catalogSha256=Hash(snapshot.Raw),id,kind=row.Kind,
            category=row.Category,isVersionPatch=row.IsPatch,displayType=row.IsPatch?PatchTitle:"社区模组",
            patchVersion=row.IsPatch?row.Version:null,notice=row.PatchNotice,
            current=current.ToString(),version=row.Version,buildId=build,dependencies=required,files=row.Files,
            notes=S(row.Doc,"notes")};
        var token=Hash(JsonSerializer.SerializeToUtf8Bytes(preview,Format));
        if(target==null) {
            Console.WriteLine(JsonSerializer.Serialize(new {preview,token},Format));
            return;
        }
        Check(token==confirmation,"预览已变化或确认值不匹配");
        Check(!Under(folder,target) && !Path.Exists(target),"需要独立且不存在的输出目录");
        var temp=Path.Combine(Path.GetDirectoryName(target)!,".prepare-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temp);
        try {
            foreach(var file in row.Files) CopyPayload(Path.Combine(folder,file),Path.Combine(temp,file));
            var (raw,signature)=Authenticate(folder,Index,pub);
            Check(snapshot.Raw.AsSpan().SequenceEqual(raw),"复制期间目录已变化");
            var expected=row.Files.ToHashSet();
            if(row.Paired) {
                var meta=new {schema=1,id,version=row.Version,buildId=row.Game,mod=row.Files[0],adapter=row.Files[1]};
                var bytes=JsonSerializer.SerializeToUtf8Bytes(meta,Format);
                var index=Path.Combine(temp,"artifacts.json");
                File.WriteAllBytes(index,bytes);
                Check(ReadSmall(index).AsSpan().SequenceEqual(bytes),"配对索引发生变化");
                expected.Add("artifacts.json");
            }
            CheckAssets(temp,row);
            Check(expected.SetEquals(Directory.EnumerateFileSystemEntries(temp).Select(p=>Path.GetFileName(p)!)),"准备结果文件集合无效");
            Directory.Move(temp,target);
            // Keep classification with the signed proof, never in mod.json or pair.package input.
            if(receipt) {
                Console.WriteLine(JsonSerializer.Serialize(new {
                    directory=target,installed=false,preview,
                    catalogBase64=Convert.ToBase64String(raw),signature
                },Format));
            } else {
                if(row.IsPatch) Console.Error.WriteLine($"【{PatchTitle}】 {row.Id} · {row.PatchNotice}");
                Console.WriteLine(target);
            }
        } finally { if(Directory.Exists(temp)) Directory.Delete(temp,true); }
    }
}
