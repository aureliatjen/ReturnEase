@echo off
cd /d "%~dp0"
echo Tests local services and saves a synthetic review ticket.
docker compose run --rm -T --no-deps -e API_URL=http://backend:8000 -v "%cd%:/work" -w /work backend python test_api.py --save
if errorlevel 1 goto fail
docker compose run --rm -T --no-deps -e API_URL=http://backend:8000 -v "%cd%:/work" -w /work backend python evaluate.py
if errorlevel 1 goto fail
pause
exit /b 0
:fail
echo Check service health with docker compose ps.
pause
exit /b 1
