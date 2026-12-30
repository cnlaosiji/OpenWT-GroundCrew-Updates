// SPDX-License-Identifier: GPL-3.0-only
using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Security.Cryptography;
using System.Collections.Generic;

namespace GroundCrew.Publisher;

// Only compile-time trust material can authorize a release or a target.
public static class FixesContract
{
    public const string Id="groundcrew.fixes.v1_0_2", Target="0.1.1", Game="1.0.2", Build="2.63.0.32-9501ac2dfa2269b3";
    public const string ProductionPin="718c333a968c67763d0a480ef203045b8ca676d2a374673780dd5a82de5660d0";
    public const string TagRoot="https://github.com/cnlaosiji/OpenWT-GroundCrew-Updates/releases/download/"+Id, BaseUrl=TagRoot+"-v"+Target+"/";
    public const string Index="fixes-catalog.json", Zip=Id+".zip", IndexUrl=BaseUrl+Index;
    public const string ZipHash="3ceb70ecaf319303d3514634179016777a88ab0d96575a8425bdc2d35167eaf3";
    public const string RawHash="afb2c06143320cf0a67f63fb1ae316f30ca4acf16859620c655e05f0345fbd6e";
    public const int ZipSize=32132;
    internal const DSASignatureFormat P1363=DSASignatureFormat.IeeeP1363FixedFieldConcatenation;
    internal static readonly UTF8Encoding Text=new(false,true);
    static readonly Dictionary<string,string> Files=new(StringComparer.Ordinal) {
        ["delta.json"]="be53aa6aa210845486e417c6b2976e8c2f797c271f9eb2b45fb01b1e5fbd6b0a",
        ["fixes.json"]="c60dce894e89d516378209301f81959d5d10e65e971163503b45add047652aa7",
        ["FIXES.md"]="9fb9445728052de8cbfe10a08170fcabdbf8d373fa536654c083b7a5be0d3c6a"
    };
    internal static void Check(bool ok,string why) { if(!ok) throw new InvalidDataException(why); }
    internal static string Hash(byte[] raw)=>Convert.ToHexStringLower(SHA256.HashData(raw));
    internal static string Pin(ECDsa key)=>Hash(key.ExportSubjectPublicKeyInfo());
    internal static ECDsa Public(string pem,string pin) {
        var block=PemEncoding.Find(pem);
        Check(pem[block.Label]=="PUBLIC KEY" && pem[block.Location]==pem.Trim(),"需要单一 SPKI 公钥");
        var raw=Convert.FromBase64String(pem[block.Base64Data]);
        var key=ECDsa.Create();
        try {
            key.ImportSubjectPublicKeyInfo(raw,out var length);
            Check(length==raw.Length && key.ExportParameters(false).Curve.Oid.Value=="1.2.840.10045.3.1.7","仅支持 P-256");
            Check(pin==Hash(raw) && Pin(key)==pin,"公钥指纹不匹配");
            return key;
        } catch { key.Dispose();throw; }
    }

    public const string ToolVersion="0.7.2";
    internal const string Service="backend/service.py", Settlement="backend/core_settlement.py", Squadrons="backend/squadrons.py";
    static readonly Version FirstV2 = new("0.6.9"), Current = new(ToolVersion), FirstExpanded = new("0.1.5");

