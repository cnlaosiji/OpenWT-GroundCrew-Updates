// SPDX-License-Identifier: GPL-3.0-only
using System.Security.Cryptography;
using System.Text.Json;
using static GroundCrew.Publisher.FixesContract;

namespace GroundCrew.Publisher;
internal static class Program
{
    internal const string License="LICENSE", Notice="OPENWT-NOTICE.txt";
    static readonly Dictionary<string,string> Notices=new() {
        [License]="bfde1fd94c3b17b89fbbfa6321660c8284f631bf126db1e0a32c897944a842db",
        [Notice]="3b76d6e6bb4e75b4ed308519687a7d6f8fcc02cbee6779bc2e7629a1f1fd16d2"
    };
    static string Local(string path) {
        var full=Path.GetFullPath(path);
        Check(!full.StartsWith(@"\\") && !full.StartsWith("//"),"禁止网络路径");
        return full;
    }
    internal static byte[] Read(string path,int limit) {
        Check((File.GetAttributes(path)&(FileAttributes.Directory|FileAttributes.ReparsePoint))==0,"需要普通文件");
        using var f=File.OpenRead(path);
        Check(f.Length>0 && f.Length<=limit,"文件大小不符 "+Path.GetFileName(path));
        var bytes=new byte[(int)f.Length]; f.ReadExactly(bytes); return bytes;
    }
    internal static Dictionary<string,byte[]> Payload(string root) {
        var output=new Dictionary<string,byte[]>();
        var raw=Read(Path.Combine(root,Zip),ZipSize);
        VerifyPackage(raw);
        output.Add(Zip,raw);
        foreach(var p in Notices) {
            var bytes=Read(Path.Combine(root,p.Key),65536);
            Check(Hash(bytes)==p.Value,"许可附件不匹配 "+p.Key);
            output.Add(p.Key,bytes);
        }
        return output;
    }
    internal static byte[] Sign(ECDsa key,byte[] raw) =>
        Text.GetBytes(Convert.ToBase64String(key.SignData(raw,HashAlgorithmName.SHA256,P1363)));

    internal static void Verify(string dir,ECDsa pub,string game,string build,string current) {
        var names=new HashSet<string>{FixesContract.Index,FixesContract.Index+".sig",Zip,License,Notice};
        Check(names.SetEquals(Directory.EnumerateFileSystemEntries(dir).Select(p=>Path.GetFileName(p)!)),"候选附件集合不符");
        var raw=Read(Path.Combine(dir,FixesContract.Index),65536);
        var sig=Read(Path.Combine(dir,FixesContract.Index+".sig"),88);
        VerifyWithKey(pub,raw,sig,game,build,current);
        Payload(dir);
    }

    static ECDsa ReadSecret(ECDsa pub) {
        Check(Console.IsInputRedirected,"私钥只允许来自标准输入");
        var secret=ECDsa.Create();
        try {
            char[] buffer=new char[16385];
            try {
                int count=Console.In.ReadBlock(buffer,0,buffer.Length);
                Check(count>0 && count<buffer.Length,"无效密钥长度");
                var span=buffer.AsSpan(0,count).Trim();
                var one=PemEncoding.Find(span);
                Check(one.Location.GetOffsetAndLength(span.Length).Length==span.Length &&
                    (span[one.Label].SequenceEqual("PRIVATE KEY") || span[one.Label].SequenceEqual("EC PRIVATE KEY")),
                    "无效 PEM");
                secret.ImportFromPem(span);
                Check(Pin(secret)==Pin(pub),"密钥不匹配");
                return secret;
            } finally { Array.Clear(buffer); }
        } catch {
            secret.Dispose();
            throw new InvalidDataException("无法读取匹配的私钥");
        }
    }

