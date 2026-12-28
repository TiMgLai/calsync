# Remove the CalSync Scheduled Task. Data directory and backups are kept.
param([string]$TaskName = "CalSync")
$ErrorActionPreference = "Stop"
$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if (-not $task) { Write-Host "Scheduled task '$TaskName' is not registered."; exit 0 }
Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
Write-Host "Scheduled task '$TaskName' removed. Data directory and backups were not deleted."
