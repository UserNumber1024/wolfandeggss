@echo off
setlocal
cd /d "%~dp0"
set "runtime=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%runtime%" if exist ".runtime\pygame\__init__.py" goto local
where py >nul 2>nul
if errorlevel 1 goto python
py -3 main.py %*
goto end
:python
python main.py %*
goto end
:local
set "PYTHONPATH=%~dp0.runtime"
"%runtime%" -B main.py %*
:end
if errorlevel 1 (
  echo Check Python and dependencies. See README.md
  pause
  exit /b 1
)
