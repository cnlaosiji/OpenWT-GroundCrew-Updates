using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;

internal static partial class Program
{
    static string LocalPath(string path)
    {
        var full=Path.TrimEndingDirectorySeparator(Path.GetFullPath(path));
        Check(!full.StartsWith(@"\\") && !full.StartsWith("//") &&
            new DriveInfo(Path.GetPathRoot(full)!).DriveType!=DriveType.Network,"stage 只允许本地路径");
        var chain=new Stack<string>();
        for(string? p=full;p!=null;p=Path.GetDirectoryName(p)) chain.Push(p);
        foreach(var p in chain) {
            try {
                Check((File.GetAttributes(p)&FileAttributes.ReparsePoint)==0,"禁止重解析路径");
            } catch(FileNotFoundException) { break; }
              catch(DirectoryNotFoundException) { break; }
        }
        return full;
    }

    static void Stage(string source,string target,Version current,ECDsa pub)
    {
        Check(!Under(source,target) && !Path.Exists(target),"需要独立且不存在的输出目录");
        var signed=Verify(source,"mods",current,pub);
        var parent=Path.GetDirectoryName(target) ?? throw new InvalidDataException("无效输出目录");
        var temp=Path.Combine(parent,".stage-"+Guid.NewGuid().ToString("N"));
        var catalog=Path.Combine(temp,Manifest("mods"));
        Directory.CreateDirectory(temp);
        try {
            // Keep the originally authenticated bytes even if the input directory changes.
            File.WriteAllBytes(catalog,signed.Raw);
            File.WriteAllText(catalog+".sig",signed.Signature,Utf8);
            foreach(var file in new[]{Mod,Adapter}) {
                var src=Path.Combine(source,file);
                Check(new FileInfo(src).Length<=1048576,"超过配对工具 ZIP 上限");
                CopyPayload(src,Path.Combine(temp,file));
            }
            var snapshot=Verify(temp,"mods",current,pub);
            Check(snapshot.Raw.AsSpan().SequenceEqual(signed.Raw) && snapshot.Signature==signed.Signature,
                "复制过程中签名清单发生变化");
            var obj=Json(snapshot.Raw);
            var item=obj.GetProperty("mods")[0];
            var metadata=new {
                schema=obj.GetProperty("schema").GetInt32(),id=S(item,"id"),version=S(item,"version"),
                buildId=S(item,"buildId"),mod=S(item.GetProperty("mod"),"file"),
                adapter=S(item.GetProperty("adapter"),"file")
            };
            foreach(var file in new[]{metadata.mod,metadata.adapter}) {
                var path=Path.Combine(temp,file);
                using var archive=ZipFile.OpenRead(path);
                Check(new FileInfo(path).Length<=1048576 && archive.Entries.All(e=>e.Length<1048576),
                    "超过配对工具大小上限");
                if(file==Mod) {
                    using var stream=archive.GetEntry("mod.json")!.Open();
                    using var doc=JsonDocument.Parse(stream);
                    Check(doc.RootElement.GetProperty("dependencies").GetArrayLength()==0,
                        "当前配对工具要求 dependencies 为空数组");
                }
            }
            File.Delete(catalog);
            File.Delete(catalog+".sig");
            var bytes=JsonSerializer.SerializeToUtf8Bytes(metadata,Format);
            var index=Path.Combine(temp,"artifacts.json");
            using(var output=new FileStream(index,FileMode.CreateNew,FileAccess.Write,FileShare.None))
                output.Write(bytes);
            Check(Directory.EnumerateFileSystemEntries(temp).Select(Path.GetFileName).ToHashSet()
                .SetEquals(["artifacts.json",metadata.mod,metadata.adapter]) &&
                ReadSmall(index).AsSpan().SequenceEqual(bytes) &&
                Digest(Path.Combine(temp,metadata.mod))==S(item.GetProperty("mod"),"sha256") &&
                Digest(Path.Combine(temp,metadata.adapter))==S(item.GetProperty("adapter"),"sha256"),
                "输出内容与签名数据不一致");
            Directory.Move(temp,target);
        } finally {
            if(Directory.Exists(temp)) Directory.Delete(temp,true);
        }
    }
}
