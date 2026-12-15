@echo off
setlocal
cd /d "%~dp0"
if not defined ATLAS_SOURCE set "ATLAS_SOURCE=%~dp0..\Project23_GitHub_Submission"
if not exist "%ATLAS_SOURCE%\data\final\works.csv" (
  echo Set ATLAS_SOURCE to the root of the original verified submission.
  exit /b 1
)
if defined ATLAS_PYTHON goto run
set "ATLAS_PYTHON=%ATLAS_SOURCE%\.venv\Scripts\python.exe"
if exist "%ATLAS_PYTHON%" goto run
set "ATLAS_PYTHON=%~dp0.runtime\Scripts\python.exe"
if exist "%~dp0.runtime\installed.ok" goto run
echo Preparing a local Python 3.11 environment from bundled wheels.
py -3.11 -m venv "%~dp0.runtime" || exit /b 1
"%ATLAS_PYTHON%" -m pip install --disable-pip-version-check --no-index --find-links "%~dp0wheelhouse" -r "%ATLAS_SOURCE%\requirements.txt" || exit /b 1
type nul > "%~dp0.runtime\installed.ok"
:run
"%ATLAS_PYTHON%" "%~dp0atlas_v3.py" %*
exit /b %ERRORLEVEL%
