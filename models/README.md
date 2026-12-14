# YuNet and SFace setup

Run `.\.venv\Scripts\python scripts/download_models.py` on Windows or `.venv/bin/python scripts/download_models.py` on Linux from the project root. The script fetches missing or damaged ONNX files from OpenCV Zoo and verifies the pinned SHA-256 digests before writing. Both models are ignored by Git and checked again before inference.

- [YuNet, March 2023](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) uses the digest in src/faceauth/detection/model.py.
- [SFace, December 2021](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) uses the [upstream checksum](https://raw.githubusercontent.com/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx) in src/faceauth/recognition/model.py.
