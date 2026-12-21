"""
Build Royal Banquet into a double-clickable app.

    pip install pyinstaller
    python build_app.py

Output (in the ./dist folder):
    Windows -> RoyalBanquet.exe
    macOS   -> RoyalBanquet.app
    Linux   -> RoyalBanquet   (executable)

PyInstaller can't cross-compile: build on Windows for a Windows app,
on a Mac for a Mac app, and so on.

Optional icon: put icon.ico (Windows) or icon.icns (macOS) next to this file.
"""

import os
import sys

import PyInstaller.__main__

args = [
    "royal_banquet_desktop.py",
    "--name", "RoyalBanquet",
    "--windowed",      # no console window
    "--onefile" if not sys.platform == "darwin" else "--onedir",
    "--noconfirm",
    "--clean",
]

icon = "icon.icns" if sys.platform == "darwin" else "icon.ico"
if os.path.exists(icon):
    args += ["--icon", icon]

PyInstaller.__main__.run(args)
