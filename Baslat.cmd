@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
  start "" ".venv\Scripts\pythonw.exe" -B "%~dp0Basketbol.pyw"
) else (
  start "" pythonw.exe -B "%~dp0Basketbol.pyw"
)
