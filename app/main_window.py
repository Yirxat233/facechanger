"""
主窗口 — 无边框现代暗黑主题 · 专业 AI 视觉工作台
"""
import os, sys, subprocess, time, shutil, socket, re, secrets
import cv2, numpy as np
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QCheckBox, QPushButton, QMessageBox,
    QApplication, QSplitter, QFileDialog, QScrollArea,
    QSizeGrip, QSizePolicy,
)
from PyQt5.QtCore import Qt, QPoint, QTimer
from PyQt5.QtGui import QPainter, QPixmap, QImage

from app.widgets import (
    DropZone, ProgressPanel, AdvancedPanel,
    ComparisonView, LiveThumbnailWidget, FaceGallery,
    GlassPanel, create_blurred_background,
)
from app.utils.file_check import check_ready
from app.utils.background_cache import scaled_background
from engine.worker import FaceSwapWorker

from app.styles.resources import (
    COLOR_BG_DEEP, COLOR_ACCENT, COLOR_SUCCESS, COLOR_ERROR,
    COLOR_TEXT_SECONDARY,
    WINDOW_WIDTH, WINDOW_HEIGHT, WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT,
    TITLE_BAR_HEIGHT, FONT_SIZE_SMALL,
    LIVE_THUMB_SIZE, LIVE_THUMB_H,
)



class _CentralPanel(QWidget):
    """中央面板 — paintEvent 绘制背景图（QSS 无法可靠拉伸 background-image）"""

    def __init__(self, bg_path: str = "", parent=None):
        super().__init__(parent)
        self._bg = QPixmap(bg_path)

    def set_bg(self, path: str):
        self._bg = QPixmap(path)
        self.update()

    def paintEvent(self, event):
        if self._bg and not self._bg.isNull():
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            scaled = scaled_background(self._bg, self)
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            p.drawPixmap(x, y, scaled)



class _TransparentPanel(QWidget):
    """透明容器 — 绘制背景图对应片段，与 _CentralPanel 完美对齐"""

    def __init__(self, bg_pixmap: QPixmap, central_widget: QWidget, parent=None):
        super().__init__(parent)
        self._bg = bg_pixmap
        self._central = central_widget

    def paintEvent(self, event):
        if self._bg and not self._bg.isNull() and self._central:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            # 与 _CentralPanel 相同的缩放逻辑
            cw, ch = self._central.width(), self._central.height()
            scaled = scaled_background(self._bg, self._central)
            # _CentralPanel 的居中偏移
            off_x = (cw - scaled.width()) // 2
            off_y = (ch - scaled.height()) // 2
            # 本 widget 在 central 中的坐标
            pos = self.mapTo(self._central, QPoint(0, 0))
            src_x = pos.x() - off_x
            src_y = pos.y() - off_y
            p.drawPixmap(0, 0, scaled, src_x, src_y, self.width(), self.height())


