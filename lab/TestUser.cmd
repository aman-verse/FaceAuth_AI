@echo off
setlocal
pushd "%~dp0"
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; if ((Get-CimInstance Win32_ComputerSystem).Model -notlike '*VirtualBox*') {throw 'VirtualBox guest required'}; $id=[Security.Principal.WindowsIdentity]::GetCurrent(); $account=Get-LocalUser -SID $id.User; if ($account.PrincipalSource -ne 'Local') {throw 'Use a local test account'}; $env:FACEAUTH_TEST_SID=$id.User.Value; .\TileContract.exe --fixture; exit $LASTEXITCODE"
set "result=%errorlevel%"
if "%result%"=="0" (echo PASS - offline association only. Windows sign-in unchanged.) else (echo FAILED - exit %result%)
popd
pause
exit /b %result%
