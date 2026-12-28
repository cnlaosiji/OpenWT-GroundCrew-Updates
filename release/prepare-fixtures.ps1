#requires -Version 7.5
$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot
$pins=Get-Content "$base/ai/tools/pins.json" -Raw|ConvertFrom-Json
foreach ($name in 'wop.fc.zip','wop.fc.adapter.zip'){
    $src=Join-Path "$base/ai/delivery" $name
    if((Get-FileHash $src).Hash -ne $pins.artifacts.$name){throw "Unexpected release bytes: $name"}
    foreach($dest in 'input','signed/v1/assets','signed/v2/assets','patch/input','patch/signed/assets'){
        Copy-Item -LiteralPath $src -Destination (Join-Path "$PSScriptRoot/fixtures/$dest" $name)
    }
}
