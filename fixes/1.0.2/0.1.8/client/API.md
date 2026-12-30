# 补丁客户端 CLI · 0.7.2

适用 OpenWT 1.0.2，构建 2.63.0.32-9501ac2dfa2269b3。使用 Windows 本机绝对路径，启动器通过 ProcessStartInfo.ArgumentList 逐项传参。双击或 ui --root ROOT 为中文交互入口。以下命令不交互。

```text
OpenWTFixes.exe version
OpenWTFixes.exe selftest
OpenWTFixes.exe status --root ROOT
OpenWTFixes.exe prelaunch --root ROOT
OpenWTFixes.exe check --local DIR
OpenWTFixes.exe preview-install --root ROOT --local DIR
OpenWTFixes.exe install --root ROOT --local DIR --token TOKEN --yes
OpenWTFixes.exe preview-uninstall --root ROOT
OpenWTFixes.exe uninstall --root ROOT --token TOKEN --yes
OpenWTFixes.exe recover --root ROOT --yes
```

* stdout 单行 UTF-8 JSON。退出码 0 且 ok=true 才成功。错误返回 1，参数错误返回 2，包含 error、message，launchAllowed=false。非零、超时、缺字段、非预期日志均停止。建议单次等待上限 180 秒。
* version 和 selftest 校验内置资源，返回 toolVersion、buildId、spkiSha256、adapterSha256、runtimeLockSha256、bridgeSha256、bridge015Sha256、bridge016Sha256、targetPolicySha256、schemas、assetsVerified，以及原始 0.1.1 的 catalogSha256 与 packageSha256。
* DIR 下要求原始 fixes-catalog.json、fixes-catalog.json.sig 与 groundcrew.fixes.v1_0_2.zip。启动器获取并核验外层静态 envelope 后，始终使用 --local，重复使用受保护的同一附件目录。独立命令省略 --local 仅检查旧版 0.1.1 固定 GitHub 地址。工具无运行时密钥、主机、脚本或白名单覆盖入口。
* check、preview-install、install 返回已验签候选 id、version、schema、minLauncherVersion、targets、notes、buildId、catalogSha256、sha256、verified。v1 的 minLauncherVersion 为原样空字符串。check 不检查本机，installedVersion 为空。验签和静态检查通过后，仍需游戏根预演才能确认本机状态和实际输出摘要。
* 所有带游戏根目录的成功操作返回 installed、installedVersion、installedSchema、installedTargets、canRollback、launchAllowed。未安装时版本为空字符串、协议为 0、目标为空数组。除带附件命令外，version 是实装版本，未装时回 0.1.1。启动判定只能使用本次 prelaunch。
* 预览返回 changes、token、affectedTargets、addedTargets、removedTargets。数组依次为旧新并集、新增和恢复原件的目标，按 ordinal 排序。changes=false 无需提交。确认前展示版本变化、候选说明、目录和涉及的文件。用户明确同意后以原参数、token 和 --yes 提交，再复核 status 及 prelaunch。拒绝跨版本重放令牌、同版异包、降级与 v2 回到 v1。旧工具生成的未提交预览请重做。
* recovery_required 时阻止启动，明确确认后 recover，再读 status 及 prelaunch。busy、foreign_lock 等待其他操作，stale_preview 重新预览。signature、update_tool、unsupported_version、package、metadata_conflict、backup_conflict、unsafe_path 及目标或依赖冲突均保留现场，禁止自动覆盖或清锁。
* 启动器在所有启动入口先持有 Windows 命名互斥 Local\OpenWT.GroundCrew.Fixes.v1，再调用 prelaunch，要求本次 ok 和 launchAllowed 均为 true，持有至游戏建立活动标记。不得持有该互斥调用 install、uninstall 或 recover。工具不启动游戏。

## v2 限额

原始索引 1–65536 字节，严格 UTF-8，无 BOM，无重复键。签名为 88 字节标准 Base64，解码为 P1363 固定 64 字节。ZIP 不超过 1 MiB，仅允许三个非空根文件 delta.json、fixes.json、FIXES.md，各小于 512 KiB。每目标最多 4096 个按原件偏移严格递增且互不重叠的编辑，单个输出文件不超过 2 MiB。当前 v2 固定同仓库的 groundcrew.fixes.v1_0_2-p2-vX.Y.Z 正式标签，最低补丁版本 0.1.3。

