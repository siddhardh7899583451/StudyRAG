@echo off
setlocal
cd /d "%~dp0"

echo ========================================
echo StudyRAG - Installation
echo ========================================

set "PYTHON_CMD="
where py >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=py -3"
) else (
    where python >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=python"
)

if not defined PYTHON_CMD (
    echo.
    echo ERROR: Python was not found. Install Python 3.11 or newer and try again.
    pause
    exit /b 1
)

echo.
echo [1/4] Preparing Python virtual environment...
if not exist ".venv\Scripts\python.exe" (
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 (
        echo ERROR: Could not create the .venv virtual environment.
        pause
        exit /b 1
    )
)

echo.
echo [2/4] Installing backend packages...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :failure
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :failure

echo.
echo [3/4] Creating local configuration...
if not exist ".env" (
    copy /y ".env.example" ".env" >nul
    if errorlevel 1 (
        echo ERROR: Could not create .env.
        goto :failure
    )
)

echo.
echo [4/4] Installing frontend packages...
where npm >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js/npm was not found. Install Node.js and try again.
    goto :failure
)
cd /d "%~dp0frontend"
if exist "package-lock.json" (
    call npm ci
) else (
    call npm install
)
if errorlevel 1 (
    cd /d "%~dp0"
    echo ERROR: Frontend package installation failed.
    goto :failure
)
cd /d "%~dp0"

where ollama >nul 2>&1
if not errorlevel 1 (
    echo.
    echo Optional: downloading Ollama model...
    ollama pull qwen2.5:1.5b
    if errorlevel 1 echo WARNING: Model download failed. StudyRAG will use extractive mode.
) else (
    echo.
    echo Optional Ollama not found. StudyRAG will use extractive mode.
)

echo.
echo Installation complete.
echo Run start.bat to start StudyRAG.
pause
exit /b 0

:failure
echo.
echo Installation failed. Review the error above.
pause
exit /b 1
