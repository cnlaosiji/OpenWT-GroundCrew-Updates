# OpenWT 1.0.2 综合补丁 0.1.1

[玩家下载和安装步骤](https://github.com/cnlaosiji/OpenWT-GroundCrew-Updates/releases/tag/groundcrew.fixes.v1_0_2-v0.1.1) · [修复清单与待测项](patch/FIXES.md) · [客户端构建](client/BUILD.md) · [启动器接入](client/API.md)

社区版，适用于构建 `2.63.0.32-9501ac2dfa2269b3`。请使用完整玩家包。补丁工具只处理本次发行，独立于启动器及普通模组。安装时备份并更新 `backend/maps.py` 和 `core/reactive_gui.py`，界面差分在会话中应用。无需重打游戏资源归档。回退依赖本机原件、备份和回执。

## 复现差分

在独立工作副本中操作。使用自己持有的匹配原版，按 patch/delta.json 的 before 字段把九个原始文件按相对路径复制到 patch/lab。另将原版 GUI 的 scripts/offline/modifications.nut 和 scripts/missions/mappreferencesmodal.nut 按原路径放到 patch/lab/gui。不要把这些文件提交到仓库。

在 patch 目录用 Windows Python 运行 `python -B build.py`，会重新生成 delta.json。以下代码在同一目录重建无压缩数据包并核对摘要。

```python
from pathlib import Path
import hashlib, zipfile

target = Path("groundcrew.fixes.v1_0_2.zip")
with zipfile.ZipFile(target, "w", allowZip64=False) as archive:
    for name in ("delta.json", "fixes.json", "FIXES.md"):
        entry = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
        entry.create_system = 0
        entry.external_attr = 0x20
        archive.writestr(entry, Path(name).read_bytes())
assert hashlib.sha256(target.read_bytes()).hexdigest() == "3ceb70ecaf319303d3514634179016777a88ab0d96575a8425bdc2d35167eaf3"
```

## 离线验证

把 Release 的 fixes-catalog.json、fixes-catalog.json.sig、groundcrew.fixes.v1_0_2.zip、LICENSE、OPENWT-NOTICE.txt 单独放在此目录下的 signed 文件夹中。使用 .NET 10 SDK 运行以下命令。

```powershell
dotnet run --project ./publisher/FixesPublisher.csproj -c Release -- verify --dir ./signed --public ./client/catalog.pem --game 1.0.2 --build 2.63.0.32-9501ac2dfa2269b3 --current 0.0.0
```

验证使用公开密钥。正式签名依赖发布者的独立审核记录和私钥，仓库不包含这些材料。自写代码按 [GPL-3.0-only](client/LICENSE) 提供。请保留 [OpenWT 声明](client/OPENWT-NOTICE.txt) 和客户端目录内的 .NET 许可与第三方声明。
