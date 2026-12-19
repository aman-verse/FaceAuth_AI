@echo off
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $n='FaceAuthVmCompareV3'; $path=Join-Path $env:SystemRoot 'ServiceProfiles\LocalService\AppData\Local\FaceAuth_AI\comparison-status.txt'; $t=Get-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue; if (Test-Path $path) {Write-Host 'Last progress file' (Get-Item $path).LastWriteTime; Get-Content $path -Tail 7}; if (!$t) {Write-Host 'No task found. Any progress above is from the last recorded scan.'; exit 1}; if ($t.State -eq 'Running') {Write-Host 'Still running. Wait until the camera light goes off and check again.'; exit 1}; $i=Get-ScheduledTaskInfo -TaskName $n; $i | Format-List LastRunTime,LastTaskResult; switch ($i.LastTaskResult) {0 {'Temporary face match after sign-out. Windows sign-in unchanged.'} 41 {'Expected VM camera or active console missing.'} 42 {'Could not collect 15 acceptable initial samples.'} 43 {'Sign-out timed out.'} 44 {'Camera or signed-out state changed.'} 45 {'No usable face after sign-out.'} 46 {'No stable match after sign-out.'} 47 {'Camera read failed.'} 48 {'Model or processing failure.'} default {'Incomplete or interrupted test.'}}"
if errorlevel 1 goto end
echo Remove the completed comparison task when prompted.
schtasks.exe /Delete /TN FaceAuthVmCompareV3
:end
pause