    static string Create(string output,ECDsa signer,bool demo) {
        var parent=Path.GetDirectoryName(output);
        Check(!Path.Exists(output) && parent!=null,"输出必须为新目录");
        var raw=Read(FixesContract.Index,65536);
        CheckIndex(raw,Game,Build,"0.0.0");
        var files=Payload("data");
        files.Add(FixesContract.Index,raw);
        files.Add(FixesContract.Index+".sig",Sign(signer,raw));
        var work=Path.Combine(parent!,".stage-"+Guid.NewGuid().ToString("N"));
        var dir=demo?Path.Combine(work,"assets"):work;
        Directory.CreateDirectory(dir);
        try {
            foreach(var p in files) {
                using var f=new FileStream(Path.Combine(dir,p.Key),FileMode.CreateNew,FileAccess.Write,FileShare.None);
                f.Write(p.Value);
            }
            using var pub=Public(signer.ExportSubjectPublicKeyInfoPem(),demo?Pin(signer):ProductionPin);
            Verify(dir,pub,Game,Build,"0.0.0");
            if(demo) File.WriteAllText(Path.Combine(work,"test-public.pem"),pub.ExportSubjectPublicKeyInfoPem(),Text);
            Directory.Move(work,output);
        } finally { if(Directory.Exists(work)) Directory.Delete(work,true); }
        return demo?Path.Combine(output,"assets"):output;
    }

    static void Success(string mode,string dir,string pin) {
        Console.WriteLine(JsonSerializer.Serialize(new {ok=true,mode,dir,spkiSha256=pin,id=Id,version=Target,
            buildId=Build,sha256=ZipHash,manifestSha256=RawHash,verified=true,installed=false,uploaded=false}));
    }

    static int Main(string[] args) {
        try {
            if(args.Length==0 || args[0]=="--help") {
                Console.WriteLine("""
                demo --out NEW_DIR
                selftest
                verify-test --dir DIR --public TEST_PUBLIC.pem --pin TEST_SHA256 --game 1.0.2 --build 2.63.0.32-9501ac2dfa2269b3 --current 0.0.0
                verify --dir DIR --public CATALOG.pem --game 1.0.2 --build 2.63.0.32-9501ac2dfa2269b3 --current 0.0.0
                sign --out NEW_DIR --public CATALOG.pem --key -
                """);
                return args.Length==0?2:0;
            }
            var mode=args[0];
            var options=new Dictionary<string,string>();
            for(int i=1;i<args.Length;i+=2) {
                Check(i+1<args.Length && args[i].StartsWith("--") && !string.IsNullOrWhiteSpace(args[i+1]),"参数错误");
                Check(options.TryAdd(args[i],args[i+1]),"重复参数");
            }
            string Take(string k)=>options.Remove("--"+k,out var val)?val:throw new ArgumentException("缺少 --"+k);
            void End()=>Check(options.Count==0,"未知或不允许的参数");
            if(mode=="selftest") {End(); OfflineChecks.Run();return 0;}
            if(mode=="demo") {
                var output=Local(Take("out"));End();
                using var key=ECDsa.Create(ECCurve.NamedCurves.nistP256);
                Success(mode,Create(output,key,true),Pin(key));return 0;
            }
            Check(mode is "sign" or "verify" or "verify-test","命令不支持");
            string pin=mode=="verify-test"?Take("pin"):ProductionPin;
            Check(mode!="verify-test" || pin!=ProductionPin,"测试路径不接受正式公钥");
            using var pub=Public(Text.GetString(Read(Local(Take("public")),4096)),pin);
            if(mode=="sign") {
                var output=Local(Take("out"));
                Check(Take("key")=="-","仅接受 --key -");End();
                using var key=ReadSecret(pub);
                Success(mode,Create(output,key,false),pin);
            } else {
                var dir=Local(Take("dir"));var game=Take("game");var build=Take("build");var current=Take("current");End();
                Verify(dir,pub,game,build,current);
                Success(mode,dir,pin);
            }
            return 0;
        } catch(Exception ex) {
            Console.Error.WriteLine(JsonSerializer.Serialize(new {ok=false,error=ex.Message}));
            return 1;
        }
    }
}

