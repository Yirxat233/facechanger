"""
FaceFusion 调用封装 (FaceFusion 3.x CLI)

通过 subprocess 调用，支持高级参数、实时进度和任务取消。
"""
import os
import re
import subprocess
import sys
import tempfile
import time
import threading
import signal
import uuid
from collections import deque
from pathlib import Path
from typing import Callable, Optional
from engine.runtime import execution_providers


class ProcessingCancelled(RuntimeError):
    """The user requested cancellation of this job."""


# ── 预设最优参数（全部写死）───────────────────────────
PRESET = {
    # 人脸检测
    "face_detector_model":  "retinaface",       # retinaface / yolo_face / scrfd / many / yunet
    "face_detector_size":   "640x640",
    "face_detector_score":  "0.5",

    # 人脸关键点
    "face_landmarker_model": "2dfan4",
    "face_landmarker_score": "0.5",

    # 换脸模型
    "face_swapper_model":        "inswapper_128_fp16",
    "face_swapper_pixel_boost":  "256x256",
    "face_swapper_weight":       "1.0",

    # 人脸选择
    "face_selector_mode":   "reference",
    "face_selector_order":  "large-small",
    "reference_face_distance": "0.6",

    # 人脸遮罩
    "face_occluder_model":  "xseg_1",
    "face_parser_model":    "bisenet_resnet_34",
    "face_mask_types":      "occlusion region",
    "face_mask_blur":       "0.3",
    "face_mask_padding":    "0 0 0 0",   # top right bottom left

    # 输出
    "output_video_encoder": "libx264",
    "output_video_quality": "90",
    "output_video_preset":  "medium",

    # 执行（当前只保留 CUDA → CPU，避免额外安装其他 GPU 运行时）
    "execution_thread_count": "4",
    "execution_device_ids":   "0",
    "execution_providers":    "cuda cpu",
    # 下载源（HF_ENDPOINT 指向 hf-mirror.com 国内镜像）
    "download_providers":     "huggingface",

    # 帧处理
    "temp_frame_format": "png",
    "trim_frame_start":   None,
    "trim_frame_end":     None,

    # 日志级别
    "log_level": "info",
}

# 高清增强参数
ENHANCE = {
    "face_enhancer_model":  "gfpgan_1.4",
    "face_enhancer_blend":  "80",
    "face_enhancer_weight": "0.5",
}


