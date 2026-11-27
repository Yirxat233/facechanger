"""Find an existing GUI environment and start the desktop application."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def python_candidates():
    scripts = 'Scripts/python.exe' if os.name == 'nt' else 'bin/python'
    candidates = [str(ROOT / 'venv' / scripts), str(ROOT / '.venv' / scripts), sys.executable]
    launcher = shutil.which('py') if os.name == 'nt' else None
    if launcher:
        try:
            result = subprocess.run([launcher, '-0p'], capture_output=True, timeout=10)
            output = result.stdout + result.stderr
            try:
                output = output.decode('utf-8')
            except UnicodeDecodeError:
                output = output.decode('mbcs', errors='replace')
            for line in output.splitlines():
                match = re.search(r'([A-Za-z]:\\.*?python(?:w)?\.exe)\s*$', line, re.I)
                if match:
                    candidates.append(match.group(1))
        except (OSError, subprocess.TimeoutExpired):
            pass
    candidates.extend(filter(None, (shutil.which('python3'), shutil.which('python'))))
    seen = set()
    for path in candidates:
        key = os.path.normcase(os.path.realpath(path))
        if key not in seen and Path(path).is_file():
            seen.add(key)
            yield path


def find_python():
    probe = 'import PyQt5.QtCore, cv2, numpy'
    for path in python_candidates():
        try:
            check = subprocess.run([path, '-B', '-c', probe], capture_output=True, timeout=15)
            if check.returncode == 0:
                return path
        except (OSError, subprocess.TimeoutExpired):
            continue
    return None


def main():
    parser = argparse.ArgumentParser(description='启动 FaceChanger 桌面客户端')
    parser.add_argument('--check', action='store_true', help='仅检查运行环境')
    args = parser.parse_args()
    python = find_python()
    if python is None:
        print('未找到含 PyQt5、OpenCV 和 NumPy 的 Python 环境。请按 README.md 安装项目依赖。')
        return 1
    print(f'使用 Python：{python}', flush=True)
    engine = Path(os.environ.get('FACEFUSION_PATH') or ROOT / 'facefusion')
    if (engine / 'facefusion.py').is_file():
        print(f'FaceFusion：{engine}', flush=True)
    else:
        print('未找到 FaceFusion 源码。界面可启动；处理素材前请设置 FACEFUSION_PATH 或准备 facefusion/。', flush=True)
    if args.check:
        return 0
    return subprocess.call([python, '-u', str(ROOT / 'main.py')], cwd=str(ROOT))


if __name__ == '__main__':
    raise SystemExit(main())
