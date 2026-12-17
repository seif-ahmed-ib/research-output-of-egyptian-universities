@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" dashboard.py --open
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        py -3.11 dashboard.py --open
    ) else (
        python dashboard.py --open
    )
)
if errorlevel 1 (
    echo.
    echo Atlas needs Python 3.11 and the project's requirements.txt dependencies.
    echo See docs/atlas-v2/GUI_README_AR.md for help.
    pause
)
