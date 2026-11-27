"""
实时缩略图控件 — 处理过程中以 ~2fps 显示当前帧 · 现代暗黑风格
"""
from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap

from app.styles.resources import (
    LIVE_THUMB_SIZE, LIVE_THUMB_H, THUMBNAIL_RADIUS,
    COLOR_ACCENT, COLOR_ERROR, COLOR_TEXT_DIM, COLOR_PREVIEW_BG,
)


class LiveThumbnailWidget(QWidget):
    """实时缩略图 (120×80) — 处理过程中右下角显示当前帧"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("liveThumb")
        self.setFixedSize(LIVE_THUMB_SIZE + 16, LIVE_THUMB_H + 18)
        self._active = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._image_label = QLabel()
        self._image_label.setObjectName("liveThumbImage")
        self._image_label.setAlignment(Qt.AlignCenter)
        self._image_label.setFixedSize(LIVE_THUMB_SIZE, LIVE_THUMB_H)
        self._image_label.setScaledContents(True)
        self._image_label.setStyleSheet(
            f"background-color: rgba(0,0,0,0.35); "
            f"border: 1px solid rgba(10,132,255,0.35); "
            f"border-radius: {THUMBNAIL_RADIUS}px;"
        )
        layout.addWidget(self._image_label)

        self._badge = QLabel("● LIVE")
        self._badge.setObjectName("liveBadge")
        self._badge.setAlignment(Qt.AlignRight | Qt.AlignTop)
        self._badge.setStyleSheet(
            f"color: {COLOR_ERROR}; font-size: 8px; "
            f"font-weight: 600; padding: 0px 5px; "
            f"background-color: rgba(0,0,0,0.65); "
            f"border-radius: 4px;"
        )
        self._badge.setVisible(False)
        layout.addWidget(self._badge)

        self.clear()

    def set_pixmap(self, pm: QPixmap):
        if pm and not pm.isNull():
            scaled = pm.scaled(
                LIVE_THUMB_SIZE, LIVE_THUMB_H,
                Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self._image_label.setPixmap(scaled)
            self._badge.setVisible(True)
            self._active = True
            self._image_label.setStyleSheet(
                f"background-color: rgba(0,0,0,0.35); "
                f"border: 1px solid rgba(10,132,255,0.45); "
                f"border-radius: {THUMBNAIL_RADIUS}px;"
            )

    def clear(self):
        self._image_label.setText("预览")
        self._image_label.setStyleSheet(
            f"color: rgba(255,255,255,0.25); font-size: 11px; "
            f"background-color: rgba(0,0,0,0.2); "
            f"border: 1px dashed rgba(255,255,255,0.08); "
            f"border-radius: {THUMBNAIL_RADIUS}px;"
        )
        self._badge.setVisible(False)
        self._active = False

    def is_active(self) -> bool:
        return self._active