    static void ValidateScope(string version, string minimum, string[] targets, string[] ids) {
        Check(ValidVersion(minimum) && new Version(minimum)>=FirstV2 && new Version(minimum)<=Current,
              "不支持的地勤站版本");
        foreach (var n in targets) {
            if (n is not (Service or Settlement or Squadrons)) continue;
            Check(new Version(version)>=FirstExpanded && new Version(minimum)>=new Version("0.6.10"),
                  "扩展目标需要新版协议");
            bool ok=n switch {
                Service => ids.Any(x=>x is "GC102-017" or "GC102-020" or "GC102-033"),
                Settlement => ids.Contains("GC102-017"),
                Squadrons => ids.Contains("GC102-032"),
                _ => false
            };
            Check(ok,"缺少对应的修复编号");
        }
    }
    internal const string Composer="core/session_composer.py";
    internal static readonly string[] LegacyTargets=["backend/maps.py","core/reactive_gui.py"];
    internal sealed record OriginalSource(string hash, int length);
    internal static readonly Dictionary<string,OriginalSource> Allowed=
        JsonSerializer.Deserialize<Dictionary<string,OriginalSource>>(Assets.Policy)!;
    internal sealed record Catalog(string Version, string Notes, int Size, string Digest,
        Dictionary<string,string> Members, string[] Includes,int Schema,string[] Targets, string Minimum);
    internal static bool Digest(string? h) => h is {Length:64} && h.All(char.IsAsciiHexDigitLower);
    internal static bool ValidVersion(string v) => Regex.IsMatch(v,
        @"\A(0|[1-9][0-9]{0,4})(\.(0|[1-9][0-9]{0,4})){2}\z") && new Version(v)>=new Version(Target);
    static string S(JsonElement o,string k)=>o.GetProperty(k).GetString()??throw new InvalidDataException(k);
    static void Fields(JsonElement o,params string[] names) =>
        Check(o.EnumerateObject().Select(p=>p.Name).ToHashSet().SetEquals(names),"字段异常");
    static JsonDocument Parse(byte[] data) => JsonDocument.Parse(data,
        new JsonDocumentOptions{ AllowDuplicateProperties=false, MaxDepth=12 });

