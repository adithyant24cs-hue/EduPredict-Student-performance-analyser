# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).resolve().parent.parent

hidden_imports = (
    collect_submodules("uvicorn")
    + collect_submodules("sklearn")
    + collect_submodules("webview")
    + [
        "app.pdf_extractor",
        "app.performance_analyzer",
        "app.predictor",
        "app.recommendations",
        "app.report_generator",
        "app.utils",
        "backend.main",
        "backend.api.routes.batches",
        "backend.api.routes.system",
        "ml.evaluation.evaluate_models",
        "ml.explainability.explain",
        "ml.models.registry",
        "openpyxl",
        "pdfplumber",
        "pymupdf",
        "reportlab",
        "pythonnet",
        "clr_loader",
    ]
)

datas = [
    (str(ROOT / "models"), "models"),
    (str(ROOT / "data" / "processed"), "data/processed"),
    (str(ROOT / "data" / "templates"), "data/templates"),
    (str(ROOT / "desktop" / "dist"), "desktop/dist"),
    (str(ROOT / "backend" / "database" / "schema.sql"), "backend/database"),
]

excludes = [
    "pytest",
    "IPython",
    "ipykernel",
    "jupyter",
    "notebook",
    "streamlit",
    "tkinter",
]

a = Analysis(
    [str(ROOT / "packaging" / "desktop_launcher.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="EduPredict",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ROOT / "packaging" / "windows" / "edupredict.ico"),
    version=str(ROOT / "packaging" / "pyinstaller" / "version_info.txt"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="EduPredict",
)
