import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
try:
    import onnxruntime  # Keep native DLL loading ahead of Qt.
except ImportError:
    pass
import PyQt5
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication, QWidget
from app.main_window import MainWindow
from app.utils.background_cache import scaled_background
from engine.pipeline import ProcessingCancelled


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ['QT_PLUGIN_PATH'] = str(Path(PyQt5.__file__).parent / 'Qt5' / 'plugins')
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = MainWindow()
        self.directory = tempfile.TemporaryDirectory()
        self.image = str(Path(self.directory.name) / '目标素材.png')
        pixmap = QPixmap(40, 30)
        pixmap.fill(Qt.green)
        self.assertTrue(pixmap.save(self.image))

    def tearDown(self):
        self.window.close()
        self.app.processEvents()
        self.directory.cleanup()

    def pump_until(self, condition):
        deadline = time.monotonic() + 4
        while not condition() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(condition(), 'Desktop did not complete the requested transition')

    def test_cancel_releases_worker_and_restores_input(self):
        started, cancelled = threading.Event(), threading.Event()
        class Pipeline:
            def run(self, **kwargs):
                started.set()
                if not cancelled.wait(3):
                    raise RuntimeError('Test cancellation did not arrive')
                raise ProcessingCancelled('任务已取消')
            def cancel(self):
                cancelled.set()
        self.window._target_path = self.image
        with patch.object(self.window._face_gallery, 'paths', return_value=[self.image]), patch('engine.worker.FaceFusionPipeline', Pipeline):
            self.window._start_worker(preview=True)
            self.pump_until(started.is_set)
            self.assertFalse(self.window._drop_target.isEnabled())
            self.assertFalse(self.window._face_gallery.isEnabled())
            self.assertFalse(self.window._advanced_panel.isEnabled())
            self.assertTrue(self.window._btn_cancel.isEnabled())
            # A result callback alone must not enable controls while the thread runs.
            self.window._on_preview_ready(self.image)
            self.assertFalse(self.window._btn_preview.isEnabled())
            self.window._on_cancel()
            self.pump_until(lambda: self.window._worker is None)
        self.assertTrue(self.window._drop_target.isEnabled())
        self.assertTrue(self.window._btn_preview.isEnabled())
        self.assertFalse(self.window._btn_cancel.isEnabled())
        self.assertEqual(self.window._progress_panel._status_label.text(), '任务已取消')

    def test_new_target_clears_old_result_and_uses_image_export_label(self):
        self.window._comparison_view.set_after(QPixmap(self.image))
        self.window._on_target_changed(self.image)
        self.assertFalse(self.window._comparison_view.has_image())
        self.assertEqual(self.window._btn_export.text(), '导出图片')

    def test_export_cannot_overwrite_input_media(self):
        self.window._target_path = self.image
        with patch.object(self.window._face_gallery, 'paths', return_value=[self.image]), patch('app.main_window.QFileDialog.getSaveFileName', return_value=(self.image, '')), patch('app.main_window.QMessageBox.warning') as warning, patch.object(self.window, '_start_worker') as start:
            self.window._on_export()
            warning.assert_called_once()
            start.assert_not_called()
        self.assertFalse(QPixmap(self.image).isNull())

    def test_background_cache_keeps_render_identical_and_invalidates_on_resize(self):
        host = QWidget()
        host.resize(200, 140)
        pixmap = QPixmap(self.image)
        cached = scaled_background(pixmap, host)
        expected = pixmap.scaled(host.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        self.assertEqual(cached.toImage(), expected.toImage())
        self.assertEqual(cached.cacheKey(), scaled_background(pixmap, host).cacheKey())
        host.resize(240, 180)
        resized = scaled_background(pixmap, host)
        expected = pixmap.scaled(host.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        self.assertEqual(resized.toImage(), expected.toImage())
        self.assertNotEqual(cached.cacheKey(), resized.cacheKey())

    def test_color_option_is_disabled_when_engine_does_not_apply_it(self):
        self.assertFalse(self.window._advanced_panel._combo_color.isEnabled())


if __name__ == '__main__':
    unittest.main()
