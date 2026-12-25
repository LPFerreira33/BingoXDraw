#!/usr/bin/env bash
# Build BingoXDraw as a single-file dist/BingoXDraw.
# Prerequisite: Python 3.12 (with pip and venv). Python is NOT auto-installed.
# CI uses the same command via .github/workflows/build.yml.
set -euo pipefail
# Scripts live in scripts/; build from the repo root.
cd "$(dirname "$0")/.."

PYTHON=""
for candidate in python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
        PYTHON="$candidate"
        break
    fi
done
if [ -z "$PYTHON" ]; then
    echo "ERROR: no Python 3 interpreter was found on PATH. Install Python 3.12 first, then re-run this script." >&2
    exit 1
fi

if [ ! -x .build-venv/bin/python ]; then
    # Remove a partial venv left by a failed attempt (e.g. missing python3-venv)
    rm -rf .build-venv
    echo "Creating build virtual environment with $PYTHON..."
    "$PYTHON" -m venv .build-venv
fi

echo "Installing dependencies..."
.build-venv/bin/python -m pip install --upgrade pip
.build-venv/bin/python -m pip install -r requirements.txt pyinstaller

echo "Building single-file executable..."
.build-venv/bin/python -m PyInstaller --noconfirm --clean BingoXDraw.spec

chmod +x dist/BingoXDraw
echo "Done: dist/BingoXDraw"
