"""Preview regressions that run without a display or inference models."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

os.environ['QT_QPA_PLATFORM'] = 'offscreen'

# Match the application's DLL load order when the inference runtime is installed.
try:
    import onnxruntime
except ImportError:
    pass

import cv2
import numpy as np
import PyQt5

qt_plugins = Path(PyQt5.__file__).parent / 'Qt5' / 'plugins'
os.environ['QT_PLUGIN_PATH'] = str(qt_plugins)
os.environ['QT_QPA_PLATFORM_PLUGIN_PATH'] = str(qt_plugins / 'platforms')

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPainter, QPixmap
from PyQt5.QtWidgets import QApplication

from app.widgets.comparison_view import ComparisonView
from app.widgets.drop_zone import DropZone
from app.widgets.face_gallery import FaceThumbnail


class PreviewWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_widget(self, widget_class, *args):
        widget = widget_class(*args)
        self.addCleanup(widget.close)
        self.addCleanup(widget.deleteLater)
        return widget

    def image(self, width=800, height=400):
        pixmap = QPixmap(width, height)
        pixmap.fill(Qt.red)
        return pixmap

    def test_unicode_image_loads_in_drop_zone_and_face_thumbnail(self):
        with tempfile.TemporaryDirectory(prefix='中文预览-') as directory:
            path = str(Path(directory) / '替换人脸.png')
            self.assertTrue(self.image().save(path))
            drop_zone = self.make_widget(DropZone)
            with patch.object(cv2, 'imread', side_effect=AssertionError('Unicode paths must not use imread')):
                drop_zone._set_file(path)
                face = self.make_widget(FaceThumbnail, path)
                face_image = face._load_thumb(path)
            self.assertIsNotNone(drop_zone._thumb_pixmap)
            self.assertFalse(drop_zone._thumb_pixmap.isNull())
            self.assertIsNotNone(face_image)
            self.assertEqual(face_image.size(), self.image().size())

    def test_video_capture_released_on_failure_and_exception(self):
        for stage in ('open', 'metadata', 'seek', 'read', 'empty', 'success'):
            with self.subTest(stage=stage):
                capture = MagicMock()
                capture.isOpened.return_value = stage != 'open'
                capture.get.return_value = 12
                capture.read.return_value = (stage != 'empty', np.zeros((8, 8, 3), dtype=np.uint8))
                if stage == 'metadata':
                    capture.get.side_effect = RuntimeError('metadata failed')
                elif stage == 'seek':
                    capture.set.side_effect = RuntimeError('seek failed')
                elif stage == 'read':
                    capture.read.side_effect = RuntimeError('read failed')
                zone = self.make_widget(DropZone)
                with patch('app.widgets.drop_zone.cv2.VideoCapture', return_value=capture):
                    pixmap = zone._load_thumbnail('broken.mp4')
                capture.release.assert_called_once()
                if stage == 'success':
                    self.assertIsNotNone(pixmap)
                else:
                    self.assertIsNone(pixmap)

    def test_drop_zone_resize_uses_cached_original(self):
        zone = self.make_widget(DropZone)
        original = self.image(1600, 900)
        zone.resize(300, 220)
        zone.show()
        self.app.processEvents()
        with patch.object(zone, '_load_thumbnail', return_value=original) as load:
            zone._set_file('target.mp4')
            zone.resize(600, 220)
            self.app.processEvents()
            zone.resize(350, 220)
            self.app.processEvents()
        load.assert_called_once_with('target.mp4')
        self.assertEqual(zone._thumb_pixmap.size(), original.size())

    def test_failed_replacement_and_reset_clear_old_thumbnail(self):
        zone = self.make_widget(DropZone)
        with patch.object(zone, '_load_thumbnail', side_effect=[self.image(), None]):
            zone._set_file('valid.png')
            zone._set_file('broken.png')
        self.assertIsNone(zone._thumb_pixmap)
        self.assertTrue(zone._thumb_label.pixmap() is None or zone._thumb_label.pixmap().isNull())
        zone.reset()
        self.assertFalse(zone.has_file())

    def test_comparison_resizes_from_original_images(self):
        view = self.make_widget(ComparisonView)
        view.resize(620, 300)
        view.show()
        self.app.processEvents()
        original = self.image(1600, 900)
        painter = QPainter(original)
        painter.setPen(Qt.white)
        for x in range(0, original.width(), 9):
            painter.drawLine(x, 0, x // 2, original.height() - 1)
        painter.end()
        view.set_before(original)
        view.set_after(original)
        initial_width = view._after_label.pixmap().width()
        view.resize(1200, 600)
        self.app.processEvents()
        self.assertGreater(view._after_label.pixmap().width(), initial_width)
        for label in (view._before_label, view._after_label):
            expected = original.scaled(label.contentsRect().size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.assertEqual(label.pixmap().toImage(), expected.toImage())
        self.assertEqual(view._before_pixmap.size(), original.size())
        self.assertEqual(view._after_pixmap.size(), original.size())

    def test_empty_after_and_clear_stay_empty_after_resize(self):
        view = self.make_widget(ComparisonView)
        view.show()
        self.app.processEvents()
        for clear_action in (lambda: view.set_after(QPixmap()), view.clear):
            view.set_before(self.image())
            view.set_after(self.image())
            self.assertTrue(view.has_image())
            clear_action()
            view.resize(view.width() + 20, view.height() + 20)
            self.app.processEvents()
            self.assertFalse(view.has_image())
            self.assertIsNone(view._after_pixmap)
            self.assertTrue(view._after_label.pixmap() is None or view._after_label.pixmap().isNull())
            self.assertIn('单帧预览', view._after_label.text())
        self.assertIsNone(view._before_pixmap)


if __name__ == '__main__':
    unittest.main()
