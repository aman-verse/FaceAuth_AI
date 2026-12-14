"""Fetch missing or damaged OpenCV weights for offline use."""

import sys
from pathlib import Path
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from faceauth.detection import model as yunet  # noqa: E402
from faceauth.recognition import model as sface  # noqa: E402


def main() -> None:
    for model in (yunet, sface):
        path = model.MODEL
        if path.is_file():
            try:
                model.verify(path.read_bytes())
            except ValueError:
                print(f"Replacing invalid {path.name}")
            else:
                print(f"Verified {path.name}")
                continue
        with urlopen(model.URL, timeout=90) as response:
            data = response.read(model.SIZE + 1)
        model.verify(data)
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
        print(f"Verified and saved {path.name}")


if __name__ == "__main__":
    main()
