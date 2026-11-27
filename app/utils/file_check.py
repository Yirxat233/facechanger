"""
文件校验工具
"""
import os

ALLOWED_VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".flv", ".wmv"}
ALLOWED_IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff"}


def check_ready(target_path: str, source_paths: list) -> tuple[bool, str]:
    """
    返回 (可以开始, 错误消息)
    source_paths: 人脸图片路径列表 (支持单张或多张)
    """
    if not target_path or not os.path.isfile(target_path):
        return False, "请先上传目标视频/图片"

    if not source_paths:
        return False, "请先上传替换人脸图片"

    t_ext = os.path.splitext(target_path)[1].lower()
    if t_ext not in ALLOWED_VIDEO_EXT | ALLOWED_IMAGE_EXT:
        return False, f"目标文件格式不支持：{t_ext}"

    t_size = os.path.getsize(target_path)
    if t_size == 0:
        return False, "目标文件为空"

    for sp in source_paths:
        if not os.path.isfile(sp):
            return False, f"人脸图片不存在：{os.path.basename(sp)}"
        s_ext = os.path.splitext(sp)[1].lower()
        if s_ext not in ALLOWED_IMAGE_EXT:
            return False, f"人脸图片格式不支持：{os.path.basename(sp)} ({s_ext})"
        s_size = os.path.getsize(sp)
        if s_size == 0:
            return False, f"人脸图片为空：{os.path.basename(sp)}"
        if s_size > 20 * 1024 * 1024:
            return False, f"人脸图片过大（> 20 MB）：{os.path.basename(sp)}"

    return True, ""
