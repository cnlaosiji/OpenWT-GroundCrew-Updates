using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using static System.Security.Cryptography.DSASignatureFormat;

internal static partial class Program
{
    const string Product = "OpenWT-GroundCrew", Exe = "OpenWTLauncher.exe";
    const string Mod = "wop.fc.zip", Adapter = "wop.fc.adapter.zip";
    const string Build = "2.63.0.32-9501ac2dfa2269b3";
    static readonly UTF8Encoding Utf8 = new(false, true);
    static readonly JsonSerializerOptions Format = new() {
        WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
    };
    static void Check(bool ok, string error)
    {
        if (!ok) throw new InvalidDataException(error);
    }

    static int Main(string[] args)
    {
        try {
            if (args.Length == 0 || args[0] == "--help") {
                Console.WriteLine("""
                OpenWT 地勤站 | 离线发布工具
                pin --public SPKI.pem
                launcher --channel stable|beta --version X.Y.Z --exe PATH
                catalog --delivery DIR
                  两种打包命令均需 --out ROOT --notes FILE --key PRIVATE.pem|- --public SPKI.pem --current X.Y.Z
                batch --input DIR --baseline FILE --out NEW_DIR --key PRIVATE.pem|- --public SPKI.pem [--previous ASSETS]
                verify --channel mods --dir ASSETS --baseline FILE --public SPKI.pem
                preview --dir ASSETS --id ID --current X.Y.Z --public SPKI.pem [--build BUILD] [--installed FILE]
                stage --dir ASSETS --id ID --current X.Y.Z --public SPKI.pem --out NEW_DIR --confirm TOKEN [--build BUILD] [--installed FILE] [--format json]
                stage --dir ASSETS --out NEW_DIR --public SPKI.pem --current X.Y.Z
                verify --channel stable|beta|mods --dir DIR --public SPKI.pem --current X.Y.Z
                """);
                return args.Length == 0 ? 2 : 0;
            }
            var options = new Dictionary<string,string>(StringComparer.Ordinal);
            for (int i=1; i<args.Length; i+=2) {
                Check(args[i].StartsWith("--") && i+1<args.Length && !string.IsNullOrWhiteSpace(args[i+1]), "参数不完整");
                options.Add(args[i][2..], args[i+1]);
            }
            string Take(string name) => options.Remove(name,out var v) ? v : throw new ArgumentException("缺少 --"+name);
            void Done() => Check(options.Count==0,"存在未知参数");
            var pubPath=Take("public");
            if(args[0] is "stage" or "batch" or "preview" or "verify") pubPath=LocalPath(pubPath);
            using var pub = ReadKey(pubPath, false);
            var fingerprint = Hash(pub.ExportSubjectPublicKeyInfo());
            if (args[0]=="pin") { Done(); Console.WriteLine(fingerprint); return 0; }
#if ISOLATED_TEST
            Console.Error.WriteLine("仅供隔离测试，不得用于发布");
#else
            var pin = Assembly.GetExecutingAssembly().GetCustomAttributes<AssemblyMetadataAttribute>()
                .Single(a=>a.Key=="PublisherPin").Value;
            Check(pin==fingerprint && fingerprint is not ("a8a4bbb826a77d8f80e4e306eb8b08ec85fed0959b56a5bdde03591f61db959f" or
                "2cdfe26c08fc9e85164665a0cbb86916bb4ad7f063a558e94ad529d1c07af3c3"), "未配置发布者指纹或公钥不匹配");
#endif
            if(args[0]=="batch") {
                var input=LocalPath(Take("input"));
                var destination=LocalPath(Take("out"));
                var baseline=Versions(Take("baseline"));
                var previous=options.Remove("previous",out var before) ? LocalPath(before) : null;
                var keyPath=Take("key");
                Done();
                var privatePath=keyPath=="-"?"-":LocalPath(keyPath);
                Check(!Under(input,privatePath) && !Under(destination,privatePath),"私钥必须位于交付目录之外");
                using var batchKey=ReadKey(privatePath,true);
                Check(Hash(batchKey.ExportSubjectPublicKeyInfo())==fingerprint,"签名私钥不匹配");
                Batch(input,destination,baseline,previous,batchKey,pub);
                Console.WriteLine(Path.Combine(destination,"assets"));
                return 0;
            }
            if(args[0]=="verify" && options.Remove("baseline",out var baselineFile)) {
                var folder=LocalPath(Take("dir"));
                Check(Take("channel")=="mods","需要 mods 通道");
                var previous=options.Remove("previous",out var prev)?Catalog(LocalPath(prev),pub):null;
                Done();
                var rows=Catalog(folder,pub).Rows;
                CheckVersions(rows,Versions(baselineFile),previous);
                Console.WriteLine($"验证通过 {rows.Count} 项");
                foreach(var patch in rows.Values.Where(r=>r.IsPatch))
                    Console.WriteLine($"【{PatchTitle}】 {patch.Id} · {patch.PatchNotice}");
                return 0;
            }
            var current = Parse(Take("current"));
            if(args[0]=="preview" || (args[0] is "stage" or "verify" && options.ContainsKey("id"))) {
                var folder=LocalPath(Take("dir"));
                var id=Take("id");
                var build=options.Remove("build",out var game)?game:Build;
                var installed=options.Remove("installed",out var state)?Versions(state):new Dictionary<string,Version>();
                if(options.Remove("channel",out var ch)) Check(ch=="mods","仅支持 mods");
                var target=args[0]=="stage"?LocalPath(Take("out")):null;
                var confirmation=args[0]=="stage"?Take("confirm"):null;
                var receipt=options.Remove("format",out var format);
                Check(!receipt || (target!=null && format=="json"),"仅按条目 stage 支持 --format json");
                Done();
                SelectMod(folder,id,current,build,installed,target,confirmation,pub,receipt);
                return 0;
            }
            if (args[0]=="stage") {
                var dir=LocalPath(Take("dir"));
                var target=LocalPath(Take("out"));
                if(options.ContainsKey("channel")) Check(Take("channel")=="mods","stage 仅支持 mods");
                Done();
                Stage(dir,target,current,pub);
                Console.WriteLine(target);
                return 0;
            }
            if (args[0]=="verify") {
                var dir=Take("dir");
                var channel=Take("channel");
                Done();
                Console.WriteLine("验证通过 "+Verify(dir,channel,current,pub).Version);
                return 0;
            }
            var root=Path.GetFullPath(Take("out"));
            var notes=Utf8.GetString(ReadSmall(Take("notes"))).TrimStart('\uFEFF').Trim();
            var keyArg=Take("key");
            var secret=keyArg=="-"?"-":Path.GetFullPath(keyArg);
            Check(!Under(root,secret),"私钥必须在待发布目录之外");
            using var signer=ReadKey(secret,true);
            Check(Hash(signer.ExportSubjectPublicKeyInfo())==fingerprint,"签名私钥不匹配");
            switch(args[0]) {
                case "launcher":
                    var lane=Take("channel");
                    Check(lane is "stable" or "beta","启动器通道无效");
                    var version=Take("version");
                    var exe=Path.GetFullPath(Take("exe"));
                    Done();
                    Check(exe.EndsWith(".exe",StringComparison.OrdinalIgnoreCase),"需要 EXE");
                    Pack(lane,version,notes,current,root,signer,pub,exe,null);
                    break;
                case "catalog":
                    var delivery=Path.GetFullPath(Take("delivery"));
                    Done();
                    Check(!Under(delivery,secret),"私钥必须在交付目录之外");
                    var a=Json(ReadSmall(Path.Combine(delivery,"artifacts.json")));
                    Fields(a,"schema","id","version","buildId","mod","adapter");
                    Check(a.GetProperty("schema").GetInt32()==1 && S(a,"id")=="wop.fc" &&
                        S(a,"buildId")==Build && S(a,"mod")==Mod && S(a,"adapter")==Adapter,"交付元数据不匹配");
                    Pack("mods",S(a,"version"),notes,current,root,signer,pub,
                        Path.Combine(delivery,Mod),Path.Combine(delivery,Adapter));
                    break;
                default: throw new ArgumentException("未知命令");
            }
            return 0;
        } catch(Exception e) { Console.Error.WriteLine("失败 "+e.Message); return 1; }
    }

