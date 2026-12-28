# Stop and remove the CalSync Windows service. Configuration, logs and backups are kept.
param(
    [string]$PythonExe = "",
    [switch]$RemoveServiceSettings
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ServiceName = "CalSyncService"
if (-not $PythonExe) { $PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe" }
if (-not (Test-Path $PythonExe)) { throw "Python interpreter not found: $PythonExe" }

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Administrator rights are required. Re-open PowerShell with 'Run as Administrator'."
}

$svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
if ($svc) {
    if ($svc.Status -ne "Stopped") {
        Write-Host "Stopping $ServiceName ..."
        Stop-Service -Name $ServiceName -Force
    }
    Push-Location $ProjectRoot
    try { & $PythonExe -m calsync.winservice remove } finally { Pop-Location }
    Write-Host "Service $ServiceName removed. Data directory and backups were not deleted."
} else {
    Write-Host "Service $ServiceName is not installed."
}
if ($RemoveServiceSettings) {
    $cfg = Join-Path $ProjectRoot "service.json"
    if (Test-Path $cfg) { Remove-Item $cfg -Force }
}
