"""
可折叠高级参数面板 — 小白化参数矩阵 · 现代暗黑风格

四组参数：
  1. 基础换脸与修复 (Processors)
  2. 脸型与特征控制 (Face Swapper Tweaks)  ← 新增
  3. 边缘与防穿模 (Masking Control)
  4. 瘦脸/胖脸微调 (Mask Padding)  ← 扩展
"""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QComboBox, QSlider, QCheckBox, QGroupBox, QSpinBox,
)
from PyQt5.QtCore import Qt, QPropertyAnimation, QEasingCurve

from app.styles.resources import (
    COLOR_ACCENT, COLOR_TEXT_PRIMARY, COLOR_TEXT_SECONDARY, COLOR_TEXT_DIM,
    FONT_SIZE_TITLE, FONT_SIZE_BODY, FONT_SIZE_SMALL,
    ADVANCED_PANEL_H, MAX_CPU_CORES,
)

# ── 选项映射 ────────────────────────────────────────────
COLOR_MATCH_OPTIONS = {
    "None (关闭)": "", "Basic (基础)": "basic", "Advanced (高级)": "advanced",
}
FACE_DETECTOR_OPTIONS = {
    "RetinaFace (推荐)": "retinaface", "YOLOv5-Face": "yolo_face", "SCRFD": "scrfd",
}
FACE_RECOGNIZER_OPTIONS = {
    "Large-Small (从大到小)": "large-small", "Small-Large (从小到大)": "small-large",
    "Left-Right (从左至右)": "left-right", "Top-Bottom (从上至下)": "top-bottom",
}
ENHANCER_MODEL_OPTIONS = {
    "GFPGAN 1.4 (推荐)": "gfpgan_1.4",
    "CodeFormer": "codeformer",
    "RestoreFormer++": "restoreformer_plus_plus",
}


