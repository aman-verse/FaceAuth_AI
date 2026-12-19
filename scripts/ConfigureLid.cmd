@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
title Configure FaceAuth Lid Watch
".venv\Scripts\python.exe" -u scripts\lid_wake.py --configure
pause
