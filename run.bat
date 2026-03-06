@echo off
setlocal

cd /d "%~dp0"

set "PYTHON_EXE=%CD%\.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
    echo Virtual environment not found at ".venv".
    echo Run install.bat first.
    exit /b 1
)

set "APP_URL=http://127.0.0.1:7860"
start "" powershell -NoProfile -WindowStyle Hidden -Command "$url = '%APP_URL%'; $opened = $false; for ($i = 0; $i -lt 600 -and -not $opened; $i++) { try { $resp = Invoke-WebRequest -Uri $url -TimeoutSec 2; if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 500) { Start-Process $url; $opened = $true } } catch {} ; Start-Sleep -Milliseconds 500 }"

"%PYTHON_EXE%" "%CD%\run.py" --host 127.0.0.1 --port 7860 %*
