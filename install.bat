@echo off
cd /d "%~dp0"
if not exist ".env" copy ".env.example" ".env"
python -m pip install -r requirements.txt
if errorlevel 1 exit /b %errorlevel%
cd /d "%~dp0frontend"
call npm install
if errorlevel 1 exit /b %errorlevel%
cd /d "%~dp0"
where ollama >nul 2>&1 && ollama pull qwen2.5:1.5b || echo Ollama not installed - using extractive mode.
pause
