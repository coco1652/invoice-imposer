@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1

if not exist ".venv\Scripts\python.exe" (
    echo 首次运行，正在准备运行环境...
    echo.
    call "%~dp0安装依赖.bat"
    if not exist ".venv\Scripts\python.exe" (
        echo.
        echo [失败] 运行环境未准备好，请把上面的报错信息保留下来。
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" app.py
if errorlevel 1 (
    echo.
    echo 程序异常退出，请查看上面的错误信息。
    pause
)
