@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $p=Join-Path ([Environment]::GetFolderPath('Startup')) 'FaceAuth Lid Watch.lnk'; if (Test-Path -LiteralPath $p) {$s=(New-Object -ComObject WScript.Shell).CreateShortcut($p); if ($s.TargetPath -ne (Resolve-Path '.\scripts\WatchLid.cmd').Path) {throw 'Shortcut target differs.'}; Remove-Item -LiteralPath $p}; Write-Host 'Lid startup disabled. Close the watcher window to end the current session.'"
pause
