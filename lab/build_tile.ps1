$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $env:ZIG_GLOBAL_CACHE_DIR="$PWD\build\zig-cache"
    $zig = '.\build\lab-tools\ziglang\zig.exe'
    & $zig cc -Wall -Werror -shared lab/TileProvider.c lab/TileProvider.def -lole32 -luuid -o build/FaceAuthTile.dll
    if ($LASTEXITCODE) { throw 'Provider build failed' }
    & $zig cc -Wall -Werror lab/TileContract.c -lole32 -luuid -o build/TileContract.exe
    if ($LASTEXITCODE) { throw 'Test build failed' }
    .\build\TileContract.exe
    if ($LASTEXITCODE) { throw 'Contract test failed' }
} finally { Pop-Location }
