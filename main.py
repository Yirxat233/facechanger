"""
FaceChanger · 机甲换脸桌面客户端
面向普通用户的一键 AI 换脸工具
"""
import sys
import os

_dll_directories = []


def _setup_cuda() -> None:
    """CUDA DLL 加载 — 必须在 import PyQt5 之前执行！
       PyQt5 会污染 DLL 搜索路径，导致 onnxruntime 初始化失败。"""
    try:
        import torch
        torch_lib = os.path.join(os.path.dirname(torch.__file__), "lib")
        if os.path.isdir(torch_lib):
            if hasattr(os, "add_dll_directory"):
                _dll_directories.append(os.add_dll_directory(torch_lib))
    except Exception:
        pass


def _detect_gpu() -> dict:
    """检测 GPU 加速方案 — 必须在 import PyQt5 之前调用"""
    from app.utils.gpu_info import gpu_status
    print("=" * 55)
    print("  FaceChanger · GPU 检测")
    print("=" * 55)

    # 1. NVIDIA GPU / CUDA
    try:
        import torch
        cuda_ok = torch.cuda.is_available()
        if cuda_ok:
            gpu_status["device"] = torch.cuda.get_device_name(0)
            print(f"  [OK] PyTorch CUDA: {gpu_status['device']}")
        else:
            print(f"  [X] PyTorch CUDA: 不可用")
    except Exception:
        print(f"  [X] PyTorch: 未安装")

    # 2. ONNX Runtime providers
    try:
        import onnxruntime
        providers = onnxruntime.get_available_providers()
        print(f"  ONNX Runtime providers: {providers}")
        if "CUDAExecutionProvider" in providers:
            gpu_status["provider"] = "CUDA (GPU)"
            gpu_status["ok"] = True
            print(f"  [OK] GPU 加速: CUDA (最快)")
        else:
            gpu_status["provider"] = "CPU"
            gpu_status["ok"] = False
            print(f"  [X] GPU 加速: 不可用，将使用 CPU（很慢）")
    except Exception as e:
        gpu_status["provider"] = "CPU (ONNX Runtime 未安装)"
        print(f"  [X] ONNX Runtime: 未安装 - {e}")

    # 3. ffmpeg
    import shutil
    ffmpeg = shutil.which("ffmpeg")
    print(f"  ffmpeg: {ffmpeg if ffmpeg else '未找到（请安装）'}")
    print("=" * 55)
    print()

    return gpu_status


def _setup_env() -> None:
    """Qt 插件路径 + ffmpeg PATH（在 GPU 检测之后运行，避免 DLL 冲突）"""
    env_path = os.environ.get("PATH", "")

    # Qt 插件路径
    try:
        import PyQt5
        pyqt5_dir = os.path.dirname(PyQt5.__file__)
        qt_plugins = os.path.join(pyqt5_dir, "Qt5", "plugins")
        if os.path.isdir(qt_plugins):
            os.environ["QT_PLUGIN_PATH"] = qt_plugins
    except Exception:
        pass

    # ffmpeg 路径（自动扫描 winget / 便携版 / PATH）
    ffmpeg_dirs = [
        os.path.join(os.path.dirname(__file__), "tools", "ffmpeg", "bin"),
        os.path.join(os.path.dirname(__file__), "ffmpeg", "bin"),
    ]
    # 扫描 winget 安装目录
    try:
        import glob
        winget_base = os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            "Microsoft", "WinGet", "Packages")
        for ff_dir in glob.glob(os.path.join(winget_base, "*FFmpeg*", "*", "bin")):
            ffmpeg_dirs.append(ff_dir)
    except Exception:
        pass

    for d in ffmpeg_dirs:
        ffmpeg_exe = os.path.join(d, "ffmpeg.exe")
        if os.path.isfile(ffmpeg_exe) and d not in env_path:
            env_path = d + ";" + env_path
            break

    os.environ["PATH"] = env_path


# 确保项目根目录在 sys.path 中（PyInstaller 打包后需要）
if getattr(sys, "frozen", False):
    os.chdir(os.path.dirname(sys.executable))

_setup_cuda()
_detect_gpu()
_setup_env()

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from app.main_window import MainWindow


def main():
    # 启用高 DPI 缩放
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("FaceChanger")
    app.setApplicationDisplayName("FaceChanger · 机甲换脸")

    # 全局调色板强制白字 — 比 QSS 更底层，Qt 原生按钮也用这个
    from PyQt5.QtGui import QPalette, QColor
    palette = app.palette()
    palette.setColor(QPalette.ButtonText, QColor(255, 255, 255))
    palette.setColor(QPalette.Button, QColor(45, 45, 48))
    palette.setColor(QPalette.Text, QColor(255, 255, 255))
    palette.setColor(QPalette.WindowText, QColor(255, 255, 255))
    app.setPalette(palette)

    # 全局样式兜底
    app.setStyleSheet("QPushButton { color: #FFFFFF !important; }"
                      "QComboBox { color: #FFFFFF !important; }")

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
