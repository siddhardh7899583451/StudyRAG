@echo off
setlocal
cd /d "%~dp0"

echo ========================================
echo StudyRAG - Start
echo ========================================

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Python environment missing. Run install.bat first.
    pause
    exit /b 1
)

if not exist "frontend\node_modules" (
    echo ERROR: Frontend dependencies missing. Run install.bat first.
    pause
    exit /b 1
)

echo Starting backend on http://127.0.0.1:8000 ...
start "StudyRAG Backend" /D "%~dp0backend" cmd.exe /k ""%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"

echo Waiting for backend readiness...
curl.exe --fail --silent --show-error --retry 60 --retry-delay 1 --retry-connrefused "http://127.0.0.1:8000/health" >nul
if errorlevel 1 (
    echo ERROR: Backend did not start. Review the StudyRAG Backend window.
    pause
    exit /b 1
)

echo Starting frontend on http://127.0.0.1:5173 ...
start "StudyRAG Frontend" /D "%~dp0frontend" cmd.exe /k "npm run dev"

echo Waiting for frontend readiness...
curl.exe --fail --silent --show-error --retry 60 --retry-delay 1 --retry-connrefused "http://127.0.0.1:5173" >nul
if errorlevel 1 (
    echo ERROR: Frontend did not start. Review the StudyRAG Frontend window.
    pause
    exit /b 1
)

start "" "http://127.0.0.1:5173"
exit /b 0
