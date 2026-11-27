"""
后台工作线程 — 将 AI 运算放入 QThread，绝不阻塞主 GUI 线程
"""
import os
import tempfile
import threading
from pathlib import Path
from PyQt5.QtCore import QThread, pyqtSignal
import cv2

from engine.pipeline import FaceFusionPipeline, ProcessingCancelled


class FaceSwapWorker(QThread):
    """
    换脸工作线程 · 完整 R&D 参数

    信号:
        progress(percent, status)
        result_ready(output_path)
        cancelled()
        error(error_message)
        preview_ready(image_path)
        frame_progress(cur, total)
        step_changed(index, state, pct)
    """

    progress = pyqtSignal(int, str)
    result_ready = pyqtSignal(str)
    cancelled = pyqtSignal()
    error    = pyqtSignal(str)
    preview_ready = pyqtSignal(str)
    frame_progress = pyqtSignal(int, int)
    step_changed = pyqtSignal(int, str, int)

    def __init__(
        self,
        target_path: str,
        source_paths: list,
        use_face_swapper: bool = True,
        use_face_enhancer: bool = False,
        use_frame_enhancer: bool = False,
        color_match: str = "",
        mask_blur: float = 0.3,
        mask_types: str = "box occlusion region",
        mask_padding: tuple = (0, 0, 0, 0),
        enhancer_model: str = "gfpgan_1.4",
        enhancer_blend: int = 50,
        face_swapper_weight: float = 0.5,
        reference_face_distance: float = 0.6,
        face_detector_model: str = "retinaface",
        face_selector_order: str = "large-small",
        execution_thread_count: int = 4,
        max_memory: int = 80,
        preview_mode: bool = False,
    ):
        super().__init__()
        self._target_path    = target_path
        self._source_paths   = list(source_paths)
        self._use_face_swapper    = use_face_swapper
        self._use_face_enhancer   = use_face_enhancer
        self._use_frame_enhancer  = use_frame_enhancer
        self._color_match    = color_match
        self._mask_blur      = mask_blur
        self._mask_types     = mask_types
        self._mask_padding   = mask_padding
        self._enhancer_model = enhancer_model
        self._enhancer_blend = enhancer_blend
        self._face_swapper_weight = face_swapper_weight
        self._reference_face_distance = reference_face_distance
        self._face_detector_model = face_detector_model
        self._face_selector_order = face_selector_order
        self._execution_thread_count = execution_thread_count
        self._max_memory     = max_memory
        self._preview_mode   = preview_mode
        self._pipeline: FaceFusionPipeline | None = None
        self._cancel_requested = threading.Event()

    def run(self):
        try:
            self._pipeline = FaceFusionPipeline()
            if self._cancel_requested.is_set():
                raise ProcessingCancelled("任务已取消")
            if self._preview_mode:
                self._run_preview()
            else:
                self.result_ready.emit(self._run_pipeline(self._target_path))
        except ProcessingCancelled:
            self.cancelled.emit()
        except Exception as exc:
            self.error.emit(str(exc))

    def _run_pipeline(self, target):
        if self._cancel_requested.is_set():
            raise ProcessingCancelled("任务已取消")
        return self._pipeline.run(
            target_path=target,
            source_paths=self._source_paths,
            use_face_swapper=self._use_face_swapper,
            use_face_enhancer=self._use_face_enhancer,
            use_frame_enhancer=self._use_frame_enhancer,
            color_match=self._color_match,
            mask_blur=self._mask_blur,
            mask_types=self._mask_types,
            mask_padding=self._mask_padding,
            enhancer_model=self._enhancer_model,
            enhancer_blend=self._enhancer_blend,
            face_swapper_weight=self._face_swapper_weight,
            reference_face_distance=self._reference_face_distance,
            face_detector_model=self._face_detector_model,
            face_selector_order=self._face_selector_order,
            execution_thread_count=self._execution_thread_count,
            max_memory=self._max_memory,
            on_progress=self._on_progress,
            on_step=self._on_step,
            on_frame=self._on_frame,
        )

    def _run_preview(self):
        from app.utils.file_check import ALLOWED_VIDEO_EXT
        if Path(self._target_path).suffix.lower() not in ALLOWED_VIDEO_EXT:
            self.preview_ready.emit(self._run_pipeline(self._target_path))
            return

        cap = cv2.VideoCapture(self._target_path)
        try:
            if not cap.isOpened():
                raise RuntimeError("无法打开视频文件")
            total_frames = max(0, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
            cap.set(cv2.CAP_PROP_POS_FRAMES, total_frames // 2)
            ret, frame = cap.read()
            if not ret:
                raise RuntimeError("无法读取视频帧")
        finally:
            cap.release()

        # 每个任务独立目录；imencode + tofile 支持中文 Windows 路径。
        with tempfile.TemporaryDirectory(prefix="FaceChanger-preview-") as directory:
            preview_input = os.path.join(directory, "preview_input.png")
            ok, encoded = cv2.imencode(".png", frame)
            if not ok:
                raise RuntimeError("无法编码预览帧")
            encoded.tofile(preview_input)
            output = self._run_pipeline(preview_input)
        self.preview_ready.emit(output)

    def cancel(self):
        self._cancel_requested.set()
        if self._pipeline:
            self._pipeline.cancel()

    def _on_progress(self, pct, status):
        self.progress.emit(pct, status)

    def _on_step(self, idx, state, pct):
        self.step_changed.emit(idx, state, pct)

    def _on_frame(self, cur, total):
        self.frame_progress.emit(cur, total)
