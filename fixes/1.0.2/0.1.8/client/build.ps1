# SPDX-License-Identifier: GPL-3.0-only
param([string]$AttachmentsDir, [string]$Dotnet = "dotnet")
$ErrorActionPreference = "Stop"
$env:DOTNET_CLI_TELEMETRY_OPTOUT='1'
$project = Join-Path $PSScriptRoot "OpenWTFixes.csproj"
$out = Join-Path $PSScriptRoot "out"
$cfg = Join-Path $PSScriptRoot 'offline.config'
& $Dotnet publish $project -c Release -r win-x64 --self-contained false -o $out --configfile $cfg -p:NuGetAudit=false
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$exe = Join-Path $out "OpenWTFixes.exe"
& $exe selftest
if ($LASTEXITCODE) { exit $LASTEXITCODE }
foreach ($name in "LICENSE","OPENWT-NOTICE.txt") {
    if ((Get-FileHash -LiteralPath (Join-Path $out $name)).Hash -ne (Get-FileHash -LiteralPath (Join-Path $PSScriptRoot $name)).Hash) {
        throw "Missing or changed $name"
    }
}
if ($AttachmentsDir) {
    & $exe check --local (Resolve-Path -LiteralPath $AttachmentsDir).Path
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
Get-FileHash -LiteralPath $exe
