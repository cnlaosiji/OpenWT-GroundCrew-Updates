#requires -Version 7.5
param([string]$Dotnet='dotnet',[string]$TrustedPair,[string]$ModGraph,[string]$Python='python')
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$root=(Resolve-Path "$PSScriptRoot/..").Path
$run=Join-Path $root ('.local/replay-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $run | Out-Null
$tool="$root/bin/Test/net10.0/GroundCrew.Release.dll"
$dir="$root/fixtures/signed/v2/assets"
$pub="$root/fixtures/signed/test-public.pem"
$pin=& $Dotnet $tool pin --public $pub
if($LASTEXITCODE -or $pin -cne 'a8a4bbb826a77d8f80e4e306eb8b08ec85fed0959b56a5bdde03591f61db959f'){throw 'Unexpected test key'}
$result=[ordered]@{time=(Get-Date -Format o);publicKeySha256=$pin;schema=2;localOnly=$true}
& $Dotnet $tool verify --channel mods --dir $dir --public $pub --baseline "$root/fixtures/baseline.json"
if($LASTEXITCODE){throw 'Fixture validation failed'}
foreach($item in @(@('paired','wop.fc','1.3.0','1.3.1'),@('native','groundcrew.sample','0.0.0','1.0.0'))){
    $kind,$id,$current,$target=$item
    $parameters=@('--dir',$dir,'--id',$id,'--current',$current,'--public',$pub)
    $raw=& $Dotnet $tool preview @parameters
    if($LASTEXITCODE){throw "Preview failed $id"}
    $view=$raw | ConvertFrom-Json
    if($view.preview.kind -cne $kind -or $view.preview.version -cne $target -or $view.preview.id -cne $id){throw 'Unexpected fixture values'}
    & $Dotnet $tool stage @parameters --out "$run/$kind" --confirm $view.token
    if($LASTEXITCODE){throw "Stage failed $id"}
    $result[$kind]=$view.preview
}
if($TrustedPair -or $ModGraph) {
    if(!$TrustedPair -or !$ModGraph){throw 'Supply both trusted tool sources'}
    $copy=New-Item -ItemType Directory "$run/trusted"
    foreach($name in 'pair.py','layout.py','bridge.py','pins.json'){
        Copy-Item -LiteralPath (Join-Path $TrustedPair $name) -Destination $copy
    }
    Copy-Item -LiteralPath $ModGraph -Destination "$copy/mod_graph.py"
    $data=& $Python -I -B "$PSScriptRoot/check-input.py" $copy.FullName $run
    if($LASTEXITCODE){throw 'Trusted pair or API 2 declaration check failed'}
    $result['integration']=$data | ConvertFrom-Json
}
$result | ConvertTo-Json -Depth 12 | Set-Content "$run/report.json" -Encoding utf8NoBOM
Write-Output "$run/report.json"
