// SPDX-License-Identifier: GPL-3.0-only
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using static GroundCrew.Publisher.FixesContract;

static class Program
{
    static readonly string Home = AppContext.BaseDirectory;
    static JsonObject Invoke(string op, string? root, string? dir, string? token = null)
    {
        if (op is "version" or "selftest")
            return new() {
                ["ok"]=true, ["toolVersion"]=ToolVersion, ["buildId"]=Build, ["spkiSha256"]=ProductionPin,
                ["adapterSha256"]=Assets.AdapterHash, ["runtimeLockSha256"]=Assets.RuntimeHash,
                ["schemas"]=new JsonArray(1,2), ["targetPolicySha256"]=Assets.PolicyHash, ["bridgeSha256"]=Assets.BridgeHash, ["bridge015Sha256"]=Assets.Bridge015Hash, ["bridge016Sha256"]=Assets.Bridge016Hash, ["catalogSha256"]=RawHash, ["packageSha256"]=ZipHash, ["assetsVerified"]=true
            };
        if (root != null) Adapter.ValidateRoot(root);
        var data = op is "check" or "preview-install" or "install" ? Attachments.Load(dir) : null;
        JsonObject result = op == "check" ? new() { ["ok"]=true } : Adapter.Run(root!, op, data, token);
        data?.Describe(result);
        return result;
    }

    static JsonObject Cli(string[] args)
    {
        string op = args[0];
        if (op is not ("version" or "selftest" or "status" or "prelaunch" or "check" or "preview-install" or "install"
            or "preview-uninstall" or "uninstall" or "recover" or "ui")) throw new Refusal("arguments");
        var options = new Dictionary<string,string>();
        for (int i=1; i<args.Length; i++) {
            var name = args[i];
            if (name is not ("--root" or "--local" or "--token" or "--yes") || options.ContainsKey(name))
                throw new Refusal("arguments");
            if (name == "--yes") options.Add(name, "");
            else if (++i >= args.Length || string.IsNullOrWhiteSpace(args[i]) || args[i].StartsWith("--", StringComparison.Ordinal))
                throw new Refusal("arguments");
            else options.Add(name, args[i]);
        }
        options.TryGetValue("--root",out var root);
        options.TryGetValue("--local",out var dir);
        options.TryGetValue("--token",out var token);
        bool needsToken = op is "install" or "uninstall";
        if ((root != null) != (op is not ("version" or "selftest" or "check")) ||
            (dir != null && op is not ("check" or "preview-install" or "install")) ||
            (token != null) != needsToken ||
            (token != null && (token.Length != 64 || !token.All(char.IsAsciiHexDigitLower))) ||
            options.ContainsKey("--yes") != (needsToken || op == "recover"))
            throw new Refusal("arguments");
        if (root != null) root = Adapter.LocalPath(root);
        if (dir != null) dir = Adapter.LocalPath(dir);
        if (op == "ui") { Menu(root); return new(); }
        return Invoke(op,root,dir,token);
    }

    static string? Ask(string message)
    {
        Console.Write(message);
        return Console.ReadLine()?.Trim().Trim('"');
    }

    static void Menu(string? root)
    {
        Console.WriteLine($"地勤站补丁工具  {ToolVersion}    ·    OpenWT {Game}    ·    Windows x64");
        Console.WriteLine("请先退出游戏。安装和回退只更新已验证的目标文件，保留原件备份。");
        while (true) {
            try {
                if (root == null) {
                    var path = Ask("\n粘贴或拖入含 OpenWT.exe 的可信游戏根目录，回车退出 > ");
                    if (string.IsNullOrEmpty(path)) return;
                    var selected = Adapter.LocalPath(path);
                    Adapter.ValidateRoot(selected);
                    root = selected;
                }
                Console.WriteLine("\n游戏目录  " + root);
                bool recovery = false;
                try {
                    var status = Invoke("status",root,null);
                    Console.WriteLine(status["installed"]!.GetValue<bool>() ? $"已安装 {status["installedVersion"]}，可回退" : "未安装本补丁");
                } catch (Refusal e) {
                    Console.WriteLine(e.Message + "  [" + e.Code + "]");
                    recovery = e.Code == "recovery_required";
                }
                Console.WriteLine("1  本地安装或检查     2  在线检查 0.1.1     3  卸载并回退");
                Console.WriteLine("4  恢复中断           5  更换目录           6  刷新状态     0  退出");
                var choice = Ask("请选择 > ");
                if (choice is "0" or null) return;
                if (choice == "5") { root = null; continue; }
                if (choice == "4") {
                    if (!recovery) { Console.WriteLine("未发现可恢复的本工具事务。"); continue; }
                    if (Ask("将恢复到操作中断前的状态。输入 YES 确认，其他输入取消 > ") == "YES") {
                        Invoke("recover",root,null);
                        Console.WriteLine("恢复完成。");
                    }
                    continue;
                }
                if (choice is not ("1" or "2" or "3")) continue;
                string? dir = null;
                if (choice == "1") {
                    Console.WriteLine("默认使用工具所在目录  " + Home);
                    var value = Ask("回车使用默认目录，或拖入含索引、签名和 ZIP 的文件夹 > ");
                    if (value == null) return;
                    dir = Adapter.LocalPath(value == "" ? Home : value);
                }
                string action = choice == "3" ? "uninstall" : "install";
                Console.WriteLine("正在核对文件，请稍候…");
                var plan = Invoke("preview-" + action,root,dir);
                if (plan["notes"] != null) Console.WriteLine($"签名和数据包已验证  ·  {plan["version"]}\n{plan["notes"]}");
                if (!plan["changes"]!.GetValue<bool>()) {
                    Console.WriteLine(action == "install" ? "已安装本版，无需更新。" : "未安装，无需回退。");
                    continue;
                }
                Console.WriteLine(action == "install" ? "即将备份原件并安装补丁。" : "即将卸载补丁，从本机备份恢复原件。");
                Console.WriteLine(root);
                var removed = plan["removedTargets"]!.AsArray().Select(n=>n!.GetValue<string>()).ToHashSet(StringComparer.Ordinal);
                foreach (var target in plan["affectedTargets"]!.AsArray()) {
                    string path = target!.GetValue<string>();
                    Console.WriteLine((removed.Contains(path) ? "  恢复原件  " : "  写入补丁  ") + path);
                }
                if (Ask("输入 YES 确认，其他输入取消 > ") != "YES") { Console.WriteLine("已取消。"); continue; }
                Invoke(action,root,dir,plan["token"]!.GetValue<string>());
                Console.WriteLine(action == "install" ? "安装完成。" : "已回退到原版。");
            } catch (Exception ex) {
                var e = Error(ex);
                Console.WriteLine(e.Message + "  [" + e.Code + "]");
            }
        }
    }

    static Refusal Error(Exception ex) => ex as Refusal ?? new Refusal("adapter");
    static void Print(JsonObject result) => Console.WriteLine(result.ToJsonString(new JsonSerializerOptions {
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
    }));

    static int Main(string[] args)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        Console.InputEncoding = new UTF8Encoding(false);
        try {
            try { Assets.Verify(); } catch { throw new Refusal("internal"); }
            if (args.Length == 0) Menu(null);
            else {
                var result = Cli(args);
                if (args[0] != "ui") Print(result);
            }
            return 0;
        } catch (Exception ex) {
            var e = Error(ex);
            Print(new() { ["ok"]=false, ["launchAllowed"]=false, ["error"]=e.Code, ["message"]=e.Message });
            return e.Code == "arguments" ? 2 : 1;
        }
    }
}
