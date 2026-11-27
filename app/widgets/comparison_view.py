"""
Before/After 对比预览面板 — 双栏并排 · 现代暗黑风格
"""
from PyQt5.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QSizePolicy
from PyQt5.QtCore import Qt, QEvent
from PyQt5.QtGui import QPixmap

from app.styles.resources import (
    COLOR_ACCENT, COLOR_TEXT_DIM, COLOR_TEXT_SECONDARY,
    COLOR_PREVIEW_BG, COLOR_PREVIEW_BORDER, COLOR_BORDER,
    THUMBNAIL_RADIUS,
)


class ComparisonView(QWidget):
    """并排 Before / After 预览"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("comparisonView")
        self._before_pixmap: QPixmap | None = None
        self._after_pixmap: QPixmap | None = None
        self._build_ui()

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # ── Before ──
        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(6)

        left_header = QLabel("原始素材")
        left_header.setAlignment(Qt.AlignCenter)
        left_header.setStyleSheet(
            f"color: {COLOR_TEXT_SECONDARY}; font-size: 10px; "
            f"font-weight: 500; letter-spacing: 1px;"
        )
        left.addWidget(left_header)

        self._before_label = QLabel()
        self._before_label.setObjectName("previewImage")
        self._before_label.setAlignment(Qt.AlignCenter)
        self._before_label.setMinimumSize(280, 220)
        self._before_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self._show_placeholder(self._before_label, "等待上传素材...")
        left.addWidget(self._before_label)

        root.addLayout(left)

        # ── 分割 ──
        div = QLabel("")
        div.setFixedWidth(1)
        div.setStyleSheet(f"background-color: rgba(255,255,255,0.1); border-radius: 1px;")
        root.addWidget(div)

        # ── After ──
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(6)

        right_header = QLabel("换脸预览")
        right_header.setAlignment(Qt.AlignCenter)
        right_header.setStyleSheet(
            f"color: {COLOR_ACCENT}; font-size: 10px; "
            f"font-weight: 500; letter-spacing: 1px;"
        )
        right.addWidget(right_header)

        self._after_label = QLabel()
        self._after_label.setObjectName("previewImage")
        self._after_label.setAlignment(Qt.AlignCenter)
        self._after_label.setMinimumSize(280, 220)
        self._after_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self._show_placeholder(self._after_label, "点击 [单帧预览] 生成结果")
        right.addWidget(self._after_label)

        root.addLayout(right)
        self._before_label.installEventFilter(self)
        self._after_label.installEventFilter(self)

    # ── API ────────────────────────────────────────
    def set_before(self, pixmap: QPixmap):
        if pixmap and not pixmap.isNull():
            self._before_pixmap = QPixmap(pixmap)
            self._before_label.setStyleSheet(
                f"background-color: rgba(0,0,0,0.3); "
                f"border: 1px solid rgba(255,255,255,0.1); "
                f"border-radius: {THUMBNAIL_RADIUS}px; padding: 4px;"
            )
            self._update_preview(self._before_label, self._before_pixmap)
        else:
            self._before_pixmap = None
            self._show_placeholder(self._before_label, "等待上传素材...")

    def set_after(self, pixmap: QPixmap):
        if pixmap and not pixmap.isNull():
            self._after_pixmap = QPixmap(pixmap)
            self._after_label.setStyleSheet(
                f"background-color: rgba(0,0,0,0.3); "
                f"border: 1px solid rgba(10,132,255,0.35); "
                f"border-radius: {THUMBNAIL_RADIUS}px; padding: 4px;"
            )
            self._update_preview(self._after_label, self._after_pixmap)
        else:
            self._after_pixmap = None
            self._show_placeholder(self._after_label, "点击 [单帧预览] 生成结果")

    def set_before_path(self, path: str):
        self.set_before(QPixmap(path))

    def set_after_path(self, path: str):
        self.set_after(QPixmap(path))

    def clear(self):
        self._before_pixmap = None
        self._after_pixmap = None
        self._show_placeholder(self._before_label, "等待上传素材...")
        self._show_placeholder(self._after_label, "点击 [单帧预览] 生成结果")

    def has_image(self) -> bool:
        return self._after_pixmap is not None and not self._after_pixmap.isNull()

    def _update_preview(self, label: QLabel, pixmap: QPixmap):
        label.setPixmap(pixmap.scaled(
            label.contentsRect().size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Resize:
            if watched is self._before_label and self._before_pixmap is not None:
                self._update_preview(self._before_label, self._before_pixmap)
            elif watched is self._after_label and self._after_pixmap is not None:
                self._update_preview(self._after_label, self._after_pixmap)
        return super().eventFilter(watched, event)

    def _show_placeholder(self, label: QLabel, text: str):
        label.clear()
        label.setText(text)
        label.setStyleSheet(
            f"color: rgba(255,255,255,0.35); font-size: 12px; "
            f"background-color: rgba(0,0,0,0.2); "
            f"border: 1px dashed rgba(255,255,255,0.1); "
            f"border-radius: {THUMBNAIL_RADIUS}px; padding: 8px;"
        )
