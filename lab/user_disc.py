"""Build and read back the offline V2 guest disc. Requires pycdlib."""

import io
from pathlib import Path

import pycdlib

root = Path(__file__).resolve().parents[1]
target = root / "dist" / "FaceAuthUser.iso"
target.parent.mkdir(exist_ok=True)
files = {
    "TILE.EXE": root / "build" / "TileContract.exe",
    "PROVIDER.DLL": root / "build" / "FaceAuthTile.dll",
    "TESTUSER.CMD": root / "lab" / "TestUser.cmd",
}
disc = pycdlib.PyCdlib()
disc.new(vol_ident="FACEAUTH_USER", joliet=3)
for alias, file in files.items():
    disc.add_file(str(file), iso_path=f"/{alias};1", joliet_path=f"/{file.name}")
disc.write(str(target))
disc.close()
disc.open(str(target))
for file in files.values():
    data = io.BytesIO()
    disc.get_file_from_iso_fp(data, joliet_path=f"/{file.name}")
    if data.getvalue() != file.read_bytes():
        raise ValueError(f"Disc verification failed for {file.name}")
disc.close()
print("Verified", target)
