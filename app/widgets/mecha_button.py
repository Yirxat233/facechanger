"""
机甲风切角按钮组件
使用 QPainterPath 绘制八边形切角按钮，模拟装甲拼接质感
"""
from PyQt5.QtWidgets import QPushButton
from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtGui import (
    QFont, QPainter, QPainterPath, QPen, QBrush, QColor,
    QLinearGradient,
)

from app.styles.resources import (
    FONT_FAMILY, FONT_SIZE_MEGA_BTN, FONT_SIZE_SMALL,
    CHAMFER_SIZE,
    COLOR_ACCENT_YELLOW, COLOR_ACCENT_RED,
    COLOR_BG_CONTROL, COLOR_BG_PANEL, COLOR_BORDER, COLOR_BORDER_LIGHT,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_DIM,
)

# 切角按钮配色（按 objectName 区分）
BTN_COLORS = {
    # objectName: (bg_normal, bg_hover, bg_pressed, border, text)
    "btnGenerate": (
        "#FFCC00", "#FFDD33", "#E6B800",  # bg: normal/hover/pressed
        "#CC9900",                          # border
        "#1a1a1a",                          # text
    ),
    "btnSmall": (
        "#1E1E1E", "#222222", "#FFCC00",
        "#333333",
        "#FFCC00",
    ),
    "btnAdvancedToggle": (
        "#121212", "#1E1E1E", "#FFCC00",
        "#333333",
        "#FFCC00",
    ),
}


class MechaButton(QPushButton):
    """
    机甲风切角按钮 —— 重写 paintEvent 用 QPainterPath
    绘制八边形（矩形四个角切掉 CHAMFER_SIZE px）

    objectName 决定配色方案：
      - btnGenerate:        机甲黄底 + 黑字（主生成按钮）
      - btnSmall:           暗底 + 黄字（通用小按钮）
      - btnAdvancedToggle:  透明暗底 + 黄字（高级面板切换）
    """

    def __init__(self, text: str = "", object_name: str = "btnGenerate", parent=None):
        super().__init__(text, parent)
        self.setObjectName(object_name)
        self.setCursor(Qt.PointingHandCursor)
        self._hovered = False
        self._chamfer = CHAMFER_SIZE

        if object_name == "btnGenerate":
            self.setFont(QFont(FONT_FAMILY, FONT_SIZE_MEGA_BTN, QFont.Bold))
            self.setMinimumHeight(56)
        else:
            self.setFont(QFont(FONT_FAMILY, FONT_SIZE_SMALL))

    # ── 状态跟踪 ──────────────────────────────────────
    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    # ── 绘制 ──────────────────────────────────────────
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        w, h = self.width(), self.height()
        c = self._chamfer

        # 构建八边形路径
        path = QPainterPath()
        path.moveTo(c, 0)               # 顶边起点（切角后）
        path.lineTo(w - c, 0)           # 顶边
        path.lineTo(w, c)               # 右上切角
        path.lineTo(w, h - c)           # 右边
        path.lineTo(w - c, h)           # 右下切角
        path.lineTo(c, h)               # 底边
        path.lineTo(0, h - c)           # 左下切角
        path.lineTo(0, c)               # 左边
        path.closeSubpath()

        # 获取配色
        obj = self.objectName()
        colors = BTN_COLORS.get(obj, BTN_COLORS["btnSmall"])
        bg_normal, bg_hover, bg_pressed, border_color, text_color = colors

        # 确定当前填充色
        if not self.isEnabled():
            fill = QColor(COLOR_BG_CONTROL)
            text_c = QColor(COLOR_TEXT_DIM)
            border_c = QColor(COLOR_BORDER)
        elif self.isDown():
            fill = QColor(bg_pressed)
            text_c = QColor(text_color)
            if obj == "btnSmall" or obj == "btnAdvancedToggle":
                text_c = QColor("#1a1a1a")
            border_c = QColor(border_color)
        elif self._hovered:
            fill = QColor(bg_hover)
            text_c = QColor(text_color)
            border_c = QColor(COLOR_ACCENT_YELLOW)
        else:
            fill = QColor(bg_normal)
            text_c = QColor(text_color)
            border_c = QColor(border_color)

        # 绘制填充
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(fill))
        painter.drawPath(path)

        # 绘制切角边框（1px）
        pen = QPen(border_c, 1)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)

        # 绘制文字
        painter.setPen(text_c)
        painter.setFont(self.font())
        painter.drawText(self.rect(), Qt.AlignCenter, self.text())

        painter.end()
