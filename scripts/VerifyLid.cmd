@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
title FaceAuth AI - One lid wake comparison
if not exist "build\lid-test" mkdir "build\lid-test"
echo Waiting> "build\lid-test\verify-result.txt"
".venv\Scripts\python.exe" -u scripts\lid_wake.py --verify-once
set "rc=%errorlevel%"
> "build\lid-test\verify-result.txt" echo %rc%
pause
exit /b %rc%