    internal static Catalog VerifyIndex(byte[] raw,byte[] signature) {
        using var key=Public(Assets.Key,ProductionPin);
        try {
            string encoded=Text.GetString(signature);
            var sig=Convert.FromBase64String(encoded);
            Check(raw.Length is >0 and <=65536 && signature.Length==88 && sig.Length==64 &&
                encoded==Convert.ToBase64String(sig) && key.VerifyData(raw,sig,HashAlgorithmName.SHA256,P1363),"签名校验失败");
        } catch { throw new Refusal("signature"); }
        try {
            using var doc=Parse(raw);
            var d=doc.RootElement;
            int schema=d.GetProperty("schema").GetInt32();
            string[] fields=["schema","product","id","version","openwtVersion","buildId","category","cumulative","includes","notes","package","members"];
            string[] targets=LegacyTargets;
            string minimum="";
            if (schema==1) Fields(d,fields);
            else {
                Check(schema==2,"不支持的目录协议");
                Fields(d,[..fields,"minLauncherVersion","targets"]);
                minimum=S(d,"minLauncherVersion");
                targets=d.GetProperty("targets").EnumerateArray().Select(x=>x.GetString()??"").ToArray();
                Check(targets.Length is >0 and <=32 && targets.Length<=Allowed.Count &&
                    targets.SequenceEqual(targets.Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal)) &&
                    targets.All(Allowed.ContainsKey),"不受支持的补丁目标");
            }
            string version=S(d,"version"),notes=S(d,"notes");
            if (!ValidVersion(version) || schema==2 && new Version(version)<new Version("0.1.3")) throw new Refusal("unsupported_version");
            var ids=d.GetProperty("includes").EnumerateArray().Select(x=>x.GetString()??"").ToArray();
            Check(S(d,"product")=="OpenWT-GroundCrew-Fixes" &&
                S(d,"id")==Id && S(d,"openwtVersion")==Game && S(d,"buildId")==Build &&
                S(d,"category")=="版本补丁" && d.GetProperty("cumulative").GetBoolean() &&
                ids.Length is >=2 and <=256 && ids.Contains("GC102-001") && ids.Contains("GC102-002") &&
                ids.Distinct().Count()==ids.Length && ids.All(x=>Regex.IsMatch(x,@"\AGC102-[0-9]{3,5}\z")) &&
                !string.IsNullOrWhiteSpace(notes) && notes.Length<=4096 &&
                !notes.Any(c=>char.IsControl(c) && c is not ('\n' or '\r' or '\t')),"补丁身份或范围不符");
            if (schema==2) ValidateScope(version,minimum,targets,ids);
            if (new Version(version)>=new Version("0.1.8"))
                Check(schema==2 && new Version(minimum)>=new Version("0.7.2"),"补丁需要新版地勤站");
            bool modes=targets.Contains("backend/modes.py"), ground=targets.Contains("backend/ground_player_ai.py");
            if (ids.Contains("GC102-003") || modes || ground)
                Check(schema==2 && ids.Contains("GC102-003") && modes && ground &&
                      new Version(version)>=new Version("0.1.7") && new Version(minimum)>=new Version("0.7.1"),
                      "普通陆历分房缺少配套目标或版本不符");
            if (ids.Contains("GC102-037"))
                Check(schema==2 && new Version(version)>=new Version("0.1.6") &&
                      new Version(minimum)>=new Version("0.6.11") &&
                      ids.Contains("GC102-036") && ids.Contains("GC102-019") && ids.Contains("GC102-014") &&
                      targets.Contains(Composer) && targets.Contains("core/reactive_gui.py"),
                      "ACES 桥接缺少配套修复或版本不符");
            if (ids.Contains("GC102-019"))
                Check(schema==2 && targets.Contains(Composer) && new Version(version)>=FirstExpanded &&
                      new Version(minimum)>=new Version("0.6.10"),"需要新版会话桥接");
            if (targets.Contains(Composer))
                Check(schema==2 && targets.Contains("core/reactive_gui.py") && ids.Contains("GC102-014"),"会话桥接缺少配套修复");
            var p=d.GetProperty("package");
            Fields(p,"file","url","size","sha256");
            int size=p.GetProperty("size").GetInt32();
            string hash=S(p,"sha256");
            Check(size is >0 and <=1048576 && Digest(hash) && S(p,"file")==Zip &&
                S(p,"url")==TagRoot+(schema==1?"-v":"-p2-v")+version+"/"+Zip,"附件地址或摘要不匹配");
            var m=d.GetProperty("members");
            Fields(m,Files.Keys.ToArray());
            var members=Files.Keys.ToDictionary(k=>k,k=>S(m,k));
            Check(members.Values.All(Digest),"文件摘要无效");
            if (version==Target)
                Check(Hash(raw)==RawHash && size==ZipSize && hash==ZipHash &&
                    Files.All(k=>members[k.Key]==k.Value),"内置版摘要不符");
            return new(version,notes,size,hash,members,ids,schema,targets,minimum);
        } catch(Refusal) { throw; }
        catch { throw new Refusal("update_tool"); }
    }

    static readonly Dictionary<string,string> Original = new(StringComparer.Ordinal) {
        ["backend/maps.py"]="1176253141628b7f21aa502a40cf68ddcb180cf152548827e67afb8a3444a113",
        ["client/gui.vromfs.bin"]="166354f8b728f57276c1d8fcaff724dcdf20e7755144bf725b7a389525141522",
        ["data/mode-worlds/catalog.json"]="afecba3d35c4483a6a6803cf2ae4dd9d4aa973666b9e9821163036f473a07e31",
        ["core/reactive_gui.py"]="eba415286deee90f909e4fc78cc4e8d3082ba067edebc94e59aac47797bbaa0c",
        ["manifests/client.json"]="af80e61ede8e38ec7c0e6510ea54cec1ecef590b0fdc573133114ee448b6ce15",
        ["manifests/published.json"]="8a17b83ca0632056455f4dabd1dc57e7891f9223256349ed8d7d6adf87d44041",
        ["backend/modifications.py"]="7fbcf145a484b5d4533b0aa36bd077bdd6f84e9745044bc65f8c40fc6e74fc87",
        ["backend/service.py"]="f173895dafe1d520da4d8bea7b6a6717a8fbec97fe5034032baa63717ec5078a",
        ["data/modification-catalog.json"]="3c3a4ca6924fc4190f8c9c2affe95e4ce76b9be9dfa3847c5de74adcba70a0b9",
    };

    const string Archive="client/game.vromfs.bin";
    const string ArchiveHash="01f8e668ee2fbb7b74bd746258d11b0556f5c20545886fadb7d9792367a1636f";
    static void ValidateDelta(JsonElement d,Catalog cat) {
        if (cat.Schema==1) Fields(d,"before","changes","member","display");
        else {
            Fields(d,"schema","before","changes");
            Check(d.GetProperty("schema").GetInt32()==2,"差分版本不一致");
        }
        var original=d.GetProperty("before");
        if (cat.Schema==1) Fields(original,Original.Keys.ToArray());
        Check(Original.All(p=>S(original,p.Key)==p.Value),"固定原件不匹配");
        foreach (var p in original.EnumerateObject()) {
            if (Original.ContainsKey(p.Name)) continue;
            if(cat.Schema==2 && p.Name==Archive && p.Value.GetString()==ArchiveHash) continue;
            Check(cat.Schema==2 && Allowed.TryGetValue(p.Name,out var src) &&
                p.Value.GetString()==src.hash,"未知依赖或原件不匹配");
        }
        Check(!original.TryGetProperty(Composer,out _) || cat.Targets.Contains(Composer),
            "会话桥接不能只声明依赖");
        var changes=d.GetProperty("changes");
        Fields(changes,cat.Targets);
        foreach(var row in changes.EnumerateObject()) {
            var r=row.Value;
            Fields(r,"before","after","edits");
            if (row.Name==Composer) {
                using var bridge=Parse(cat.Includes.Contains("GC102-037") ? Assets.Bridge016 :
                    cat.Includes.Contains("GC102-019") ? Assets.Bridge015 : Assets.Bridge);
                // Compare typed values and every edit byte; never trust a layout or
                // an alternative physical preimage provided by a signed attachment.
                Check(cat.Schema==2 && JsonElement.DeepEquals(r,bridge.RootElement.GetProperty("stock")),
                      "只接受固定的会话桥接差分");
            }
            var source=Allowed[row.Name];
            string after=S(r,"after");
            Check(S(original,row.Name)==source.hash && S(r,"before")==source.hash && Digest(after),"目标摘要无效");
            int last=0,previous=-1,output=source.length;
            var edits=r.GetProperty("edits");
            Check(edits.GetArrayLength()<=4096,"编辑范围过大");
            foreach(var e in edits.EnumerateArray()) {
                Check(e.GetArrayLength()==3,"非法编辑");
                int a=e[0].GetInt32(),b=e[1].GetInt32();
                string text=e[2].GetString()??throw new InvalidDataException();
                Check((cat.Schema==1 || a!=previous) && last<=a && a<=b && b<=source.length && !text.Contains('\0'),"非法差分");
                output=checked(output+Text.GetByteCount(text)-(b-a));
                previous=a; last=b;
            }
            Check(output is >0 and <=2097152,"输出超出范围");
        }
    }

    internal static void VerifyPackage(byte[] raw,Catalog cat) {
        Check(raw.Length==cat.Size && Hash(raw)==cat.Digest,"整包摘要或大小不匹配");
        using var z=new ZipArchive(new MemoryStream(raw,false),ZipArchiveMode.Read);
        Check(z.Entries.Count==3 && z.Entries.Select(e=>e.FullName).ToHashSet().SetEquals(Files.Keys),"ZIP 条目不匹配");
        foreach(var e in z.Entries) {
            Check(e.Length is >0 and <524288 && !e.IsEncrypted &&
                ((e.ExternalAttributes>>28)&15) is 0 or 8 &&
                (e.ExternalAttributes & (int)(FileAttributes.Directory|FileAttributes.ReparsePoint))==0,
                "文件类型或长度不匹配");
            using var input=e.Open();
            byte[] buf=new byte[(int)e.Length];
            input.ReadExactly(buf);
            Check(input.ReadByte()==-1 && Hash(buf)==cat.Members[e.FullName],"ZIP 内文件被修改");
            if(e.FullName=="delta.json") {
                using var doc=Parse(buf);
                ValidateDelta(doc.RootElement,cat);
            } else if(e.FullName=="fixes.json") {
                using var doc=Parse(buf);
                var f=doc.RootElement;
                Check(S(f,"id")==Id && S(f,"version")==cat.Version && S(f,"openwtVersion")==Game &&
                    S(f,"buildId")==Build && S(f,"category")=="版本补丁" && f.GetProperty("cumulative").GetBoolean() &&
                    f.GetProperty("includes").EnumerateArray().Select(x=>x.GetString()).SequenceEqual(cat.Includes),
                    "附件元数据不匹配");
                if (cat.Schema==2) {
                    if (f.TryGetProperty("schema",out var schema)) Check(schema.GetInt32()==cat.Schema,"元数据版本不同");
                    if (f.TryGetProperty("minLauncherVersion",out var min)) Check(min.GetString()==cat.Minimum,"最低版本不同");
                    if (f.TryGetProperty("targets",out var names)) Check(names.EnumerateArray().Select(n=>n.GetString()).SequenceEqual(cat.Targets),"元数据目标不同");
                }
            } else _=Text.GetString(buf);
        }
    }
}
