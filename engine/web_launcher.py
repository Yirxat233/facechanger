"""
FaceChanger · Web 服务启动脚本（子进程入口）

Monkey-patch FaceFusion 的 Gradio launch 参数，
注入 server_name / server_port / auth，
使局域网内其他设备可通过浏览器访问换脸服务。
"""
import os
import secrets
import sys

# ── 确保能找到 facefusion 模块 ─────────────────────────
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)
FACE_FUSION_DIR = os.environ.get("FACEFUSION_PATH") or os.path.join(PROJECT_ROOT, "facefusion")
WEB_THEME_CSS = os.path.join(PROJECT_ROOT, "app", "styles", "web_ios26.css")

WEB_HEADER_HTML = """
<section class="fc-shell-hero">
  <div class="fc-brand">
    <div class="fc-brand-mark" aria-hidden="true"></div>
    <div>
      <h1>FaceChanger Web Studio</h1>
      <p>Liquid glass workspace for local AI face composition</p>
    </div>
  </div>
  <div class="fc-status">
    <span class="fc-pill is-live">LAN Online</span>
    <span class="fc-pill">FaceFusion Engine</span>
    <span class="fc-pill">Private Session</span>
  </div>
</section>
"""

def _read_web_theme_css() -> str:
    if os.path.isfile(WEB_THEME_CSS):
        with open(WEB_THEME_CSS, "r", encoding="utf-8") as f:
            return f.read()
    return ""


def _patch_gradio_web_ui():
    """
    在 core.cli() 调用前 patch FaceFusion 的 Gradio 界面。
    只改主题、顶部视觉和 launch 参数，不碰处理逻辑。
    """
    import gradio
    from facefusion.uis import core as ui_core

    original_get_css = ui_core.get_css

    def _patched_get_css():
        return original_get_css() + "\n\n" + _read_web_theme_css()

    ui_core.get_css = _patched_get_css

    host = os.environ.get("FC_WEB_HOST", "127.0.0.1")
    port = int(os.environ.get("FC_WEB_PORT", "7860"))
    user = os.environ.get("FC_WEB_USER", "admin")
    password = os.environ.get("FC_WEB_PASSWORD") or secrets.token_urlsafe(12)

    # 动态加载 default layout 模块并替换其 run() 方法
    import importlib
    try:
        default_mod = importlib.import_module(
            "facefusion.uis.layouts.default")
    except ModuleNotFoundError:
        raise RuntimeError(
            "FaceFusion Web UI 模块缺失 (facefusion.uis.layouts.default)。\n"
            "请确保 facefusion 源码完整，或重新 git clone。"
        )

    original_render = default_mod.render

    def _patched_render():
        gradio.HTML(WEB_HEADER_HTML)
        return original_render()

    default_mod.render = _patched_render

    def _patched_run(ui):
        ui.launch(
            favicon_path="facefusion.ico",
            inbrowser=False,
            server_name=host,
            server_port=port,
            auth=(user, password),
            show_error=False,  # Gradio 5.x auth 健康检查兼容
        )

    default_mod.run = _patched_run
    print(f"[FaceChanger Web] Patched Gradio web UI: bind={host}:{port}, user={user}")


def main():
    os.chdir(FACE_FUSION_DIR)
    sys.path.insert(0, FACE_FUSION_DIR)
    sys.path.insert(0, PROJECT_ROOT)
    from engine.runtime import execution_providers

    # 强制无缓冲输出（管道模式下父进程才能实时读取）
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]

    # 设置环境（FaceFusion 需要）
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "0")
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

    # 模拟 CLI 参数 — 指定已下载的模型，避免触发下载
    sys.argv = [
        "facefusion.py",
        "run",
        "--ui-layouts", "default",
        "--face-swapper-model", "inswapper_128_fp16",
        "--face-enhancer-model", "gfpgan_1.4",
        "--face-detector-model", "retinaface",
        "--face-landmarker-model", "2dfan4",
        "--face-occluder-model", "xseg_1",
        "--face-parser-model", "bisenet_resnet_34",
        "--voice-extractor-model", "kim_vocal_2",
        "--execution-providers", *execution_providers(),
        "--download-providers", "huggingface",
    ]

    print("[FaceChanger Web] Starting FaceFusion web server...")
    print(
        "[FaceChanger Web] Gradio will bind to "
        f"{os.environ.get('FC_WEB_HOST', '127.0.0.1')}:{os.environ.get('FC_WEB_PORT', '7860')}")
    sys.stdout.flush()

    # 导入 facefusion 并 patch
    from facefusion import conda
    conda.setup()

    # Patch 必须在 core.cli() 之前完成
    # core.cli() 内部会调用 ui.launch() → layout.run(ui)
    _patch_gradio_web_ui()

    from facefusion import core
    core.cli()


if __name__ == "__main__":
    main()
