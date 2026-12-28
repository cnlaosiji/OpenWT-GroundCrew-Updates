// SPDX-License-Identifier: GPL-3.0-only
using System.Diagnostics;
using System.IO.Compression;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using static GroundCrew.Publisher.FixesContract;

static class Adapter
{
    public const string Gate = @"Local\OpenWT.GroundCrew.Fixes.v1";
    const string ManifestHash = "af80e61ede8e38ec7c0e6510ea54cec1ecef590b0fdc573133114ee448b6ce15";
    const string PublishedHash = "8a17b83ca0632056455f4dabd1dc57e7891f9223256349ed8d7d6adf87d44041";

    public static string LocalPath(string path)
    {
        if (path.Length < 3 || !char.IsAsciiLetter(path[0]) || path[1] != ':' ||
            path[2] is not ('/' or '\\') || path[2..].Contains(':') || path.Any(char.IsControl) ||
            new DriveInfo(path[..3]).DriveType is not (DriveType.Fixed or DriveType.Removable))
            throw new Refusal("unsafe_path");
        return Path.TrimEndingDirectorySeparator(Path.GetFullPath(path));
    }

    static void Physical(string path)
    {
        for (string? p = path; p != null; p = Path.GetDirectoryName(p))
            if ((File.GetAttributes(p) & FileAttributes.ReparsePoint) != 0) throw new Refusal("unsafe_path");
    }

    public static byte[] ReadLocal(string path, int limit, string code)
    {
        try {
            Physical(path);
            using var input = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
            if (input.Length > limit) throw new Refusal(code);
            byte[] bytes = new byte[input.Length];
            input.ReadExactly(bytes);
            if (input.ReadByte() != -1) throw new Refusal(code);
            return bytes;
        } catch (Refusal) { throw; }
        catch { throw new Refusal(code); }
    }

    public static void ValidateRoot(string root)
    {
        if (root.Length <= 3 || !File.Exists(Path.Combine(root,"OpenWT.exe")) || !Directory.Exists(Path.Combine(root,"work")))
            throw new Refusal("wrong_root");
        Physical(Path.Combine(root,"OpenWT.exe"));
        Physical(Path.Combine(root,"work"));
        byte[] client = ReadLocal(Path.Combine(root,"manifests/client.json"), 2<<20, "wrong_build");
        if (Hash(client) != ManifestHash ||
            Hash(ReadLocal(Path.Combine(root,"manifests/published.json"), 2<<20, "wrong_build")) != PublishedHash)
            throw new Refusal("wrong_build");
        using var doc = JsonDocument.Parse(client);
        if (doc.RootElement.GetProperty("buildId").GetString() != Build ||
            doc.RootElement.GetProperty("openwtVersion").GetString() != Game) throw new Refusal("wrong_build");
    }

    // Never run the Python environment in place. Its original ._pth includes
    // backend, and that could resolve game scripts before standard modules.
    static void Stage(string root, string scratch)
    {
        using var lib = ZipFile.Open(Path.Combine(scratch, "stdlib.zip"), ZipArchiveMode.Create);
        foreach (var line in Assets.Runtime.Split('\n', StringSplitOptions.RemoveEmptyEntries)) {
            var parts = line.Split(' ',3);
            string name = parts[2];
            var bytes = ReadLocal(Path.Combine(root, "runtime/python", name), int.Parse(parts[1]), "runtime");
            if (Hash(bytes) != parts[0]) throw new Refusal("runtime");
            if (name.StartsWith("Lib/", StringComparison.Ordinal)) {
                using var entry = lib.CreateEntry(name[4..], CompressionLevel.NoCompression).Open();
                entry.Write(bytes);
            } else {
                File.WriteAllBytes(Path.Combine(scratch, Path.GetFileName(name)), bytes);
            }
        }
        File.WriteAllText(Path.Combine(scratch, "python314._pth"), "stdlib.zip\n.\n", Encoding.ASCII);
        File.WriteAllBytes(Path.Combine(scratch, "trusted.py"), Assets.Script);
    }

    public static JsonObject Run(string root, string op, Attachments? data = null, string? token = null)
    {
        ValidateRoot(root);
        using var gate = new Mutex(false, Gate);
        bool owned = false;
        if (op is "install" or "uninstall" or "recover") {
            try { owned = gate.WaitOne(0); } catch (AbandonedMutexException) { owned = true; }
            if (!owned) throw new Refusal("busy");
        }
        try {
            string parent = LocalPath(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData));
            Physical(parent);
            string dir = Path.Combine(parent, "OpenWTFixes-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(dir);
            try {
                Physical(dir);
                Stage(root, dir);
                var psi = new ProcessStartInfo(Path.Combine(dir, "python.exe")) {
                    WorkingDirectory = dir, UseShellExecute = false, CreateNoWindow = true,
                    RedirectStandardOutput = true, RedirectStandardError = true, StandardOutputEncoding = Encoding.UTF8
                };
                psi.Environment.Clear();
                psi.Environment["SystemRoot"] = Environment.GetFolderPath(Environment.SpecialFolder.Windows);
                psi.Environment["PATH"] = Environment.SystemDirectory;
                psi.Environment["TEMP"] = psi.Environment["TMP"] = dir;
                void Add(params string[] args) { foreach (string a in args) psi.ArgumentList.Add(a); }
                Add("-I", "-B", "-S", Path.Combine(dir,"trusted.py"), op, "--root", root);
                if (data != null) {
                    var package = Path.Combine(dir, "data.zip");
                    File.WriteAllBytes(package, data.Package);
                    Add("--zip", package);
                }
                if (token != null) Add("--token", token);
                using var child = Process.Start(psi) ?? throw new Refusal("adapter");
                var output = child.StandardOutput.ReadToEndAsync();
                var errors = child.StandardError.ReadToEndAsync();
                if (!child.WaitForExit(75000)) {
                    child.Kill(true);
                    child.WaitForExit();
                    throw new Refusal("timeout");
                }
                var text = output.GetAwaiter().GetResult();
                if (text.Length is 0 or > 8192 || errors.Result.Length != 0) throw new Refusal("adapter");
                var result = JsonNode.Parse(text, null, new JsonDocumentOptions { AllowDuplicateProperties = false })!.AsObject();
                if (child.ExitCode != 0 || result["ok"]?.GetValue<bool>() != true)
                    throw new Refusal(result["error"]?.GetValue<string>() ?? "adapter");
                if (result["id"]?.GetValue<string>() != Id || result["version"]?.GetValue<string>() != Target ||
                    result["launchAllowed"]?.GetValue<bool>() != true ||
                    result["installed"]?.GetValue<bool>() is not bool installed ||
                    result["canRollback"]?.GetValue<bool>() != installed)
                    throw new Refusal("adapter");
                if (op.StartsWith("preview-", StringComparison.Ordinal) &&
                    (result["changes"]?.GetValue<bool>() is null || result["token"]?.GetValue<string>().Length != 64))
                    throw new Refusal("adapter");
                return result;
            } finally {
                try { Directory.Delete(dir, true); } catch (IOException) {} catch (UnauthorizedAccessException) {}
            }
        } finally { if (owned) gate.ReleaseMutex(); }
    }
}
