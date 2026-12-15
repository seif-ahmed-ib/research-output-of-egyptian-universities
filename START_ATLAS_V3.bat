@echo off
setlocal
cd /d "%~dp0"
set "ATLAS_SOURCE=%~dp0"
if not exist ".venv\Scripts\python.exe" exit /b 1
".venv\Scripts\python.exe" "atlas_v3\atlas_v3.py"