@echo off
set "PROJECT_DIR=%~dp0"
start "StudyRAG Backend" /D "%PROJECT_DIR%backend" cmd /k "set HF_HUB_OFFLINE=1 && uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
start "StudyRAG Frontend" /D "%PROJECT_DIR%frontend" cmd /k "npm run dev"
timeout /t 5 >nul
start http://localhost:5173
