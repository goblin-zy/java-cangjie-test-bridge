param([switch]$Install)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if ($PSScriptRoot -match '[^\x00-\x7f]') {throw 'Use an ASCII path such as D:\sa'}
$manifest = Get-Content env/manifest.json -Raw | ConvertFrom-Json
if ($Install) {
    $zip = Join-Path $PSScriptRoot $manifest.archive
    if (!(Test-Path -LiteralPath $zip)) {
        $url = "https://github.com/goblin-zy/java-cangjie-test-bridge/releases/download/$($manifest.tag)/$($manifest.archive)"
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile "$zip.part"
        if ((Get-FileHash -LiteralPath "$zip.part" -Algorithm SHA256).Hash -ne $manifest.sha256) {throw 'Download checksum mismatch'}
        Move-Item -LiteralPath "$zip.part" -Destination $zip
    }
    if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $manifest.sha256) {throw 'Archive checksum mismatch'}
    foreach ($dir in 'jdk17','python','cangjie','stdx','jars','pm-ast') {
        if (Test-Path "env/$dir") {throw "Existing env/$dir. Run check instead. Existing files will not be replaced."}
    }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($zip, (Join-Path $PSScriptRoot 'env'))
}
$py = 'env\python\python.exe'
if (!(Test-Path $py)) {throw 'Python missing. Run setup.ps1 -Install first.'}
& ".\$py" -X utf8 -B check_env.py
if ($LASTEXITCODE) {throw 'Check failed. See messages above.'}
if (!(Get-Command codex -ErrorAction SilentlyContinue)) {Write-Warning 'Codex CLI missing. Offline checks are available.'}