## 固定目标例外

core/session_composer.py 的签名身份永远是 stock，且必须同时声明 core/reactive_gui.py 和 GC102-014。安装器以完整哈希选择已知的原版或火控布局，不从 ZIP 接收变体。合法火控切换不改变已装补丁的目录哈希。预演后切换应重新预演，事务中切换时返回 bridge_changed，未知布局返回 bridge_layout；两者均禁止自动覆盖或自动删锁。

## 0.7.2 升级约束

* CLI 返回目录签名中原有的 minLauncherVersion。v1 为空。v2 支持规范数值 0.6.9 至 0.7.2（含两端）。新发行的 0.1.5 应声明 0.6.10。0.7.2 允许表共 35 项，候选目标最多 32 项。预演时两侧的并集 affectedTargets 可能多至 35 项。
* 三个新增写目标均要求 v2、补丁至少 0.1.5、目录最低版本至少 0.6.10。backend/service.py 要求 GC102-017、GC102-020、GC102-033 之一。backend/core_settlement.py 要求 GC102-017。backend/squadrons.py 要求 GC102-032。已装或候选未将 service.py 作为写目标时仍按固定基线读取。退出目标集时从原件备份还原。
* bridge015.json 的 SHA-256 为 2648d0797ff00a66fb08494889a691fad37ef9967c896df3b715cd653a6e5fa2。在此前两处精确插入的基础上，允许新增一次 GUI 回调。该插入与 GC102-019 互相绑定，同时要求 v2、补丁至少 0.1.5、最低地勤站至少 0.6.10、GC102-014、core/reactive_gui.py 和 core/session_composer.py。其余含会话目标的候选仍限定原 bridge.json 的 stock 模板。
* 工具校验每个布局的原始、两处插入、三处插入及四处插入共四种状态。015 升级 016 时，受阻操作确认恢复返回 015 及其逻辑回执。成功卸载返回未安装状态，保留当时合法的火控布局。正常降级仍拒绝。预览和执行须使用同一版本的工具。

## 0.1.6 固定 ACES 桥接

bridge016.json 的 SHA-256 为 b0630ecca3957e59b9db246582d704facaf0110284edf0ea432057ddf0a440a1。第四处固定插入位于 SDK 处理载具后，继承三处既有插入。仅允许 v2 补丁 0.1.6 起、最低地勤站 0.6.11，同时含 GC102-037、036、019、014 及 core/reactive_gui.py 和 core/session_composer.py。037 与该模板互相绑定。只接受固定 stock 条目，禁止由包指定物理布局。签名校验和目标清单沿用前版，不新增 ACES 归档写目标。

已装 0.1.5 的回执仍按原始目录摘要和包摘要验证。断点恢复回到操作前版本，成功卸载保留本机已识别的火控布局并恢复游戏原件。使用新工具重新预演。遇到 busy、未知文件或布局不符时停止，不清理占用进程或外部文件。


## 0.1.8 普通陆历分房

GC102-003 与 backend/modes.py 和 backend/ground_player_ai.py 两个写目标绑定。0.1.8 起必须使用 v2 并声明最低地勤站 0.7.2 或更高。当前工具最高接受 0.7.2。保留已有签名版本、原件表、桥接模板及旧回执格式。同内容的不同版本可在明确确认后更新签名记录，不重复写入相同文件。

0.1.8 起，预演和安装检查现有陆战 AI 配套文件，支持纯净布局及原公开配套。发现不兼容的配套、回执或编队文件时返回 adapter_conflict。请保留原安装，使用对应版本的地勤站管理。该检查只能阻止不兼容的写入，不能代替完整的模组校验。工具不会安装、卸载或更新 AI。恢复中断仍回到操作前版本，成功卸载恢复补丁原件并保留受信火控布局。升级工具后重新预演。
