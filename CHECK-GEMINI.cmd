@echo off
cd /d "%~dp0"
echo Uses Gemini quota and sends synthetic questions and claim details. One review ticket will be saved.
choice /m "Run the agent checks and 8 evaluation questions"
if errorlevel 2 exit /b
docker compose run --rm -T --no-deps -e API_URL=http://backend:8000 -v "%cd%:/work" -w /work backend python test_api.py --save --live
if errorlevel 1 goto fail
docker compose run --rm -T --no-deps -e API_URL=http://backend:8000 -v "%cd%:/work" -w /work backend python evaluate.py --live --holdout
if errorlevel 1 goto fail
echo Inspect results\qa_hosted_holdout.csv and evidence\hosted_tools.json
pause
exit /b 0
:fail
echo A live check failed. Inspect the first error before retrying.
pause
exit /b 1
