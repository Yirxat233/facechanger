"""
一键下载 FaceFusion 核心模型（跳过 NSFW）
从 hf-mirror.com 镜像下载，实时显示进度
"""
import os
import sys
import time
import requests

MIRROR = "https://hf-mirror.com"
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "facefusion", ".assets", "models")

# 要下载的模型：(文件名, 版本目录)
MODELS = [
    ("retinaface_10g",     "models-3.0.0"),
    ("2dfan4",             "models-3.0.0"),
    ("xseg_1",             "models-3.1.0"),
    ("bisenet_resnet_34",  "models-3.0.0"),
    ("inswapper_128_fp16", "models-3.0.0"),
    ("gfpgan_1.4",         "models-3.0.0"),
]

os.makedirs(DIR, exist_ok=True)


class Progress:
    def __init__(self, name, total):
        self.name = name
        self.total = total
        self.done = 0
        self.start = time.time()
        self.last_report = 0

    def update(self, n):
        self.done += n
        now = time.time()
        if now - self.last_report < 0.5 and self.done < self.total:
            return
        self.last_report = now
        pct = self.done / self.total * 100 if self.total > 0 else 100
        elapsed = now - self.start
        speed = self.done / elapsed / 1024 if elapsed > 0 else 0
        bar_len = 30
        filled = int(bar_len * self.done / self.total) if self.total > 0 else bar_len
        bar = "#" * filled + "-" * (bar_len - filled)
        print(f"\r  {self.name:22s} [{bar}] {pct:5.1f}%  {speed:6.0f} KB/s", end="", flush=True)


def download_one(name, version):
    """下载一个模型的 .onnx 和 .hash"""
    for ext in (".onnx", ".hash"):
        url = f"{MIRROR}/facefusion/{version}/resolve/main/{name}{ext}"
        dst = os.path.join(DIR, f"{name}{ext}")

        # 跳过已存在的有效文件（.hash 文件大小正常）
        if os.path.exists(dst) and ext == ".onnx":
            size = os.path.getsize(dst)
            if size > 100000:  # 大于 100KB，认为是完整文件
                print(f"  {name}{ext} - exists ({size/1024/1024:.0f} MB), skip")
                continue
            else:
                os.remove(dst)

        try:
            resp = requests.get(url, stream=True, timeout=30, allow_redirects=True,
                              headers={"User-Agent": "FaceChanger/1.0"})
            resp.raise_for_status()
            total = int(resp.headers.get("Content-Length", 0))
            progress = Progress(f"{name}{ext}", total)
            with open(dst, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        progress.update(len(chunk))
            print()  # 换行
        except Exception as e:
            print(f"\n  X {name}{ext} failed: {e}")
            return False
    return True


def main():
    print("=" * 55)
    print("  FaceChanger - Model Downloader")
    print(f"  Mirror: {MIRROR}")
    print(f"  Total: {len(MODELS)} models")
    print("=" * 55)
    print()

    ok = 0
    fail = 0
    for i, (name, ver) in enumerate(MODELS, 1):
        size_hint = ""
        if name == "inswapper_128_fp16":
            size_hint = " (~500 MB)"
        elif name == "gfpgan_1.4":
            size_hint = " (~300 MB)"
        print(f"[{i}/{len(MODELS)}] {name}{size_hint}")

        if download_one(name, ver):
            ok += 1
        else:
            fail += 1
            print(f"  ! {name} download failed, continue...")
        print()

    print("=" * 55)
    print(f"  Done: {ok} ok, {fail} failed")
    print("=" * 55)

    # 列出最终文件
    print("\nDownloaded models:")
    for f in sorted(os.listdir(DIR)):
        path = os.path.join(DIR, f)
        size = os.path.getsize(path)
        if size > 1024 * 1024:
            print(f"  {f:30s} {size/1024/1024:6.0f} MB")
        else:
            print(f"  {f:30s} {size:6d} B")


if __name__ == "__main__":
    main()
