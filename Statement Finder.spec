# -*- mode: python ; coding: utf-8 -*-
# Builds two single-file exes:
#   Statement Finder.exe            the window
#   Statement Finder Headless.exe   no window, no report; searches every fixed drive when double-clicked
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

ICON = 'assets/icon.ico'
docx_data = collect_data_files('docx')
pymupdf_libs = collect_dynamic_libs('pymupdf')
COMMON_EXCLUDES = [
    'fitz', 'pdfplumber', 'pypdf', 'pdfminer', 'pypdfium2',
    'cryptography', 'PIL', 'numpy', 'pandas', 'PyQt6', 'PySide6',
    'cv2', 'openpyxl', 'reportlab', 'pytest', 'hypothesis',
    'paramiko', 'uvicorn', 'fastapi',
    'lxml.html', 'setuptools', 'pkg_resources', 'win32com',
]


def one_exe(script, name, datas, excludes):
    a = Analysis(
        [script],
        pathex=[],
        binaries=pymupdf_libs,
        datas=datas,
        hiddenimports=[],
        hookspath=[],
        hooksconfig={},
        runtime_hooks=[],
        excludes=excludes,
        noarchive=False,
        optimize=0,
    )
    pyz = PYZ(a.pure)
    return EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name=name,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=ICON,
    )


window_exe = one_exe('statement_finder.py', 'Statement Finder', docx_data + [(ICON, 'assets')], COMMON_EXCLUDES)
headless_exe = one_exe('headless.py', 'Statement Finder Headless', docx_data,
                       COMMON_EXCLUDES + ['tkinter', '_tkinter', 'tcl', 'tk'])
