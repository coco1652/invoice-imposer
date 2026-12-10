# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置（单文件、无控制台、不用 UPX）。

    pyinstaller build/invoice_imposer.spec --noconfirm

产物：dist/发票拼版打印.exe
"""

import os
import sys

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
sys.path.insert(0, ROOT)
from invoice_imposer import config  # noqa: E402

# 本地产物也带版本后缀，和发布附件一致
EXE_NAME = "发票拼版打印-" + config.APP_VERSION.lstrip("v")

# 只带运行时真正要用的东西：页面、图标
datas = [
    (os.path.join(ROOT, "web"), "web"),
]

# 这些模块跟本工具无关，剔掉能少几 MB，也少几个被杀软盯上的入口
excludes = [
    "tkinter", "_tkinter", "turtle",
    "unittest", "doctest", "pydoc", "pdb",
    "distutils", "setuptools", "pip", "pkg_resources",
    "lib2to3", "idlelib", "ensurepip",
    "sqlite3", "xmlrpc", "curses",
    "numpy", "PIL", "matplotlib",
]

a = Analysis(
    [os.path.join(ROOT, "app.py")],
    pathex=[ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=[],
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
    a.binaries,
    a.datas,
    [],
    name=EXE_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                       # UPX 压缩会显著提高误报率，坚决不用
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,                   # 无黑窗口；日志走 %TEMP%\invoice_imposer\launch.log
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(ROOT, "build", "app.ico"),
    version=os.path.join(ROOT, "build", "version_info.txt"),
)