class FaceFusionPipeline:
    """封装 FaceFusion 3.x CLI（headless-run）"""

    def __init__(self):
        self._process: Optional[subprocess.Popen] = None
        self._entry, self._cwd = self._resolve_entry()
        self._total_frames = 0
        self._cancelled = threading.Event()
        self._process_lock = threading.Lock()
        self._terminator = None

    # ── 入口解析 ──────────────────────────────────────
    def _resolve_entry(self) -> tuple[list[str], Optional[str]]:
        """
        返回 ([python, facefusion.py], cwd)
        FaceFusion 必须在自己的目录下运行，否则找不到 processors 等子模块。
        """
        env_path = os.environ.get("FACEFUSION_PATH", "")
        if env_path:
            candidate = os.path.join(env_path, "facefusion.py")
            if os.path.isfile(candidate):
                return [sys.executable, candidate], env_path

        here = Path(__file__).parent.parent
        ff_dir = here / "facefusion"
        candidate = ff_dir / "facefusion.py"
        if candidate.is_file():
            return [sys.executable, str(candidate)], str(ff_dir)

        return [sys.executable, "-m", "facefusion"], None

    # ── 主要入口 ──────────────────────────────────────
    def run(
        self,
        target_path: str,
        source_paths: list,   # 单图或多人脸路径列表
        use_face_swapper: bool = True,
        use_face_enhancer: bool = False,
        use_frame_enhancer: bool = False,
        color_match: str = "",
        mask_blur: float = 0.3,
        mask_types: str = "box occlusion region",
        mask_padding: tuple = (0, 0, 0, 0),  # top, right, bottom, left
        enhancer_model: str = "gfpgan_1.4",
        enhancer_blend: int = 50,
        face_swapper_weight: float = 0.5,
        reference_face_distance: float = 0.6,
        face_detector_model: str = "retinaface",
        face_selector_order: str = "large-small",
        execution_thread_count: int = 4,
        max_memory: int = 80,
        preview_mode: bool = False,
        on_progress: Optional[Callable[[int, str], None]] = None,
        on_step: Optional[Callable[[int, str, int], None]] = None,
        on_frame: Optional[Callable[[int, int], None]] = None,
    ) -> str:
        """
        执行换脸。target=目标视频, source=替换用的人脸图。
        """
        if self._cancelled.is_set():
            raise ProcessingCancelled("任务已取消")
        output_path = self._make_output_path(target_path)
        self._total_frames = 0

        cmd = self._build_cmd(
            source_paths, target_path, output_path,
            use_face_swapper, use_face_enhancer, use_frame_enhancer,
            color_match, mask_blur, mask_types, mask_padding,
            enhancer_model, enhancer_blend, face_swapper_weight,
            reference_face_distance,
            face_detector_model, face_selector_order,
            execution_thread_count, max_memory,
        )
        self._emit(on_progress, 1, "正在初始化处理管道...")

        # 诊断：显示实际命令中的 provider 设置
        try:
            ep_idx = cmd.index("--execution-providers")
            # 收集 --execution-providers 后的所有值（直到下一个 -- 开头的参数）
            providers = []
            for i in range(ep_idx + 1, len(cmd)):
                if cmd[i].startswith("--"):
                    break
                providers.append(cmd[i])
            self._emit(on_progress, 2, f"诊断: providers={providers}")
        except ValueError:
            self._emit(on_progress, 2, "诊断: --execution-providers 未设置")

        # 注入 HuggingFace + CUDA DLL 路径
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

        # 确保子进程能找到 CUDA runtime DLL（从 PyTorch 提取）
        try:
            import torch
            torch_lib = os.path.join(os.path.dirname(torch.__file__), "lib")
            if os.path.isdir(torch_lib):
                sep = ";" if sys.platform == "win32" else ":"
                env["PATH"] = torch_lib + sep + env.get("PATH", "")
        except Exception:
            pass

        try:
            with self._process_lock:
                if self._cancelled.is_set():
                    raise ProcessingCancelled("任务已取消")
                process = self._process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    cwd=self._cwd,
                    env=env,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
                    start_new_session=sys.platform != "win32",
                )
        except FileNotFoundError:
            raise RuntimeError(
                "未找到 Python 或 FaceFusion。\n"
                "请确保 FaceFusion 源代码在程序同目录下。"
            )

        # 合并管道，实时消费 stderr 上的 tqdm，避免双管道互相阻塞。
        recent_lines = deque(maxlen=80)
        read_error: str | None = None
        try:
            for line in process.stdout:
                line = line.rstrip("\n\r")
                if line:
                    recent_lines.append(line)
                    self._parse_line(line, on_progress, on_step, on_frame)
        except Exception as exc:
            read_error = f"日志读取中断: {exc}"
            if process.poll() is None:
                process.kill()
        finally:
            process.stdout.close()
            retcode = process.wait()
            with self._process_lock:
                self._process = None
        if self._cancelled.is_set():
            raise ProcessingCancelled("任务已取消")
        if retcode != 0 or read_error:
            error_candidates = list(recent_lines)
            error_lines = [l for l in error_candidates[-20:]
                         if any(k in l.lower() for k in
                                ("error", "fail", "traceback", "no module",
                                 "not found", "ffmpeg", "model", "download",
                                 "cuda", "out of memory", "kill", "denied"))]
            detail_parts = []
            if read_error:
                detail_parts.append(read_error)
            if error_lines:
                detail_parts.append("\n".join(error_lines))
            if not detail_parts:
                detail_parts.append(f"exit code: {retcode}\n" + "\n".join(error_candidates[-10:]))
            raise RuntimeError(f"FaceFusion 处理失败\n\n" + "\n".join(detail_parts))

        if not os.path.isfile(output_path) or os.path.getsize(output_path) == 0:
            raise RuntimeError("输出文件未生成，处理可能异常中断")

        self._emit(on_progress, 100, "处理完成")
        return output_path

    def cancel(self):
        self._cancelled.set()
        with self._process_lock:
            process = self._process
            if not process or process.poll() is not None or self._terminator is not None:
                return
            self._terminator = threading.Thread(target=self._terminate_tree,
                                                args=(process,), daemon=True)
            self._terminator.start()

    @staticmethod
    def _terminate_tree(process):
        # ffmpeg 子进程也可能持有日志管道；一起结束才能让读日志线程退出。
        if process.poll() is not None:
            return
        try:
            if sys.platform == 'win32':
                subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW, timeout=5)
            else:
                os.killpg(process.pid, signal.SIGKILL)
        except (OSError, subprocess.TimeoutExpired):
            pass
        if process.poll() is None:
            try:
                process.kill()
            except OSError:
                pass

    # ── 命令构建 ──────────────────────────────────────
    def _build_cmd(self, source_paths: list, target_video: str,
                   output: str,
                   use_face_swapper: bool, use_face_enhancer: bool,
                   use_frame_enhancer: bool,
                   color_match: str, mask_blur: float,
                   mask_types: str, mask_padding: tuple,
                   enhancer_model: str, enhancer_blend: int,
                   face_swapper_weight: float,
                   reference_face_distance: float,
                   face_detector_model: str,
                   face_selector_order: str,
                   execution_thread_count: int,
                   max_memory: int) -> list[str]:
        """
        FaceFusion 3.x 语义：
          -s / --source-paths  = 替换人脸图片（我们要换上去的脸）
          -t / --target-path   = 目标视频/图片（被换脸的对象）
        """
        cmd = self._entry + ["headless-run"]

        # FaceFusion 的 -s 使用 nargs='+'，一次传入全部源图。
        if source_paths:
            cmd += ["-s", *source_paths]
        elif use_face_swapper:
            raise ValueError("换脸处理需要至少一张人脸图片")
        cmd += [
            "-t", target_video,
            "-o", output,
        ]

        # 处理器（动态组合）
        processors = []
        if use_face_swapper: processors.append("face_swapper")
        if use_face_enhancer: processors.append("face_enhancer")
        if use_frame_enhancer: processors.append("frame_enhancer")
        if not processors:
            raise ValueError("请至少启用一个处理器")
        cmd += ["--processors"] + processors

        # 人脸检测
        cmd += [
            "--face-detector-model", face_detector_model,
            "--face-detector-size",  PRESET["face_detector_size"],
            "--face-detector-score", PRESET["face_detector_score"],
        ]

        # 人脸关键点
        cmd += [
            "--face-landmarker-model", PRESET["face_landmarker_model"],
            "--face-landmarker-score", PRESET["face_landmarker_score"],
        ]

        # 换脸模型 — face_swapper_weight 由用户控制
        cmd += [
            "--face-swapper-model",       PRESET["face_swapper_model"],
            "--face-swapper-pixel-boost", PRESET["face_swapper_pixel_boost"],
            "--face-swapper-weight",      str(round(face_swapper_weight * 20) / 20),
        ]

        # 人脸选择
        cmd += [
            "--face-selector-mode",     PRESET["face_selector_mode"],
            "--face-selector-order",    face_selector_order,
            "--reference-face-distance", str(round(reference_face_distance * 20) / 20),
        ]

        # 遮罩（使用动态参数）
        cmd += [
            "--face-occluder-model", PRESET["face_occluder_model"],
            "--face-parser-model",   PRESET["face_parser_model"],
            "--face-mask-types",     *mask_types.split(),
            "--face-mask-blur",      str(round(mask_blur * 20) / 20),
            "--face-mask-padding",   str(mask_padding[0]),
                                     str(mask_padding[1]),
                                     str(mask_padding[2]),
                                     str(mask_padding[3]),
        ]

        # 肤色融合 → FaceFusion 3.x 无原生 color-transfer
        # 注意：face_swapper_weight 现在由用户独立控制，color_match 不再覆盖它

        # 输出
        cmd += [
            "--output-video-encoder", PRESET["output_video_encoder"],
            "--output-video-quality", PRESET["output_video_quality"],
            "--output-video-preset",  PRESET["output_video_preset"],
        ]

        # 执行（provider + 设备 + 线程数）
        # 根据显存限制调整线程数（FaceFusion 无原生 --max-memory，用线程数近似）
        thread_count = execution_thread_count
        if max_memory <= 25:
            thread_count = min(thread_count, 1)
        elif max_memory <= 50:
            thread_count = min(thread_count, 2)
        elif max_memory <= 75:
            thread_count = min(thread_count, 4)
        cmd += [
            "--execution-providers", *execution_providers(),
            "--execution-device-ids", PRESET["execution_device_ids"],
            "--execution-thread-count", str(thread_count),
        ]

        # 帧格式
        cmd += ["--temp-frame-format", PRESET["temp_frame_format"]]

        # 修剪
        if PRESET["trim_frame_start"] is not None:
            cmd += ["--trim-frame-start", str(PRESET["trim_frame_start"])]
        if PRESET["trim_frame_end"] is not None:
            cmd += ["--trim-frame-end", str(PRESET["trim_frame_end"])]

        # 高清增强（如果用户启用了 Face Enhancer 处理器）
        if use_face_enhancer:
            cmd += [
                "--face-enhancer-model", enhancer_model,
                "--face-enhancer-blend", str(enhancer_blend),
            ]

        # 下载源 + 日志
        cmd += [
            "--download-providers", PRESET["download_providers"],
            "--log-level", PRESET["log_level"],
        ]

        return cmd

    # ── 输出解析（进度）────────────────────────────────
    def _parse_line(self, line: str, on_progress,
                    on_step=None, on_frame=None):
        lower = re.sub(r"\x1b\[[0-9;]*m", "", line).lower()
        percent = re.search(r"(\d{1,3})\s*%", lower)

        # 下载必须有明确阶段标识，不能把所有 tqdm 百分比当作下载。
        if "downloading" in lower:
            pct = min(int(percent.group(1)), 100) if percent else 0
            self._emit(on_progress, 5, f"正在下载模型... {pct}%" if pct < 100 else "模型下载完成")
            return

        # 先识别带计数的进度，再匹配通用 process / frame 关键词。
        frames = re.search(r"(?<![\d.])(\d+)\s*/\s*(\d+)(?![\d.])", lower)
        if frames and re.search(r"processing|swapping|frame|enhancing|analys|analyz|extracting", lower):
            cur, total = map(int, frames.groups())
            if total > 0:
                cur = min(cur, total)
                stage_pct = int(100 * cur / total)
                if re.search(r"extracting|analys|analyz", lower):
                    self._emit_step(on_step, 1, "active", stage_pct)
                    self._emit(on_progress, 10 + stage_pct // 10, f"正在分析/拆解视频帧... {cur}/{total}")
                else:
                    self._total_frames = total
                    self._emit_step(on_step, 1, "done", 100)
                    self._emit_step(on_step, 2, "active", stage_pct)
                    self._emit(on_progress, 25 + int(55 * cur / total), f"正在逐帧合成... {cur}/{total}")
                    if on_frame:
                        on_frame(cur, total)
                return

        if re.search(r"error|failed|fallback|falling back", lower):
            self._emit(on_progress, 1, line[-500:])
            return
        if "cpuexecutionprovider" in lower and "cudaexecutionprovider" not in lower:
            self._emit(on_progress, 1, "使用 CPU 推理")
            return
        if "cudaexecutionprovider" in lower:
            self._emit(on_progress, 1, "检测到 CUDA 推理日志")
            return

        if re.search(r"audio|merge|mux", lower):
            self._emit_step(on_step, 0, "done", 100)
            self._emit(on_progress, 83, "正在处理音频/合并视频...")
        elif re.search(r"analyz|analys|decod|extract.*frame|frame.*extract", lower):
            self._emit_step(on_step, 1, "active", 0)
            self._emit(on_progress, 12, "正在分析视频帧...")
        elif re.search(r"output|finali|complet|writ", lower):
            self._emit_step(on_step, 2, "done", 100)
            self._emit_step(on_step, 3, "active", 0)
            self._emit(on_progress, 95, "正在封装输出文件...")
        elif re.search(r"loading|load.*model", lower):
            self._emit(on_progress, 4, "正在加载模型权重...")
        elif re.search(r"enhanc|gfpgan|codeformer|gpen|restore", lower):
            self._emit(on_progress, 88, "正在进行高清增强...")
        elif re.search(r"process|swapping|swap", lower):
            self._emit_step(on_step, 2, "active", 0)
            self._emit(on_progress, 25, "正在逐帧换脸合成...")

    # ── 辅助 ──────────────────────────────────────────
    def _make_output_path(self, target_path: str) -> str:
        src = Path(target_path)
        stem = src.stem
        suffix = src.suffix or ".mp4"
        out_dir = Path(tempfile.gettempdir()) / "FaceChanger"
        out_dir.mkdir(parents=True, exist_ok=True)

        # 清理超过 7 天的旧临时文件，防止磁盘被占满
        try:
            cutoff = time.time() - 7 * 24 * 3600
            for old in out_dir.iterdir():
                if old.is_file() and old.stat().st_mtime < cutoff:
                    old.unlink(missing_ok=True)
        except Exception:
            pass

        return str(out_dir / f"{stem}_swapped_{uuid.uuid4().hex}{suffix}")

    @staticmethod
    def _emit(on_progress, pct: int, status: str):
        if on_progress:
            on_progress(pct, status)

    @staticmethod
    def _emit_step(on_step, index: int, state: str, percent: int):
        if on_step:
            on_step(index, state, percent)
