using System.IO.Compression;
using System.Reflection.PortableExecutable;
using System.Text.RegularExpressions;

internal static partial class Program
{
    static void CheckExe(string path,string version)
    {
        Check(new FileInfo(path).Length is >0 and <=268435456,"EXE 最大 256 MiB");
        using var f=File.OpenRead(path);
        using var pe=new PEReader(f);
        var h=pe.PEHeaders;
        Check(h.PEHeader!=null && h.IsExe && !h.IsDll && h.SectionHeaders.Length>0 &&
            h.SectionHeaders.All(s=>s.PointerToRawData>=0 && s.SizeOfRawData>=0 &&
                (long)s.PointerToRawData+s.SizeOfRawData<=f.Length),"EXE 结构无效");
        var info=System.Diagnostics.FileVersionInfo.GetVersionInfo(path);
        Check(info.ProductName=="OpenWT GroundCrew","EXE 产品不匹配");
        Check($"{info.FileMajorPart}.{info.FileMinorPart}.{info.FileBuildPart}"==version &&
            info.FilePrivatePart==0,"EXE 版本不匹配");
    }

    static readonly uint[] CrcTable=Enumerable.Range(0,256).Select(i=>{
        var c=(uint)i;
        for(int b=0;b<8;b++) c=(c&1)!=0?0xedb88320u^(c>>1):c>>1;
        return c;
    }).ToArray();

    static Dictionary<string,byte[]> CheckZip(string path,bool native,bool general=false)
    {
        using var f=File.OpenRead(path);
        Check(f.Length is >=22 and <=268435456,"ZIP 大小不符");
        using var reader=new BinaryReader(f,Utf8,true);
        Check(reader.ReadUInt32()==0x04034b50,"需要普通 ZIP，禁止自解压包");
        f.Position=f.Length-22;
        Check(reader.ReadUInt32()==0x06054b50,"ZIP 不得带尾注或后缀");
        f.Position=0;
        using var zip=new ZipArchive(f,ZipArchiveMode.Read,false,Utf8);
        Check(zip.Entries.Count is >0 and <=4096,"ZIP 条目数不符合限制");
        var paths=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var dirs=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var files=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        long total=0;
        var content=new Dictionary<string,byte[]>(StringComparer.Ordinal);
        var buf=new byte[65536];
        foreach(var e in zip.Entries) {
            var isDir=e.FullName.EndsWith('/');
            var name=isDir?e.FullName[..^1]:e.FullName;
            var parts=name.Split('/');
            Check(name.Length<=240 && paths.Add(name) &&
                parts.All(p=>p.Length>0 && !p.EndsWith('.') && !p.EndsWith(' ') &&
                    !Regex.IsMatch(p,@"[\\:*?""<>|\x00-\x1f]|^(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]) *(?:\.|$)",RegexOptions.IgnoreCase|RegexOptions.CultureInvariant)),
                "ZIP 路径不安全或重复");
            for(int i=1;i<parts.Length;i++) dirs.Add(string.Join('/',parts[..i]));
            var type=(e.ExternalAttributes>>28)&0xf;
            Check((type==0 || type==(isDir?4:8)) && (e.ExternalAttributes&0x400)==0,"禁止链接或特殊文件");
            Check(e.Length is >=0 and <=134217728 && (total+=e.Length)<=536870912,"解压大小超限");
            if(isDir && general && e.Length==0) { dirs.Add(name); continue; }
            Check(!isDir,"不允许独立目录项");
            files.Add(name);
            Check(!Regex.IsMatch(name,@"\.(exe|com|scr|msi|bat|cmd|ps1|py|pyc|sh|js|pk8|der|pyd|vbs|lnk|hta|dll|sys|pfx|p12|key|pem|ppk|zip|7z|rar)$|(^|/)(\.env|id_rsa|id_ed25519)$",RegexOptions.IgnoreCase|RegexOptions.CultureInvariant),
                "禁止可执行安装包、嵌套包或密钥文件");
            Check(e.Length is >0 and <=16777216,"ZIP 条目为空或超过 16 MiB");
            Check(general || (native ? name is "mod.json" or Policy : name is "adapter.json" or Payload),
                "不在包文件白名单内");
            using var input=e.Open();
            using var json=new MemoryStream();
            uint crc=uint.MaxValue;
            long count=0;
            string carry="";
            while(true) {
                int n=input.Read(buf);
                if(n==0) break;
                count+=n;
                Check(count<=e.Length,"解压长度超限");
                for(int i=0;i<n;i++) crc=CrcTable[(crc^buf[i])&255]^(crc>>8);
                var chunk=carry+System.Text.Encoding.ASCII.GetString(buf,0,n);
                Check(!chunk.Contains("PRIVATE KEY-----",StringComparison.Ordinal),"压缩包包含私钥标记");
                carry=chunk.Length>32?chunk[^32..]:chunk;
                if(!general || name=="mod.json") json.Write(buf,0,n);
            }
            Check(count==e.Length && ~crc==e.Crc32,"ZIP 长度或 CRC 错误");
            if(!general || name=="mod.json") content.Add(name,json.ToArray());
        }
        Check(!files.Overlaps(dirs) && (general?content.ContainsKey("mod.json"):content.Count==2),"ZIP 缺少必要文件或存在路径冲突");
        return content;
    }

