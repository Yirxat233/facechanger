@echo off
chcp 65001 >nul
echo ═══════════════════════════════════════════════════
echo   FaceChanger 一键打包脚本
echo   目标：生成带 CUDA 的独立文件夹分发版
echo ═══════════════════════════════════════════════════
echo.

REM ═══ 第1步：环境检查 ═══════════════════════════════
echo [1/6] 检查 Python 环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.10
    pause & exit /b 1
)
python -c "import sys; v=sys.version_info; print(f'Python {v.major}.{v.minor}.{v.micro}')"

REM ═══ 第2步：安装依赖 ═══════════════════════════════
echo.
echo [2/6] 安装核心依赖...
pip install pyqt5 pyinstaller opencv-python numpy Pillow onnx onnxruntime-gpu requests -q
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124 -q
pip install insightface -q

REM ═══ 第3步：拉取 FaceFusion 源码 ════════════════════
echo.
echo [3/6] 检查 FaceFusion 源码...
if not exist "facefusion\run.py" (
    echo   正在 git clone facefusion...
    git clone https://github.com/facefusion/facefusion.git
) else (
    echo   FaceFusion 源码已存在，跳过克隆
)

REM ═══ 第4步：预下载模型 ═════════════════════════════
echo.
echo [4/6] 检查 ONNX 模型文件...
if not exist "facefusion\.assets\models" (
    echo   请先手动运行一次 FaceFusion 以下载模型，
    echo   或从其他机器拷贝 .assets 目录到 facefusion\ 下
    echo   模型约 500MB，下载后即可离线使用
)

REM ═══ 第5步：PyInstaller 打包 ═══════════════════════
echo.
echo [5/6] 执行 PyInstaller 打包...

REM 自动检测 CUDA DLL 路径
set CUDA_DLL_DIR=
for /f "tokens=*" %%i in ('python -c "import torch; from pathlib import Path; p=list(Path(torch.__file__).parent.glob('lib/cudnn*.dll'))+list(Path(torch.__file__).parent.glob('cudnn*.dll')); print(p[0].parent if p else '')" 2^>nul') do set "CUDA_DLL_DIR=%%i"

if "%CUDA_DLL_DIR%"=="" (
    set CUDA_DLL_DIR=%CONDA_PREFIX%\Library\bin
)

echo   使用 CUDA DLL 目录: %CUDA_DLL_DIR%

pyinstaller ^
    --onedir ^
    --windowed ^
    --name FaceChanger ^
    --icon=assets\icon.ico ^
    --add-data "app;app" ^
    --add-data "engine;engine" ^
    --add-data "app\styles\mecha.qss;app\styles" ^
    --add-data "facefusion;facefusion" ^
    --add-data "%CUDA_DLL_DIR%\cudart64_*.dll;." ^
    --add-data "%CUDA_DLL_DIR%\cublas64_*.dll;." ^
    --add-data "%CUDA_DLL_DIR%\cudnn64_*.dll;." ^
    --add-data "%CUDA_DLL_DIR%\cublasLt64_*.dll;." ^
    --hidden-import PyQt5.QtCore ^
    --hidden-import PyQt5.QtGui ^
    --hidden-import PyQt5.QtWidgets ^
    --hidden-import numpy ^
    --hidden-import cv2 ^
    --hidden-import onnx ^
    --hidden-import onnxruntime ^
    --hidden-import torch ^
    --hidden-import insightface ^
    --exclude-module matplotlib ^
    --exclude-module pandas ^
    --exclude-module scipy ^
    --exclude-module tkinter ^
    --clean ^
    main.py

if errorlevel 1 (
    echo [错误] PyInstaller 打包失败！
    pause & exit /b 1
)

REM ═══ 第6步：后处理 ════════════════════════════════
echo.
echo [6/6] 整理输出目录...

REM 拷贝 CUDA runtime
if exist "%CUDA_DLL_DIR%" (
    xcopy /Y /Q "%CUDA_DLL_DIR%\cudart64_*.dll" "dist\FaceChanger\_internal\" >nul 2>&1
    xcopy /Y /Q "%CUDA_DLL_DIR%\cublas64_*.dll" "dist\FaceChanger\_internal\" >nul 2>&1
    xcopy /Y /Q "%CUDA_DLL_DIR%\cudnn64_*.dll"  "dist\FaceChanger\_internal\" >nul 2>&1
    xcopy /Y /Q "%CUDA_DLL_DIR%\cublasLt64_*.dll" "dist\FaceChanger\_internal\" >nul 2>&1
    xcopy /Y /Q "%CUDA_DLL_DIR%\zlibwapi.dll"    "dist\FaceChanger\_internal\" >nul 2>&1
)

REM 生成启动批处理（设置 CUDA 路径）
(
echo @echo off
echo cd /d "%%~dp0"
echo set "PATH=%%CD%%\_internal;%%PATH%%"
echo start "" "FaceChanger.exe"
) > "dist\FaceChanger\启动.bat"

echo.
echo ═══════════════════════════════════════════════════
echo   打包完成！
echo   输出目录：dist\FaceChanger\
echo   用户双击 "启动.bat" 即可运行
echo   文件夹大小：约 5-8GB（包含完整 AI 环境）
echo ═══════════════════════════════════════════════════
pause
