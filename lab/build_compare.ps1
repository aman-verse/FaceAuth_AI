$ErrorActionPreference="Stop"
$env:ZIG_GLOBAL_CACHE_DIR="$PWD\build\zig-cache"
.\build\lab-tools\ziglang\zig.exe cc -Os -DFACE_LAB -shared lab/FrameCheck.c -lmfplat -lmf -lmfreadwrite -lmfuuid -lole32 -lwtsapi32 -o build/LabGuard.dll
if($LASTEXITCODE){throw 'DLL build failed'}
.\.venv\Scripts\python -m PyInstaller --onefile --console --noupx --log-level WARN --name FaceCompare3 --paths src --specpath build --workpath build/work --distpath dist/lab --add-binary "$PWD\build\LabGuard.dll:." --add-data "$PWD\models\*.onnx:models" --add-data "$PWD\config\settings.json:config" lab/compare_vm.py
if($LASTEXITCODE){throw 'Packaging failed'}
$oldLocal = $env:LOCALAPPDATA
try {
$env:LOCALAPPDATA="$PWD\build\lab-test"
.\dist\lab\FaceCompare3.exe --self-test
if($LASTEXITCODE){throw 'Self test failed'}
.\dist\lab\FaceCompare3.exe --vm-compare
if ($LASTEXITCODE -ne 41){throw 'Desktop guard failed'}
Get-FileHash dist/lab/FaceCompare3.exe | Format-List Hash
} finally { $env:LOCALAPPDATA=$oldLocal }