class MainWindow(QMainWindow):
    """现代暗黑主题主窗口 — 专业级 AI 视觉工作台"""

    def __init__(self):
        super().__init__()
        self._worker: FaceSwapWorker | None = None
        self._closing = False
        self._web_process: subprocess.Popen | None = None
        self._web_timer: QTimer | None = None
        self._web_poll_count: int = 0
        self._web_user: str = "admin"
        self._web_password: str = ""
        self._drag_pos = QPoint()
        self._video_cap: cv2.VideoCapture | None = None
        self._last_thumb_time: float = 0.0
        self._target_path: str = ""
        self._save_path = ""
        # 背景图（MainWindow 层保底绘制）
        bg = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "..", "assets", "background.png")
        bg = os.path.normpath(bg)
        self._bg_pixmap = QPixmap(bg)
        # 预计算模糊背景（毛玻璃效果 — 一次性 OpenCV 高斯模糊）
        self._blurred_bg = create_blurred_background(bg, blur_radius=50)
        if self._blurred_bg is None:
            self._blurred_bg = self._bg_pixmap  # 回退：无模糊

        self._setup_window()
        self._build_title_bar()
        self._build_content()
        self._load_stylesheet()

    # ═══════════════════════════════════════════════════
    def _setup_window(self):
        self.setWindowTitle("FaceChanger · AI Visual Workspace")
        self.resize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.setMinimumSize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setStyleSheet(f"background-color: {COLOR_BG_DEEP};")
        bg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "..", "assets", "background.png")
        central = _CentralPanel(os.path.normpath(bg_path))
        central.setObjectName("centralPanel")
        self.setCentralWidget(central)
        self._root_layout = QVBoxLayout(central)
        self._root_layout.setContentsMargins(0, 0, 0, 0); self._root_layout.setSpacing(0)

    # ═══════════════════════════════════════════════════
    def _build_title_bar(self):
        bar = QWidget(); bar.setObjectName("titleBar"); bar.setFixedHeight(TITLE_BAR_HEIGHT)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(0)
        title = QLabel("  FaceChanger · AI Visual Workspace"); title.setObjectName("titleLabel")
        layout.addWidget(title); layout.addStretch()

        # ── 局域网 Web 控制开关 ──────────────────────────
        self._web_toggle = QCheckBox("🌐 LAN Web")
        self._web_toggle.setObjectName("webToggle")
        self._web_toggle.setCursor(Qt.PointingHandCursor)
        self._web_toggle.setToolTip("启用局域网 Web 控制 · 每次启动自动生成访问密码")
        self._web_toggle.toggled.connect(self._on_web_toggle)
        layout.addWidget(self._web_toggle)
        layout.addSpacing(10)

        for name, icon, obj in [
            ("btnMin", " ─ ", "btnMin"), ("btnMax", " □ ", "btnMax"), ("btnClose", " ✕ ", "btnClose")]:
            btn = QPushButton(icon); btn.setObjectName(obj); btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda ch, n=name: self._on_title_button(n))
            layout.addWidget(btn)
        self._root_layout.addWidget(bar)

        # ── Web 信息栏（默认隐藏，启动成功后显示）────────
        self._web_info_bar = QWidget()
        self._web_info_bar.setObjectName("webInfoBar")
        il = QHBoxLayout(self._web_info_bar)
        il.setContentsMargins(0, 0, 0, 0); il.setSpacing(0)
        self._web_info_label = QLabel()
        self._web_info_label.setObjectName("webInfoLabel")
        self._web_info_label.setCursor(Qt.PointingHandCursor)
        self._web_info_label.mousePressEvent = self._on_copy_web_info
        il.addWidget(self._web_info_label); il.addStretch()
        self._web_info_bar.hide()
        self._root_layout.addWidget(self._web_info_bar)

    def _on_title_button(self, name: str):
        if name == "btnMin": self.showMinimized()
        elif name == "btnMax": self.showNormal() if self.isMaximized() else self.showMaximized()
        elif name == "btnClose": self.close()

    # ═══════════════════════════════════════════════════════
    # 局域网 Web 服务器（subprocess + QTimer，无线程）
    # ═══════════════════════════════════════════════════════
    PORT_WEB = 7860

    def _get_lan_ip(self) -> str:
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

    def _on_web_toggle(self, checked: bool):
        if checked:
            self._start_web_server()
        else:
            self._stop_web_server()

    def _start_web_server(self):
        """启动 Web 子进程 + 轮询定时器"""
        if self._web_process is not None:
            return

        if QMessageBox.question(
            self,
            "启用局域网 Web",
            "这会让同一局域网内的设备可以访问换脸 Web 界面。\n\n"
            "请只在可信网络中开启；本次会自动生成随机访问密码。\n\n"
            "是否继续？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        ) != QMessageBox.Yes:
            self._web_toggle.blockSignals(True)
            self._web_toggle.setChecked(False)
            self._web_toggle.blockSignals(False)
            return

        # 确保端口空闲
        if self._port_in_use(self.PORT_WEB):
            QMessageBox.warning(self, "提示", f"端口 {self.PORT_WEB} 已被占用，请先关闭占用程序")
            self._web_toggle.blockSignals(True)
            self._web_toggle.setChecked(False)
            self._web_toggle.blockSignals(False)
            return

        launcher = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "engine", "web_launcher.py")
        launcher = os.path.normpath(launcher)

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["HF_ENDPOINT"] = "https://hf-mirror.com"
        self._web_user = "admin"
        self._web_password = secrets.token_urlsafe(12)
        env["FC_WEB_HOST"] = "0.0.0.0"
        env["FC_WEB_PORT"] = str(self.PORT_WEB)
        env["FC_WEB_USER"] = self._web_user
        env["FC_WEB_PASSWORD"] = self._web_password
        try:
            import torch
            d = os.path.join(os.path.dirname(torch.__file__), "lib")
            if os.path.isdir(d):
                env["PATH"] = d + ";" + env.get("PATH", "")
        except Exception:
            pass

        try:
            self._web_process = subprocess.Popen(
                [sys.executable, "-u", launcher],
                stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
                env=env,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except Exception as e:
            self._web_process = None
            QMessageBox.warning(self, "错误", f"启动失败: {e}")
            self._web_toggle.blockSignals(True)
            self._web_toggle.setChecked(False)
            self._web_toggle.blockSignals(False)
            return

        self._web_toggle.setEnabled(False)
        self._web_toggle.setText("🌐 启动中…")
        self._web_poll_count = 0
        self._web_check_started = time.time()
        # 开始轮询
        self._web_timer = QTimer(self)
        self._web_timer.timeout.connect(self._poll_web_startup)
        self._web_timer.start(1000)  # 每秒检查一次

    def _stop_web_server(self):
        """终止子进程，清理状态"""
        if self._web_timer:
            self._web_timer.stop()
            self._web_timer = None
        p = self._web_process
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
        self._web_process = None
        self._web_password = ""
        self._web_toggle.blockSignals(True)
        self._web_info_bar.hide()
        self._web_toggle.setEnabled(True)
        self._web_toggle.setChecked(False)
        self._web_toggle.setText("🌐 LAN Web")
        self._web_toggle.blockSignals(False)

    def _poll_web_startup(self):
        """定时器回调 — 检查进程和端口状态"""
        # 进程已退出 = 启动失败
        if self._web_process is not None and self._web_process.poll() is not None:
            ret = self._web_process.returncode
            self._web_process = None
            self._web_password = ""
            if self._web_timer:
                self._web_timer.stop()
                self._web_timer = None
            self._web_toggle.blockSignals(True)
            self._web_toggle.setEnabled(True)
            self._web_toggle.setChecked(False)
            self._web_toggle.setText("🌐 LAN Web")
            self._web_toggle.blockSignals(False)
            self._web_info_bar.hide()
            QMessageBox.warning(self, "Web 服务启动失败",
                               f"进程异常退出 (code: {ret})")
            return

        # 端口打开 = 启动成功
        if self._port_in_use(self.PORT_WEB):
            if self._web_timer:
                self._web_timer.stop()
                self._web_timer = None
            ip = self._get_lan_ip()
            url = f"http://{ip}:{self.PORT_WEB}"
            self._web_toggle.blockSignals(True)
            self._web_toggle.setEnabled(True)
            self._web_toggle.setChecked(True)
            self._web_toggle.blockSignals(False)
            self._web_info_label.setText(
                f"🌐 局域网服务已开启：{url}  (用户名: {self._web_user}  密码: {self._web_password}) — 点击复制")
            self._web_info_bar.show()
            return

        # 超时（120 秒）
        if time.time() - self._web_check_started > 120:
            self._web_timer.stop()
            self._web_timer = None
            self._web_process.terminate()
            self._web_process = None
            self._web_password = ""
            self._web_toggle.blockSignals(True)
            self._web_toggle.setEnabled(True)
            self._web_toggle.setChecked(False)
            self._web_toggle.setText("🌐 LAN Web")
            self._web_toggle.blockSignals(False)
            QMessageBox.warning(self, "超时", "Web 服务启动超时（120秒）")
            return

        # 更新提示文字
        self._web_poll_count += 1
        dots = "." * (self._web_poll_count % 4)
        self._web_toggle.setText(f"🌐 启动中{dots}")

    @staticmethod
    def _port_in_use(port: int) -> bool:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.5)
            r = s.connect_ex(("127.0.0.1", port))
            s.close()
            return r == 0
        except Exception:
            return False

    def _on_copy_web_info(self, _event):
        """点击信息栏复制 URL 到剪贴板（只复制 URL，不复制密码）"""
        text = self._web_info_label.text()
        import re
        m = re.search(r"http://[\d.]+:\d+", text)
        if m:
            QApplication.clipboard().setText(m.group())

    # ═══════════════════════════════════════════════════
    def _build_content(self):
        self._splitter = QSplitter(Qt.Horizontal)
        self._splitter.setHandleWidth(2); self._splitter.setChildrenCollapsible(False)
        # 强制代码层透明 — QSplitter 原生渲染可能忽略 QSS background
        self._splitter.setAutoFillBackground(False)
        self._splitter.setStyleSheet("QSplitter { background: transparent; }")
        self._splitter.addWidget(self._build_left_panel())
        self._splitter.addWidget(self._build_right_panel())
        self._splitter.setSizes([448, 832])
        self._root_layout.addWidget(self._splitter)

    # ═══════════════════════════════════════════════════
    def _build_left_panel(self):
        # ── 毛玻璃底层 ──
        left_glass = GlassPanel(self._blurred_bg, self.centralWidget())
        left_glass.set_glass(overlay_alpha=72, border_alpha=30, radius=16)
        left_glass_layout = QVBoxLayout(left_glass)
        left_glass_layout.setContentsMargins(0, 0, 0, 0)
        left_glass_layout.setSpacing(0)

        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")
        panel = QWidget()
        panel.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 15, 15, 15); layout.setSpacing(12)

        sec = QLabel("素材上传"); sec.setObjectName("sectionLabel"); layout.addWidget(sec)

        tl = QLabel("目标视频 / 图片")
        tl.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-size: {FONT_SIZE_SMALL}px; padding-left: 2px;")
        layout.addWidget(tl)
        self._drop_target = DropZone(mode="target")
        self._drop_target.fileChanged.connect(self._on_target_changed)
        layout.addWidget(self._drop_target)

        sl = QLabel("替换人脸图片 (可拖入多张)")
        sl.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-size: {FONT_SIZE_SMALL}px; padding-left: 2px;")
        layout.addWidget(sl)
        self._face_gallery = FaceGallery()
        self._face_gallery.facesChanged.connect(self._on_source_changed)
        layout.addWidget(self._face_gallery)

        # 高级面板切换
        atr = QHBoxLayout(); atr.setContentsMargins(0, 4, 0, 0); atr.addStretch()
        self._btn_advanced = QPushButton("+ 高级参数")
        self._btn_advanced.setObjectName("btnAdvancedToggle")
        self._btn_advanced.setCursor(Qt.PointingHandCursor)
        self._btn_advanced.setMinimumWidth(180)
        self._btn_advanced.setStyleSheet(
            "QPushButton { color: #FFFFFF !important; "
            "background-color: rgba(255, 255, 255, 0.06); "
            "border: 1px solid rgba(255, 255, 255, 0.15); "
            "border-radius: 10px; padding: 5px 18px; font-size: 11px; }"
            "QPushButton:hover { background-color: rgba(255, 255, 255, 0.12); "
            "border-color: #0A84FF; color: #FFFFFF !important; }"
            "QPushButton:pressed { background-color: rgba(10, 132, 255, 0.25); "
            "color: #FFFFFF !important; }")
        self._btn_advanced.clicked.connect(self._on_toggle_advanced)
        atr.addWidget(self._btn_advanced); atr.addStretch()
        layout.addLayout(atr)

        self._advanced_panel = AdvancedPanel(); layout.addWidget(self._advanced_panel)
        layout.addStretch()
        scroll.setWidget(panel)
        left_glass_layout.addWidget(scroll)
        return left_glass

    # ═══════════════════════════════════════════════════
    def _build_right_panel(self):
        # ── 毛玻璃面板 — 用预计算的模糊背景替代原来的清晰 _TransparentPanel ──
        panel = GlassPanel(self._blurred_bg, self.centralWidget())
        panel.set_glass(overlay_alpha=60, border_alpha=28, radius=16)
        panel.setObjectName("rightPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 15, 15, 15); layout.setSpacing(12)

        pt = QLabel("预览对比"); pt.setObjectName("sectionLabel"); layout.addWidget(pt)
        self._comparison_view = ComparisonView()
        self._comparison_view.setMinimumHeight(280)
        layout.addWidget(self._comparison_view, stretch=1)

        btn_row = QHBoxLayout(); btn_row.setContentsMargins(0, 6, 0, 6); btn_row.setSpacing(12)
        self._btn_preview = QPushButton("单帧预览"); self._btn_preview.setObjectName("btnPreview")
        self._btn_preview.setCursor(Qt.PointingHandCursor); self._btn_preview.setMinimumHeight(40)
        self._btn_preview.clicked.connect(self._on_preview)
        btn_row.addWidget(self._btn_preview)
        self._btn_export = QPushButton("完整导出视频"); self._btn_export.setObjectName("primaryButton")
        self._btn_export.setCursor(Qt.PointingHandCursor); self._btn_export.setMinimumHeight(40)
        self._btn_export.clicked.connect(self._on_export)
        btn_row.addWidget(self._btn_export)
        self._btn_cancel = QPushButton("取消任务")
        self._btn_cancel.setCursor(Qt.PointingHandCursor)
        self._btn_cancel.setMinimumHeight(40)
        self._btn_cancel.setEnabled(False)
        self._btn_cancel.clicked.connect(self._on_cancel)
        btn_row.addWidget(self._btn_cancel); btn_row.addStretch()
        layout.addLayout(btn_row)

        self._progress_panel = ProgressPanel(); layout.addWidget(self._progress_panel)

        fl = QHBoxLayout(); fl.setContentsMargins(0, 4, 0, 0)
        footer = QLabel("FaceChanger v2.1  ·  FaceFusion Engine  ·  Pro Workspace")
        footer.setObjectName("footerLabel"); footer.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        fl.addWidget(footer); fl.addStretch()
        self._gpu_label = QLabel("GPU: 检测中..."); self._gpu_label.setObjectName("footerLabel")
        self._gpu_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self._gpu_label.setStyleSheet(f"color: {COLOR_ACCENT};")
        fl.addWidget(self._gpu_label)
        layout.addLayout(fl)

        gl = QHBoxLayout(); gl.setContentsMargins(0, 0, 0, 0); gl.addStretch()
        gl.addWidget(QSizeGrip(self)); layout.addLayout(gl)

        self._update_gpu_label()
        return panel

    # ═══════════════════════════════════════════════════
    def _load_stylesheet(self):
        qss = os.path.join(os.path.dirname(os.path.abspath(__file__)), "styles", "mecha.qss")
        if os.path.isfile(qss):
            with open(qss, "r", encoding="utf-8") as f:
                styles = f.read()

        # ── 背景图穿透：关键容器强制透明，让底层 paintEvent 背景图透出 ──
        styles += (
            "\n/* ── 背景图穿透（由 Python 注入）─────────── */\n"
            "#centralPanel { background: transparent; }\n"
            "#rightPanel   { background: transparent; }\n"
            "QSplitter     { background: transparent; }\n"
            "QMainWindow   { background: transparent; }\n"
        )

        self.setStyleSheet(styles)

    # ═══════════════════════════════════════════════════
    def _on_target_changed(self, path: str):
        self._release_video()
        self._comparison_view.clear()
        self._progress_panel.reset()
        self._target_path = path; self._load_before_preview(path)
        self._btn_export.setText(self._export_label())

    def _on_source_changed(self, paths: list):
        self._comparison_view.set_after(QPixmap())
        self._progress_panel.reset()

    def _load_before_preview(self, path: str):
        try:
            ext = os.path.splitext(path)[1].lower()
            is_vid = ext in {".mp4", ".mov", ".avi", ".mkv", ".webm", ".flv", ".wmv"}
            if is_vid:
                cap = cv2.VideoCapture(path)
                try:
                    if not cap.isOpened():
                        return
                    total = max(0, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
                    cap.set(cv2.CAP_PROP_POS_FRAMES, total // 2)
                    ret, frame = cap.read()
                    if ret:
                        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        h, w = rgb.shape[:2]
                        self._comparison_view.set_before(QPixmap.fromImage(
                            QImage(rgb.data, w, h, w*3, QImage.Format_RGB888)))
                        return
                finally:
                    cap.release()
            else:
                pm = QPixmap(path)
                if not pm.isNull(): self._comparison_view.set_before(pm); return
        except Exception: pass
        self._comparison_view.set_before(QPixmap())

    # ═══════════════════════════════════════════════════
    def _on_toggle_advanced(self):
        self._advanced_panel.toggle()
        self._btn_advanced.setText(
            "− 收起高级参数" if self._advanced_panel.is_expanded() else "+ 高级参数")

    def _get_params(self) -> dict:
        """读取高级面板全部参数"""
        return self._advanced_panel.values()

    def _export_label(self):
        from app.utils.file_check import ALLOWED_IMAGE_EXT
        is_image = os.path.splitext(self._target_path)[1].lower() in ALLOWED_IMAGE_EXT
        return "导出图片" if is_image else "完整导出视频"

    def _set_busy(self, busy, preview=False):
        for widget in (self._drop_target, self._face_gallery, self._advanced_panel,
                       self._btn_advanced, self._btn_preview, self._btn_export):
            widget.setEnabled(not busy)
        self._btn_cancel.setEnabled(busy)
        self._btn_cancel.setText("取消任务")
        self._btn_preview.setText("处理中..." if busy and preview else "单帧预览")
        self._btn_export.setText("处理中..." if busy and not preview else self._export_label())

    def _start_worker(self, preview=False, save_path=""):
        params = self._get_params()
        params['mask_padding'] = tuple(params.pop('mask_padding_' + side)
                                       for side in ('top', 'right', 'bottom', 'left'))
        worker = FaceSwapWorker(target_path=self._target_path,
                                source_paths=self._face_gallery.paths(),
                                preview_mode=preview, **params)
        self._worker = worker
        self._save_path = save_path
        self._release_video()
        self._set_busy(True, preview)
        self._progress_panel.reset()
        self._progress_panel.set_global_status("正在生成单帧预览…" if preview else "正在初始化…")
        worker.progress.connect(self._on_progress)
        worker.finished.connect(self._on_worker_stopped)
        worker.cancelled.connect(self._on_cancelled)
        if preview:
            worker.preview_ready.connect(self._on_preview_ready)
            worker.error.connect(self._on_preview_error)
        else:
            worker.result_ready.connect(self._on_export_ready)
            worker.error.connect(self._on_error)
            worker.step_changed.connect(self._on_step_changed)
            worker.frame_progress.connect(self._on_frame_progress)
        worker.start()

    def _on_export_ready(self, output_path):
        self._on_finished(output_path, self._save_path)

    def _on_worker_stopped(self):
        worker = self.sender()
        if worker is self._worker:
            self._worker = None
            self._save_path = ""
            self._release_video()
            if not self._closing:
                self._set_busy(False)
        if worker is not None:
            worker.deleteLater()

    def _on_cancel(self):
        if self._worker is not None:
            self._btn_cancel.setEnabled(False)
            self._btn_cancel.setText("正在取消…")
            self._progress_panel.set_global_status("正在取消任务…")
            self._worker.cancel()

    def _on_cancelled(self):
        if not self._closing:
            self._progress_panel.reset()
            self._progress_panel.set_global_status("任务已取消")

    # ═══════════════════════════════════════════════════
    def _on_preview(self):
        if self._worker is not None:
            QMessageBox.warning(self, "提示", "请等待当前任务完成后再操作")
            return
        source_paths = self._face_gallery.paths()
        ok, msg = check_ready(self._target_path, source_paths)
        if not ok: QMessageBox.warning(self, "提示", msg); return

        self._start_worker(preview=True)

    def _on_preview_ready(self, output_path: str):
        if self._closing:
            return
        self._progress_panel.set_global_status("预览就绪")
        self._comparison_view.set_after_path(output_path)

    def _on_preview_error(self, error_msg: str):
        if self._closing:
            return
        self._progress_panel.show_error(error_msg)
        QMessageBox.critical(self, "预览失败", f"单帧预览出错：\n\n{error_msg}")

    # ═══════════════════════════════════════════════════
    def _on_export(self):
        if self._worker is not None:
            QMessageBox.warning(self, "提示", "请等待当前任务完成后再操作")
            return
        source_paths = self._face_gallery.paths()
        ok, msg = check_ready(self._target_path, source_paths)
        if not ok: QMessageBox.warning(self, "提示", msg); return

        ext = os.path.splitext(self._target_path)[1].lower() or ".mp4"
        save_path, _ = QFileDialog.getSaveFileName(
            self, "保存换脸结果",
            os.path.join(os.path.expanduser("~"), "Desktop", f"facechanged{ext}"),
            f"媒体文件 (*{ext})")
        if not save_path: return
        if os.path.splitext(save_path)[1].lower() != ext:
            QMessageBox.warning(self, "格式不匹配", f"请使用 {ext} 扩展名保存，当前导出保持原媒体格式。")
            return
        input_paths = [self._target_path, *source_paths]
        if any(os.path.normcase(os.path.realpath(save_path)) == os.path.normcase(os.path.realpath(path))
               for path in input_paths):
            QMessageBox.warning(self, "请选择其他位置", "导出结果不能覆盖目标素材或人脸源图。")
            return

        self._start_worker(save_path=save_path)

    # ═══════════════════════════════════════════════════
    def _on_progress(self, pct, status):
        if not self._closing:
            self._progress_panel.set_progress(pct, status)

    def _on_step_changed(self, idx, state, pct):
        if not self._closing:
            self._progress_panel.set_step(idx, state, pct)

    def _on_frame_progress(self, cur, total):
        if self._closing:
            return
        now = time.time()
        if now - self._last_thumb_time < 0.5: return
        self._last_thumb_time = now
        try:
            if self._video_cap is None:
                self._video_cap = cv2.VideoCapture(self._worker._target_path)
                if not self._video_cap.isOpened():
                    self._release_video()
                    return
            self._video_cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, cur - 1))
            ret, frame = self._video_cap.read()
            if ret:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w = rgb.shape[:2]
                pm = QPixmap.fromImage(QImage(rgb.data, w, h, w*3, QImage.Format_RGB888))
                pm = pm.scaled(LIVE_THUMB_SIZE, LIVE_THUMB_H, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self._progress_panel.set_live_thumbnail(pm)
        except Exception: pass

    def _on_finished(self, output_path: str, save_path: str = ""):
        if self._closing:
            return
        final = output_path
        if save_path and output_path != save_path:
            try:
                os.makedirs(os.path.dirname(save_path), exist_ok=True)
                shutil.move(output_path, save_path); final = save_path
            except Exception as exc:
                self._release_video()
                self._progress_panel.show_error(f"导出保存失败，结果仍保留在：{output_path}")
                QMessageBox.warning(self, "保存失败",
                    f"处理已完成，但无法保存到指定位置：\n{exc}\n\n结果保留在：\n{output_path}")
                return
        self._progress_panel.show_finished(final); self._release_video()
        if QMessageBox.question(self, "生成完成",
            f"换脸完成！\n\n文件保存在：\n{final}\n\n是否打开所在文件夹？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes) == QMessageBox.Yes:
            self._open_folder(final)

    def _on_error(self, error_msg: str):
        if self._closing:
            return
        self._progress_panel.show_error(error_msg); self._release_video()
        QMessageBox.critical(self, "处理失败", f"换脸过程中出现错误：\n\n{error_msg}")

    # ═══════════════════════════════════════════════════
    def _cancel_if_running(self):
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
        self._stop_web_server()
        self._release_video()

    def _release_video(self):
        if self._video_cap is not None:
            try: self._video_cap.release()
            except Exception: pass
            self._video_cap = None
        self._last_thumb_time = 0.0

    def _update_gpu_label(self):
        try:
            from app.utils.gpu_info import gpu_status
            c = COLOR_SUCCESS if gpu_status["ok"] else COLOR_ERROR
            t = f"GPU: {gpu_status['provider']}  |  {gpu_status['device']}" if gpu_status["ok"] else f"GPU: {gpu_status['provider']} (慢)"
        except Exception as e:
            t = f"GPU: 检测失败({e})"; c = COLOR_ERROR
        self._gpu_label.setText(t); self._gpu_label.setStyleSheet(f"color: {c}; font-size: 9px;")

    def _open_folder(self, path: str):
        try:
            if sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
            else: subprocess.Popen(["open", "-R", path])
        except Exception: pass

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft(); event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and not self._drag_pos.isNull():
            self.move(event.globalPos() - self._drag_pos); event.accept()

    def paintEvent(self, event):
        """窗口层绘制背景图 — 保底：即使子控件 QSS 未透明也能在空隙处显示"""
        if self._bg_pixmap and not self._bg_pixmap.isNull():
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            scaled = scaled_background(self._bg_pixmap, self)
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            p.drawPixmap(x, y, scaled)

    def closeEvent(self, event):
        if not self._closing:
            self._closing = True
            self._cancel_if_running()
        if self._worker and self._worker.isRunning():
            event.ignore()
            QTimer.singleShot(100, self.close)
            return
        event.accept()
