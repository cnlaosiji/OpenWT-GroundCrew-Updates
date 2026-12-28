# Dot-sourced after v2.ps1 by run.ps1. Never edit shipped fixture bytes.
$patchRoot="$root/fixtures/patch"
$patchAssets="$patchRoot/signed/assets"
$patchPub="$patchRoot/test-public.pem"
$patchId='groundcrew.patch.demo'
$patchPin='2cdfe26c08fc9e85164665a0cbb86916bb4ad7f063a558e94ad529d1c07af3c3'
$patchVerify=@('verify','--channel','mods','--dir',$patchAssets,'--public',$patchPub,'--baseline',"$patchRoot/baseline.json")
Invoke-Local 'verify signed three-item patch fixture' $patchVerify
$listing=& $Dotnet $tool @patchVerify 2>$null
Confirm-Case 'one distinct patch in verified listing' ($listing.Count -eq 2 -and $listing[1].Contains('地勤站 · 游戏版本补丁') -and $listing[1].Contains($patchId))
Build-Local @('-c','Release','--artifacts-path',"$run/deny-patch","-p:PublisherPin=$patchPin")
Invoke-Local 'deny patch sample key in Release even if pinned' $patchVerify '未配置' "$run/deny-patch/bin/GroundCrew.Release/release/GroundCrew.Release.dll"
$choose=@('--dir',$patchAssets,'--public',$patchPub,'--id',$patchId,'--current','0.0.0')
$pview=Get-Preview $choose
Confirm-Case 'patch exact reserved category' ($pview.preview.isVersionPatch -and $pview.preview.displayType -ceq '地勤站 · 游戏版本补丁' -and $pview.preview.category -ceq '版本补丁' -and $pview.preview.kind -ceq 'native')
Confirm-Case 'patch independent version and scope' ($pview.preview.patchVersion -eq '0.1.0' -and $pview.preview.notice.Contains($pview.preview.buildId) -and $pview.preview.notice.Contains('本体版本不变，非上游官方升级，不自动安装'))
foreach($plainId in 'groundcrew.sample','wop.fc'){
    $pick=$choose.Clone();$pick[5]=$plainId
    $plain=Get-Preview $pick
    Confirm-Case "$plainId remains ordinary" (!$plain.preview.isVersionPatch -and $null -eq $plain.preview.patchVersion)
}
Confirm-Case 'v1 paired is not a patch' (!$oldPreview.preview.isVersionPatch)
$destPatch="$run/confirmed-patch"
$receipt=& $Dotnet $tool stage @choose --confirm $pview.token --out $destPatch --format json 2>$null | ConvertFrom-Json
Confirm-Case 'stage reports category without installing' ($LASTEXITCODE -eq 0 -and !$receipt.installed -and $receipt.preview.isVersionPatch -and $receipt.preview.category -ceq '版本补丁')
$bytes=[Convert]::FromBase64String($receipt.catalogBase64)
$publicReader=[Security.Cryptography.ECDsa]::Create()
try {
    $publicReader.ImportFromPem([IO.File]::ReadAllText($patchPub))
    $valid=$publicReader.VerifyData($bytes,[Convert]::FromBase64String($receipt.signature),[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.DSASignatureFormat]::IeeeP1363FixedFieldConcatenation)
    $proof=[Text.Encoding]::UTF8.GetString($bytes) | ConvertFrom-Json
    Confirm-Case 'stage proof reverified independently' ($valid -and ($proof.mods | Where-Object id -eq $patchId).category -ceq '版本补丁')
} finally {$publicReader.Dispose()}
Confirm-Case 'unchanged native ZIP and no installer' (@(Get-ChildItem $destPatch -Force).Count -eq 1 -and (Get-FileHash "$destPatch/$patchId.zip").Hash -eq (Get-FileHash "$patchAssets/$patchId.zip").Hash)
$z=[IO.Compression.ZipFile]::OpenRead("$destPatch/$patchId.zip")
try {
    $m=[IO.StreamReader]::new($z.GetEntry('mod.json').Open()).ReadToEnd()|ConvertFrom-Json -AsHashtable
    Confirm-Case 'no script or mod.json patch marker' ($z.Entries.Count -eq 1 -and !$m.defaultEnabled -and !$m.Contains('category') -and !$m.patches.Count -and !$m.provides.Count)
} finally {$z.Dispose()}
$wrongBuild=@('preview')+$choose+@('--build','2.63.0.32-0000000000000000')
Invoke-Local 'patch incompatible build' $wrongBuild '不兼容'
$repeat=$choose.Clone();$repeat[7]='0.1.0'
Invoke-Local 'patch independent replay blocked' (@('preview')+$repeat) '禁止降级'
$trial="$run/patch-builder"
$buildPatch=@('batch','--input',"$patchRoot/input",'--baseline',"$patchRoot/baseline.json",'--out',$trial,'--public',$pub,'--key','-')
Invoke-Local 'batch signs explicit patch category' $buildPatch '' $test
Confirm-Case 'draft separate patch label' ((Get-Content "$trial/draft.md" -Raw).Contains('【地勤站 · 游戏版本补丁】'))
$trialPick=$choose.Clone();$trialPick[1]="$trial/assets";$trialPick[3]=$pub
$rebuilt=Get-Preview $trialPick
Confirm-Case 'batch roundtrip retains category' ($rebuilt.preview.isVersionPatch)
$catalogPath="$trial/assets/catalog.json"
$original=[IO.File]::ReadAllText($catalogPath)
[IO.File]::WriteAllText($catalogPath,$original.Replace('版本补丁','其他分类'))
Invoke-Local 'category edit without signature refused' (@('preview')+$trialPick) '签名无效'
$modified=$original|ConvertFrom-Json -AsHashtable
$modified.mods[2].name='地勤站 · 游戏版本补丁'
$modified.mods[2].notes='版本补丁'
foreach($category in '版本补丁 ','版本补丁更新','普通模组',$null) {
    if($null -eq $category){$modified.mods[2].Remove('category')} else {$modified.mods[2].category=$category}
    Write-SignedCase $modified
    $view=Get-Preview $trialPick
    Confirm-Case "title and nonexact category do not classify [$category]" (!$view.preview.isVersionPatch)
}
Invoke-Local 'reclassification invalidates confirmation' (@('stage')+$trialPick+@('--confirm',$rebuilt.token,'--out',"$run/no-patch")) '确认值'
# A synthetic signed paired row may carry the category independently of its package kind.
$modified.mods[0].category='版本补丁'
Write-SignedCase $modified
$pickPair=$trialPick.Clone();$pickPair[5]='wop.fc'
$pairedView=Get-Preview $pickPair
Confirm-Case 'classification orthogonal to paired kind' ($pairedView.preview.kind -ceq 'paired' -and $pairedView.preview.isVersionPatch -and $pairedView.preview.files.Count -eq 2)
Invoke-Local 'paired patch still requires both packages' (@('stage')+$pickPair+@('--confirm',$pairedView.token,'--out',"$run/pair-kind"))
$spoof="$run/claimed"
New-Item -ItemType Directory $spoof | Out-Null
Copy-Item "$patchRoot/input/*" $spoof
$m.category='版本补丁'
$m.name='地勤站 · 游戏版本补丁'
New-MockZip "$spoof/$patchId.zip" @{'mod.json'=($m|ConvertTo-Json -Depth 10)}
$spoofPlan=Get-Content "$spoof/batch.json" -Raw | ConvertFrom-Json -AsHashtable
$spoofPlan.mods[2].Remove('category')
$spoofPlan | ConvertTo-Json -Depth 12 | Set-Content "$spoof/batch.json" -Encoding utf8NoBOM
$spoofArgs=$buildPatch.Clone();$spoofArgs[2]=$spoof;$spoofArgs[6]="$run/spoof-result"
Invoke-Local 'build third-party declaration case' $spoofArgs
$spoofChoice=$trialPick.Clone();$spoofChoice[1]="$run/spoof-result/assets"
$spoofPreview=Get-Preview $spoofChoice
Confirm-Case 'mod.json category cannot grant classification' (!$spoofPreview.preview.isVersionPatch)

