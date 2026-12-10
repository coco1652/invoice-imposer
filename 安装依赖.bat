@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1

echo ============================================================
echo   发票拼版打印 - 运行环境安装
echo ============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    where py >nul 2>nul
    if errorlevel 1 (
        echo [失败] 没有找到 Python。
        echo        请先安装 Python 3.9 及以上版本，安装时勾选 "Add to PATH"。
        echo        下载地址：https://www.python.org/downloads/
        pause
        exit /b 1
    )
    set "PYEXE=py -3"
) else (
    set "PYEXE=python"
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] 创建虚拟环境 .venv ...
    %PYEXE% -m venv .venv
    if errorlevel 1 (
        echo [失败] 创建虚拟环境失败。
        pause
        exit /b 1
    )
) else (
    echo [1/3] 虚拟环境已存在，跳过。
)

echo [2/3] 升级 pip ...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet

echo [3/3] 安装 PDF 处理库 PyMuPDF（约 60 MB，请耐心等待）...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo [失败] 依赖安装失败，请检查网络后重试。
    pause
    exit /b 1
)

echo.
echo 安装完成，正在自检...
".venv\Scripts\python.exe" -c "import pymupdf; print('  PyMuPDF 版本：' + pymupdf.__doc__.strip().splitlines()[0] if pymupdf.__doc__ else '  可用')"
echo.
echo 现在可以双击「启动.bat」使用了。
pause
