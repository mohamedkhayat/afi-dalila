# Start both demo apps on this laptop: Dalila (Project 1) on :8000 and Amine (Project 2, ..\afi-marches) on :8010.
# Stops whatever listens on those ports first, then opens one window per server (close the window to stop it).
#   powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1
$root = Split-Path -Parent $PSScriptRoot
$p2 = Join-Path (Split-Path -Parent $root) "afi-marches"

foreach ($port in 8000, 8010) {
    $ids = (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue).OwningProcess | Sort-Object -Unique
    foreach ($id in $ids) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue; "stopped :$port (pid $id)" }
}

# model endpoint, API key, agent token: from the gitignored .env, set for this session and inherited by the two windows
foreach ($line in Get-Content (Join-Path $root ".env")) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$') { Set-Item -Path "env:$($Matches[1])" -Value $Matches[2].Trim('"') }
}
$env:AFI_PIPER_VOICES_DIR = "voices"; $env:AFI_AGENT_TIMEOUT_S = "170"; $env:AFI_LLM_TIMEOUT = "170"
# voice recognition on the GPU when it is on, else on the CPU (slower) instead of failing
& nvidia-smi *> $null
if ($LASTEXITCODE -ne 0) { $env:AFI_STT_DEVICE = "cpu"; "GPU off: voice recognition on CPU" }
# poppler, for scanned PDFs
$poppler = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\*Poppler*\*\Library\bin" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
if ($poppler) { $env:PATH = "$($poppler.FullName);$env:PATH" }

Start-Process powershell -WorkingDirectory $root -ArgumentList "-NoExit", "-Command", "`$Host.UI.RawUI.WindowTitle='Dalila :8000'; uv run --no-sync uvicorn dalila.api:create_app --factory --host 127.0.0.1 --port 8000"
Start-Process powershell -WorkingDirectory $p2 -ArgumentList "-NoExit", "-Command", "`$Host.UI.RawUI.WindowTitle='Amine :8010'; `$env:AFI_TODAY='2026-11-28'; uv run --no-sync uvicorn afi.api:app --host 127.0.0.1 --port 8010"

foreach ($i in 1..30) {
    Start-Sleep -Seconds 1
    $ok = 0
    foreach ($port in 8000, 8010) { try { if ((Invoke-WebRequest "http://127.0.0.1:$port/" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200) { $ok++ } } catch {} }
    if ($ok -eq 2) { break }
}
"Dalila : http://127.0.0.1:8000/   (agent page: http://127.0.0.1:8000/#/agent)"
"Amine  : http://127.0.0.1:8010/"
"Close a server's window to stop it."
