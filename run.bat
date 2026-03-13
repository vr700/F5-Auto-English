@echo off
setlocal

cd /d "%~dp0"

set "PYTHON_EXE=%CD%\.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
    echo Virtual environment not found at ".venv".
    echo Run install.bat first.
    exit /b 1
)

set "APP_HOST=127.0.0.1"
set "APP_PORT="
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "$start=7860; $end=7900; $listenHost='127.0.0.1'; $port=$null; for($p=$start; $p -le $end; $p++){ try { $listener=[System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Parse($listenHost), $p); $listener.Start(); $listener.Stop(); $port=$p; break } catch {} }; if($null -eq $port){ exit 1 }; Write-Output $port"`) do set "APP_PORT=%%P"

if not defined APP_PORT (
    echo Could not find an available port in range 7860-7900.
    exit /b 1
)

echo Using port %APP_PORT%
set "APP_URL=http://%APP_HOST%:%APP_PORT%"
start "" powershell -NoProfile -WindowStyle Hidden -Command "$url = '%APP_URL%'; $opened = $false; for ($i = 0; $i -lt 600 -and -not $opened; $i++) { try { $resp = Invoke-WebRequest -Uri $url -TimeoutSec 2; if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 500) { Start-Process $url; $opened = $true } } catch {} ; Start-Sleep -Milliseconds 500 }"

"%PYTHON_EXE%" "%CD%\run.py" %* --host %APP_HOST% --port %APP_PORT%
