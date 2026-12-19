#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
if [ "$(id -u)" = 0 ]; then
    echo "Run without sudo."
    exit 1
fi
python3 scripts/check_garuda.py
if [ ! -r /dev/video0 ] || [ ! -w /dev/video0 ]; then
    echo "Camera /dev/video0 is unavailable. Check camera access before continuing."
    exit 1
fi
if ! python3 -c 'import cv2, numpy; assert hasattr(cv2, "FaceRecognizerSF") and hasattr(cv2, "FaceDetectorYN")'; then
    echo "Install python-opencv and python-numpy from the Garuda package manager."
    exit 1
fi
echo "This uses the webcam and a temporary template, removed at normal exit."
printf 'Press Enter to begin or Ctrl+C to cancel. '
read -r reply
export PYTHONPATH="$PWD/src:$PWD/lab/ubuntu"
exec python3 -B lab/garuda/trial.py
