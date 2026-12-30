# OpenWT 地勤站 · 模组和补丁

这里维护 [OpenWT 地勤站](https://github.com/cnlaosiji/OpenWT-GroundCrew) 的补丁源码与离线发布工具。独立社区项目，和 OpenWT 原作者无隶属关系。请到[主仓库报告问题](https://github.com/cnlaosiji/OpenWT-GroundCrew/issues/new/choose)。本仓库不提供游戏本体、账号或存档。

## OpenWT 1.0.2 综合补丁 0.1.8

先把 [地勤站更新至 0.7.2 或更高版本](https://github.com/cnlaosiji/OpenWT-GroundCrew/releases/latest)，再从「更新中心」安装综合补丁。可直接从原版或 0.1.1 升级，无需安装 AI 模组。

这是独立社区补丁，仅发布游戏差分，不含游戏本体和陆战 AI 调优模组。源码与发行附件保留 GPL-3.0-only 和 OpenWT 上游 MIT 许可原文。

这份补丁包含 25 项修复与调整。普通陆历默认和经典随机分房改按整套编组的最高 BR 计算，保留已选的居中、固定档和自定义设置。

[下载完整玩家包](https://github.com/cnlaosiji/OpenWT-GroundCrew-Updates/releases/download/groundcrew.fixes.v1_0_2-p2-v0.1.8/OpenWTFixes-0.1.8-win-x64.zip) · [安装与回退](fixes/1.0.2/0.1.8/) · [查看修复清单](fixes/1.0.2/0.1.8/FIXES.md)

## 目录

- [OpenWT 1.0.2 综合补丁 0.1.1](fixes/1.0.2/0.1.1/) 修正配件批量购买和普通陆战选图。[下载玩家包及查看使用说明](https://github.com/cnlaosiji/OpenWT-GroundCrew-Updates/releases/tag/groundcrew.fixes.v1_0_2-v0.1.1)。
- [火控 1.3.1](ai/) 包含原生 ModSDK API 2 模组、策略源码、适配器生成器、安装与回退工具。当前目标为 OpenWT 1.0.2，构建号 2.63.0.32-9501ac2dfa2269b3。普通包单独安装不能完整启用火控。
- [旧版名称修复](legacy/unit-names/) 仅适用于特定 1.0.1 原始语言包，保留作历史参考。1.0.2 已内置同类修复，无需再安装。
- [签名发布工具](release/README.md) 和 [目录 v2 标准](release/V2.md) 支持签名、依赖检查、版本校验和按条目准备安装输入。fixtures 内是隔离测试数据，公钥仅用于模拟目录，不得作为正式信任来源。

## 游戏版本补丁

每个 OpenWT 本体版本维护一个独立 ID 的累积修复包。以 1.0.2 为例，ID 为 groundcrew.fixes.v1_0_2。更新沿用此 ID，提升补丁版本，包含之前所有适用修复。不同上游构建需分别验收。每次发布都需列出修复编号、症状、适用范围、验证情况和已知问题。目录中的“版本补丁”分类独立于普通模组和火控。此处为发布约定，实际交付以 Releases 为准。

## 旧版火控的本地构建与复验

在 Windows 使用可信的独立、未改动的 OpenWT 1.0.2 副本，先退出游戏。以下示例使用 PowerShell 7.5 和 .NET 10 SDK。外部客户端、原生 SDK 和游戏资源需自行提供，生成器只读取匹配的上游归档并生成差异数据。构建中会运行所选副本的 Python 和 SDK。

~~~powershell
$lab='D:\OpenWT-Test'
& "$lab\runtime\python\python.exe" -B -X utf8 ./ai/tools/build.py $lab
if ($LASTEXITCODE) { throw 'Fire control build failed' }
./release/prepare-fixtures.ps1
dotnet build ./release/GroundCrew.Release.csproj -c Release
dotnet build ./release/GroundCrew.Release.csproj -c Test
./release/tests/run.ps1
~~~

生成的两份 ZIP 和 artifacts.json 在 ai/delivery。构建结果必须与受信 pins.json 相符，修改源码后的新哈希需要单独审核。测试用的签名目录不含实际火控附件，prepare-fixtures.ps1 会从本地构建结果补齐。通过 ai/tools/pair.py 的 status、preflight 和 preview-rollback 检查。实际安装需要用户确认和匹配的预检 token。不要将适配 ZIP 当普通模组或本体升级包安装。

## 许可证

Copyright © 2026 cnlaosiji and contributors. 自写源码采用 [GPL-3.0-only](LICENSE)。重发程序或其衍生版本时须按许可提供相应源码。与 OpenWT 对接涉及的上游脚本片段保留 [原始 MIT 声明](licenses/OpenWT-MIT.txt)。上游游戏资源和独立第三方作品不在本项目授权范围内。
