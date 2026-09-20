@echo off
echo ===================================================
echo   Starting ConceptLens Backend & Frontend
echo ===================================================

cd /d "%~dp0"

echo [1/2] Launching Backend Server...
start "ConceptLens Backend" cmd /k "set PATH=C:\Users\ranav\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.1-full_build\bin;%%PATH%%&&where ffmpeg&&where ffprobe&&cd backend&&if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat&&python -m pip install -r requirements.txt&&python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

echo [2/2] Launching Frontend Dev Server...
start "ConceptLens Frontend" cmd /k "cd frontend && npm install && npm run dev"

echo.
echo Both servers are starting in separate windows!
echo   - Backend API: http://127.0.0.1:8000
echo   - Frontend UI: http://localhost:5173
echo.
