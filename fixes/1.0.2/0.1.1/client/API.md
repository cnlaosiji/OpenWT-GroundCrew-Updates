# 地勤站补丁工具 0.1.1 · Windows x64 · CLI v1

交付 `delivery/OpenWTFixes.exe`，依赖 .NET 10 x64 运行时。独立目录运行，不替换任何启动器或本体文件。仅支持 OpenWT 1.0.2 构建 2.63.0.32-9501ac2dfa2269b3。双击进入中文控制台，也可传入 `ui --root "游戏根目录"`。下列 CLI 命令均非交互，路径请传绝对路径，用 ProcessStartInfo.ArgumentList 分项传参，禁止 Shell 拼接。

```text
OpenWTFixes.exe version
OpenWTFixes.exe selftest
OpenWTFixes.exe status --root ROOT
OpenWTFixes.exe prelaunch --root ROOT
OpenWTFixes.exe check [--local DIR]
OpenWTFixes.exe preview-install --root ROOT [--local DIR]
OpenWTFixes.exe install --root ROOT [--local DIR] --token TOKEN --yes
OpenWTFixes.exe preview-uninstall --root ROOT
OpenWTFixes.exe uninstall --root ROOT --token TOKEN --yes
OpenWTFixes.exe recover --root ROOT --yes
```

* stdout 为单行 UTF-8 JSON，退出码 0 且 ok=true 才成功，1 为拒绝或失败，2 为参数错误。失败含 error、message 和 launchAllowed=false。version 和 selftest 均检查内嵌脚本、运行时清单、公钥与两份许可文件，返回 toolVersion、buildId、spkiSha256、adapterSha256 和 assetsVerified。外部三件附件另用 check --local DIR 校验。status/prelaunch 与两种预览、提交、恢复成功返回 id、version、installed、canRollback、launchAllowed。version 指支持版本，installed=false 表示未安装。预览返回 changes 和 token。check 独立验签校验数据包，无需游戏目录，返回 id、version、buildId、notes、sha256、verified=true。安装预览和提交也附这些字段。
* 省略 --local 时从 GitHub 的 cnlaosiji/OpenWT-GroundCrew-Updates 固定发行标签 groundcrew.fixes.v1_0_2-v0.1.1 读取。DIR 为同放 fixes-catalog.json、fixes-catalog.json.sig 和 groundcrew.fixes.v1_0_2.zip 的目录。每次都重验，不信任缓存。没有公钥、地址、Python 或脚本覆盖选项。其他版本请更新工具。
* 先读 status，安装调用 preview-install，展示根路径、notes、版本与改动。changes=false 时结束。仅用户明确同意后以相同参数加原 token 和 --yes 提交，随后读 status。回退用 preview-uninstall 和 uninstall，无需附件。仅 recovery_required 时征得确认后 recover，复查 status 和 prelaunch。busy/foreign_lock 等待其他操作，stale_preview 重新预览，其他错误保留现场。禁止自动提交、强制覆盖、自动恢复或清锁。
* 启动器对所有启动入口先持有 Windows 命名互斥 `Local\OpenWT.GroundCrew.Fixes.v1`，再执行 prelaunch（该子命令不申请此外层互斥），仅本次退出 0 且 ok 和 launchAllowed 均为 true 才允许启动，持有至游戏已建立活动标记。启动器不得持该互斥调用提交或恢复，工具会自行申请。超时、崩溃、缺失、无效输出均停止，建议每次等待最多 180 秒。工具本身永不启动游戏。
