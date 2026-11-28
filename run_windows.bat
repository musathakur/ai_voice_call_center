@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1 || (echo Python 3.11+ is required. Install it from https://www.python.org/downloads/ & exit /b 1)
if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  py -3 -m venv .venv || exit /b 1
)
echo Installing/updating local dependencies...
.venv\Scripts\python.exe -m pip install -e ".[test]" || exit /b 1
echo Running proof tests...
.venv\Scripts\python.exe -m pytest || exit /b 1
echo Starting IHMS Voice Concierge at http://127.0.0.1:8000
start "IHMS Voice Concierge" /D "%~dp0" "%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
echo Waiting for the local server...
timeout /t 2 /nobreak >nul
echo Opening the admin dashboard in your default browser...
start "" "http://127.0.0.1:8000/admin/"
echo The server is running in a separate window. Close that window to stop it.
endlocal
