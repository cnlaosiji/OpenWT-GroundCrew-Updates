# OpenWT 地勤站 · 离线发布工具 0.5.0

独立维护的第三方社区项目。此目录只生成本地待审文件，工具不联网、不安装、不上传、不调用 GitHub CLI，不创建任何远端草稿。当前没有配置正式信任指纹。[v2 多模组规范和样例](V2.md) 包含真实火控 1.3.1 双包与自制无副作用原生示例。以下 v1 启动器版本号仅用于演示。

### 地勤站 · 游戏版本补丁

[独立三条目样例](fixtures/patch/signed/assets/) 使用[单独的测试公钥](fixtures/patch/test-public.pem)。其中只有 `groundcrew.patch.demo` 标记为版本补丁，其他两项分别是普通原生模组和火控双包。见 [v2 分类约定与复验](V2.md) 和 [实际预览](tests/patch-preview.json)。原有两条目夹具保持不变。

## 构建与复验

在本目录使用 Windows、PowerShell 7.5+ 和 .NET 10 SDK，项目无第三方 NuGet 包。可把下方 `dotnet` 替换成 SDK 的绝对路径，PowerShell 调用路径时用 `&`。

```powershell
$env:DOTNET_GENERATE_ASPNET_CERTIFICATE='0'
dotnet build -c Release
dotnet build -c Test
./tests/run.ps1 -Dotnet dotnet
./tests/replay.ps1 -Dotnet dotnet
```

测试用临时 P-256 密钥仅在内存中产生，通过子进程标准输入传递，退出时释放。测试在 `.local/test-<随机编号>` 下构建模拟 PE、匹配的两个 ZIP、无指纹和临时绑定指纹的隔离版本，并用 PowerShell 单独核验原始字节、签名格式、链接、大小和哈希。测试目录含故意破坏的样本，保留供定位问题，不得分发。通过记录见 [tests/results.json](tests/run.ps1)。测试构建 `bin/Test` 允许调用者指定测试公钥，禁止用于发布。验签、打包出错返回非零，最后一次通过记录不能替代本次退出状态。

### 复核样例与受信桥接程序

[复验脚本](tests/replay.ps1) 会核对内置测试公钥指纹、验签、对两个固定测试条目逐项预览并核对预期值，然后在全新的 `.local/replay-随机编号` 下分别准备 paired 和 native 输入。无需私钥。可选步骤只复制受信的本地工具并运行只读的 `pair.package` 与上游 `mod_graph.declaration`，不传入游戏或存档路径。不要把下载包中的脚本当作工具来源。

```powershell
./tests/replay.ps1 -Dotnet dotnet -TrustedPair ../ai/tools -ModGraph D:/OpenWT-Test/backend/mod_graph.py
```

复验可用[脚本](tests/replay.ps1)。每次运行的新报告在命令输出的 report.json 中。测试公钥指纹为 `a8a4bbb826a77d8f80e4e306eb8b08ec85fed0959b56a5bdde03591f61db959f`，Release 对该指纹显式拒绝。独立的 [样例生成脚本](tests/make-fixture.ps1) 仅用于新目录，例如 `./tests/make-fixture.ps1 -Out ./.local/another-sample`。每次生成一把不同的临时测试密钥，仅写公钥，已有样例不会被替换。

## 正式信任与输入

发布者从外部可信渠道提供 P-256 SPKI 公钥 PEM 和经核对的 SPKI DER SHA-256 小写指纹。先独立比对指纹，再绑定到 Release。不要把待验证包旁边的公钥作为信任来源。默认 Release 的 `pin` 只打印指纹，其他业务命令在未绑定或公钥不匹配时拒绝执行。配置发布工具不会自动修改客户端信任公钥。

```powershell
$cli='./bin/Release/net10.0/GroundCrew.Release.dll'
$pub=$env:GROUND_PUBLIC_FILE
$pin=$env:GROUND_VERIFIED_PIN
$actual=dotnet $cli pin --public $pub
if ($LASTEXITCODE -ne 0 -or !$pin -or $actual -cne $pin) { throw '指纹不匹配' }
dotnet build -c Release -t:Rebuild "-p:PublisherPin=$pin"
if ($LASTEXITCODE) { throw '构建失败' }
```

`--key` 接受仓库、交付目录和输出目录以外的未加密 PKCS#8 或 SEC1 PEM 文件路径。推荐由外部秘密管理器通过管道输入 PEM，使用 `--key -` 并关闭输入流。不要将私钥内容写入命令行、日志或附件。工具不生成正式密钥。测试命令不需要任何正式凭据。

## v1 单项打包与启动器更新

下面的示例使用外部文件路径变量。将版本、当前基线和说明替换为本次审核值。启动器来自单文件自包含发布构建，三段文件版本必须与目标一致。模组读取 [artifacts.json 样例](examples/artifacts.json) 同结构的交付目录及两个 ZIP。版本由交付清单确定，示例按 1.4.0 演示。

```powershell
$common=@('--out','./pending','--public',$pub,'--key',$env:GROUND_PRIVATE_FILE,'--notes','./examples/notes.txt')
dotnet $cli launcher --channel stable --version 0.4.1 --current 0.4.0 --exe $env:GROUND_EXE @common
dotnet $cli launcher --channel beta --version 0.4.1 --current 0.4.0 --exe $env:GROUND_EXE @common
dotnet $cli catalog --delivery $env:GROUND_AI_DELIVERY --current 1.3.0 @common
dotnet $cli verify --channel stable --dir ./pending/stable/0.4.1/assets --public $pub --current 0.4.0
dotnet $cli verify --channel beta --dir ./pending/beta/0.4.1/assets --public $pub --current 0.4.0
dotnet $cli verify --channel mods --dir ./pending/mods/1.4.0/assets --public $pub --current 1.3.0
```

