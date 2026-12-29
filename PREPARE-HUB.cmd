@echo off
cd /d "%~dp0"
docker compose run --rm --no-deps -v "%cd%:/work" -w /work backend python release.py
pause
