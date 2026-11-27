"""
毛玻璃面板 (Glassmorphism Panel) — 真正的高斯模糊背景

使用预计算的高斯模糊背景图 + 半透明暗色遮罩 + 细边框，
模拟 iOS/macOS 的亚克力毛玻璃效果。

背景图在启动时由 OpenCV 进行一次高斯模糊（静态），
所有 GlassPanel 共用同一份模糊结果，无实时性能开销。
"""
import cv2
import numpy as np
from PyQt5.QtWidgets import QWidget
from PyQt5.QtCore import Qt, QPoint
from PyQt5.QtGui import QPainter, QPixmap, QImage, QPen, QColor, QBrush
from app.utils.background_cache import scaled_background


def create_blurred_background(bg_path: str, blur_radius: int = 50) -> QPixmap | None:
    """
    对背景图施加高斯模糊，返回模糊后的 QPixmap。
    blur_radius: 模糊半径（像素），越大模糊越强。默认 50 ≈ iOS 毛玻璃强度。
    """
    # cv2.imread 不支持中文路径 → 用 np.fromfile + cv2.imdecode 绕过
    try:
        raw = np.fromfile(bg_path, dtype=np.uint8)
        img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
    except Exception:
        return None

    if img is None:
        return None

    # 高斯模糊：内核大小必须为奇数
    ksize = blur_radius * 2 + 1
    blurred = cv2.GaussianBlur(img, (ksize, ksize), 0)

    # BGR → RGB → QImage → QPixmap
    h, w = blurred.shape[:2]
    rgb = cv2.cvtColor(blurred, cv2.COLOR_BGR2RGB)
    qimg = QImage(rgb.data, w, h, w * 3, QImage.Format_RGB888)
    # 强制拷贝 — 否则 numpy 数组释放后 QImage 数据变为野指针
    return QPixmap.fromImage(qimg.copy())


class GlassPanel(QWidget):
    """
    毛玻璃面板

    在 paintEvent 中绘制：
      1. 模糊背景的对应区域（从 pre-blurred QPixmap 裁切）
      2. 半透明暗色遮罩层（rgba 玻璃色调）
      3. 1px 白色半透明圆角边框（玻璃质感灵魂）

    使用方式：
      panel = GlassPanel(blurred_bg, central_widget)
      panel.set_glass(overlay_alpha=72, border_alpha=30, radius=16)
      layout = QVBoxLayout(panel)
      layout.addWidget(...)   # 所有控件放在 panel 内
    """

    def __init__(self, blurred_bg: QPixmap, central_widget: QWidget,
                 parent=None):
        """
        blurred_bg:    预计算的模糊背景 QPixmap（来自 create_blurred_background）
        central_widget: _CentralPanel 实例（用于计算坐标映射）
        """
        super().__init__(parent)
        self._blurred_bg = blurred_bg
        self._central = central_widget
        self._overlay_alpha = 72    # 暗色遮罩 → ~28% 叠加模糊底
        self._border_alpha = 30     # 玻璃边框 → ~12%
        self._radius = 16           # 圆角 16px

        # 禁用 QSS 背景绘制 — 我们自己在 paintEvent 里画
        self.setAttribute(Qt.WA_StyledBackground, False)

    def set_glass(self, overlay_alpha: int = 72, border_alpha: int = 30,
                  radius: int = 16):
        """调整玻璃外观参数"""
        self._overlay_alpha = overlay_alpha
        self._border_alpha = border_alpha
        self._radius = radius
        self.update()

    # ── 绘制 ──────────────────────────────────────────
    def paintEvent(self, event):
        if not self._blurred_bg or self._blurred_bg.isNull():
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        cw, ch = self._central.width(), self._central.height()

        # ── 1. 缩放模糊背景 — 与 _CentralPanel 保持完全一致的缩放逻辑 ──
        scaled = scaled_background(self._blurred_bg, self._central)
        off_x = (cw - scaled.width()) // 2
        off_y = (ch - scaled.height()) // 2
        pos = self.mapTo(self._central, QPoint(0, 0))
        src_x = pos.x() - off_x
        src_y = pos.y() - off_y

        # 绘制模糊背景的精确裁切区域
        painter.drawPixmap(0, 0, scaled, src_x, src_y,
                           self.width(), self.height())

        # ── 2. 半透明暗色遮罩 — 压暗背景，让文字可读 ──
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(28, 28, 30, self._overlay_alpha))
        painter.drawRoundedRect(self.rect(), self._radius, self._radius)

        # ── 3. 1px 白色半透明玻璃边框 — 质感关键 ──
        pen = QPen(QColor(255, 255, 255, self._border_alpha))
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        # inset 0.5px 让边框居中于 widget 边缘（半像素抗锯齿）
        r = self.rect().adjusted(0, 0, -1, -1)
        painter.drawRoundedRect(r, self._radius, self._radius)

        painter.end()
