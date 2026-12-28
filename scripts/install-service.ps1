# Install CalSync as a native Windows service (run from an elevated PowerShell).
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\install-service.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\install-service.ps1 -Port 8765 -DataDir D:\CalSyncData
param(
    [string]$PythonExe = "",
    [string]$DataDir = "",
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8765,
    [int]$StartupDelay = 3,
    [switch]$NoStart
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ServiceName = "CalSyncService"

if (-not $PythonExe) { $PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe" }
if (-not (Test-Path $PythonExe)) {
    throw "Python interpreter not found: $PythonExe. Create .venv and run 'pip install -r requirements.txt' first."
}

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Administrator rights are required. Re-open PowerShell with 'Run as Administrator' and run this script again."
}

if (-not $DataDir) { $DataDir = Join-Path $ProjectRoot "data" }
$DataDir = [System.IO.Path]::GetFullPath($DataDir)
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

# service.json is read by calsync.winservice at every start.
$settings = [ordered]@{
    host          = $HostAddress
    port          = $Port
    data_dir      = $DataDir
    startup_delay = $StartupDelay
}
$json = $settings | ConvertTo-Json
[System.IO.File]::WriteAllText((Join-Path $ProjectRoot "service.json"), $json, (New-Object System.Text.UTF8Encoding($false)))

Push-Location $ProjectRoot
try {
    $existing = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if ($existing) {
        Write-Host "Updating existing service $ServiceName ..."
        & $PythonExe -m calsync.winservice update
    } else {
        Write-Host "Installing service $ServiceName ..."
        & $PythonExe -m calsync.winservice --startup auto install
    }
    if ($LASTEXITCODE -ne 0) { throw "Service registration failed (exit code $LASTEXITCODE)." }

    Set-Service -Name $ServiceName -StartupType Automatic
    # Restart automatically after crashes: 5s, 10s, 30s; reset failure counter daily.
    & sc.exe failure $ServiceName reset= 86400 actions= restart/5000/restart/10000/restart/30000 | Out-Null

    if (-not $NoStart) {
        if ($existing -and $existing.Status -ne "Stopped") { Stop-Service -Name $ServiceName -Force }
        Start-Service -Name $ServiceName
        Start-Sleep -Seconds 3
        Get-Service -Name $ServiceName | Format-Table -AutoSize
    }
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "CalSync service is ready."
Write-Host "  Web console : http://${HostAddress}:${Port}/"
Write-Host "  Data dir    : $DataDir"
Write-Host "  Service name: $ServiceName"
Write-Host "  Logs        : $DataDir\logs\calsync.log and server.log"
Write-Host "Use scripts\uninstall-service.ps1 to remove the service (data is kept)."
