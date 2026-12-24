@echo off
rem Starts the assistant in the browser. Close this window to stop it.
cd /d "%~dp0"
".venv\Scripts\python.exe" -m streamlit run app.py --server.showEmailPrompt false --browser.gatherUsageStats false --server.address 127.0.0.1
pause