    static bool Under(string root,string path) =>
        path.StartsWith(Path.TrimEndingDirectorySeparator(root)+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase);
    static string Hash(byte[] data) => Convert.ToHexStringLower(SHA256.HashData(data));
    static ECDsa ReadKey(string path,bool secret)
    {
        if(secret && path=="-") Check(Console.IsInputRedirected,"请从管道提供 PEM，禁止在终端直接输入");
        var pem=secret && path=="-" ? Console.In.ReadToEnd().Trim() : Utf8.GetString(ReadSmall(path)).Trim();
        var fields=PemEncoding.Find(pem);
        var label=pem[fields.Label];
        Check(pem[fields.Location]==pem && (secret ? label is "PRIVATE KEY" or "EC PRIVATE KEY" : label=="PUBLIC KEY"),"PEM 类型或数量错误");
        var key=ECDsa.Create();
        try {
            if(secret) key.ImportFromPem(pem);
            else {
                var der=Convert.FromBase64String(pem[fields.Base64Data]);
                key.ImportSubjectPublicKeyInfo(der,out int count);
                Check(count==der.Length,"公钥包含额外字节");
            }
            Check(key.ExportParameters(false).Curve.Oid.Value=="1.2.840.10045.3.1.7","需要 P-256 密钥");
            return key;
        } catch { key.Dispose(); throw; }
    }
    static byte[] ReadSmall(string path)
    {
        using var f=File.OpenRead(path);
        Check(f.Length is >0 and <=1048576,"文件大小不符 "+Path.GetFileName(path));
        var bytes=new byte[f.Length];
        f.ReadExactly(bytes);
        return bytes;
    }
    static Version Parse(string v)
    {
        Check(Regex.IsMatch(v,@"\A(0|[1-9][0-9]{0,9})(\.(0|[1-9][0-9]{0,9})){2}\z"),"版本必须为规范三段整数");
        Check(v.Split('.').All(p=>p.Length<=5 && int.Parse(p)<=65534),"版本分段最大 65534");
        return Version.Parse(v);
    }
    static JsonElement Json(byte[] bytes)
    {
        using var doc=JsonDocument.Parse(bytes,new JsonDocumentOptions { AllowDuplicateProperties=false });
        return doc.RootElement.Clone();
    }
    static string S(JsonElement e,string name) => e.GetProperty(name).GetString() ?? throw new InvalidDataException(name);
    static void Fields(JsonElement obj,params string[] names) =>
        Check(obj.EnumerateObject().Select(p=>p.Name).ToHashSet().SetEquals(names),"字段不符合 v1");
    static string Manifest(string lane) => lane switch {
        "stable"=>"latest.json","beta"=>"beta.json","mods"=>"catalog.json",_=>throw new ArgumentException("通道无效")
    };
    static string Tag(string lane,string v) => (lane=="mods"?"wop.fc-v":lane=="beta"?"beta-v":"v")+v;
    static string Repo(string lane) => "https://github.com/cnlaosiji/"+Product+(lane=="mods"?"-Updates":"");
    static string Url(string lane,string v,string file) => $"{Repo(lane)}/releases/download/{Tag(lane,v)}/{file}";

