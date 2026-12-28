# Dot-sourced from run.ps1, using its isolated CLI runner and ephemeral signer.
$fixture="$root/fixtures/signed"
$assets="$fixture/v2/assets"
$fixturePub="$fixture/test-public.pem"
$baseMap="$root/fixtures/baseline.json"
$all=@('verify','--channel','mods','--dir',$assets,'--baseline',$baseMap,'--public',$fixturePub)
Invoke-Local 'v2 two signed entries' $all
$transition=$all.Clone(); $transition[6]="$run/v1baseline.json"
'{"wop.fc":"1.3.1","groundcrew.sample":"0.0.0"}' | Set-Content $transition[6]
Invoke-Local 'v1 to v2 with unchanged real pair' ($transition+@('--previous',"$fixture/v1/assets"))
$samplePin='a8a4bbb826a77d8f80e4e306eb8b08ec85fed0959b56a5bdde03591f61db959f'
Build-Local @('-c','Release','--artifacts-path',"$run/deny","-p:PublisherPin=$samplePin")
Invoke-Local 'Release denies fixture even if accidentally pinned' $all '未配置' "$run/deny/bin/GroundCrew.Release/release/GroundCrew.Release.dll"
Invoke-Local 'v2 unconfigured production' $all '未配置' $prod
Invoke-Local 'v2 unrelated pinned publisher' $all '未配置' $test
Invoke-Local 'v1 original CLI on real ZIPs' @('verify','--dir',"$fixture/v1/assets",'--channel','mods','--current','1.3.0','--public',$fixturePub)
function Get-Preview([string[]]$parameters) {
    $raw=& $Dotnet $tool preview @parameters 2>$null
    if($LASTEXITCODE -ne 0){throw 'preview failed'}
    return ($raw | ConvertFrom-Json)
}
$nativeChoice=@('--dir',$assets,'--public',$fixturePub,'--id','groundcrew.sample','--current','0.0.0')
$pairChoice=@('--dir',$assets,'--public',$fixturePub,'--id','wop.fc','--current','1.3.0')
$pairPreview=Get-Preview $pairChoice
$nativePreview=Get-Preview $nativeChoice
Confirm-Case 'v2 preview metadata' ($pairPreview.preview.kind -eq 'paired' -and $pairPreview.preview.version -eq '1.3.1' -and $nativePreview.preview.kind -eq 'native' -and $nativePreview.preview.files.Count -eq 1)
$oldChoice=$pairChoice.Clone();$oldChoice[1]="$fixture/v1/assets"
$oldPreview=Get-Preview $oldChoice
Confirm-Case 'v1 normalized paired' ($oldPreview.preview.kind -eq 'paired' -and $oldPreview.preview.schema -eq 1)
$pairedOut="$run/real-pair"
$nativeOut="$run/plain"
$pairStage=@('stage')+$pairChoice+@('--out',$pairedOut,'--confirm',$pairPreview.token)
$plainStage=@('stage')+$nativeChoice+@('--out',$nativeOut,'--confirm',$nativePreview.token)
Invoke-Local 'v2 paired stage' $pairStage
Invoke-Local 'v2 native stage' $plainStage
Invoke-Local 'v2 no overwrite' $plainStage '不存在'
$converted=Get-Content "$pairedOut/artifacts.json" -Raw | ConvertFrom-Json
Confirm-Case 'v2 to pair metadata v1' ($converted.schema -eq 1 -and $converted.id -ceq 'wop.fc' -and $converted.version -eq '1.3.1' -and $converted.buildId -eq '2.63.0.32-9501ac2dfa2269b3' -and $converted.mod -ceq 'wop.fc.zip' -and $converted.adapter -ceq 'wop.fc.adapter.zip' -and @($converted.psobject.Properties).Count -eq 6)
Confirm-Case 'v2 exact native output' (@(Get-ChildItem $nativeOut -Force).Count -eq 1 -and (Get-FileHash "$nativeOut/groundcrew.sample.zip").Hash -eq (Get-FileHash "$assets/groundcrew.sample.zip").Hash)
foreach($file in 'wop.fc.zip','wop.fc.adapter.zip'){
    Confirm-Case "real original $file" ((Get-FileHash "$pairedOut/$file").Hash -eq (Get-FileHash "$root/fixtures/input/$file").Hash)
}
$rejected="$run/untouched"
$bad=@('stage')+$nativeChoice+@('--out',$rejected,'--confirm',$pairPreview.token)
Invoke-Local 'token scoped to ID' $bad '确认值'
$bad=@('stage')+$pairChoice+@('--out',$rejected,'--confirm',$oldPreview.token)
Invoke-Local 'token scoped to signed catalog' $bad '确认值'
$bad[-1]=$pairPreview.token;$bad[8]='1.2.0'
Invoke-Local 'token scoped to baseline' $bad '确认值'
$bad[8]='1.3.1'
Invoke-Local 'v2 equal version denied' $bad '禁止降级'
$bad[8]='1.4.0'
Invoke-Local 'v2 rollback denied' $bad '禁止降级'
Invoke-Local 'v2 unknown ID' (@('preview')+$pairChoice[0..4]+@('example.unknown','--current','0.0.0')) '无此 ID'
Invoke-Local 'v2 build mismatch' (@('preview')+$pairChoice+@('--build','2.63.0.32-0000000000000000')) '不兼容'
Invoke-Local 'v2 stage missing confirmation' (@('stage')+$pairChoice+@('--out',$rejected)) '缺少 --confirm'
$workInput=New-Item -ItemType Directory "$run/input"
Copy-Item "$root/fixtures/input/*" $workInput
$batch=@('batch','--input',$workInput.FullName,'--baseline',$baseMap,'--out',"$run/batch",'--public',$pub,'--key','-')
Invoke-Local 'batch pinned two entries' $batch '' $test
Invoke-Local 'batch destination exists' $batch '不存在'
$produced=$all.Clone();$produced[4]="$run/batch/assets";$produced[8]=$pub
Invoke-Local 'independent batch verify' $produced '' $test
Confirm-Case 'batch draft includes both tags' ((Get-Content "$run/batch/draft.md" -Raw) -match '(?s)wop.fc-v1.3.1.*groundcrew.sample-v1.0.0')
$history="$run/batch/assets"
$badBatch=$batch.Clone(); $badBatch[6]=$rejected
$baseline2="$run/baseline2.json"
'{"wop.fc":"1.3.1","groundcrew.sample":"0.0.0"}' | Set-Content $baseline2
$badBatch[4]=$baseline2
Invoke-Local 'same version needs authenticated previous' $badBatch '同版本'
$prior=@('--previous',$history)
Invoke-Local 'prevents replay of all unchanged' ($badBatch+$prior) '没有更高'
'{"wop.fc":"1.3.2","groundcrew.sample":"0.0.0"}' | Set-Content $baseline2
Invoke-Local 'batch historical rollback' ($badBatch+$prior) '版本回退'
'{"wop.fc":"1.3.1"}' | Set-Content $baseline2
Invoke-Local 'missing native baseline' ($badBatch+$prior) '缺少版本基线'
'{"wop.fc":"1.3.1","groundcrew.sample":"1.0.0"}' | Set-Content $baseline2
$planFile="$workInput/batch.json"
$initial=Get-Content $planFile -Raw
function Write-Plan($plan) {$plan | ConvertTo-Json -Depth 20 | Set-Content $planFile -Encoding utf8NoBOM}
$sampleSource=Get-Content "$root/fixtures/native/mod.json" -Raw
$sampleZip="$workInput/groundcrew.sample.zip"
New-MockZip $sampleZip @{'mod.json'=$sampleSource+' '}
Invoke-Local 'prevent in-place replacement of same version' ($badBatch+$prior) '同版本'
$plan=$initial|ConvertFrom-Json -AsHashtable
$plan.mods[1].version='1.0.1'
$plan.mods[1].dependencies=@('wop.fc')
Write-Plan $plan
$sample=$sampleSource|ConvertFrom-Json -AsHashtable
$sample.version='1.0.1';$sample.dependencies=@('wop.fc')
New-MockZip $sampleZip @{'mod.json'=($sample | ConvertTo-Json -Depth 8)}
$next=$badBatch.Clone();$next[6]="$run/next"
Invoke-Local 'batch keep paired and update native' ($next+$prior)
$depends=@('--dir',"$run/next/assets",'--id','groundcrew.sample','--current','1.0.0','--public',$pub)
Invoke-Local 'dependency not installed' (@('preview')+$depends) '尚未安装'
Invoke-Local 'installed dependency present' (@('preview')+$depends+@('--installed',$baseline2))
$badBatch[4]=$baseMap
$plan.mods[1].dependencies=@('groundcrew.sample')
Write-Plan $plan
Invoke-Local 'reject dependency cycle' $badBatch '循环依赖'
$plan.mods[1].dependencies=@('groundcrew.missing')
Write-Plan $plan
Invoke-Local 'reject missing dependency' $badBatch '缺失依赖'
$plan.mods[1].dependencies=@()
Write-Plan $plan
Invoke-Local 'manifest dependencies disagree' $badBatch '与目录不一致'
$plan.mods[1].buildId='2.63.0.33-0000000000000001'
Write-Plan $plan
$sample.dependencies=@()
New-MockZip $sampleZip @{'mod.json'=($sample | ConvertTo-Json -Depth 8)}
$otherBuild=$badBatch.Clone();$otherBuild[6]="$run/multibuild"
Invoke-Local 'catalog with separate native build' $otherBuild
$altChoice=$depends.Clone();$altChoice[1]="$run/multibuild/assets"
Invoke-Local 'refuse default build mismatch' (@('preview')+$altChoice) '不兼容'
Invoke-Local 'allow only explicit matching build' (@('preview')+$altChoice+@('--build',$plan.mods[1].buildId))
New-MockZip $sampleZip @{'mod.json'=$sampleSource;'setup.cmd'='@echo off'}
Invoke-Local 'native installer rejected' $badBatch '安装包'
New-MockZip $sampleZip @{'mod.json'=$sampleSource;'../out'='bad'}
Invoke-Local 'native path traversal rejected' $badBatch '路径'
foreach($case in @(
    @('duplicate','id','wop.fc','配对类型'),@('reserved namespace','id','core.sample','ID'),
    @('unsafe ID','id','../bad','ID'),@('blocked paired kind','kind','paired','配对类型'),
    @('API 1','apiVersion',1,'API'),@('invalid version','version','1.0.1-dev','规范三段'),
    @('invalid build','buildId','any','buildId'),@('unrecognized field','extra',1,'字段')
)){
    $plan=$initial|ConvertFrom-Json -AsHashtable
    $plan.mods[1][$case[1]]=$case[2]
    Write-Plan $plan
    Invoke-Local $case[0] $badBatch $case[3]
}
$plan=$initial|ConvertFrom-Json -AsHashtable
$plan.mods+=@($plan.mods[1])
Write-Plan $plan
Invoke-Local 'duplicate native entry' $badBatch 'ID 重复'
$plan=$initial|ConvertFrom-Json -AsHashtable
$plan.mods[0].kind='native'
Write-Plan $plan
Invoke-Local 'wop.fc cannot lose paired status' $badBatch '配对类型'
$copies=New-Item -ItemType Directory "$run/corrupt"
Copy-Item "$history/*" $copies
$corrupt=$produced.Clone();$corrupt[4]=$copies.FullName
$catalogPath="$copies/catalog.json"
$rawIndex=[IO.File]::ReadAllText($catalogPath)
[IO.File]::AppendAllText($catalogPath,' ')
Invoke-Local 'v2 raw byte tamper' $corrupt '签名无效'
function Write-SignedCase($doc) {
    $raw=[Text.Encoding]::UTF8.GetBytes(($doc|ConvertTo-Json -Depth 20))
    [IO.File]::WriteAllBytes($catalogPath,$raw)
    [IO.File]::WriteAllText("$catalogPath.sig",[Convert]::ToBase64String($key.SignData($raw,[Security.Cryptography.HashAlgorithmName]::SHA256)))
}
$index=$rawIndex|ConvertFrom-Json -AsHashtable
$index.mods[1].mod.url=$index.mods[1].mod.url.Replace('github.com','invalid.test')
Write-SignedCase $index
Invoke-Local 'signed foreign URL' $corrupt 'URL'
$index=$rawIndex|ConvertFrom-Json -AsHashtable
$index.mods[1].adapter=$index.mods[0].adapter
Write-SignedCase $index
Invoke-Local 'native cannot carry adapter' $corrupt '字段'
$index=$rawIndex|ConvertFrom-Json -AsHashtable
$index.mods[0].Remove('adapter')
Write-SignedCase $index
Invoke-Local 'paired must carry adapter' $corrupt '字段'
Copy-Item "$history/catalog.json*" $copies -Force
[IO.File]::AppendAllText("$copies/wop.fc.adapter.zip",'changed')
Invoke-Local 'replaced paired ZIP' $corrupt '哈希'
Confirm-Case 'no rejected output' (!(Test-Path $rejected) -and !(Get-ChildItem $run -Directory -Force -Filter '.batch-*'))
