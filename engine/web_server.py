"""
FaceChanger · Web 服务器管理线程

用 subprocess 启动 FaceFusion Gradio Web 服务，
通过轮询 TCP 端口检测启动状态。
"""
import os
import socket
import subprocess
import sys
import time
from typing import Optional

from PyQt5.QtCore import QThread, pyqtSignal


def get_lan_ip() -> str:
    """获取本机局域网 IPv4"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(2)
        s.connect(("223.5.5.5", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        pass
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                return ip
    except Exception:
        pass
    return "127.0.0.1"


def _port_open(port: int) -> bool:
    """检查 127.0.0.1:port 是否可连接"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.5)
        r = s.connect_ex(("127.0.0.1", port))
        s.close()
        return r == 0
    except Exception:
        return False


class WebServerWorker(QThread):
    """后台启动 FaceFusion Web 界面，轮询端口检测启动"""

    started = pyqtSignal(str, int)   # lan_ip, port
    stopped = pyqtSignal()
    error = pyqtSignal(str)

    PORT = 7860

    def __init__(self):
        super().__init__()
        self._process: Optional[subprocess.Popen] = None

    def run(self):
        lan_ip = get_lan_ip()

        # 启动脚本路径
        launcher = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "web_launcher.py")

        if not os.path.isfile(launcher):
            self.error.emit(f"启动脚本缺失: {launcher}")
            return

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["HF_ENDPOINT"] = "https://hf-mirror.com"

        # CUDA 路径
        try:
            import torch
            d = os.path.join(os.path.dirname(torch.__file__), "lib")
            if os.path.isdir(d):
                env["PATH"] = d + (";" if sys.platform == "win32" else ":") + env.get("PATH", "")
        except Exception:
            pass

        try:
            self._process = subprocess.Popen(
                [sys.executable, "-u", launcher],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
                env=env,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )
        except Exception as e:
            self.error.emit(f"启动失败: {e}")
            return

        # 轮询端口，最多等 120 秒（首次可能下载模型）
        deadline = time.time() + 120
        started = False
        while time.time() < deadline:
            if self._process.poll() is not None:
                # 进程已退出
                self.error.emit(f"Web 服务进程异常退出 (code: {self._process.returncode})")
                return
            if _port_open(self.PORT):
                started = True
                break
            time.sleep(1)

        if not started:
            self._process.terminate()
            self.error.emit("Web 服务启动超时（端口未响应）")
            return

        self.started.emit(lan_ip, self.PORT)

        # 等待进程退出（Web 服务运行中）
        self._process.wait()
        self._process = None
        self.stopped.emit()

    def cancel(self):
        """终止 Web 服务"""
        p = self._process
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
        self._process = None
