@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
title FaceAuth Lid Watch - Close to stop
".venv\Scripts\python.exe" -u scripts\lid_wake.py --watch-session
if errorlevel 1 pause
