// SPDX-License-Identifier: GPL-3.0-only
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using static GroundCrew.Publisher.FixesContract;

namespace GroundCrew.Publisher;
static class OfflineChecks
{
    internal static void Run() {
        var passed=new List<string>();
        void Reject(string label,Action test) {
            try {test();}
            catch(Exception ex) when(ex is InvalidDataException or JsonException or FormatException or CryptographicException) {
                passed.Add(label);return;
            }
            throw new Exception("Unexpected acceptance "+label);
        }
        using var key=ECDsa.Create(ECCurve.NamedCurves.nistP256);
        using var wrong=ECDsa.Create(ECCurve.NamedCurves.nistP256);
        using var pub=Public(key.ExportSubjectPublicKeyInfoPem(),Pin(key));
        var raw=Program.Read(FixesContract.Index,65536);
        var payload=Program.Payload("data")[Zip];
        var sig=Program.Sign(key,raw);
        void Verify(byte[] data,byte[] signature,string game=Game,string build=Build,string current="0.0.0") =>
            VerifyWithKey(pub,data,signature,game,build,current);
        Verify(raw,sig);
        passed.Add("verified origin and P1363");
        VerifyPackage(payload);
        passed.Add("canonical ZIP, all members, separate notices");
        Reject("test key in production",()=>VerifyIndex(key.ExportSubjectPublicKeyInfoPem(),raw,sig,Game,Build,"0.0.0"));
        Reject("other signature",()=>Verify(raw,Program.Sign(wrong,raw)));
        Reject("noncanonical signature",()=>Verify(raw,[..sig,10]));
        Reject("changed raw bytes",()=>Verify([..raw,32],sig));
        Reject("BOM",()=>Verify([239,187,191,..raw],sig));
        Reject("limit",()=>Verify(new byte[65537],sig));
        Reject("wrong game",()=>Verify(raw,sig,game:"1.0.1"));
        Reject("wrong build",()=>Verify(raw,sig,build:"2.63.0.32-0000000000000000"));
        Reject("same version",()=>Verify(raw,sig,current:Target));
        Reject("downgrade",()=>Verify(raw,sig,current:"0.1.2"));
        Reject("malformed version",()=>Verify(raw,sig,current:"00.0.0"));
        void Mutate(string name,Action<JsonObject> change) {
            var obj=JsonNode.Parse(raw)!.AsObject();change(obj);
            var bytes=JsonSerializer.SerializeToUtf8Bytes(obj, new JsonSerializerOptions {
                WriteIndented=true,Encoder=System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping});
            Reject("re-signed "+name,()=>Verify(bytes,Program.Sign(key,bytes)));
        }
        Mutate("other product",o=>o["product"]="OpenWT-GroundCrew-Updates");
        Mutate("other ID",o=>o["id"]="wop.fc");
        Mutate("other build",o=>o["buildId"]="other");
        Mutate("other version",o=>o["version"]="0.1.2");
        Mutate("extra field",o=>o["script"]="untrusted");
        Mutate("wrong category",o=>o["category"]="版本补丁 ");
        Mutate("not cumulative",o=>o["cumulative"]=false);
        Mutate("wrong scope",o=>o["includes"]![0]="GC102-003");
        Mutate("foreign host",o=>o["package"]!["url"]="https://example.com/"+Zip);
        Mutate("attachment traversal",o=>o["package"]!["file"]="../"+Zip);
        Mutate("wrong package size",o=>o["package"]!["size"]=43232);
        Mutate("wrong digest",o=>o["package"]!["sha256"]=new string('0',64));
        Mutate("member substitution",o=>o["members"]!["delta.json"]=new string('a',64));
        Mutate("notes changed",o=>o["notes"]="other");
        var dup=Text.GetBytes(Text.GetString(raw).Replace("\"schema\": 1","\"schema\": 1, \"schema\": 1"));
        Reject("re-signed duplicate field",()=>Verify(dup,Program.Sign(key,dup)));
        var changed=payload.ToArray();changed[99]^=1;
        Reject("corrupt package",()=>VerifyPackage(changed));
        Reject("extra trailing bytes",()=>VerifyPackage([..payload,0]));
        void BadZip(string label,string[] names,bool replace=false) {
            using var memory=new MemoryStream();
            using(var good=new ZipArchive(new MemoryStream(payload),ZipArchiveMode.Read))
            using(var bad=new ZipArchive(memory,ZipArchiveMode.Create,true))
                foreach(string name in names){
                    var e=bad.CreateEntry(name,CompressionLevel.NoCompression);
                    e.ExternalAttributes=32;
                    using var s=e.Open();
                    if(!replace && good.GetEntry(name) is {} input) {
                        using var t=input.Open();t.CopyTo(s);
                    } else s.WriteByte(42);
                }
            Reject(label,()=>CheckMembers(memory.ToArray()));
        }
        string[] names=["delta.json","fixes.json","FIXES.md"];
        BadZip("script in ZIP",[..names,"adapter.py"]);
        BadZip("duplicate member",[..names,"delta.json"]);
        BadZip("traversal",["../delta.json","fixes.json","FIXES.md"]);
        BadZip("missing member",names[..2]);
        BadZip("member hash",names,true);
        Console.WriteLine(JsonSerializer.Serialize(new {ok=true,checks=passed.Count,passed},new JsonSerializerOptions{WriteIndented=true}));
    }
}

