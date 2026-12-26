@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" build_desktop.py %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo Fieldwork installation failed. Close any running Fieldwork window and check the error above.
pause
exit /b 1
