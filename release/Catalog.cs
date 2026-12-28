using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;

internal static partial class Program
{
    const string PatchCategory="版本补丁", PatchTitle="地勤站 · 游戏版本补丁";
    const string Index="catalog.json";
    sealed record Item(string Id,string Kind,string Version,string Game,string[] Dependencies,JsonElement Doc)
    {
        public string? Category => Doc.TryGetProperty("category",out var value)?value.GetString():null;
        public bool IsPatch => string.Equals(Category,PatchCategory,StringComparison.Ordinal);
        public string? PatchNotice => IsPatch?
            $"适用构建 {Game}。独立补丁版本 {Version}。本体版本不变，非上游官方升级，不自动安装。":null;
        public bool Paired => Kind=="paired";
        public string[] Files => Paired?[Id+".zip",Id+".adapter.zip"]:[Id+".zip"];
        public string Tag => Id+"-v"+Version;
        public string Url(string file) => Repo("mods")+"/releases/download/"+Tag+"/"+file;
    }
    sealed record SignedIndex(byte[] Raw,int Schema,Dictionary<string,Item> Rows);

    static string Id(string id)
    {
        Check(id.Length is >=2 and <=128 && Regex.IsMatch(id,@"\A(?!(?:core|con|aux|prn|nul|com[0-9]|lpt[0-9])(?:\.|\z))[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*\z"),
            "模组 ID 不符合 API 2 或文件名规则");
        return id;
    }
    static string[] Dependencies(JsonElement obj)
    {
        if(!obj.TryGetProperty("dependencies",out var deps)) return [];
        var names=deps.EnumerateArray().Select(v=>Id(v.GetString()??"")).ToArray();
        Check(names.Distinct().Count()==names.Length && names.Length<=128,"依赖项重复或过多");
        return names;
    }

    static Dictionary<string,Item> Rows(JsonElement doc,int schema,bool source)
    {
        Fields(doc,"schema","product","mods");
        Check(schema is 1 or 2 && doc.GetProperty("schema").GetInt32()==schema &&
            S(doc,"product")==Product+"-Updates","目录 schema 或 product 不匹配");
        var mods=doc.GetProperty("mods");
        Check(mods.GetArrayLength() is >0 and <=128 && (schema!=1 || mods.GetArrayLength()==1),"目录条目数量无效");
        var rows=new Dictionary<string,Item>();
        var paths=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach(var entry in mods.EnumerateArray()) {
            var id=Id(S(entry,"id"));
            var kind=schema==1?"paired":S(entry,"kind");
            var game=S(entry,"buildId");
            var version=S(entry,"version");
            Parse(version);
            Check(entry.GetProperty("apiVersion").GetInt32()==2 &&
                Regex.IsMatch(game,@"\A[0-9]{1,5}(?:\.[0-9]{1,5}){3}-[a-f0-9]{16}\z"),"API 或 buildId 无效");
            Check(kind is "native" or "paired" && (kind=="paired")== (id=="wop.fc"),"配对类型或 ID 无效");
            var row=new Item(id,kind,version,game,Dependencies(entry),entry);
            Check(!row.Paired || (game==Build && row.Dependencies.Length==0),"配对构建或依赖不符合要求");
            var fields=new HashSet<string>{"id","version","buildId","apiVersion","notes"};
            if(schema==2) {
                fields.Add("name"); fields.Add("kind");
                foreach(var opt in new[]{"author","description","category","dependencies"})
                    if(entry.TryGetProperty(opt,out _)) fields.Add(opt);
            }
            if(!source) {
                fields.Add("mod");
                if(row.Paired) fields.Add("adapter");
            }
            Fields(entry,fields.ToArray());
            foreach(var name in new[]{"notes","name","category","author","description"}) {
                if(!fields.Contains(name)) continue;
                var value=S(entry,name);
                Check(value.Length<=(name is "notes" or "description"?16000:256) &&
                    (name is not ("name" or "notes") || !string.IsNullOrWhiteSpace(value)) &&
                    !value.Contains("-----BEGIN",StringComparison.Ordinal) &&
                    !value.Any(c=>char.IsControl(c) && !(name is "notes" or "description" && c is '\r' or '\n' or '\t')),
                    "文本字段无效 "+name);
            }
            Check(rows.TryAdd(id,row),"目录 ID 重复");
            foreach(var file in row.Files) Check(paths.Add(file),"附件名冲突");
        }
        var done=new HashSet<string>();
        var visiting=new HashSet<string>();
        void Visit(string id) {
            if(done.Contains(id)) return;
            Check(visiting.Add(id),"检测到循环依赖");
            foreach(var dep in rows[id].Dependencies) {
                Check(rows.TryGetValue(dep,out var other) && other.Game==rows[id].Game,"缺失依赖或依赖构建不匹配 "+dep);
                Visit(dep);
            }
            visiting.Remove(id);
            done.Add(id);
        }
        foreach(var id in rows.Keys) Visit(id);
        return rows;
    }

