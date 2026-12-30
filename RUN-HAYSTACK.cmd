@echo off
setlocal
cd /d "%~dp0"
echo [1/4] Building the source version before stopping the old review stack...
docker compose build backend frontend
if errorlevel 1 goto fail
echo [2/4] Checking if the old review stack is running...
if not exist "release\compose.yaml" goto start
docker compose -p refunddesk-review -f release/compose.yaml stop
if errorlevel 1 goto fail
:start
echo [3/4] Starting ReturnEase from this project...
docker compose up -d --no-build --wait
if errorlevel 1 goto fail
echo [4/4] Checking the backend. No Gemini request or case write.
python check_haystack.py
if errorlevel 1 goto fail
echo Ready. Open http://localhost:8501
exit /b 0
:fail
echo ReturnEase check failed. Run docker compose ps and docker compose logs --tail=40 backend
exit /b 1
