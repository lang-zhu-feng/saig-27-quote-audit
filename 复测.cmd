@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
node test09.cjs
if errorlevel 1 exit /b 1
echo PASS
