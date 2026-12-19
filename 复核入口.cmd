@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "SAIG_QA="
where python >nul 2>nul
if errorlevel 1 goto launcher
python -B launch.py --audit
goto result
:launcher
py -3 -B launch.py --audit
:result
if errorlevel 1 (
  echo 请确认已经安装 Python 3.12 或更高版本，并检查启动信息。
  if not defined SAIG_NO_OPEN pause
  exit /b 1
)
