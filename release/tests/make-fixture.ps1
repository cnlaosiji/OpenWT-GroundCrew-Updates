#requires -Version 7.5
param([Parameter(Mandatory)][string]$Out)
$ErrorActionPreference='Stop'
$src=(Resolve-Path "$PSScriptRoot/../fixtures").Path
$dest=[IO.Path]::GetFullPath($Out)
if(Test-Path -LiteralPath $dest){throw '目标必须为新目录'}
$assets=New-Item -ItemType Directory "$dest/v2/assets"
$v1=New-Item -ItemType Directory "$dest/v1/assets"
$doc=Get-Content "$src/input/batch.json" -Raw | ConvertFrom-Json -AsHashtable
$key=[Security.Cryptography.ECDsa]::Create([Security.Cryptography.ECCurve+NamedCurves]::nistP256)
function New-Asset($row,$name) {
    $path="$assets/$name"
    [ordered]@{file=$name;url="https://github.com/cnlaosiji/OpenWT-GroundCrew-Updates/releases/download/$($row.id)-v$($row.version)/$name";size=(Get-Item $path).Length;sha256=(Get-FileHash $path).Hash.ToLowerInvariant()}
}
function Write-Signed($folder,$obj) {
    $raw=[Text.Encoding]::UTF8.GetBytes(($obj | ConvertTo-Json -Depth 12))
    $sig=$key.SignData($raw,[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.DSASignatureFormat]::IeeeP1363FixedFieldConcatenation)
    [IO.File]::WriteAllBytes("$folder/catalog.json",$raw)
    [IO.File]::WriteAllText("$folder/catalog.json.sig",[Convert]::ToBase64String($sig))
}
try {
    [IO.File]::WriteAllText("$dest/test-public.pem",$key.ExportSubjectPublicKeyInfoPem())
    foreach($folder in $assets,$v1){Copy-Item "$src/input/wop.fc*.zip" $folder}
    [IO.Compression.ZipFile]::CreateFromDirectory("$src/native","$assets/groundcrew.sample.zip")
    foreach($row in $doc.mods) {
        $row.mod=New-Asset $row "$($row.id).zip"
        if($row.kind -eq 'paired'){$row.adapter=New-Asset $row "$($row.id).adapter.zip"}
    }
    Write-Signed $assets $doc
    $doc.schema=1
    $doc.mods=@($doc.mods[0])
    foreach($field in 'name','kind','category','description','author','dependencies'){$doc.mods[0].Remove($field)}
    Write-Signed $v1 $doc
} finally {$key.Dispose()}