各命令独立，非零退出时停止该次交付。每个通道使用独占锁，在同盘临时目录完成签名和复验后才改名到 `<out>/<通道>/<版本>/`。只把 `assets/` 视作候选附件，旁边的 `draft.md` 是供人工审核的中文说明、标签和哈希列表，不在签名覆盖范围内。工具不复制输入目录中的其他文件。正式审核还需核实来源、完整自包含运行、客户端信任配置及模组实机效果。

## v1 单项火控配对输入

在可信本地目录下，给 `--dir` 指定仅有 `catalog.json`、`catalog.json.sig`、`wop.fc.zip`、`wop.fc.adapter.zip` 的附件目录。给 `--out` 指定尚不存在的独立目录，不能是输入目录的子目录。仅限模组，可选 `--channel mods`。当前基线和公钥从可信记录取得，正式工具要求公钥匹配构建时的指纹。无需私钥。

```powershell
$assets='./pending/mods/1.4.0/assets'
$folder='./pending/paired-1.4.0'
dotnet $cli stage --dir $assets --out $folder --public $pub --current 1.3.0
if ($LASTEXITCODE) { throw '不能交给配对工具' }
```

成功时标准输出为新目录绝对路径。该目录可作为 Python 的 `pair.package(Path(folder))` 参数。只生成以下三份文件。

- `artifacts.json` 用已验签目录的 schema、id、version、buildId 和两个附件文件名生成，字段与 [交付样例](examples/artifacts.json) 一致。
- `wop.fc.zip` 和 `wop.fc.adapter.zip` 逐字节复制。按当前配对工具限制，每包不超过 1 MiB，每个条目小于 1 MiB，原生声明的 dependencies 必须为空数组。

输入只读。命令先执行与 `verify` 完全相同的检查，将首次验签的清单与签名原始内容保留在本地临时目录，再对复制后的包执行第二次完整验证。移除临时清单、写出配对索引并复核文件集合和哈希后，同盘改名交付。失败时不会覆盖已有目标。输出供本地配对使用，不可替代原始签名目录。工具不调用 Python、不安装、不读取游戏目录，也不会绕过 AI 工具自身对版本和受信包指纹的限制。

## v1 文件约定

- 清单为无 BOM 的 UTF-8 JSON，至多 65536 字节。直接对文件原始字节使用 ECDSA P-256 / SHA-256，IEEE P1363 格式固定 64 字节，写入同名追加 `.sig` 的文件，标准 ASCII Base64 共 88 字符，无换行。不要重排、格式化或改换行。
- 三段十进制版本各为 0 到 65534，不允许多余前导零。打包和复验都要求严格高于 `--current`，打包还要高于同一输出根目录内同通道的所有既有版本。离线工具无法得知远端最新版本，保留输出历史并从可信记录提供当前基线，跨通道切换需以实际已安装版本为下限。
- 启动器入口为 `https://github.com/cnlaosiji/OpenWT-GroundCrew/releases/latest/download/latest.json`，测试通道将末尾替换为 `beta.json`。两者共用 GitHub 的 latest 入口。以后安排发布时，需让同一 latest 版本同时提供两组有效清单和签名，旧通道沿用原始已签名文件；只在预发布版本挂 beta 清单无法保证此入口可用。离线工具分通道输出，不代为合并。
- 启动器清单包含 `schema=1`、`product=OpenWT-GroundCrew`、`channel`、`version`、`url`、整数 `size`、64 位小写十六进制 `sha256`、`notes`。说明最多 16000 个 UTF-16 代码单元。URL 固定到同仓库 `releases/download/vX.Y.Z/OpenWTLauncher.exe`，beta 用 `beta-vX.Y.Z`。PE 最大 256 MiB，产品名为 `OpenWT GroundCrew`，文件版本第四段须为 0。PE 检查不证明自包含或运行时行为。
- 模组入口约定为 `https://github.com/cnlaosiji/OpenWT-GroundCrew-Updates/releases/latest/download/catalog.json`。顶层为 `schema=1`、`product=OpenWT-GroundCrew-Updates`、`mods` 数组。v1 只收录一项，字段为 `id=wop.fc`、`version`、`buildId=2.63.0.32-9501ac2dfa2269b3`、`apiVersion=2`、`mod`、`adapter`、`notes`。两个附件对象均含 `file,url,size,sha256`，链接指向同仓库 `releases/download/wop.fc-vX.Y.Z/<file>`。
- `wop.fc.zip` 保留上游 OpenWT ModSDK API 2 原生 `mod.json` 和 `scripts/policy_common.das`，`wop.fc.adapter.zip` 仅含 `adapter.json` 和 `session-patches.json`。两包保持原始字节，拒绝额外条目、路径穿越、链接、重复条目、空文件、CRC 错误、单条超过 16 MiB 或带尾注的 ZIP。复核适配器版本、构建、原合成器指纹、模组 ZIP / 策略 / 适配数据哈希、策略路径及 game 和 gui 编辑数据。不会应用编辑、执行脚本或重新生成合成器和辅助程序，后两者的输出指纹仅检查格式。新增构建、脚本布局或其他模组需单独审查兼容性。

