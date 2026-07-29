# stop_all.ps1 -- Stop all AI Resume Optimizer services
$pidFile = Join-Path $PSScriptRoot ".running_pids"

if (-not (Test-Path $pidFile)) {
    Write-Host "No .running_pids file found. Services may not be running." -ForegroundColor Yellow
    exit 0
}

$pidList = Get-Content $pidFile -Encoding UTF8 | Where-Object { $_ -match "^\d+$" }
$stopped = 0

foreach ($procId in $pidList) {
    $id = [int]$procId
    try {
        $proc = Get-Process -Id $id -ErrorAction Stop
        $proc | Stop-Process -Force
        Write-Host "  Stopped PID $id ($($proc.Name))" -ForegroundColor Green
        $stopped++
    } catch {
        Write-Host "  PID $id already stopped" -ForegroundColor DarkGray
    }
}

Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
Write-Host ""
Write-Host "Stopped $stopped service(s)." -ForegroundColor Cyan
