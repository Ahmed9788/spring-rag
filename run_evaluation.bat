@echo off
rem Repeats all the measurements. If the free Gemini limit ends, run it again the next day: it continues.
cd /d "%~dp0"
".venv\Scripts\python.exe" evaluation\eval_embeddings.py
if errorlevel 1 goto end
".venv\Scripts\python.exe" evaluation\eval_router.py
if errorlevel 1 goto end
".venv\Scripts\python.exe" evaluation\eval_final.py
:end
echo.
echo The reports are in the results folder.
pause