    const string Policy="scripts/policy_common.das", Payload="session-patches.json";
    const string Stock="6e36c25755b55ef47067e15cefccd2f7d8ed079fc2fc89fc3bac972f577b5595";
    static bool Hex(string value) => Regex.IsMatch(value,@"\A[0-9a-f]{64}\z");

    static void CheckPair(string dir,string version)
    {
        var modFile=Path.Combine(dir,Mod);
        var native=CheckZip(modFile,true);
        var m=Json(native["mod.json"]);
        Check(m.GetProperty("apiVersion").GetInt32()==2 && S(m,"id")=="wop.fc" &&
            S(m,"version")==version && !string.IsNullOrWhiteSpace(Utf8.GetString(native[Policy])),"原生 mod.json 或策略不匹配");
        Check(m.GetProperty("provides").EnumerateArray().Any(p=>S(p,"id")=="wop.fc.script.policy" &&
              S(p,"type")=="gameplay.script" &&
              p.GetProperty("data").GetProperty("scripts").EnumerateArray().Any(a=>a.GetString()==Policy)),
              "模组未声明火控策略");
        var adapter=CheckZip(Path.Combine(dir,Adapter),false);
        var a=Json(adapter["adapter.json"]);
        Fields(a,"schema","kind","id","version","buildId","modSha256","policySha256","payload","payloadSha256",
            "upstreamComposer","composerSha256","helperSha256");
        Check(a.GetProperty("schema").GetInt32()==1 && S(a,"kind")=="groundcrew.session-adapter" &&
            S(a,"id")=="wop.fc" && S(a,"version")==version && S(a,"buildId")==Build &&
            S(a,"upstreamComposer")==Stock && Hex(S(a,"composerSha256")) && Hex(S(a,"helperSha256")),
            "适配器版本、构建或合成器不匹配");
        var policy=Hash(native[Policy]);
        Check(S(a,"modSha256")==Digest(modFile) && S(a,"policySha256")==policy &&
            S(a,"payload")==Payload && S(a,"payloadSha256")==Hash(adapter[Payload]),"适配包绑定哈希不匹配");
        var data=Json(adapter[Payload]);
        Fields(data,"version","policy","game","gui");
        var p=data.GetProperty("policy");
        Fields(p,"path","sha256");
        Check(S(data,"version")==version && S(p,"path")=="game/es/mod_wop_fc_policy_common.das" &&
            S(p,"sha256")==policy,"适配数据与策略不匹配");
        foreach(var group in new[]{"game","gui"}) {
            int changes=0;
            foreach(var row in data.GetProperty(group).EnumerateObject()) {
                Check(Regex.IsMatch(row.Name,group=="game"?@"\Agame/es/[a-z0-9_]+\.das\z":
                    @"\A(?:gui/offline/[a-z0-9_]+\.tpl|scripts/offline/[a-z0-9_]+\.nut)\z"),"适配目标无效");
                var item=row.Value;
                Fields(item,"before","after","edits");
                Check((item.GetProperty("before").ValueKind==System.Text.Json.JsonValueKind.Null ||
                    Hex(S(item,"before"))) && Hex(S(item,"after")),"适配条目指纹无效");
                int prev=0;
                foreach(var edit in item.GetProperty("edits").EnumerateArray()) {
                    Check(edit.GetArrayLength()==3 && edit[0].GetInt32()>=prev &&
                        edit[1].GetInt32()>=edit[0].GetInt32() && edit[2].GetString()!=null,"适配编辑范围错误");
                    prev=edit[1].GetInt32();
                    if(prev!=edit[0].GetInt32() || edit[2].GetString()!.Length>0) changes++;
                }
            }
            Check(changes>0,"适配数据为空");
        }
    }
}
