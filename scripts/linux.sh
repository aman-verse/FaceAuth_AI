#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
if [ ! -f .venv/.faceauth-ready ]; then
    .venv/bin/python -m pip install -r requirements.txt
    touch .venv/.faceauth-ready
fi
exec .venv/bin/python main.py --gui
