# Run CalSync in the foreground for development or quick verification.
param(
    [string]$PythonExe = "",
    [string]$DataDir = "",
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8765,
    [int]$StartupDelay = 3
)
$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $PythonExe) { $PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe" }
if (-not $DataDir) { $DataDir = Join-Path $ProjectRoot "data" }
Push-Location $ProjectRoot
try {
    & $PythonExe -m calsync --host $HostAddress --port $Port --data-dir $DataDir --startup-delay $StartupDelay
} finally {
    Pop-Location
}
