// SPDX-License-Identifier: GPL-3.0-only
using System.Net;
using System.Text;
using System.Text.Json.Nodes;
using static GroundCrew.Publisher.FixesContract;

sealed class Refusal(string code, string? detail = null) : Exception(detail ?? Explain(code))
{
    public string Code => code;
    static string Explain(string code) => code.Split(':')[0] switch {
        "arguments" => "参数错误。请查看 API.md，写入需先预览并明确确认。",
        "wrong_root" or "root" => "请选择本地 OpenWT 根目录，目录内应有 OpenWT.exe、work 和 manifests。",
        "wrong_build" or "baseline" => "本体文件或构建不匹配。仅支持 OpenWT 1.0.2 构建 " + Build + "。",
        "runtime" => "游戏内置 Python 文件缺失或不匹配，请核对原版运行时。",
        "unsafe_path" => "检测到不安全路径或链接，请选择本地原始目录。",
        "busy" or "foreign_lock" => "游戏、挂载或其他更新正在占用文件，请关闭游戏并等待操作完成。",
        "recovery_required" => "上次操作中断，请先选择「恢复中断」。",
        "stale_preview" => "状态已变化，请重新预览。",
        "signature" => "签名无效，请重新获取完整的正式附件。",
        "update_tool" => "签名有效，但索引不属于本工具支持的版本。请更新补丁工具。",
        "package" => "数据包校验失败，请重新获取原始 ZIP。",
        "attachments" => "附件缺失或无法读取。请将索引、签名、数据 ZIP 原样放在同一文件夹。",
        "network" => "无法取得正式附件，请检查网络或选择本地签名附件。",
        "internal" => "工具内置文件校验失败，请重新获取完整工具。",
        "timeout" or "adapter" => "补丁进程未正常完成。请重新检查状态，保留备份与事务记录。",
        _ => "本地文件、回执或备份异常。请保留现场，勿强制覆盖。"
    };
}

static class Assets
{
    public const string AdapterHash = "29277351a4c99fb573847497611bb2a7bbf1ab4594c316ba595814292aa04fca";
    public const string RuntimeHash = "861271aa1f034b8e485455f4d0423459f5c3b4a921aa9b26813f373803b3ac61";
    public static readonly byte[] Script = Read("trusted.py", AdapterHash);
    public static readonly string Runtime = Encoding.UTF8.GetString(Read("runtime.lock", RuntimeHash));
    public static readonly string Key = Encoding.ASCII.GetString(Read("catalog.pem", null));

    static byte[] Read(string name, string? expected)
    {
        using var stream = typeof(Assets).Assembly.GetManifestResourceStream(name) ?? throw new Refusal("internal");
        using var data = new MemoryStream();
        stream.CopyTo(data);
        byte[] bytes = data.ToArray();
        if (expected != null && Hash(bytes) != expected) throw new Refusal("internal");
        return bytes;
    }
    public static void Verify()
    {
        using var key = Public(Key, ProductionPin);
        Read("LICENSE", "bfde1fd94c3b17b89fbbfa6321660c8284f631bf126db1e0a32c897944a842db");
        Read("OPENWT-NOTICE.txt", "3b76d6e6bb4e75b4ed308519687a7d6f8fcc02cbee6779bc2e7629a1f1fd16d2");
    }
}

sealed record Attachments(byte[] Package, string Notes)
{
    static readonly HttpClient Client = new(new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false });
    static async Task<byte[]> Download(string name, int max)
    {
        var uri = new Uri(BaseUrl + name);
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(25));
        var ct = timeout.Token;
        for (int i = 0; i < 5; i++) {
            using var request = new HttpRequestMessage(HttpMethod.Get, uri);
            request.Headers.UserAgent.ParseAdd("OpenWT-Fixes/" + Target);
            request.Headers.CacheControl = new() { NoCache = true };
            using var res = await Client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, ct);
            if ((int)res.StatusCode is 301 or 302 or 303 or 307 or 308) {
                if (res.Headers.Location is not { IsAbsoluteUri: true } next ||
                    next.Scheme != "https" || !next.IsDefaultPort || next.UserInfo != "" || next.Fragment != "" ||
                    next.Host is not ("release-assets.githubusercontent.com" or "objects.githubusercontent.com"))
                    throw new Refusal("network");
                uri = next;
                continue;
            }
            if (res.StatusCode != HttpStatusCode.OK || res.Content.Headers.ContentLength > max) throw new Refusal("network");
            using var body = await res.Content.ReadAsStreamAsync(ct);
            byte[] buf = new byte[max+1];
            int count = await body.ReadAtLeastAsync(buf, buf.Length, false, ct);
            if (count == 0 || count > max) throw new Refusal("network");
            return buf[..count];
        }
        throw new Refusal("network");
    }

    public static Attachments Load(string? dir)
    {
        byte[] Get(string name, int limit)
        {
            try {
                return dir == null ? Download(name, limit).GetAwaiter().GetResult() :
                    Adapter.ReadLocal(Path.Combine(dir, name), limit, "attachments");
            } catch (Refusal) { throw; }
            catch { throw new Refusal(dir == null ? "network" : "attachments"); }
        }
        byte[] raw = Get(GroundCrew.Publisher.FixesContract.Index, 65536), sig = Get(GroundCrew.Publisher.FixesContract.Index + ".sig", 1024);
        string notes;
        // Only a verified catalog may trigger the package download. Local state is
        // checked separately by trusted.py, including the no-op installed case.
        try { notes = VerifyIndex(Assets.Key, raw, sig, Game, Build, "0.0.0"); }
        catch {
            using var key = Public(Assets.Key, ProductionPin);
            bool valid = false;
            try {
                string s = Encoding.ASCII.GetString(sig);
                byte[] b = Convert.FromBase64String(s);
                valid = s.Length == 88 && b.Length == 64 && Convert.ToBase64String(b) == s &&
                    key.VerifyData(raw, b, System.Security.Cryptography.HashAlgorithmName.SHA256, P1363);
            } catch (FormatException) {}
            throw new Refusal(valid ? "update_tool" : "signature");
        }
        var package = Get(Zip, 1 << 20);
        try { VerifyPackage(package); }
        catch { throw new Refusal("package"); }
        return new(package, notes);
    }

    public void Describe(JsonObject result)
    {
        result["id"] = Id;
        result["version"] = Target;
        result["buildId"] = Build;
        result["notes"] = Notes;
        result["verified"] = true;
        result["sha256"] = ZipHash;
    }
}
