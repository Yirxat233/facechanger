@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo =======================================================
echo   FaceChanger · 机甲换脸
echo =======================================================
echo.

if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" launch.py %*
) else if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" launch.py %*
) else (
    where py >nul 2>&1
    if errorlevel 1 (
        python launch.py %*
    ) else (
        py launch.py %*
    )
)

pause
