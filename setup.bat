@echo off
rem Double-click this file once. It prepares the laptop. No GPU and no Ollama are needed.
cd /d "%~dp0"
set "VENV=.venv\Scripts\python.exe"

echo [1/4] Python and packages
if not exist "%VENV%" py -3.13 -m venv .venv >nul 2>nul
if not exist "%VENV%" py -3.12 -m venv .venv >nul 2>nul
if not exist "%VENV%" py -3.14 -m venv .venv >nul 2>nul
for %%v in (313 312 314) do if not exist "%VENV%" "%LOCALAPPDATA%\Programs\Python\Python%%v\python.exe" -m venv .venv >nul 2>nul
if not exist "%VENV%" python -m venv .venv >nul 2>nul
if not exist "%VENV%" goto nopython
"%VENV%" -c "import sys; sys.exit(sys.version_info < (3, 12))"
if errorlevel 1 goto nopython
"%VENV%" -m pip install -q -r requirements.txt
if errorlevel 1 goto failed

echo [2/4] Gemini key
if not exist .env copy .env.example .env >nul
findstr /c:"PUT_YOUR_KEY_HERE" .env >nul
if errorlevel 1 goto testkey
echo Notepad opens now. Write your key after GEMINI_API_KEY= , save, and close Notepad.
notepad .env
:testkey
"%VENV%" src\gemini.py
if errorlevel 1 goto failed

echo [3/4] Documentation (already in the project)
if exist data\sections.jsonl if exist data\properties.jsonl goto vectors
"%VENV%" src\build_data.py
if errorlevel 1 goto failed

:vectors
echo [4/4] Embedding model, about 130 MB, only the first time
"%VENV%" src\pipeline.py
if errorlevel 1 goto failed
echo.
echo DONE. Now you can open start_app.bat
pause
exit /b 0

:nopython
echo.
echo Python 3.12, 3.13 or 3.14 was not found. Install it from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH". If there is a folder .venv here, delete it. Then run setup.bat again.
pause
exit /b 1

:failed
echo.
echo It did not finish. Read the message above, then run setup.bat again. It continues where it stopped.
pause
exit /b 1