class AdvancedPanel(QWidget):
    """可折叠高级参数面板（小白化参数矩阵）"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("advancedPanel")
        self._expanded = False
        self._animation = None
        self._build_ui()
        self._collapsed_height = 0
        self._expanded_height = ADVANCED_PANEL_H
        self.setMaximumHeight(0)
        self.setVisible(False)

    def _build_ui(self):
        L = QVBoxLayout(self)
        L.setContentsMargins(15, 15, 15, 12)
        L.setSpacing(10)

        L.addWidget(self._title("高级参数"))

        # ═══════════════════════════════════════════════════
        # 1. 基础换脸与修复 (Processors)
        # ═══════════════════════════════════════════════════
        L.addWidget(self._section("1. 基础换脸与修复"))

        # → 高清修复开关
        self._chk_enhancer = QCheckBox("开启高清修复 (Face Enhancer)")
        self._chk_enhancer.setChecked(False)
        L.addWidget(self._chk_enhancer)
        L.addWidget(self._subtext("让模糊的五官变得像打了光一样清晰，必开。"))

        # → 修复融合度滑块
        self._slider_enh_blend = QSlider(Qt.Horizontal)
        self._slider_enh_blend.setRange(0, 100); self._slider_enh_blend.setValue(50)
        self._slider_enh_blend.setSingleStep(5); self._slider_enh_blend.setPageStep(10)
        self._val_enh_blend = self._v("50%")
        self._slider_enh_blend.valueChanged.connect(
            lambda v: self._val_enh_blend.setText(f"{v}%"))
        row = QHBoxLayout(); row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self._lbl("修复融合度")); row.addWidget(self._slider_enh_blend)
        row.addWidget(self._val_enh_blend)
        L.addLayout(row)
        L.addWidget(self._subtext(
            "数值越高越清晰但越像假人网红；数值越低越自然、越保留本人真实特征。建议 40%-60%。"))

        # → 修复模型选择
        L.addLayout(self._combo_row("修复模型", self._c("_combo_enh_model", ENHANCER_MODEL_OPTIONS, 0)))

        L.addSpacing(4)

        # ═══════════════════════════════════════════════════
        # 2. 脸型与特征控制 (Face Swapper Tweaks) — 新增
        # ═══════════════════════════════════════════════════
        L.addWidget(self._section("2. 脸型与特征控制"))

        # → 特征覆盖权重 (Face Swapper Weight)  [0.0 – 1.0, 步进 0.05]
        self._slider_face_weight = QSlider(Qt.Horizontal)
        self._slider_face_weight.setRange(0, 20)          # 20 × 0.05 = 1.0
        self._slider_face_weight.setValue(10)              # 默认 0.5
        self._slider_face_weight.setSingleStep(1)
        self._slider_face_weight.setPageStep(2)
        self._val_face_weight = self._v("0.50")
        self._slider_face_weight.valueChanged.connect(
            lambda v: self._val_face_weight.setText(f"{v*0.05:.2f}"))
        row2 = QHBoxLayout(); row2.setContentsMargins(0, 0, 0, 0)
        row2.addWidget(self._lbl("特征覆盖权重")); row2.addWidget(self._slider_face_weight)
        row2.addWidget(self._val_face_weight)
        L.addLayout(row2)
        L.addWidget(self._subtext(
            "解决【换完后脸型不像自己】的问题。拉高此值，AI 会更强硬地保留你原本的面部比例。"))

        L.addSpacing(4)

        # ═══════════════════════════════════════════════════
        # 3. 边缘与防穿模 (Masking Control)
        # ═══════════════════════════════════════════════════
        L.addWidget(self._section("3. 边缘与防穿模"))

        # → 智能防遮挡 (Occlusion Mask)
        self._chk_occlusion = QCheckBox("智能防遮挡 (Occlusion Mask)")
        self._chk_occlusion.setChecked(True)
        L.addWidget(self._chk_occlusion)
        L.addWidget(self._subtext(
            "如果原视频有人手、话筒或杯子挡住了脸，请务必打开，防止新脸贴在障碍物上（防穿模）。"))

        # → 边缘平滑过渡 (Mask Blur)
        self._slider_mask_blur = QSlider(Qt.Horizontal)
        self._slider_mask_blur.setRange(0, 100); self._slider_mask_blur.setValue(30)
        self._slider_mask_blur.setSingleStep(5); self._slider_mask_blur.setPageStep(10)
        self._val_mask_blur = self._v("0.30")
        self._slider_mask_blur.valueChanged.connect(
            lambda v: self._val_mask_blur.setText(f"{round(v / 5) * 0.05:.2f}"))
        row3 = QHBoxLayout(); row3.setContentsMargins(0, 0, 0, 0)
        row3.addWidget(self._lbl("边缘平滑过渡")); row3.addWidget(self._slider_mask_blur)
        row3.addWidget(self._val_mask_blur)
        L.addLayout(row3)
        L.addWidget(self._subtext(
            "消除脸部边缘那条生硬的切割线，让新脸完美融入背景脖子。"))

        L.addSpacing(4)

        # ═══════════════════════════════════════════════════
        # 4. 瘦脸/胖脸微调 (Mask Padding) — 重点扩充
        # ═══════════════════════════════════════════════════
        L.addWidget(self._section("4. 瘦脸／胖脸微调"))

        pad_row = QHBoxLayout(); pad_row.setContentsMargins(0, 0, 0, 0); pad_row.setSpacing(6)
        pad_lbl = QLabel("裁剪边距"); pad_lbl.setObjectName("advLabel"); pad_row.addWidget(pad_lbl)
        for name in ["上", "下", "左", "右"]:
            lb = QLabel(name)
            lb.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-size: {FONT_SIZE_SMALL}px;")
            pad_row.addWidget(lb)
            sb = QSpinBox(); sb.setRange(0, 100); sb.setValue(0)
            setattr(self, f"_spin_pad_{name}", sb)
            pad_row.addWidget(sb)
        pad_row.addStretch()
        L.addLayout(pad_row)
        L.addWidget(self._subtext(
            "遇到脸型过宽或过窄时使用。调大【左/右】可以切掉多余的脸颊；调大【上】可以露出原视频的刘海。"))

        L.addSpacing(8)

        # ═══════════════════════════════════════════════════
        # 高级选项（检测器 / 识别 / 性能 / 遮罩细节）
        # ═══════════════════════════════════════════════════
        L.addWidget(self._section("▸ 高级选项"))

        # 处理器选择
        proc_row = QHBoxLayout(); proc_row.setContentsMargins(0, 0, 0, 0); proc_row.setSpacing(16)
        self._chk_swapper = QCheckBox("Face Swapper (换脸)")
        self._chk_swapper.setChecked(True); self._chk_swapper.setEnabled(False)
        proc_row.addWidget(self._chk_swapper)
        self._chk_frame_enh = QCheckBox("Frame Enhancer (全幅修复)")
        proc_row.addWidget(self._chk_frame_enh)
        proc_row.addStretch()
        L.addLayout(proc_row)

        # 肤色融合 / 检测器 / 识别方向
        color_combo = self._c("_combo_color", COLOR_MATCH_OPTIONS, 0)
        color_combo.setEnabled(False)
        color_combo.setToolTip("当前 FaceFusion 引擎尚未接入肤色融合")
        L.addLayout(self._combo_row("肤色融合（暂不支持）", color_combo))
        L.addLayout(self._combo_row("人脸检测器", self._c("_combo_detector", FACE_DETECTOR_OPTIONS, 0)))
        L.addLayout(self._combo_row("识别方向", self._c("_combo_recognizer", FACE_RECOGNIZER_OPTIONS, 0)))

        # 相似度阈值
        self._slider_face_dist = QSlider(Qt.Horizontal)
        self._slider_face_dist.setRange(0, 20); self._slider_face_dist.setValue(12)
        self._slider_face_dist.setSingleStep(1); self._slider_face_dist.setPageStep(2)
        self._val_face_dist = self._v("0.60")
        self._slider_face_dist.valueChanged.connect(
            lambda v: self._val_face_dist.setText(f"{v*0.05:.2f}"))
        rd = QHBoxLayout(); rd.setContentsMargins(0, 0, 0, 0)
        rd.addWidget(self._lbl("相似度阈值")); rd.addWidget(self._slider_face_dist)
        rd.addWidget(self._val_face_dist)
        L.addLayout(rd)

        # 性能
        self._slider_threads = QSlider(Qt.Horizontal)
        self._slider_threads.setRange(1, MAX_CPU_CORES)
        self._slider_threads.setValue(min(4, MAX_CPU_CORES))
        self._slider_threads.setSingleStep(1); self._slider_threads.setPageStep(2)
        self._val_threads = self._v(str(min(4, MAX_CPU_CORES)))
        self._slider_threads.valueChanged.connect(lambda v: self._val_threads.setText(str(v)))
        rt = QHBoxLayout(); rt.setContentsMargins(0, 0, 0, 0)
        rt.addWidget(self._lbl("执行线程数")); rt.addWidget(self._slider_threads)
        rt.addWidget(self._val_threads)
        L.addLayout(rt)

        self._slider_memory = QSlider(Qt.Horizontal)
        self._slider_memory.setRange(10, 100); self._slider_memory.setValue(80)
        self._slider_memory.setSingleStep(5); self._slider_memory.setPageStep(10)
        self._val_memory = self._v("80%")
        self._slider_memory.valueChanged.connect(lambda v: self._val_memory.setText(f"{v}%"))
        rm = QHBoxLayout(); rm.setContentsMargins(0, 0, 0, 0)
        self._slider_memory.setToolTip("降低资源预算会减少并行处理线程，不能保证显存占用的硬上限")
        rm.addWidget(self._lbl("资源预算")); rm.addWidget(self._slider_memory)
        rm.addWidget(self._val_memory)
        L.addLayout(rm)

        # 遮罩类型（详细）
        mask_row = QHBoxLayout(); mask_row.setContentsMargins(0, 0, 0, 0); mask_row.setSpacing(12)
        mask_lbl = QLabel("遮罩类型"); mask_lbl.setObjectName("advLabel"); mask_row.addWidget(mask_lbl)
        self._chk_mask_box = QCheckBox("Box"); self._chk_mask_box.setChecked(True)
        mask_row.addWidget(self._chk_mask_box)
        self._chk_mask_reg = QCheckBox("Region"); self._chk_mask_reg.setChecked(True)
        mask_row.addWidget(self._chk_mask_reg)
        mask_row.addStretch()
        L.addLayout(mask_row)

        L.addStretch()

    # ── 辅助构建方法 ──────────────────────────────────
    def _title(self, text):
        """面板主标题 — 白色加粗"""
        lb = QLabel(text)
        lb.setStyleSheet(
            f"color: {COLOR_TEXT_PRIMARY}; font-size: {FONT_SIZE_TITLE}px; "
            f"font-weight: bold; letter-spacing: 1px;")
        return lb

    def _section(self, text):
        """分组标题 — Apple Blue，醒目"""
        lb = QLabel(text)
        lb.setStyleSheet(
            f"color: {COLOR_ACCENT}; font-size: {FONT_SIZE_BODY}px; "
            f"font-weight: bold; padding-top: 4px;")
        return lb

    def _subtext(self, text):
        """控件下方白话说明文字 — #B0B0B0"""
        lb = QLabel(text)
        lb.setWordWrap(True)
        lb.setStyleSheet(
            f"color: {COLOR_TEXT_DIM}; font-size: {FONT_SIZE_SMALL}px; "
            f"padding-left: 4px; padding-bottom: 2px;")
        return lb

    def _lbl(self, text):
        lb = QLabel(text); lb.setObjectName("advLabel"); return lb

    def _v(self, text):
        lb = QLabel(text); lb.setObjectName("advValue"); lb.setMinimumWidth(36)
        lb.setAlignment(Qt.AlignRight | Qt.AlignVCenter); return lb

    def _combo_row(self, label, combo):
        row = QHBoxLayout(); row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self._lbl(label)); row.addWidget(combo); row.addStretch()
        return row

    def _c(self, attr, opts, default_idx):
        """创建 QComboBox 并绑定到 self.{attr}"""
        combo = QComboBox()
        combo.addItems(list(opts.keys())); combo.setCurrentIndex(default_idx)
        setattr(self, attr, combo)
        return combo

    # ── 动画 ────────────────────────────────────────────
    def toggle(self):
        self._expand() if not self._expanded else self._collapse()

    def _expand(self):
        self._expanded = True; self.setVisible(True)
        self._animate(0, self._expanded_height)

    def _collapse(self):
        self._expanded = False
        self._animate(self._expanded_height, 0)

    def _animate(self, start, end):
        if self._animation and self._animation.state() == QPropertyAnimation.Running:
            self._animation.stop()
        self._animation = QPropertyAnimation(self, b"maximumHeight")
        self._animation.setDuration(300)
        self._animation.setStartValue(start); self._animation.setEndValue(end)
        self._animation.setEasingCurve(QEasingCurve.OutCubic)
        if end == 0:
            self._animation.finished.connect(lambda: self.setVisible(False))
        self._animation.start()

    def is_expanded(self) -> bool:
        return self._expanded

    # ── 取值 ────────────────────────────────────────────
    def values(self) -> dict:
        # 遮罩类型 — occlusion 由独立开关控制
        mask_types = []
        if self._chk_mask_box.isChecked(): mask_types.append("box")
        if self._chk_occlusion.isChecked(): mask_types.append("occlusion")
        if self._chk_mask_reg.isChecked(): mask_types.append("region")
        mask_types_str = " ".join(mask_types) if mask_types else "box occlusion region"

        return {
            # 处理器
            "use_face_swapper": self._chk_swapper.isChecked(),
            "use_face_enhancer": self._chk_enhancer.isChecked(),
            "use_frame_enhancer": self._chk_frame_enh.isChecked(),
            # 肤色融合
            "color_match": COLOR_MATCH_OPTIONS.get(self._combo_color.currentText(), ""),
            # 人脸检测 & 识别
            "face_detector_model": FACE_DETECTOR_OPTIONS.get(
                self._combo_detector.currentText(), "retinaface"),
            "face_selector_order": FACE_RECOGNIZER_OPTIONS.get(
                self._combo_recognizer.currentText(), "large-small"),
            # 身份保真度
            "enhancer_model": ENHANCER_MODEL_OPTIONS.get(
                self._combo_enh_model.currentText(), "gfpgan_1.4"),
            "enhancer_blend": self._slider_enh_blend.value(),
            "face_swapper_weight": self._slider_face_weight.value() * 0.05,
            "reference_face_distance": self._slider_face_dist.value() * 0.05,
            # 性能
            "execution_thread_count": self._slider_threads.value(),
            "max_memory": self._slider_memory.value(),
            # 遮罩
            "mask_types": mask_types_str,
            "mask_blur": self._slider_mask_blur.value() / 100.0,
            "mask_padding_top": self._spin_pad_上.value(),
            "mask_padding_bottom": self._spin_pad_下.value(),
            "mask_padding_left": self._spin_pad_左.value(),
            "mask_padding_right": self._spin_pad_右.value(),
        }
