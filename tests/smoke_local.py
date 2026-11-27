"""Run from the project root with FACEFUSION_PATH set if the engine is elsewhere."""
import ast
import faulthandler
import inspect
import os
from pathlib import Path
import sys
from unittest.mock import patch
import onnxruntime  # Load inference DLLs before Qt, matching main.py.

faulthandler.dump_traceback_later(20, exit=True)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['GRADIO_ANALYTICS_ENABLED'] = '0'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

for file in [ROOT / 'main.py', *ROOT.glob('app/**/*.py'), *ROOT.glob('engine/**/*.py')]:
    ast.parse(file.read_text(encoding='utf-8'), filename=str(file))
print('Application syntax OK')

if '--cli-only' not in sys.argv:
    import PyQt5
    os.environ['QT_PLUGIN_PATH'] = str(Path(PyQt5.__file__).parent / 'Qt5' / 'plugins')
    from PyQt5.QtWidgets import QApplication, QMessageBox
    from app.main_window import MainWindow
    app = QApplication([])
    window = MainWindow()
    with patch('app.main_window.shutil.move', side_effect=OSError('simulated save failure')), patch.object(QMessageBox, 'warning') as warning:
        window._on_finished('temporary-result.png', str(ROOT / 'result.png'))
        assert warning.called
        assert '导出保存失败' in window._progress_panel._result_label.text()
    window.close()
    app.processEvents()
    print('Desktop initialization, export error handling, and close OK')

ff_root = Path(os.environ.get('FACEFUSION_PATH', ROOT / 'facefusion'))
os.chdir(ff_root)
sys.path.insert(0, str(ff_root))
from engine.pipeline import FaceFusionPipeline
from facefusion.program import create_program

pipeline = FaceFusionPipeline()
defaults = inspect.signature(pipeline.run).parameters
names = list(inspect.signature(pipeline._build_cmd).parameters)[3:]
kwargs = {name: defaults[name].default for name in names}
cmd = pipeline._build_cmd(['first.png', 'second.png'], 'target.mp4', 'result.mp4', **kwargs)
args = create_program().parse_args(cmd[len(pipeline._entry):])
assert args.source_paths == ['first.png', 'second.png']
print('Actual FaceFusion CLI accepts generated command and both source images')

from engine.web_launcher import _patch_gradio_web_ui
_patch_gradio_web_ui()
from facefusion.uis.layouts import default
from unittest.mock import MagicMock
ui = MagicMock()
default.run(ui)
assert ui.launch.call_args.kwargs['auth'][0] == 'admin'
assert ui.launch.call_args.kwargs['server_name'] == '127.0.0.1'
print('Actual Gradio/FaceFusion Web patch and authenticated launch arguments OK (server not started)')
faulthandler.cancel_dump_traceback_later()
