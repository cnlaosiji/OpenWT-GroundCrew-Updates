# OpenWT 地勤站补丁工具 0.1.1

Windows x64，.NET 10 SDK。验证环境为 SDK 10.0.405，运行需要 Microsoft.NETCore.App 10 x64。Release 是框架依赖的单文件控制台程序，发布时保留 LICENSE 和 OPENWT-NOTICE.txt。源码使用 GPL-3.0-only。上游 OpenWT 声明见 OPENWT-NOTICE.txt。没有附带游戏文件、Python、私钥、启动器或个人素材。

## 独立构建

在此目录运行 PowerShell 7 命令。首次还原可能需要访问 NuGet 获取 .NET SDK 工具。源码包已带二进制敏感文件，请保留原始换行。

```powershell
dotnet publish ./OpenWTFixes.csproj -c Release -r win-x64 --self-contained false -o ./out
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& ./out/OpenWTFixes.exe selftest
if ($LASTEXITCODE) { exit $LASTEXITCODE }
```

可在 CI 中运行 `pwsh -NoProfile -File ./build.ps1`。传入 `-AttachmentsDir` 指向本地正式三件附件目录可验证另行发布的数据，无需游戏、签名私钥或网络。构建脚本不负责下载、签名或发布。

## 文件与流程

* OpenWTFixes.csproj 显式列出可编译源和资源。Program.cs 管理中文菜单、CLI 和确认。API.md 说明接入协议。
* Attachments.cs 固定正式目录公钥、内嵌资源指纹和下载规则。FixesContract.cs 与发包端共享冻结的验证代码。catalog.pem 为公开 SPKI，仅在编译时嵌入。
* Adapter.cs 校验本体清单，按 runtime.lock 从用户所选根目录验证并暂存本版所需的 Python 3.14 文件。runtime.lock 每行依次为 SHA-256、字节数及相对 runtime/python 的路径。未列出的文件、原 _pth 和外部环境变量不会送入隔离解释器。
* trusted.py 内含差分白名单、状态核验、互斥、备份、提交、回退与恢复。嵌入资源发生变化需重新评审并更新对应指纹。下载或本地包只作为数据，不导入可执行内容。
* LICENSE、OPENWT-NOTICE.txt 同时内嵌和外置。build.ps1 只构建并检查。源文件清单及摘要见 SOURCE.sha256。

只有 check、preview-install 和 install 省略 --local 时会联网。只允许固定的 GitHub 标签和受限附件跳转。程序不会使用最新发行地址或自动更新自己。新版本需要新工具。未配套接入的启动器无法保证与本工具串行，请在游戏和启动器关闭时操作。
