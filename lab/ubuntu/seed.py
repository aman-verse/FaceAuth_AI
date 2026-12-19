"""Build a NoCloud DVD for the disposable FaceAuth-Ubuntu lab only."""
import io
import tarfile
from pathlib import Path

import pycdlib

here = Path(__file__).resolve().parent
root = here.parents[1]
target = root / "build" / "faceauth-seed-v2.iso"
files = [
    "config/settings.json", "models/face_detection_yunet_2023mar.onnx",
    "models/face_recognition_sface_2021dec.onnx", "models/SFace-LICENSE.txt",
    "models/YuNet-LICENSE.txt", "src/faceauth/detection/face_detector.py",
    "src/faceauth/detection/model.py", "src/faceauth/recognition/model.py",
    "src/faceauth/recognition/face_encoder.py", "src/faceauth/recognition/face_matcher.py",
    "src/faceauth/utils/config_loader.py", "lab/ubuntu/face.py", "lab/ubuntu/setup.sh",
]
bundle = io.BytesIO()
with tarfile.open(fileobj=bundle, mode="w") as archive:
    for name in files:
        data = (root / name).read_bytes()
        if name.endswith((".sh", ".py")):
            data = data.replace(b"\r\n", b"\n")
        item = tarfile.TarInfo(name)
        item.size = len(data)
        archive.addfile(item, io.BytesIO(data))

disc = pycdlib.PyCdlib()
disc.new(vol_ident="cidata", joliet=3, rock_ridge="1.09")
for alias, name, data in [
    ("META", "meta-data", b"instance-id: faceauth-lab-02\nlocal-hostname: faceauth-lab\n"),
    ("USER", "user-data", (here / "cloud.yaml").read_bytes().replace(b"\r\n", b"\n")),
    ("LAB.TAR", "lab.tar", bundle.getvalue()),
]:
    disc.add_fp(io.BytesIO(data), len(data), iso_path=f"/{alias};1",
                rr_name=name, joliet_path=f"/{name}")
disc.write(str(target))
disc.close()
print(target)
