# PyInstaller spec per Octopus Local Protocol Router — versione corretta
#
# Uso:
#   pip install pyinstaller
#   pyinstaller pyinstaller.spec --noconfirm
#
# Output: dist/OctopusRouter/OctopusRouter.exe

# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_submodules, collect_data_files, copy_metadata
import sys

block_cipher = None

# ---------------------------------------------------------------------------
# Hidden imports
# ---------------------------------------------------------------------------
hiddenimports = []
hiddenimports += collect_submodules("streamlit")
hiddenimports += collect_submodules("streamlit.runtime")
hiddenimports += collect_submodules("streamlit.web")
hiddenimports += collect_submodules("rapidfuzz")
hiddenimports += collect_submodules("pdfplumber")
hiddenimports += collect_submodules("pypdf")
hiddenimports += collect_submodules("pytesseract")
hiddenimports += collect_submodules("PIL")
hiddenimports += collect_submodules("pandas")
hiddenimports += collect_submodules("openpyxl")
hiddenimports += collect_submodules("docx")
hiddenimports += ["sqlite3", "csv", "json", "email", "email.policy",
                  "logging.handlers", "unicodedata", "hashlib", "shutil",
                  "re", "dataclasses", "pathlib", "threading", "webbrowser",
                  "importlib.metadata", "importlib.resources"]

# ---------------------------------------------------------------------------
# Datas: file di risorse + metadati pacchetti (fix "No package metadata")
# ---------------------------------------------------------------------------
datas = []
datas += collect_data_files("streamlit")
datas += collect_data_files("altair")
datas += collect_data_files("plotly")

# CRITICO: copy_metadata include i .dist-info che importlib.metadata cerca
for pkg in ["streamlit", "altair", "pandas", "numpy", "plotly",
            "pydeck", "pyarrow", "click", "rich", "toml",
            "packaging", "PIL", "pdfplumber", "pypdf", "rapidfuzz",
            "pytesseract", "openpyxl", "docx"]:
    try:
        datas += copy_metadata(pkg)
    except Exception:
        pass   # pacchetto non installato, ignora

datas += [
    ("config",    "config"),
    ("knowledge", "knowledge"),
    ("docs",      "docs"),
]

# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------
a = Analysis(
    ["launcher.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["matplotlib", "scipy", "sklearn", "tensorflow", "torch"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="OctopusRouter",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,  # mostriamo la console con banner + log streamlit, utile per diagnosi
    icon="docs/octopus_icon.ico",
    version_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="OctopusRouter",
)
