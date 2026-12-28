#requires -Version 7.5
param([string]$Dotnet='dotnet')
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$Dotnet=(Get-Command $Dotnet -CommandType Application | Select-Object -First 1).Source
$root=(Resolve-Path "$PSScriptRoot/..").Path
$run=Join-Path $root ('.local/test-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $run | Out-Null
$test="$run/bin/GroundCrew.Release/release/GroundCrew.Release.dll"
$prod="$run/default/bin/GroundCrew.Release/release/GroundCrew.Release.dll"
$tool="$run/bin/GroundCrew.Release/test/GroundCrew.Release.dll"
$mock="$run/bin/Mock/release/Mock.exe"
$pub="$run/public.pem"
$notes="$root/examples/notes.txt"
$out="$run/pending"
$key=[Security.Cryptography.ECDsa]::Create([Security.Cryptography.ECCurve+NamedCurves]::nistP256)
$other=[Security.Cryptography.ECDsa]::Create([Security.Cryptography.ECCurve+NamedCurves]::nistP256)
$passed=[Collections.Generic.List[string]]::new()
function Confirm-Case($label,$ok) {
    if(!$ok){ throw "FAIL $label" }
    $passed.Add($label)
    Write-Host "PASS $label"
}
function Invoke-Local([string]$label,[string[]]$cli,[string]$failure='', [string]$dll=$tool) {
    $start=[Diagnostics.ProcessStartInfo]::new($Dotnet)
    $start.WorkingDirectory=$run
    $start.UseShellExecute=$false
    $start.RedirectStandardInput=$true
    $start.RedirectStandardError=$true
    $start.RedirectStandardOutput=$true
    $start.ArgumentList.Add($dll)
    foreach($arg in $cli){$start.ArgumentList.Add($arg)}
    $p=[Diagnostics.Process]::Start($start)
    try {
        if($cli -contains '--key'){$p.StandardInput.WriteLine($key.ExportPkcs8PrivateKeyPem())}
        $p.StandardInput.Close()
        $msg=$p.StandardOutput.ReadToEnd()+$p.StandardError.ReadToEnd()
        $p.WaitForExit()
        if($failure){
            if($p.ExitCode -ne 1 -or !$msg.Contains($failure)){throw "$label expected $failure got $msg"}
        } elseif($p.ExitCode -ne 0){throw "$label $msg"}
        Confirm-Case $label $true
    } finally {$p.Dispose()}
}
function New-MockZip($path,[hashtable]$items) {
    $stream=[IO.File]::Create($path)
    $z=[IO.Compression.ZipArchive]::new($stream,'Create')
    try {
        foreach($k in $items.Keys){
            $entry=$z.CreateEntry($k)
            if($k -eq 'symlink'){$entry.ExternalAttributes=[int]0xA1FF0000}
            $s=$entry.Open()
            try {$s.Write([Text.Encoding]::UTF8.GetBytes($items[$k]))} finally {$s.Dispose()}
        }
    } finally {$z.Dispose();$stream.Dispose()}
}
function Confirm-Manifest($dir,$name,$expectedTag,$channel) {
    $bytes=[IO.File]::ReadAllBytes("$dir/$name")
    $sigText=[IO.File]::ReadAllText("$dir/$name.sig")
    $sig=[Convert]::FromBase64String($sigText)
    $ok=$sigText -cmatch '^[a-zA-Z0-9+/]{86}==$' -and $sig.Length -eq 64 -and $bytes[0] -eq 123 -and
        $key.VerifyData($bytes,$sig,[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.DSASignatureFormat]::IeeeP1363FixedFieldConcatenation)
    Confirm-Case "$channel raw UTF8 and Base64 P1363" $ok
    $m=Get-Content "$dir/$name" -Raw | ConvertFrom-Json
    if($channel -eq 'mods'){
        $assets=@($m.mods[0].mod,$m.mods[0].adapter)
        $repo='OpenWT-GroundCrew-Updates'
    } else {
        $assets=@($m)
        $repo='OpenWT-GroundCrew'
        Confirm-Case "$channel v1 fields" ($m.channel -ceq $channel -and $m.version -ceq '0.4.1' -and $m.product -ceq $repo -and $m.schema -eq 1 -and $m.notes -ceq (Get-Content $notes -Raw).Trim())
    }
    foreach($a in $assets){
        $file=if($channel -eq 'mods'){$a.file}else{'OpenWTLauncher.exe'}
        Confirm-Case "$channel $file URL hash size" ($a.url -ceq "https://github.com/cnlaosiji/$repo/releases/download/$expectedTag/$file" -and
            $a.size -eq (Get-Item "$dir/$file").Length -and $a.sha256 -ceq (Get-FileHash "$dir/$file").Hash.ToLowerInvariant())
    }
    Confirm-Case "$channel local draft" ((Get-Content "$dir/../draft.md" -Raw).Contains($expectedTag))
}
function Build-Local([string[]]$parameters){
    & $Dotnet build @parameters --nologo -v:q
    if($LASTEXITCODE){throw 'Build failed'}
}
$oldCert=$env:DOTNET_GENERATE_ASPNET_CERTIFICATE
$oldHome=$env:DOTNET_CLI_HOME
$oldTelemetry=$env:DOTNET_CLI_TELEMETRY_OPTOUT
Push-Location $root
try {
    $env:DOTNET_GENERATE_ASPNET_CERTIFICATE='0'
    $env:DOTNET_CLI_HOME=$run
    $env:DOTNET_CLI_TELEMETRY_OPTOUT='1'
    [IO.File]::WriteAllText($pub,$key.ExportSubjectPublicKeyInfoPem())
    $pin=[Convert]::ToHexStringLower([Security.Cryptography.SHA256]::HashData($key.ExportSubjectPublicKeyInfo()))
    Build-Local @('tests/Mock','-c','Release','--artifacts-path',$run)
    Build-Local @('-c','Test','--artifacts-path',$run)
    Build-Local @('-c','Release','--artifacts-path',"$run/default")
    Build-Local @('-c','Release','--artifacts-path',$run,"-p:PublisherPin=$pin")
    Confirm-Case 'SPKI fingerprint' ((& $Dotnet $prod pin --public $pub) -ceq $pin)
    $opts=@('--notes',$notes,'--out',$out,'--key','-','--public',$pub)
    $launcher=@('launcher','--channel','stable','--version','0.4.1','--exe',$mock,'--current','0.4.0')+$opts
    $stable="$out/stable/0.4.1/assets"
    $verify=@('verify','--dir',$stable,'--channel','stable','--current','0.4.0','--public',$pub)
    Invoke-Local 'unconfigured Release refuses signing' $launcher '未配置' $prod
    Invoke-Local 'stage stable' $launcher
    Confirm-Manifest $stable 'latest.json' 'v0.4.1' 'stable'
    Invoke-Local 'unconfigured Release refuses verification' $verify '未配置' $prod
    Invoke-Local 'matching temporary compiled pin' $verify '' $test
    [IO.File]::WriteAllText("$run/wrong.pem",$other.ExportSubjectPublicKeyInfoPem())
    $wrong=$verify.Clone(); $wrong[-1]="$run/wrong.pem"
    Invoke-Local 'pinned Release refuses another key' $wrong '未配置' $test
    Invoke-Local 'bad signature key' $wrong '签名无效'
    $wrong=$launcher.Clone(); $wrong[-1]="$run/wrong.pem"
    Invoke-Local 'private/public mismatch' $wrong '私钥不匹配'
    Invoke-Local 'no overwrite' $launcher '已有相同'
    $bad=$launcher.Clone(); $bad[4]='0.4.0'
    Invoke-Local 'equal version' $bad '禁止降级'
    $bad[4]='0.3.9'
    Invoke-Local 'older version' $bad '禁止降级'
    $bad[8]='0.3.0'
    Invoke-Local 'stale baseline blocked by existing stage' $bad '已有相同'
    $bad[4]='0.4.2-beta'
    Invoke-Local 'invalid version' $bad '规范三段'
    $bad[4]='0.4.65535'
    Invoke-Local 'overflow version' $bad '65534'
    $bad[4]='0.4.2'
    Invoke-Local 'old executable relabeled' $bad '版本不匹配'
    Invoke-Local 'Release old executable relabeled' $bad '版本不匹配' $test
    $bad[6]="$run/fake.exe"; Set-Content $bad[6] 'bad'
    Invoke-Local 'bad PE' $bad '失败'
    [IO.File]::WriteAllText($bad[6],'-----BEGIN PRIVATE KEY-----')
    Invoke-Local 'PEM marker in EXE' $bad '私钥标记'
    $bad[6]=$Dotnet
    Invoke-Local 'wrong PE product' $bad '产品不匹配'
    $bad[6]="$run/fake.exe"
    $f=[IO.File]::Create($bad[6]); try {$f.SetLength(268435457)}finally{$f.Dispose()}
    Invoke-Local 'over 256 MiB' $bad '256 MiB'
    [IO.File]::WriteAllText($bad[6],'')
    $bad=$launcher.Clone(); $bad[2]='beta';$bad[10]="$run/oversize.txt"
    [IO.File]::WriteAllText($bad[10],([string][char]1)*12000)
    Invoke-Local 'oversize JSON' $bad '65536'
    $beta=$launcher.Clone(); $beta[2]='beta'
    Invoke-Local 'stage beta with temporary compiled pin' $beta '' $test
    Confirm-Manifest "$out/beta/0.4.1/assets" 'beta.json' 'beta-v0.4.1' 'beta'
    $bad=$verify.Clone(); $bad[6]='0.4.1'
    Invoke-Local 'verification rollback' $bad '禁止降级'
    $bad[4]='beta'
    Invoke-Local 'cross channel replay' $bad '附件列表'
    $extra="$stable/extra.txt"
    [IO.File]::WriteAllText($extra,'unexpected')
    Invoke-Local 'unexpected asset' $verify '附件列表'
    [IO.File]::Move($extra,"$run/extra.txt")
    $manifest="$stable/latest.json"
    $body=[IO.File]::ReadAllText($manifest)
    $sig=[IO.File]::ReadAllText("$manifest.sig")
    [IO.File]::WriteAllText($manifest,"$body ")
    Invoke-Local 'byte tampering' $verify '签名无效'
    $forged=[Text.Encoding]::UTF8.GetBytes($body.Replace('github.com','invalid.test'))
    [IO.File]::WriteAllBytes($manifest,$forged)
    [IO.File]::WriteAllText("$manifest.sig",[Convert]::ToBase64String($key.SignData($forged,[Security.Cryptography.HashAlgorithmName]::SHA256)))
    Invoke-Local 'valid signature with foreign URL' $verify '下载地址'
    [IO.File]::WriteAllText($manifest,$body)
    [IO.File]::WriteAllText("$manifest.sig","$sig ")
    Invoke-Local 'noncanonical Base64' $verify '签名无效'
    [IO.File]::WriteAllText("$manifest.sig",$sig)
    [IO.File]::AppendAllText("$stable/OpenWTLauncher.exe",'x')
    Invoke-Local 'replaced EXE' $verify '哈希'
    function Get-TextHash([string]$value) {
        [Convert]::ToHexStringLower([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($value)))
    }
    $delivery=New-Item -ItemType Directory "$run/delivery"
    Copy-Item examples/artifacts.json $delivery
    $mod="$delivery/wop.fc.zip"
    $adapter="$delivery/wop.fc.adapter.zip"
    $native='{"id":"wop.fc","version":"1.4.0","apiVersion":2,"name":"模拟","dependencies":[],"provides":[{"id":"wop.fc.script.policy","type":"gameplay.script","data":{"scripts":["scripts/policy_common.das"]}}]}'
    $policy='// mock policy'
    $modItems=@{'mod.json'=$native;'scripts/policy_common.das'=$policy}
    New-MockZip $mod $modItems
    $ph=Get-TextHash $policy
    $item=@{before=$null;after=(Get-TextHash 'a');edits=,@(0,0,'a')}
    $data=@{version='1.4.0';policy=@{path='game/es/mod_wop_fc_policy_common.das';sha256=$ph};
        game=@{'game/es/test.das'=$item};gui=@{'scripts/offline/test.nut'=$item}}
    $payload=$data | ConvertTo-Json -Depth 10
    $a=@{schema=1;kind='groundcrew.session-adapter';id='wop.fc';version='1.4.0';buildId='2.63.0.32-9501ac2dfa2269b3';
        modSha256=(Get-FileHash $mod).Hash.ToLowerInvariant();policySha256=$ph;payload='session-patches.json';
        payloadSha256=(Get-TextHash $payload);upstreamComposer='6e36c25755b55ef47067e15cefccd2f7d8ed079fc2fc89fc3bac972f577b5595';
        composerSha256=(Get-TextHash 'composer');helperSha256=(Get-TextHash 'helper')}
    function Write-Adapter($path,$meta,$body){
        New-MockZip $path @{'adapter.json'=($meta|ConvertTo-Json -Depth 10);'session-patches.json'=$body}
    }
    Write-Adapter $adapter $a $payload
    $cat=@('catalog','--delivery',$delivery.FullName,'--current','1.3.0')+$opts
    Invoke-Local 'stage catalog' $cat
    $dir="$out/mods/1.4.0/assets"
    Confirm-Manifest $dir 'catalog.json' 'wop.fc-v1.4.0' 'mods'
    Confirm-Case 'unchanged ZIPs' ((Get-FileHash $mod).Hash -eq (Get-FileHash "$dir/wop.fc.zip").Hash -and (Get-FileHash $adapter).Hash -eq (Get-FileHash "$dir/wop.fc.adapter.zip").Hash)
    $check=@('verify','--dir',$dir,'--channel','mods','--current','1.3.0','--public',$pub)
    Invoke-Local 'verify catalog' $check
    $stageOut="$run/paired"
    $prep=@('stage','--dir',$dir,'--out',$stageOut,'--current','1.3.0','--public',$pub)
    $before=(Get-ChildItem $dir -File | Get-FileHash).Hash -join ':'
    Invoke-Local 'stage unconfigured Release' $prep '未配置' $prod
    $bad=$prep.Clone();$bad[-1]="$run/wrong.pem"
    Invoke-Local 'stage wrong public key' $bad '未配置' $test
    Invoke-Local 'stage untrusted signature' $bad '签名无效'
    $bad=$prep.Clone();$bad[6]='1.4.0'
    Invoke-Local 'stage blocks replay' $bad '禁止降级'
    $bad[6]='1.4.1'
    Invoke-Local 'stage blocks rollback' $bad '禁止降级'
    $bad=$prep.Clone();$bad[4]="$dir/new"
    Invoke-Local 'stage cannot write under source' $bad '独立'
    $bad[4]=$notes
    Invoke-Local 'stage cannot replace existing file' $bad '不存在'
    Invoke-Local 'stage with compiled pin' $prep '' $test
    Confirm-Case 'stage source unchanged' (((Get-ChildItem $dir -File | Get-FileHash).Hash -join ':') -ceq $before)
    Confirm-Case 'stage exact output set' (((Get-ChildItem $stageOut -Force).Name | Sort-Object) -join ',' -ceq 'artifacts.json,wop.fc.adapter.zip,wop.fc.zip')
    $index=Get-Content "$stageOut/artifacts.json" -Raw | ConvertFrom-Json
    Confirm-Case 'stage pair.package metadata' ($index.schema -eq 1 -and $index.id -ceq 'wop.fc' -and $index.version -ceq '1.4.0' -and
        $index.buildId -ceq '2.63.0.32-9501ac2dfa2269b3' -and $index.mod -ceq 'wop.fc.zip' -and $index.adapter -ceq 'wop.fc.adapter.zip' -and @($index.psobject.Properties).Count -eq 6)
    foreach($name in $index.mod,$index.adapter){
        Confirm-Case "stage unchanged $name" ((Get-FileHash "$dir/$name").Hash -eq (Get-FileHash "$stageOut/$name").Hash)
    }
    Invoke-Local 'stage existing directory' $prep '不存在'
    $prep[4]="$run/rejected"
    $sigFile="$dir/catalog.json.sig"
    $original=[IO.File]::ReadAllText($sigFile)
    [IO.File]::WriteAllText($sigFile,[Convert]::ToBase64String([byte[]]::new(64)))
    Invoke-Local 'stage bad catalog signature' $prep '签名无效'
    [IO.File]::WriteAllText($sigFile,$original)
    Copy-Item $pub "$dir/public.pem"
    Invoke-Local 'stage sidecar key rejected' $prep '附件列表'
    [IO.File]::Move("$dir/public.pem","$run/unused.pem")
    $wrong=$a.Clone();$wrong.helperSha256=Get-TextHash 'another'
    Write-Adapter "$dir/wop.fc.adapter.zip" $wrong $payload
    Invoke-Local 'adapter substitution' $check '哈希'
    Invoke-Local 'stage swapped ZIP rejected' $prep '哈希'
    Confirm-Case 'stage rejection leaves no output' (!(Test-Path "$run/rejected") -and !(Get-ChildItem $run -Force -Filter '.stage-*'))
    $cat[8]="$run/bad"
    foreach($case in @(
        @('traversal','../x','路径'),@('drive','C:/x','路径'),@('reserved','aux.txt','路径'),
        @('link','symlink','链接'),@('secret','key.pem','密钥'),@('installer','setup.exe','安装包')
    )){
        New-MockZip $adapter @{$case[1]='mock'}
        Invoke-Local $case[0] $cat $case[2]
    }
    New-MockZip $adapter @{'adapter.json'='-----BEGIN PRIVATE KEY-----'}
    Invoke-Local 'PEM in package' $cat '私钥标记'
    New-MockZip $adapter @{'adapter.json'='{}'}
    Invoke-Local 'empty adapter' $cat '缺少必要文件'
    foreach($field in 'version','buildId','modSha256','policySha256','payloadSha256'){
        $bad=$a.Clone();$bad[$field]='wrong'
        Write-Adapter $adapter $bad $payload
        Invoke-Local "mismatch $field" $cat $(if($field -in 'version','buildId'){'适配器版本'}else{'绑定哈希'})
    }
    $bad=$a.Clone();$empty=$data.Clone();$empty.game=@{}
    $emptyText=$empty|ConvertTo-Json -Depth 10
    $bad.payloadSha256=Get-TextHash $emptyText
    Write-Adapter $adapter $bad $emptyText
    Invoke-Local 'empty adapter instructions' $cat '适配数据为空'
    Write-Adapter $adapter $a $payload
    New-MockZip $mod @{'mod.json'=$native}
    Invoke-Local 'empty mod' $cat '缺少必要文件'
    $modItems['mod.json']=$native.Replace('1.4.0','1.4.1')
    New-MockZip $mod $modItems
    Invoke-Local 'mod version mismatch' $cat '原生'
    $modItems['mod.json']=$native.Replace(':2',':1')
    New-MockZip $mod $modItems
    Invoke-Local 'wrong SDK' $cat '原生'
    $zip=[IO.File]::ReadAllBytes($mod)
    $zip[0]=0
    [IO.File]::WriteAllBytes($mod,$zip)
    Invoke-Local 'not plain ZIP' $cat '普通 ZIP'
    $meta="$delivery/artifacts.json"
    [IO.File]::WriteAllText($meta,([IO.File]::ReadAllText($meta)).Replace('9501','9999'))
    Invoke-Local 'wrong buildId' $cat '元数据'
    Confirm-Case 'no failed staging residue' (!(Get-ChildItem "$run/bad/mods" -Directory -Force) -and !(Test-Path "$out/stable/0.4.2"))
    . "$PSScriptRoot/v2.ps1"
    . "$PSScriptRoot/version-patch.ps1"
    [ordered]@{time=(Get-Date -Format o);sdk=(& $Dotnet --version);tests=$passed.Count;passed=$passed;mode='v1 mocks, signed isolated v1/v2 fixtures, real wop.fc 1.3.1 ZIPs, temporary keys'} |
        ConvertTo-Json | Set-Content "$root/tests/results.json" -Encoding utf8NoBOM
    Write-Host "$($passed.Count) passed"
} finally {
    $key.Dispose(); $other.Dispose()
    Pop-Location
    $env:DOTNET_GENERATE_ASPNET_CERTIFICATE=$oldCert
    $env:DOTNET_CLI_HOME=$oldHome
    $env:DOTNET_CLI_TELEMETRY_OPTOUT=$oldTelemetry
}
