# -*- mode: python ; coding: utf-8 -*-

import os
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

block_cipher = None

# PyInstaller defines SPECPATH in the spec runtime namespace
here = os.path.abspath(SPECPATH)

# ---- Hidden imports (robust for EXE builds) ----
hiddenimports = [
    # keyboard internals (windows)
    "keyboard",
    "keyboard._winkeyboard",
    "keyboard._keyboard_event",
    "keyboard._canonical_names",

    # Pillow (your code uses Image + ImageTk)
    "PIL.Image",
    "PIL.ImageTk",
    "PIL._tkinter_finder",
    "PIL._imaging",
    "PIL._imagingtk",

    # Your deps (helps PyInstaller when imports are conditional)
    "pyautogui",
    "pyscreeze",
    "pyperclip",
    "pygetwindow",
]

# Collect submodules for packages that often use conditional imports.
# This mirrors PyInstaller's own "--collect-submodules" capability.
for pkg in ("pyautogui", "pyscreeze", "pygetwindow", "pyperclip"):
    for m in collect_submodules(pkg):
        if m not in hiddenimports:
            hiddenimports.append(m)

# Collect PIL data files (fonts, etc.)
pil_datas = collect_data_files("PIL", includes=["*.txt", "*.pil"])

a = Analysis(
    ["CapShot.py"],
    pathex=[here],
    binaries=[],
    datas=[
        (os.path.join(here, "icon.ico"), "."),
        (os.path.join(here, "icon.png"), "."),
    ] + pil_datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# Filter out problematic PIL binaries from UPX compression
# UPX can cause issues with .pyd files, especially AVIF support
filtered_binaries = []
upx_exclude_list = []

for name, path, typecode in a.binaries:
    # Exclude all PIL .pyd files from UPX compression
    if 'PIL' in name or 'pil' in name.lower():
        if name.endswith('.pyd') or 'pil' in name.lower():
            upx_exclude_list.append(name)
    filtered_binaries.append((name, path, typecode))

a.binaries = filtered_binaries

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# One-file build: EXE gets scripts + binaries + zipfiles + datas.
# UPX disabled to prevent PIL .pyd extraction issues
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="CapShot",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # Disabled: UPX causes issues with PIL .pyd files (AVIF, etc.)
    upx_exclude=upx_exclude_list,
    runtime_tmpdir=None,
    console=False,  # windowed/no-console
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(here, "icon.ico"),
)