    static void Pack(string lane,string v,string notes,Version current,string root,ECDsa signer,ECDsa pub,string first,string? second)
    {
        var version=Parse(v);
        Check(version>current,"禁止降级或重复版本");
        Check(!string.IsNullOrWhiteSpace(notes) && notes.Length<=16000 && !notes.Contains("-----BEGIN",StringComparison.Ordinal),"说明为空、过长或包含 PEM");
        var parent=Directory.CreateDirectory(Path.Combine(root,lane)).FullName;
        using var gate=File.Open(Path.Combine(parent,".lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None);
        foreach(var old in Directory.EnumerateDirectories(parent)) {
            var name=Path.GetFileName(old);
            if (!name.StartsWith(".tmp-",StringComparison.Ordinal))
                Check(version>Parse(name),"待发布目录已有相同或更新版本");
        }
        var target=Path.Combine(parent,v);
        var stage=Path.Combine(parent,".tmp-"+Guid.NewGuid().ToString("N"));
        var assets=Directory.CreateDirectory(Path.Combine(stage,"assets")).FullName;
        try {
            Check(new FileInfo(first).Length is >0 and <=268435456 &&
                (second==null || new FileInfo(second).Length is >0 and <=268435456),"附件最大 256 MiB");
            CopyPayload(first,Path.Combine(assets,second==null?Exe:Mod));
            if(second!=null) CopyPayload(second,Path.Combine(assets,Adapter));
            var bytes=Describe(assets,lane,v,notes);
            Check(bytes.Length<=65536,"清单超过 65536 字节");
            var name=Manifest(lane);
            File.WriteAllBytes(Path.Combine(assets,name),bytes);
            var sig=signer.SignData(bytes,HashAlgorithmName.SHA256,IeeeP1363FixedFieldConcatenation);
            File.WriteAllText(Path.Combine(assets,name+".sig"),Convert.ToBase64String(sig),Utf8);
            var list=Directory.GetFiles(assets).Order().Select(p=>"- "+Path.GetFileName(p)+"  "+Digest(p));
            var draft=$"# OpenWT 地勤站 · {Tag(lane,v)}\n\n独立维护的第三方社区项目 · {lane}\n\n{notes}\n\n"+
                (second==null?"":$"适用构建 {Build}，模组沿用上游 OpenWT ModSDK API 2，需配套适配包。\n\n")+
                $"发布目标 {Repo(lane)}\n\n## 附件与 SHA-256\n\n"+string.Join("\n",list)+"\n";
            File.WriteAllText(Path.Combine(stage,"draft.md"),draft,Utf8);
            Verify(assets,lane,current,pub);
            Directory.Move(stage,target);
            Console.WriteLine(target);
        } finally { if(Directory.Exists(stage)) Directory.Delete(stage,true); }
    }
    static void CopyPayload(string source,string target)
    {
        Check(!File.GetAttributes(source).HasFlag(FileAttributes.ReparsePoint),"交付文件不得为链接");
        using var f=File.OpenRead(source);
        using var dest=new FileStream(target,FileMode.CreateNew,FileAccess.Write,FileShare.None);
        var buffer=new byte[65536+64];
        int carry=0;
        while(true) {
            int n=f.Read(buffer,carry,65536);
            if(n==0) break;
            var block=buffer.AsSpan(0,n+carry);
            Check(block.IndexOf("PRIVATE KEY-----"u8)<0,"附件包含私钥标记");
            dest.Write(buffer,carry,n);
            carry=Math.Min(64,block.Length);
            block[^carry..].CopyTo(buffer);
        }
    }

    static string Digest(string path)
    {
        using var f=File.OpenRead(path);
        return Convert.ToHexStringLower(SHA256.HashData(f));
    }
    static byte[] Describe(string dir,string lane,string v,string notes)
    {
        object Asset(string file) {
            var path=Path.Combine(dir,file);
            return new {file,url=Url(lane,v,file),size=new FileInfo(path).Length,sha256=Digest(path)};
        }
        if (lane=="mods") CheckPair(dir,v);
        if (lane=="mods") return JsonSerializer.SerializeToUtf8Bytes(new {
            schema=1,product=Product+"-Updates",mods=new[]{new {
                id="wop.fc",version=v,buildId=Build,apiVersion=2,mod=Asset(Mod),adapter=Asset(Adapter),notes
            }}
        },Format);
        var path=Path.Combine(dir,Exe);
        CheckExe(path,v);
        return JsonSerializer.SerializeToUtf8Bytes(new {
            schema=1,product=Product,channel=lane,version=v,url=Url(lane,v,Exe),
            size=new FileInfo(path).Length,sha256=Digest(path),notes
        },Format);
    }

    sealed record Verified(string Version,byte[] Raw,string Signature);
    static Verified Verify(string dir,string lane,Version current,ECDsa pub)
    {
        var name=Manifest(lane);
        string[] files=lane=="mods"?[name,name+".sig",Mod,Adapter]:[name,name+".sig",Exe];
        Check(Directory.EnumerateFileSystemEntries(dir).Select(Path.GetFileName).ToHashSet().SetEquals(files),"附件列表不匹配");
        foreach(var file in files) Check((File.GetAttributes(Path.Combine(dir,file)) & (FileAttributes.Directory|FileAttributes.ReparsePoint))==0,"只允许普通文件");
        var (data,b64)=Authenticate(dir,name,pub);
        var obj=Json(data);
        Check(obj.GetProperty("schema").GetInt32()==1,"schema 无效");
        var entry=lane=="mods"?obj.GetProperty("mods")[0]:obj;
        if(lane=="mods") {
            Check(entry.GetProperty("apiVersion").GetInt32()==2 &&
                entry.GetProperty("mod").GetProperty("size").GetInt64()>0 &&
                entry.GetProperty("adapter").GetProperty("size").GetInt64()>0,"模组字段无效");
        } else Check(entry.GetProperty("size").GetInt64()>0,"size 无效");
        var v=S(entry,"version");
        Check(Parse(v)>current,"禁止降级或重复版本");
        var notes=S(entry,"notes");
        Check(!string.IsNullOrWhiteSpace(notes) && notes.Length<=16000,"说明不合规");
        var expected=Json(Describe(dir,lane,v,notes));
        Check(JsonElement.DeepEquals(obj,expected),"清单字段、下载地址、大小或哈希不一致");
        return new Verified(v,data,b64);
    }
    static (byte[] Raw,string Signature) Authenticate(string dir,string name,ECDsa pub)
    {
        var data=ReadSmall(Path.Combine(dir,name));
        Check(data.Length<=65536,"清单超过 65536 字节");
        var b64=Utf8.GetString(ReadSmall(Path.Combine(dir,name+".sig")));
        var sig=Convert.FromBase64String(b64);
        Check(sig.Length==64 && Convert.ToBase64String(sig)==b64 &&
            pub.VerifyData(data,sig,HashAlgorithmName.SHA256,IeeeP1363FixedFieldConcatenation),"签名无效");
        return (data,b64);
    }
}
