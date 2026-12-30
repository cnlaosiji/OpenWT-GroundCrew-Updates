# OpenWT 1.0.2 综合补丁 0.1.8

普通陆战历史模式现在按整套编组中最高的 BR 分房。默认分房和「经典随机」下，同一局各编组最高 BR 的跨度最多为 1.0，每队最多 4 个顶档席位，包含玩家。玩家和 AI 仍可在同一编组中带入较低 BR 的载具。已选的居中、固定档和自定义设置保持不变。

这份累积补丁共 25 项，还涉及地图选择、配件研发、战斗提示和空中巡逻。无需安装陆战 AI 模组，也不用先装旧补丁。[逐项查看改动、适用范围和待验证项](./FIXES.md)

## 安装

1. 先将 [OpenWT 地勤站](https://github.com/cnlaosiji/OpenWT-GroundCrew/releases/latest) 升级至 0.7.2 或更高的兼容版本，退出游戏。确认本体为 OpenWT 1.0.2，构建号为 `2.63.0.32-9501ac2dfa2269b3`。
2. 在地勤站的「更新中心」检查综合补丁。离线使用时，把 [完整玩家包](https://github.com/cnlaosiji/OpenWT-GroundCrew-Updates/releases/download/groundcrew.fixes.v1_0_2-p2-v0.1.8/OpenWTFixes-0.1.8-win-x64.zip) 整体拖入地勤站。请勿把内层数据 ZIP 当作普通模组导入。
3. 确认预览中的目录、版本和改动范围再安装。已装 0.1.1 的玩家可以直接升级。遇到占用、文件冲突或配套不兼容时请保留现状，使用原配套工具核对。不要删除回执、缓存或备份。

补丁不改变游戏本体版本号。需回退时请退出游戏，在综合补丁页面预览并确认回退。成功卸载会恢复安装前的原件，不会自动重装上一个补丁。中断后先按工具提示恢复。

## 源码与许可

[差分源码与构建说明](./patch/) · [配套工具源码](./client/BUILD.md) · [问题反馈](https://github.com/cnlaosiji/OpenWT-GroundCrew/issues/new/choose)

这是独立社区制作的补丁，与 OpenWT 原作者无隶属关系。针对游戏只发布差分，不含游戏本体、原始资源或地勤站的陆战 AI 调优模组。自写代码采用 GPL-3.0-only。OpenWT 上游代码片段的版权归 OpenWT Contributors，沿用 MIT 许可。完整原文见同目录的 `LICENSE` 和 `OPENWT-NOTICE.txt`。游戏及其他第三方作品的权利归各自权利人。
