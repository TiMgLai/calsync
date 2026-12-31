# Desktop launcher for CalSync: make sure the Windows service is running,
# then open the web console. Invoked by the desktop shortcut (hidden window).
#   powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File scripts\start-calsync.ps1
param([switch]$NoBrowser)

$ErrorActionPreference = "SilentlyContinue"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ServiceName = "CalSyncService"

$hostAddr = "127.0.0.1"
$port = 8765
$cfg = Join-Path $ProjectRoot "service.json"
if (Test-Path $cfg) {
    try {
        $j = Get-Content $cfg -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($j.host) { $hostAddr = [string]$j.host }
        if ($j.port) { $port = [int]$j.port }
    } catch { }
}
$url = "http://${hostAddr}:${port}/"

function Test-Web {
    try {
        $r = Invoke-WebRequest -Uri ($url + "api/status") -UseBasicParsing -TimeoutSec 2
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

if (-not (Test-Web)) {
    $svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if ($svc -and $svc.Status -ne "Running") {
        try {
            Start-Service -Name $ServiceName -ErrorAction Stop
        } catch {
            # Not elevated: relaunch this script elevated (one UAC prompt),
            # wait for it to finish, then continue in this instance.
            Start-Process -FilePath "powershell.exe" -Verb RunAs -WindowStyle Hidden -ArgumentList @(
                "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`"", "-NoBrowser"
            ) -Wait
        }
    }
    for ($i = 0; $i -lt 24 -and -not (Test-Web); $i++) { Start-Sleep -Milliseconds 500 }
}

if ($NoBrowser) { exit 0 }

if (Test-Web) {
    Start-Process $url
} else {
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show(
        "CalSync web console is not reachable at $url.`nCheck the service state in services.msc (CalSyncService) and the log in data\logs\server.log.",
        "CalSync",
        [System.Windows.Forms.MessageBoxButtons]::OK,
        [System.Windows.Forms.MessageBoxIcon]::Warning
    ) | Out-Null
    exit 1
}
