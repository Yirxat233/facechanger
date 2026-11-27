"""
多图人脸上传画廊 — 动态三态切换 + 水平滚动缩略图列表
支持单图极简操作与多图 Embedding 融合的无缝兼容
"""
import os
import cv2
import numpy as np
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QStackedWidget, QFileDialog, QSizePolicy,
)
from PyQt5.QtCore import Qt, pyqtSignal, QPoint, QSize
from PyQt5.QtGui import (
    QDragEnterEvent, QDropEvent, QMouseEvent, QPixmap, QImage, QFont,
)

from app.styles.resources import (
    COLOR_BG_CARD, COLOR_BORDER_DASH, COLOR_ACCENT, COLOR_ERROR,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_SECONDARY, COLOR_TEXT_DIM,
    THUMBNAIL_RADIUS,
)

ALLOWED_FACE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff"}

THUMB_W, THUMB_H = 100, 120   # 多图模式缩略图尺寸
THUMB_SINGLE_W = 160           # 单图模式缩略图宽度


def _is_face_image(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in ALLOWED_FACE_EXT


class FaceThumbnail(QWidget):
    """单个面部缩略图 + 右上角 [x] 删除按钮"""
    removeRequested = pyqtSignal(str)  # 发出文件路径

    def __init__(self, path: str, size: int = THUMB_W, parent=None):
        super().__init__(parent)
        self._path = path
        self._size = size
        self.setFixedSize(size + 8, size + 34)
        self.setCursor(Qt.PointingHandCursor)
        self._build(path)

    def _build(self, path: str):
        # 缩略图
        thumb = QLabel()
        thumb.setFixedSize(self._size, self._size)
        thumb.setAlignment(Qt.AlignCenter)
        thumb.setStyleSheet(
            f"background-color: rgba(0,0,0,0.35); "
            f"border: 1px solid rgba(255,255,255,0.12); "
            f"border-radius: {THUMBNAIL_RADIUS}px;")
        pm = self._load_thumb(path)
        if pm:
            thumb.setPixmap(pm.scaled(
                self._size - 8, self._size - 8, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            thumb.setText("🖼")
            thumb.setStyleSheet(
                f"color: rgba(255,255,255,0.2); font-size: 28px; "
                f"background-color: rgba(0,0,0,0.35); "
                f"border: 1px solid rgba(255,255,255,0.12); "
                f"border-radius: {THUMBNAIL_RADIUS}px;")

        # [x] 删除按钮
        btn = QPushButton("✕")
        btn.setFixedSize(18, 18)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(
            f"QPushButton {{ background-color: rgba(0,0,0,0.7); color: {COLOR_ERROR}; "
            f"border: none; border-radius: 9px; font-size: 10px; font-weight: bold; }}"
            f"QPushButton:hover {{ background-color: {COLOR_ERROR}; color: #fff; }}")
        btn.clicked.connect(lambda: self.removeRequested.emit(self._path))

        # 文件名
        name = QLabel(os.path.basename(path))
        name.setAlignment(Qt.AlignCenter)
        name.setStyleSheet(
            f"color: {COLOR_TEXT_SECONDARY}; font-size: 9px; background: transparent;")
        name.setMaximumWidth(self._size + 8)
        name.setWordWrap(False)

        # 布局：按钮叠加在缩略图右上角
        # 使用绝对定位
        container = QWidget()
        container.setFixedSize(self._size + 8, self._size + 8)
        thumb.setParent(container)
        thumb.move(4, 4)
        btn.setParent(container)
        btn.move(self._size - 10, -2)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(2)
        layout.addWidget(container)
        layout.addWidget(name)

    def _load_thumb(self, path: str) -> QPixmap | None:
        try:
            img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
            if img is None: return None
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            h, w = rgb.shape[:2]
            return QPixmap.fromImage(QImage(rgb.data, w, h, w * 3, QImage.Format_RGB888))
        except Exception:
            return None


class FaceGallery(QWidget):
    """
    多图人脸上传画廊 — 三态切换

    信号:
        facesChanged(list[str]) — 图片列表变更时发出

    使用:
        gallery = FaceGallery()
        gallery.facesChanged.connect(on_faces_changed)
        paths = gallery.paths()  # → list[str]
    """

    facesChanged = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._faces: list[str] = []
        self.setAcceptDrops(True)
        self.setMinimumHeight(160)
        self.setMaximumHeight(210)
        self._build_ui()
        self._show_empty()

    def _build_ui(self):
        self._stack = QStackedWidget(self)
        self._stack.setStyleSheet("background: transparent;")

        # ── Page 0: Empty Drop Zone ──
        self._drop_page = QWidget()
        dl = QVBoxLayout(self._drop_page); dl.setAlignment(Qt.AlignCenter); dl.setSpacing(6)
        icon = QLabel("+"); icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet("color: rgba(255,255,255,0.18); font-size: 40px; font-weight: 300; background: transparent;")
        dl.addWidget(icon)
        hint = QLabel("拖拽人脸图片到此处 (可多张)")
        hint.setAlignment(Qt.AlignCenter); hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {COLOR_TEXT_DIM}; font-size: 12px; background: transparent;")
        dl.addWidget(hint)
        self._drop_page.setStyleSheet(
            f"#dropPage {{ background-color: rgba(28,28,30,0.65); "
            f"border: 2px dashed rgba(255,255,255,0.18); "
            f"border-radius: 16px; }}")
        self._drop_page.setObjectName("dropPage")
        self._drop_page.setCursor(Qt.PointingHandCursor)
        self._stack.addWidget(self._drop_page)  # index 0

        # ── Page 1: Gallery (single or multi) ──
        self._gallery_page = QWidget()
        gl = QVBoxLayout(self._gallery_page)
        gl.setContentsMargins(4, 8, 4, 4); gl.setSpacing(6)

        # 水平滚动缩略图区域
        self._scroll = QScrollArea()
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setWidgetResizable(True)
        self._scroll.setMaximumHeight(THUMB_H + 30)
        self._scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }")
        self._thumb_container = QWidget()
        self._thumb_layout = QHBoxLayout(self._thumb_container)
        self._thumb_layout.setContentsMargins(4, 4, 4, 4); self._thumb_layout.setSpacing(8)
        self._thumb_layout.addStretch()
        self._scroll.setWidget(self._thumb_container)
        gl.addWidget(self._scroll)

        # [+] 添加更多按钮
        btn_row = QHBoxLayout(); btn_row.setContentsMargins(0, 0, 0, 0)
        self._btn_add = QPushButton("+ 添加更多角度（可选）")
        self._btn_add.setObjectName("btnAddMore")
        self._btn_add.setCursor(Qt.PointingHandCursor)
        self._btn_add.setStyleSheet(
            f"QPushButton {{ background: rgba(255,255,255,0.04); color: #FFFFFF; "
            f"border: 1px dashed rgba(255,255,255,0.25); border-radius: 10px; "
            f"padding: 5px 14px; font-size: 10px; }}"
            f"QPushButton:hover {{ background: rgba(10,132,255,0.12); "
            f"border-color: rgba(10,132,255,0.6); color: #FFFFFF; }}")
        self._btn_add.clicked.connect(self._on_add_more)
        btn_row.addWidget(self._btn_add)
        btn_row.addStretch()
        gl.addLayout(btn_row)

        self._gallery_page.setStyleSheet(
            f"#galleryPage {{ background-color: rgba(28,28,30,0.65); "
            f"border: 1px solid rgba(255,255,255,0.12); border-radius: 16px; }}")
        self._gallery_page.setObjectName("galleryPage")
        self._stack.addWidget(self._gallery_page)  # index 1

        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(self._stack)

    # ── 状态切换 ────────────────────────────────────
    def _show_empty(self):
        self._stack.setCurrentIndex(0)

    def _show_gallery(self):
        self._stack.setCurrentIndex(1)

    # ── 重建缩略图列表 ──────────────────────────────
    def _rebuild_thumbnails(self):
        # 清除旧缩略图（保留 stretch）
        while self._thumb_layout.count() > 1:
            item = self._thumb_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        # 添加新缩略图
        size = THUMB_SINGLE_W if len(self._faces) == 1 else THUMB_W
        for path in self._faces:
            ft = FaceThumbnail(path, size)
            ft.removeRequested.connect(self._remove_face)
            self._thumb_layout.insertWidget(self._thumb_layout.count() - 1, ft)
        # 更新 [+] 按钮文字
        self._btn_add.setText(
            "+ 添加更多角度（可选）" if len(self._faces) == 1
            else "+ 继续添加")

    # ── 添加/删除 ───────────────────────────────────
    def _add_face(self, path: str):
        if path not in self._faces:
            self._faces.append(path)
            self._show_gallery()
            self._rebuild_thumbnails()
            self.facesChanged.emit(self._faces)

    def _remove_face(self, path: str):
        if path in self._faces:
            self._faces.remove(path)
            if not self._faces:
                self._show_empty()
                # 清理缩略图
                while self._thumb_layout.count() > 1:
                    item = self._thumb_layout.takeAt(0)
                    if item.widget():
                        item.widget().deleteLater()
            else:
                self._rebuild_thumbnails()
            self.facesChanged.emit(self._faces)

    def _on_add_more(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择人脸图片", "",
            "图片文件 (*.jpg *.jpeg *.png *.bmp *.webp *.tiff);;所有文件 (*.*)")
        for f in files:
            if _is_face_image(f):
                self._add_face(f)

    # ── 拖拽事件 ────────────────────────────────────
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if _is_face_image(url.toLocalFile()):
                    event.acceptProposedAction()
                    # 高亮效果
                    if self._stack.currentIndex() == 0:
                        self._drop_page.setStyleSheet(
                            f"#dropPage {{ background-color: rgba(28,28,30,0.78); "
                            f"border: 2px dashed rgba(10,132,255,0.55); "
                            f"border-radius: 16px; }}")
                    return
        event.ignore()

    def dragLeaveEvent(self, event):
        self._drop_page.setStyleSheet(
            f"#dropPage {{ background-color: rgba(28,28,30,0.65); "
            f"border: 2px dashed rgba(255,255,255,0.18); border-radius: 16px; }}")

    def dropEvent(self, event: QDropEvent):
        self._drop_page.setStyleSheet(
            f"#dropPage {{ background-color: rgba(28,28,30,0.65); "
            f"border: 2px dashed rgba(255,255,255,0.18); border-radius: 16px; }}")
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                f = url.toLocalFile()
                if _is_face_image(f):
                    self._add_face(f)

    # ── 点击（空态时触发文件选择）──────────────────
    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and self._stack.currentIndex() == 0:
            files, _ = QFileDialog.getOpenFileNames(
                self, "选择人脸图片", "",
                "图片文件 (*.jpg *.jpeg *.png *.bmp *.webp *.tiff);;所有文件 (*.*)")
            for f in files:
                if _is_face_image(f):
                    self._add_face(f)
            event.accept()
        else:
            super().mousePressEvent(event)

    # ── 公开 API ────────────────────────────────────
    def paths(self) -> list[str]:
        return self._faces.copy()

    def has_faces(self) -> bool:
        return len(self._faces) > 0

    def reset(self):
        self._faces.clear()
        while self._thumb_layout.count() > 1:
            item = self._thumb_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._show_empty()
        self.facesChanged.emit([])
