@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0.webdeps"
set "PYTHONUTF8=1"
set "runtime=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%runtime%" if exist ".webdeps\pygbag" goto local
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -B -m tools.web_play
goto end
:python
python -B -m tools.web_play
goto end
:local
"%runtime%" -B -m tools.web_play
:end
if errorlevel 1 pause
