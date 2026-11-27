"""
拖拽上传区域控件 — 现代虚线圆角卡片 + 居中 "+" 图标
"""
import os
import cv2
import numpy as np
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QFileDialog
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import (
    QDragEnterEvent, QDropEvent, QMouseEvent,
    QPixmap, QImage, QResizeEvent,
)

from app.styles.resources import (
    COLOR_BG_CARD, COLOR_BORDER_DASH, COLOR_ACCENT,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_SECONDARY, COLOR_TEXT_DIM,
    COLOR_SUCCESS, COLOR_ERROR, THUMBNAIL_RADIUS,
)

ALLOWED_VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".flv", ".wmv"}
ALLOWED_IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff"}

def _is_allowed(filepath: str, mode: str) -> bool:
    ext = os.path.splitext(filepath)[1].lower()
    if mode == "target":
        return ext in ALLOWED_VIDEO_EXT | ALLOWED_IMAGE_EXT
    else:
        return ext in ALLOWED_IMAGE_EXT


class DropZone(QWidget):
    """
    现代拖拽上传区域 — 虚线圆角卡片

    mode: "target" → 目标视频/图片
    mode: "source" → 替换人脸图片
    """

    fileChanged = pyqtSignal(str)

    def __init__(self, mode: str = "target", parent=None):
        super().__init__(parent)
        self._mode = mode
        self._file_path: str = ""
        self._thumb_pixmap: QPixmap | None = None
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("dropZone")
        self.setMinimumHeight(150)
        self.setMaximumHeight(220)

        self._build_ui()

    # ── UI ────────────────────────────────────────────
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(6)
        layout.setContentsMargins(16, 12, 16, 12)

        # "+" 图标 (居中大号)
        self._icon_label = QLabel("+")
        self._icon_label.setObjectName("dropIcon")
        self._icon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._icon_label)

        # 缩略图（文件就绪时替换 "+" 图标）
        self._thumb_label = QLabel()
        self._thumb_label.setObjectName("thumbLabel")
        self._thumb_label.setAlignment(Qt.AlignCenter)
        self._thumb_label.setVisible(False)
        layout.addWidget(self._thumb_label)

        # 提示文字
        self._hint_label = QLabel(
            "拖拽目标视频/图片到此处" if self._mode == "target"
            else "拖拽替换人脸图片到此处"
        )
        self._hint_label.setObjectName("dropHint")
        self._hint_label.setAlignment(Qt.AlignCenter)
        self._hint_label.setWordWrap(True)
        layout.addWidget(self._hint_label)

        # 文件名（加载后显示）
        self._file_label = QLabel("")
        self._file_label.setObjectName("dropFileName")
        self._file_label.setAlignment(Qt.AlignCenter)
        self._file_label.setWordWrap(True)
        self._file_label.setVisible(False)
        layout.addWidget(self._file_label)

        # 状态标签
        self._status_label = QLabel("")
        self._status_label.setObjectName("dropSuccess")
        self._status_label.setAlignment(Qt.AlignCenter)
        self._status_label.setVisible(False)
        layout.addWidget(self._status_label)

    # ── 缩略图 ──────────────────────────────────────
    def _load_thumbnail(self, path: str) -> QPixmap | None:
        try:
            ext = os.path.splitext(path)[1].lower()
            is_video = ext in ALLOWED_VIDEO_EXT - ALLOWED_IMAGE_EXT

            if is_video:
                cap = cv2.VideoCapture(path)
                try:
                    if not cap.isOpened():
                        return None
                    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, total // 4))
                    ret, frame = cap.read()
                finally:
                    cap.release()
                if not ret:
                    return None
            else:
                frame = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
                if frame is None:
                    return None

            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w = frame_rgb.shape[:2]
            qimg = QImage(
                frame_rgb.data, w, h,
                frame_rgb.strides[0], QImage.Format_RGB888)
            return QPixmap.fromImage(qimg)
        except Exception:
            return None

    # ── 拖拽事件 ──────────────────────────────────────
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls() and len(event.mimeData().urls()) == 1:
            path = event.mimeData().urls()[0].toLocalFile()
            if _is_allowed(path, self._mode):
                event.acceptProposedAction()
                self.setStyleSheet(
                    "#dropZone {"
                    f"  border: 2px dashed rgba(10,132,255,0.55);"
                    f"  background-color: rgba(28,28,30,0.78);"
                    f"  border-radius: 16px; }}")
                return
        event.ignore()

    def dragLeaveEvent(self, event):
        self._reset_border()

    def dropEvent(self, event: QDropEvent):
        if event.mimeData().hasUrls():
            path = event.mimeData().urls()[0].toLocalFile()
            if _is_allowed(path, self._mode):
                self._set_file(path)
        self._reset_border()

    # ── 点击选择 ──────────────────────────────────────
    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._open_file_dialog()
            event.accept()

    def _open_file_dialog(self):
        if self._mode == "target":
            filters = (
                "视频/图片文件 (*.mp4 *.mov *.avi *.mkv *.webm *.flv *.wmv "
                "*.jpg *.jpeg *.png *.bmp *.webp *.tiff);;所有文件 (*.*)")
        else:
            filters = "图片文件 (*.jpg *.jpeg *.png *.bmp *.webp *.tiff);;所有文件 (*.*)"
        path, _ = QFileDialog.getOpenFileName(self, "选择文件", "", filters)
        if path and _is_allowed(path, self._mode):
            self._set_file(path)

    # ── 内部 ──────────────────────────────────────────
    def _set_file(self, path: str):
        self._file_path = path
        fname = os.path.basename(path)

        # 加载缩略图，替换 "+" 图标
        thumb = self._load_thumbnail(path)
        self._thumb_pixmap = thumb
        if thumb and not thumb.isNull():
            self._update_thumbnail()
            self._thumb_label.setVisible(True)
            self._icon_label.setVisible(False)
        else:
            self._thumb_label.clear()
            self._thumb_label.setVisible(False)
            self._icon_label.setVisible(True)

        self._file_label.setText(fname)
        self._file_label.setVisible(True)
        self._hint_label.setText("点击可重新选择")
        self._status_label.setText("已就绪")
        self._status_label.setVisible(True)
        self.setProperty("hasFile", True)
        self.style().unpolish(self)
        self.style().polish(self)
        self.fileChanged.emit(path)

    def _reset_border(self):
        self.setProperty("hasFile", True if self._file_path else False)
        self.style().unpolish(self)
        self.style().polish(self)

    def resizeEvent(self, event: QResizeEvent):
        super().resizeEvent(event)
        self._update_thumbnail()

    def _update_thumbnail(self):
        if self._thumb_pixmap and not self._thumb_pixmap.isNull():
            self._thumb_label.setPixmap(self._thumb_pixmap.scaled(
                max(1, self.width() - 32), 140,
                Qt.KeepAspectRatio, Qt.SmoothTransformation))

    # ── 公开 ──────────────────────────────────────────
    @property
    def file_path(self) -> str:
        return self._file_path

    def has_file(self) -> bool:
        return bool(self._file_path)

    def reset(self):
        self._file_path = ""
        self._thumb_pixmap = None
        self._thumb_label.clear()
        self._thumb_label.setVisible(False)
        self._icon_label.setVisible(True)
        hint = ("拖拽目标视频/图片到此处" if self._mode == "target"
                else "拖拽替换人脸图片到此处")
        self._hint_label.setText(hint)
        self._file_label.setText("")
        self._file_label.setVisible(False)
        self._status_label.setText("")
        self._status_label.setVisible(False)
        self.setProperty("hasFile", False)
        self.style().unpolish(self)
        self.style().polish(self)
