# Install or update CalSync as a native Windows service (run from an elevated PowerShell).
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
$DisplayName = "CalSync CalDAV Sync and Backup Service"
$Description = "Synchronizes CalDAV calendars with vdirsyncer, indexes events locally, creates scheduled JSON backups, and serves the CalSync web console at http://127.0.0.1:8765/ by default."

if (-not $PythonExe) { $PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe" }
if (-not (Test-Path $PythonExe)) {
    throw "Python interpreter not found: $PythonExe. Create .venv and run 'pip install -r requirements.txt' first."
}
$ServiceScript = Join-Path $ProjectRoot "calsync\winservice.py"
if (-not (Test-Path $ServiceScript)) { throw "Service host not found: $ServiceScript" }

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Administrator rights are required. Re-open PowerShell with 'Run as Administrator' and run this script again."
}

if (-not $DataDir) { $DataDir = Join-Path $ProjectRoot "data" }
$DataDir = [System.IO.Path]::GetFullPath($DataDir)
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

# service.json is read by calsync\winservice.py at every start.
$settings = [ordered]@{
    host          = $HostAddress
    port          = $Port
    data_dir      = $DataDir
    startup_delay = $StartupDelay
}
$json = $settings | ConvertTo-Json
[System.IO.File]::WriteAllText((Join-Path $ProjectRoot "service.json"), $json, (New-Object System.Text.UTF8Encoding($false)))

# The service runs python.exe <project>\calsync\winservice.py directly, so
# sys.executable stays a real interpreter for child processes (vdirsyncer,
# secret lookup). Do not use pywin32's PythonService.exe loader: it imports
# the host module by path and cannot resolve package-relative imports.
$binPath = "`"$PythonExe`" `"$ServiceScript`""

Push-Location $ProjectRoot
try {
    $existing = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if ($existing) {
        Write-Host "Replacing existing service $ServiceName ..."
        if ($existing.Status -ne "Stopped") {
            Stop-Service -Name $ServiceName -Force -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 2
        }
        & sc.exe delete $ServiceName | Out-Null
        for ($i = 0; $i -lt 30; $i++) {
            Start-Sleep -Milliseconds 500
            if (-not (Get-Service -Name $ServiceName -ErrorAction SilentlyContinue)) { break }
        }
        if (Get-Service -Name $ServiceName -ErrorAction SilentlyContinue) {
            throw "Failed to remove the previous registration of $ServiceName. Close services.msc and retry."
        }
    }

    Write-Host "Registering service $ServiceName ..."
    New-Service -Name $ServiceName -BinaryPathName $binPath -DisplayName $DisplayName -StartupType Automatic | Out-Null
    & sc.exe description $ServiceName $Description | Out-Null
    # Restart automatically after crashes: 5s, 10s, 30s; reset failure counter daily.
    & sc.exe failure $ServiceName reset= 86400 actions= restart/5000/restart/10000/restart/30000 | Out-Null

    if (-not $NoStart) {
        try {
            Start-Service -Name $ServiceName -ErrorAction Stop
        } catch {
            Write-Host "Start-Service failed: $($_.Exception.Message)"
            $log = Join-Path $DataDir "logs\server.log"
            if (Test-Path $log) {
                Write-Host "--- $log (last 20 lines) ---"
                Get-Content $log -Tail 20 -Encoding UTF8
            }
            throw
        }
        Start-Sleep -Seconds 3
        $svc = Get-Service -Name $ServiceName
        $svc | Format-Table -AutoSize
        if ($svc.Status -ne "Running") { throw "CalSyncService did not reach the Running state (current: $($svc.Status))." }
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
