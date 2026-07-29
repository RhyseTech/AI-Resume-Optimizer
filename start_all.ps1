# start_all.ps1 -- Launch all AI Resume Optimizer services
# Run from the project root: .\start_all.ps1
# Stop everything:           .\stop_all.ps1

$Root = $PSScriptRoot

# ---------------------------------------------------------------------------
# Read .env.local
# ---------------------------------------------------------------------------
$envFile = Join-Path $Root ".env.local"
if (-not (Test-Path $envFile)) {
    Write-Host "[ERROR] .env.local not found. Run: python setup_local.py" -ForegroundColor Red
    exit 1
}

$envVars = @{}
Get-Content $envFile -Encoding UTF8 | ForEach-Object {
    $line = $_.Trim()
    if ($line -ne "" -and -not $line.StartsWith("#") -and $line.Contains("=")) {
        $idx = $line.IndexOf("=")
        $k = $line.Substring(0, $idx).Trim()
        $v = $line.Substring($idx + 1).Trim()
        $envVars[$k] = $v
    }
}
Write-Host "[OK] Loaded .env.local" -ForegroundColor Green

# ---------------------------------------------------------------------------
# Write one .bat launcher per service (avoids all PS quoting issues)
# ---------------------------------------------------------------------------
$batchDir = Join-Path $Root ".launchers"
if (-not (Test-Path $batchDir)) { New-Item -ItemType Directory -Path $batchDir | Out-Null }

function Write-Launcher {
    param($name, $cmd)
    $bat = Join-Path $batchDir "$name.bat"
    $lines = "@echo off`r`ntitle ARO-$name`r`n"
    foreach ($kv in $envVars.GetEnumerator()) {
        # Escape % in values for cmd.exe
        $val = $kv.Value -replace "%", "%%"
        $lines += "SET $($kv.Key)=$val`r`n"
    }
    $lines += "cd /d `"$Root`"`r`n"
    $lines += "$cmd`r`n"
    $lines += "pause`r`n"
    [System.IO.File]::WriteAllText($bat, $lines, [System.Text.Encoding]::ASCII)
    return $bat
}

# ---------------------------------------------------------------------------
# Service definitions
# ---------------------------------------------------------------------------
$services = @(
    @{ Name="C9-Auth";      Cmd="uvicorn ai_resume_c9.app.main:app --reload --port 8009" },
    @{ Name="C1-Parser";    Cmd="uvicorn ai_resume_c1.app.main:app --reload --port 8001" },
    @{ Name="C2-JD";        Cmd="uvicorn ai_resume_c2.app.main:app --reload --port 8002" },
    @{ Name="C3-ATS";       Cmd="uvicorn ai_resume_c3.app.main:app --reload --port 8003" },
    @{ Name="C4-Skills";    Cmd="uvicorn ai_resume_c4.app.main:app --reload --port 8004" },
    @{ Name="C5-Gate";      Cmd="uvicorn ai_resume_c5.app.main:app --reload --port 8005" },
    @{ Name="C6-Planner";   Cmd="uvicorn ai_resume_c6.app.main:app --reload --port 8006" },
    @{ Name="C7-Rewriter";  Cmd="uvicorn ai_resume_c7.app.main:app --reload --port 8007" },
    @{ Name="C8-Reports";   Cmd="uvicorn ai_resume_c8.app.main:app --reload --port 8008" }
)

$frontendCmd = "python -m http.server 8010 --directory `"$Root\services\c10-frontend`""

# ---------------------------------------------------------------------------
# Launch services
# ---------------------------------------------------------------------------
$pids = [System.Collections.Generic.List[int]]::new()

Write-Host ""
Write-Host "Starting AI Resume Optimizer..." -ForegroundColor Cyan
Write-Host ""

foreach ($svc in $services) {
    $bat = Write-Launcher -name $svc.Name -cmd $svc.Cmd
    $proc = Start-Process "cmd.exe" -ArgumentList "/c", $bat -PassThru
    $pids.Add($proc.Id)
    Write-Host "  [OK] $($svc.Name)  (PID $($proc.Id))" -ForegroundColor Green
    Start-Sleep -Milliseconds 300
}

# Frontend
$fbat = Join-Path $batchDir "C10-Frontend.bat"
$fLines = "@echo off`r`ntitle ARO-Frontend`r`ncd /d `"$Root`"`r`n$frontendCmd`r`npause`r`n"
[System.IO.File]::WriteAllText($fbat, $fLines, [System.Text.Encoding]::ASCII)
$fProc = Start-Process "cmd.exe" -ArgumentList "/c", $fbat -PassThru
$pids.Add($fProc.Id)
Write-Host "  [OK] C10-Frontend  (PID $($fProc.Id))" -ForegroundColor Magenta

# Save PIDs
$pids | Out-File -FilePath (Join-Path $Root ".running_pids") -Encoding UTF8

Write-Host ""
Write-Host "-----------------------------------------------------------" -ForegroundColor DarkGray
Write-Host "  All 10 windows opened." -ForegroundColor Yellow
Write-Host "  Browser: http://localhost:8010" -ForegroundColor Yellow
Write-Host "  Stop:    .\stop_all.ps1" -ForegroundColor DarkGray
Write-Host "-----------------------------------------------------------" -ForegroundColor DarkGray
Write-Host ""
Write-Host "Waiting 12s for services to initialise..." -ForegroundColor DarkGray
Start-Sleep -Seconds 12

# ---------------------------------------------------------------------------
# Health checks
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "Health checks:" -ForegroundColor Cyan
$ports = @(8009,8001,8002,8003,8004,8005,8006,8007,8008)
$names = @("C9-Auth","C1-Parser","C2-JD","C3-ATS","C4-Skills","C5-Gate","C6-Planner","C7-Rewriter","C8-Reports")
for ($i = 0; $i -lt $ports.Length; $i++) {
    $port = $ports[$i]
    $name = $names[$i]
    try {
        $null = Invoke-RestMethod "http://127.0.0.1:$port/health" -TimeoutSec 5 -ErrorAction Stop
        Write-Host "  [UP]   :$port  $name" -ForegroundColor Green
    } catch {
        Write-Host "  [WAIT] :$port  $name  (still loading...)" -ForegroundColor Yellow
    }
}
Write-Host ""
Write-Host "If services show [WAIT], give them 20-30 more seconds then check the cmd windows for errors." -ForegroundColor DarkGray
Write-Host ""
