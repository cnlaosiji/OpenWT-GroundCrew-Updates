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

// Frozen data contract. The client entry point has no caller-selected production pin.
public static class FixesContract
{
    public const string Id="groundcrew.fixes.v1_0_2", Target="0.1.1", Game="1.0.2", Build="2.63.0.32-9501ac2dfa2269b3";
    public const string ProductionPin="718c333a968c67763d0a480ef203045b8ca676d2a374673780dd5a82de5660d0";
    public const string BaseUrl="https://github.com/cnlaosiji/OpenWT-GroundCrew-Updates/releases/download/"+Id+"-v"+Target+"/";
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

    public static string VerifyIndex(string catalogPem,byte[] raw,byte[] signature,string game,string build,string current) {
        using var key=Public(catalogPem,ProductionPin);
        return VerifyWithKey(key,raw,signature,game,build,current);
    }

    internal static string VerifyWithKey(ECDsa key,byte[] raw,byte[] signature,string game,string build,string current) {
        Check(raw.Length is >0 and <=65536 && !raw.AsSpan().StartsWith(Encoding.UTF8.Preamble),"索引长度或 BOM 错误");
        Check(signature.Length==88,"签名长度错误");
        string encoded=Text.GetString(signature);
        var sig=Convert.FromBase64String(encoded);
        Check(sig.Length==64 && encoded==Convert.ToBase64String(sig) &&
              key.VerifyData(raw,sig,HashAlgorithmName.SHA256,P1363),"签名校验失败");
        return CheckIndex(raw,game,build,current);
    }

    internal static string CheckIndex(byte[] raw,string game,string build,string current) {
        Check(game==Game && build==Build,"本体版本或构建不匹配");
        Check(Regex.IsMatch(current,@"\A(0|[1-9][0-9]{0,4})(\.(0|[1-9][0-9]{0,4})){2}\z")
              && new Version(current)<new Version(Target),"拒绝同版、降级或非法版本");
        using var doc=JsonDocument.Parse(raw,new JsonDocumentOptions{AllowDuplicateProperties=false,MaxDepth=5});
        var d=doc.RootElement;
        static string S(JsonElement o,string k)=>o.GetProperty(k).GetString()??throw new InvalidDataException(k);
        static void Fields(JsonElement o,params string[] names) =>
            Check(o.EnumerateObject().Select(p=>p.Name).ToHashSet().SetEquals(names),"索引字段异常");
        Fields(d,"schema","product","id","version","openwtVersion","buildId","category","cumulative","includes","notes","package","members");
        Check(d.GetProperty("schema").GetInt32()==1 && S(d,"product")=="OpenWT-GroundCrew-Fixes" &&
              S(d,"id")==Id && S(d,"version")==Target && S(d,"openwtVersion")==game && S(d,"buildId")==build &&
              S(d,"category")=="版本补丁" && d.GetProperty("cumulative").GetBoolean() &&
              d.GetProperty("includes").EnumerateArray().Select(p=>p.GetString()).SequenceEqual(new[]{"GC102-001","GC102-002"}),
              "补丁身份或范围不符");
        var a=d.GetProperty("package");
        Fields(a,"file","url","size","sha256");
        Check(S(a,"file")==Zip && S(a,"url")==BaseUrl+Zip &&
            a.GetProperty("size").GetInt64()==ZipSize && S(a,"sha256")==ZipHash,"附件地址或摘要不匹配");
        var members=d.GetProperty("members");
        Fields(members,Files.Keys.ToArray());
        Check(Files.All(p=>S(members,p.Key)==p.Value),"文件摘要不匹配");
        Check(Hash(raw)==RawHash,"索引不在本次冻结范围");
        return S(d,"notes");
    }

    public static void VerifyPackage(byte[] raw) {
        Check(raw.Length==ZipSize && Hash(raw)==ZipHash,"整包摘要或大小不匹配");
        CheckMembers(raw);
    }
    internal static void CheckMembers(byte[] raw) {
        using var z=new ZipArchive(new MemoryStream(raw,false),ZipArchiveMode.Read);
        Check(z.Entries.Select(e=>e.FullName).SequenceEqual(Files.Keys),"ZIP 条目不匹配");
        foreach(var e in z.Entries) {
            Check(e.Length is >0 and <65536 && e.CompressedLength==e.Length && !e.IsEncrypted &&
                  ((e.ExternalAttributes>>28)&15)==0,"文件类型或长度不匹配");
            using var input=e.Open();
            byte[] buf=new byte[(int)e.Length];
            input.ReadExactly(buf);
            Check(input.ReadByte()==-1 && Hash(buf)==Files[e.FullName],"ZIP 内文件被修改");
        }
    }
}