    static void Regular(string file)
    {
        Check((File.GetAttributes(file)&(FileAttributes.Directory|FileAttributes.ReparsePoint))==0,"只允许普通文件");
    }

    static void CheckContent(string dir,Item row)
    {
        if(row.Paired) {
            CheckPair(dir,row.Version);
            foreach(var file in row.Files) {
                var path=Path.Combine(dir,file);
                using var zip=ZipFile.OpenRead(path);
                Check(new FileInfo(path).Length<=1048576 && zip.Entries.All(e=>e.Length<1048576),"超过配对工具大小上限");
            }
        }
        var content=CheckZip(Path.Combine(dir,row.Files[0]),true,true);
        var mod=Json(content["mod.json"]);
        Check(mod.GetProperty("apiVersion").GetInt32()==2 && S(mod,"id")==row.Id &&
            S(mod,"version")==row.Version && Dependencies(mod).Order().SequenceEqual(row.Dependencies.Order()),
            "mod.json 的 API、ID、版本或依赖与目录不一致");
        if(mod.TryGetProperty("defaultEnabled",out var enabled))
            Check(enabled.ValueKind is JsonValueKind.True or JsonValueKind.False,"defaultEnabled 必须为布尔值");
        foreach(var field in new[]{"provides","patches"})
            if(mod.TryGetProperty(field,out var list)) Check(list.ValueKind==JsonValueKind.Array,"原生声明必须为数组");
        if(row.Paired) Check(mod.GetProperty("dependencies").GetArrayLength()==0,"配对工具要求空依赖");
    }

    static void CheckAssets(string dir,Item row)
    {
        foreach(var file in row.Files) {
            var path=Path.Combine(dir,file);
            Regular(path);
            var a=row.Doc.GetProperty(file==row.Files[0]?"mod":"adapter");
            Fields(a,"file","url","size","sha256");
            var n=a.GetProperty("size").GetInt64();
            Check(S(a,"file")==file && S(a,"url")==row.Url(file) &&
                n is >0 and <=268435456 && new FileInfo(path).Length==n && S(a,"sha256")==Digest(path),
                "附件名、URL、大小或哈希不一致 "+file);
        }
        CheckContent(dir,row);
    }

    static SignedIndex Catalog(string dir,ECDsa pub)
    {
        Regular(Path.Combine(dir,Index));
        Regular(Path.Combine(dir,Index+".sig"));
        var (raw,_)=Authenticate(dir,Index,pub);
        var doc=Json(raw);
        int schema=doc.GetProperty("schema").GetInt32();
        var rows=Rows(doc,schema,false);
        var files=rows.Values.SelectMany(r=>r.Files).Append(Index).Append(Index+".sig").ToHashSet();
        Check(files.SetEquals(Directory.EnumerateFileSystemEntries(dir).Select(p=>Path.GetFileName(p)!)),"目录附件列表错误");
        foreach(var row in rows.Values) CheckAssets(dir,row);
        return new SignedIndex(raw,schema,rows);
    }

    static Dictionary<string,Version> Versions(string file) =>
        Json(ReadSmall(LocalPath(file))).EnumerateObject().ToDictionary(p=>Id(p.Name),p=>Parse(p.Value.GetString()??""));

    static void CheckVersions(Dictionary<string,Item> rows,Dictionary<string,Version> baseline,SignedIndex? previous)
    {
        if(previous!=null) Check(previous.Rows.Keys.All(rows.ContainsKey),"新目录遗漏旧条目");
        bool advanced=false;
        foreach(var row in rows.Values) {
            Check(baseline.TryGetValue(row.Id,out var floor),"缺少版本基线 "+row.Id);
            var next=Parse(row.Version);
            Item? prior=null;
            previous?.Rows.TryGetValue(row.Id,out prior);
            Check(next>=floor && (prior==null || next>=Parse(prior.Version)),"拒绝版本回退 "+row.Id);
            if(next==floor || prior?.Version==row.Version) {
                Check(prior!=null && prior.Version==row.Version && row.Game==prior.Game &&
                    row.Files.All(file=>{
                        var prop=file==row.Files[0]?"mod":"adapter";
                        return JsonElement.DeepEquals(row.Doc.GetProperty(prop),prior.Doc.GetProperty(prop));
                    }),"同版本必须有相同的已签名历史附件 "+row.Id);
            } else advanced=true;
        }
        Check(advanced,"没有更高版本的条目");
    }
}
