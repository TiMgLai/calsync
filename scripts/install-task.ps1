# Alternative to the Windows service: register a hidden logon Scheduled Task.
# No administrator rights are normally needed for the current user's own task.
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\install-task.ps1 -Port 8765
param(
    [string]$PythonExe = "",
    [string]$DataDir = "",
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8765,
    [int]$StartupDelay = 3,
    [string]$TaskName = "CalSync"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $PythonExe) { $PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe" }
if (-not (Test-Path $PythonExe)) { throw "Python interpreter not found: $PythonExe" }
if (-not $DataDir) { $DataDir = Join-Path $ProjectRoot "data" }
$DataDir = [System.IO.Path]::GetFullPath($DataDir)
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

$pythonw = Join-Path (Split-Path $PythonExe -Parent) "pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = $PythonExe }

$arguments = "-m calsync --host $HostAddress --port $Port --data-dir `"$DataDir`" --startup-delay $StartupDelay"
$action = New-ScheduledTaskAction -Execute $pythonw -Argument $arguments -WorkingDirectory $ProjectRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description "CalSync CalDAV sync and JSON backup service" -Force | Out-Null
Start-ScheduledTask -TaskName $TaskName
Start-Sleep -Seconds 3
$state = (Get-ScheduledTask -TaskName $TaskName).State
Write-Host "Scheduled task '$TaskName' registered at logon (current state: $state)."
Write-Host "Web console : http://${HostAddress}:${Port}/"
Write-Host "Data dir    : $DataDir"
Write-Host "Note: a Scheduled Task starts at user logon. Use install-service.ps1 for boot-time operation without logon."
