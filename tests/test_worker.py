import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
from engine.worker import FaceSwapWorker


class WorkerTests(unittest.TestCase):
    def test_preview_preserves_parameters_and_cleans_unicode_temp(self):
        capture = MagicMock()
        capture.isOpened.return_value = True
        capture.get.return_value = 10
        capture.read.return_value = (True, np.zeros((8, 8, 3), dtype=np.uint8))
        worker = FaceSwapWorker('target.mp4', ['source.png'], preview_mode=True, mask_blur=0.7)
        paths, outputs = [], []
        def run(**kwargs):
            paths.append(kwargs['target_path'])
            self.assertTrue(Path(paths[-1]).is_file())
            self.assertIsNotNone(cv2.imdecode(np.fromfile(paths[-1], dtype=np.uint8), cv2.IMREAD_COLOR))
            self.assertEqual(kwargs['mask_blur'], 0.7)
            return 'result.png'
        worker.preview_ready.connect(outputs.append)
        with tempfile.TemporaryDirectory(prefix='中文预览-') as directory:
            with patch('engine.worker.cv2.VideoCapture', return_value=capture), patch('engine.worker.FaceFusionPipeline') as pipeline, patch('tempfile.tempdir', directory):
                pipeline.return_value.run.side_effect = run
                worker.run()
        self.assertEqual(outputs, ['result.png'])
        self.assertFalse(os.path.exists(paths[0]))
        capture.release.assert_called_once()

    def test_unreadable_video_releases_capture(self):
        capture = MagicMock()
        capture.isOpened.return_value = False
        errors = []
        worker = FaceSwapWorker('broken.mp4', ['source.png'], preview_mode=True)
        worker.error.connect(errors.append)
        with patch('engine.worker.cv2.VideoCapture', return_value=capture):
            worker.run()
        capture.release.assert_called_once()
        self.assertIn('无法打开', errors[0])

    def test_early_cancel_survives_pipeline_initialization(self):
        worker = FaceSwapWorker('target.png', ['source.png'])
        cancelled = []
        worker.cancelled.connect(lambda: cancelled.append(True))
        worker.cancel()
        with patch('engine.worker.FaceFusionPipeline') as pipeline:
            worker.run()
            pipeline.return_value.run.assert_not_called()
        self.assertEqual(cancelled, [True])

    def test_export_has_separate_result_and_thread_finished_signals(self):
        worker = FaceSwapWorker('target.png', ['source.png'])
        self.assertNotEqual(worker.result_ready.signal, worker.finished.signal)


if __name__ == '__main__':
    unittest.main()
