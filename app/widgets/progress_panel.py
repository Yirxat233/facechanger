"""
分步状态栏 — 4 步处理进度 + 实时缩略图 · 现代暗黑风格
"""
from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QProgressBar,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap

from app.styles.resources import (
    COLOR_SUCCESS, COLOR_ACCENT, COLOR_ERROR,
    COLOR_TEXT_DIM, COLOR_TEXT_PRIMARY, COLOR_TEXT_SECONDARY,
    COLOR_BG_CARD, COLOR_PROGRESS_CHUNK, COLOR_PROGRESS_BG,
)
from app.widgets.live_thumbnail import LiveThumbnailWidget

# 步骤定义
STEP_AUDIO   = 0
STEP_DECOMP  = 1
STEP_SWAP    = 2
STEP_PACKAGE = 3

STEPS = [
    (STEP_AUDIO,   "提取音频",      "🎵"),
    (STEP_DECOMP,  "拆解视频帧",    "📦"),
    (STEP_SWAP,    "逐帧换脸合成",  "🔄"),
    (STEP_PACKAGE, "封装输出视频",  "💾"),
]

STATE_STYLES = {
    "pending": ("rgba(255,255,255,0.25)", "○"),
    "active":  (COLOR_ACCENT, "●"),
    "done":    (COLOR_SUCCESS, "✓"),
    "error":   (COLOR_ERROR, "✗"),
}


class StepBlock(QWidget):
    """单个步骤块"""

    def __init__(self, step_id: int, name: str, emoji: str, parent=None):
        super().__init__(parent)
        self._step_id = step_id
        self._name = name
        self.setObjectName("stepBlock")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignCenter)

        self._icon_label = QLabel("○")
        self._icon_label.setObjectName("stepIcon")
        self._icon_label.setAlignment(Qt.AlignCenter)
        self._icon_label.setStyleSheet(
            f"color: rgba(255,255,255,0.3); font-size: 16px; min-width: 24px;")
        layout.addWidget(self._icon_label)

        self._name_label = QLabel(name)
        self._name_label.setObjectName("stepName")
        self._name_label.setAlignment(Qt.AlignCenter)
        self._name_label.setStyleSheet(
            f"color: rgba(255,255,255,0.3); font-size: 10px;")
        layout.addWidget(self._name_label)

        self._sub_bar = QProgressBar()
        self._sub_bar.setObjectName("stepSubBar")
        self._sub_bar.setRange(0, 100)
        self._sub_bar.setValue(0)
        self._sub_bar.setVisible(False)
        self._sub_bar.setMaximumHeight(3)
        self._sub_bar.setMinimumHeight(3)
        layout.addWidget(self._sub_bar)

    def set_state(self, state: str, percent: int = 0):
        color, icon = STATE_STYLES.get(state, (COLOR_TEXT_DIM, "○"))
        self._icon_label.setText(icon)
        self._icon_label.setStyleSheet(
            f"color: {color}; font-size: 16px; min-width: 24px;")
        self._name_label.setStyleSheet(f"color: {color}; font-size: 10px;")

        if state == "active" and percent > 0:
            self._sub_bar.setVisible(True)
            self._sub_bar.setValue(percent)
        elif state == "done":
            self._sub_bar.setVisible(True)
            self._sub_bar.setValue(100)
        else:
            self._sub_bar.setVisible(False)
            self._sub_bar.setValue(0)


class ProgressPanel(QWidget):
    """
    分步进度面板 — 4 步横向排列 + 实时缩略图。
    向后兼容旧 API (set_progress / show_finished / show_error / reset)。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("stepProgress")
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(8)

        self._status_label = QLabel("就绪")
        self._status_label.setObjectName("globalStatus")
        self._status_label.setAlignment(Qt.AlignCenter)
        root.addWidget(self._status_label)

        steps_row = QHBoxLayout()
        steps_row.setContentsMargins(0, 0, 0, 0)
        steps_row.setSpacing(4)

        self._step_blocks: list[StepBlock] = []
        for step_id, name, emoji in STEPS:
            block = StepBlock(step_id, name, emoji)
            self._step_blocks.append(block)
            steps_row.addWidget(block)

        self._live_thumb = LiveThumbnailWidget()
        steps_row.addWidget(self._live_thumb)

        root.addLayout(steps_row)

        self._result_label = QLabel("")
        self._result_label.setObjectName("resultText")
        self._result_label.setAlignment(Qt.AlignCenter)
        self._result_label.setWordWrap(True)
        self._result_label.setVisible(False)
        root.addWidget(self._result_label)

    # ── 新 API ──────────────────────────────────────
    def set_step(self, index: int, state: str, percent: int = 0):
        if 0 <= index < len(self._step_blocks):
            self._step_blocks[index].set_state(state, percent)

    def set_live_thumbnail(self, pm: QPixmap):
        self._live_thumb.set_pixmap(pm)

    def set_global_status(self, text: str):
        self._status_label.setText(text)

    # ── 向后兼容 API ─────────────────────────────────
    def set_progress(self, percent: int, status: str):
        self._status_label.setText(status)

    def show_finished(self, output_path: str):
        for block in self._step_blocks:
            block.set_state("done", 100)
        self._status_label.setText("完成")
        self._live_thumb.clear()
        self._result_label.setVisible(True)
        self._result_label.setStyleSheet(
            f"color: {COLOR_SUCCESS}; font-size: 12px; font-weight: 500;")
        self._result_label.setText(f"✓ 生成完毕\n{output_path}")

    def show_error(self, error_msg: str):
        self._status_label.setText("出错")
        self._live_thumb.clear()
        self._result_label.setVisible(True)
        self._result_label.setStyleSheet(
            f"color: {COLOR_ERROR}; font-size: 12px; font-weight: 500;")
        self._result_label.setText(f"✗ 处理失败\n{error_msg}")

    def reset(self):
        for block in self._step_blocks:
            block.set_state("pending")
        self._status_label.setText("就绪")
        self._live_thumb.clear()
        self._result_label.setText("")
        self._result_label.setVisible(False)
