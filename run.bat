@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src"
set "PYTHONUTF8=1"
py -c "import sys" >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=py"
    goto ready
)
python -c "import sys" >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=python"
    goto ready
)
echo Python not found. Install Python and try py --version.
if "%~1"=="" pause
exit /b 1

:ready
if "%~1"=="" goto menu
%PY_CMD% -m depgraph.demo %*
exit /b %errorlevel%

:menu
%PY_CMD% -m depgraph.demo
set "RESULT=%errorlevel%"
if not "%RESULT%"=="0" pause
exit /b %RESULT%
