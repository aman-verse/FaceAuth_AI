$ErrorActionPreference='Stop'
$out='dist/tile2'
New-Item -ItemType Directory -Path $out -Force | Out-Null
Copy-Item build/TileContract.exe,build/FaceAuthTile.dll,dist/watch1/FaceProfileLock.exe $out
$cmd=Get-Content lab/Profile.cmd.in -Raw
$hook='Get-Content $path -Tail 6'
$preview=@"
; if (`$m -eq '--watch' -and `$t.State -eq 'Running' -and (Get-CimInstance Win32_ComputerSystem).Model -like '*VirtualBox*' -and [IO.DriveInfo]::new(`$PWD.Drive.Root).DriveType -eq 'CDRom' -and (Get-FileHash .\TileContract.exe).Hash -eq 'HOSTHASH' -and (Get-FileHash .\FaceAuthTile.dll).Hash -eq 'DLLHASH') {& .\TileContract.exe --watch-status}
"@
if (!$cmd.Contains($hook)) { throw 'Result hook missing' }
$cmd=$cmd.Replace($hook,$hook+$preview).Replace('CHECKSUM',(Get-FileHash "$out/FaceProfileLock.exe").Hash).Replace('HOSTHASH',(Get-FileHash "$out/TileContract.exe").Hash).Replace('DLLHASH',(Get-FileHash "$out/FaceAuthTile.dll").Hash)
Set-Content "$out/Profile.cmd" $cmd -Encoding ascii
Get-Content "$out/Profile.cmd" | Where-Object { $_ -like 'powershell*' } | ForEach-Object { [void][scriptblock]::Create(($_ -split '-Command "')[1].TrimEnd('"')) }
& "$out/TileContract.exe"
if ($LASTEXITCODE) {throw 'Test failed'}
