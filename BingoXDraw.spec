# -*- mode: python ; coding: utf-8 -*-
# Single-file (--onefile) build for BingoXDraw.
# Build locally with build_windows.bat / build_linux.sh, or via GitHub Actions
# (.github/workflows/build.yml) — both run:
#     pyinstaller --noconfirm --clean BingoXDraw.spec
# Prerequisites: Python 3.12, pip, venv. No auto-install is performed.
import os

from PyInstaller.utils.hooks import collect_all

block_cipher = None

# The Azure Speech SDK ships a native library (libMicrosoft.CognitiveServices.Speech.core.so
# / .dll) that PyInstaller's static analysis misses; collect_all bundles it.
azure_datas, azure_binaries, azure_hiddenimports = collect_all("azure.cognitiveservices.speech")

datas = [
    ("assets/sounds", "assets/sounds"),
    ("assets/voice_languages.json", "assets"),
    ("assets/bingo_icon.ico", "assets"),
] + azure_datas

hiddenimports = [
    "bingo_xdraw",
    "bingo_xdraw.utils",
    "gtts",
    "gtts.tts",
    "FreeSimpleGUI",
    "pygame",
    "dotenv",
    "numpy",
] + azure_hiddenimports

a = Analysis(
    ["bingo_xdraw/__main__.py"],
    pathex=[],
    binaries=azure_binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tests",
        "pytest",
        "pytest_cov",
        "ipykernel",
        "IPython",
        "notebook",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# Single-file executable: binaries and datas are embedded in the EXE itself
# (no COLLECT step), so the result is one dist/BingoXDraw.exe or dist/BingoXDraw.
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="BingoXDraw",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="assets/bingo_icon.ico" if os.name == "nt" else None,
)
