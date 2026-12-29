@echo off
setlocal
cd /d "%~dp0"
if not exist ".env" copy /y ".env.example" ".env" >nul
docker compose up -d --build --wait
if errorlevel 1 (
  echo Check Docker Desktop and stop the old project on ports 8000 and 8501.
  docker compose ps -a
  docker compose logs --tail 30 backend
  pause
  exit /b 1
)
start "" "http://localhost:8501"
