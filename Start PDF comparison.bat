@echo off
cd /d "%~dp0"
if not exist "drop-pdfs" mkdir "drop-pdfs"
start "" explorer.exe "%~dp0drop-pdfs"
python -u "%~dp0scripts\watch_pdfs.py"
echo.
echo The watcher stopped. Press any key to close this window.
pause >nul
