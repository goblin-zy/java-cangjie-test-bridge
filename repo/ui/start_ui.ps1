param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8765,
    [string]$RunsDir,
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$localEnv = Join-Path $workspace 'env'
$runtime = if (Test-Path -LiteralPath (Join-Path $localEnv 'python\python.exe') -PathType Leaf) {
    $localEnv
} else {
    Join-Path (Split-Path -Parent $workspace) 'cj-platform\env'
}
$python = Join-Path $runtime 'python\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "Cannot find the platform Python: $python"
}
if (!$RunsDir) { $RunsDir = Join-Path $workspace 'runs' }
$runsPath = [IO.Path]::GetFullPath($RunsDir)
$prefix = $workspace.TrimEnd('\') + '\'
if (!$runsPath.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'RunsDir must be inside the isolated workspace.'
}

# Match activate.ps1, with scratch files redirected to the isolated workspace.
$scratch = Join-Path $runsPath '_ui_cache\launcher'
New-Item -ItemType Directory -Force -Path $scratch | Out-Null
$env:JAVA_HOME = Join-Path $runtime 'jdk17'
$env:CANGJIE_HOME = Join-Path $runtime 'cangjie'
$env:CANGJIE_STDX_PATH = Join-Path $runtime 'stdx'
$env:CJ_BLIND_AST = Join-Path $runtime 'pm-ast\ast_dump.exe'
$env:PYTHONHOME = Join-Path $runtime 'python'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$env:PYTHONNOUSERSITE = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:TEMP = $scratch
$env:TMP = $scratch
$platform = 'windows_x86_64_cjnative'
$sdkPaths = @(
    $env:PYTHONHOME
    (Join-Path $env:JAVA_HOME 'bin')
    (Join-Path $env:CANGJIE_HOME 'bin')
    (Join-Path $env:CANGJIE_HOME 'tools\bin')
    (Join-Path $env:CANGJIE_HOME 'tools\lib')
    (Join-Path $env:CANGJIE_HOME "lib\$platform")
    (Join-Path $env:CANGJIE_HOME "runtime\lib\$platform")
    (Join-Path $env:CANGJIE_STDX_PATH "$platform\dynamic\stdx")
)
$env:Path = ($sdkPaths -join ';') + ';' + $env:Path

$server = Join-Path $PSScriptRoot 'server.py'

function Test-ConsoleRunning([int]$CandidatePort) {
    try {
        $resp = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$CandidatePort/api/projects" -TimeoutSec 2
        return ($resp.StatusCode -eq 200 -and $resp.Content -match '"projects"')
    } catch {
        return $false
    }
}

function Test-PortFree([int]$CandidatePort) {
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $CandidatePort)
        $listener.Start()
        $listener.Stop()
        return $true
    } catch {
        return $false
    }
}

if (Test-ConsoleRunning $Port) {
    $url = "http://127.0.0.1:$Port"
    Write-Host "Console already running: $url"
    if (!$NoBrowser) { Start-Process $url }
    exit 0
}

$selectedPort = $null
for ($p = $Port; $p -le [Math]::Min(65535, $Port + 10); $p++) {
    if (Test-PortFree $p) {
        $selectedPort = $p
        break
    }
}
if (!$selectedPort) {
    throw "Ports $Port..$([Math]::Min(65535, $Port + 10)) are all in use."
}
if ($selectedPort -ne $Port) {
    Write-Host "Port $Port is occupied by another program; switched to port $selectedPort."
}
$Port = $selectedPort
$url = "http://127.0.0.1:$Port"
$launchId = [guid]::NewGuid().ToString('N').Substring(0, 8)
$outLog = Join-Path $scratch "server-$Port-$launchId.stdout.log"
$errLog = Join-Path $scratch "server-$Port-$launchId.stderr.log"
$serverArgs = @('-u', ('"' + $server + '"'), '--port', "$Port", '--runs-dir', ('"' + $runsPath + '"'))
$process = Start-Process -FilePath $python -ArgumentList $serverArgs -WorkingDirectory $PSScriptRoot -RedirectStandardOutput $outLog -RedirectStandardError $errLog -WindowStyle Hidden -PassThru
try {
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        $process.Refresh()
        if ($process.HasExited) { throw "Server startup failed. See $errLog" }
        try {
            $status = Invoke-WebRequest -UseBasicParsing -Uri "$url/api/projects" -TimeoutSec 2
            if ($status.StatusCode -eq 200 -and (Get-Item -LiteralPath $outLog).Length -gt 0) {
                $ready = $true
                break
            }
        } catch {
            Start-Sleep -Milliseconds 180
        }
    }
    if (!$ready) { throw "Server did not become ready. See $errLog" }
    Write-Host "Console: $url  |  Ctrl+C to stop"
    if (!$NoBrowser) { Start-Process $url }
    while (!$process.WaitForExit(400)) {}
    if ($process.ExitCode -ne 0) { throw "Server exited with code $($process.ExitCode). See $errLog" }
} finally {
    $process.Refresh()
    if (!$process.HasExited) { Stop-Process -Id $process.Id }
}
