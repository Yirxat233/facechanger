import argparse
import inspect
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.pipeline import FaceFusionPipeline, ProcessingCancelled
from engine.runtime import execution_providers


class PipelineTests(unittest.TestCase):
    def command(self, **overrides):
        pipeline = FaceFusionPipeline()
        defaults = inspect.signature(pipeline.run).parameters
        names = list(inspect.signature(pipeline._build_cmd).parameters)[3:]
        arguments = {name: defaults[name].default for name in names}
        arguments.update(overrides)
        with patch('engine.pipeline.execution_providers', return_value=['cpu']):
            return pipeline._build_cmd(['第一张.png', 'second face.png'], 'target.mp4', 'out.mp4', **arguments)

    def test_all_source_images_survive_argparse(self):
        parser = argparse.ArgumentParser()
        parser.add_argument('-s', nargs='+')
        parsed, _ = parser.parse_known_args(self.command())
        self.assertEqual(parsed.s, ['第一张.png', 'second face.png'])

    def test_no_processor_is_rejected(self):
        with self.assertRaisesRegex(ValueError, '至少启用'):
            self.command(use_face_swapper=False)

    def test_mask_blur_preserves_cli_five_percent_step(self):
        cmd = self.command(mask_blur=0.35)
        self.assertEqual(cmd[cmd.index('--face-mask-blur') + 1], '0.35')
        cmd = self.command(mask_blur=0.33)
        self.assertEqual(cmd[cmd.index('--face-mask-blur') + 1], '0.35')

    def test_provider_selection(self):
        for available, expected in [(['CPUExecutionProvider'], ['cpu']),
                                    (['CUDAExecutionProvider', 'CPUExecutionProvider'], ['cuda', 'cpu'])]:
            fake = types.SimpleNamespace(get_available_providers=lambda: available)
            with patch.dict(sys.modules, onnxruntime=fake):
                self.assertEqual(execution_providers(), expected)

    def test_processing_percent_is_not_download(self):
        progress, steps, frames = [], [], []
        FaceFusionPipeline()._parse_line(
            'processing: 42%|====| 42/100 [00:03<00:05, 12frame/s]',
            lambda *args: progress.append(args), lambda *args: steps.append(args),
            lambda *args: frames.append(args))
        self.assertEqual(frames, [(42, 100)])
        self.assertIn((2, 'active', 42), steps)
        self.assertNotIn('下载', progress[-1][1])

    def test_download_bytes_do_not_become_frames(self):
        frames, progress = [], []
        FaceFusionPipeline()._parse_line('downloading: 100%|====| 100/100',
            lambda *args: progress.append(args), on_frame=lambda *args: frames.append(args))
        self.assertEqual(frames, [])
        self.assertEqual(progress[-1][1], '模型下载完成')

    def test_analysis_progress_is_not_swapping(self):
        frames, steps = [], []
        FaceFusionPipeline()._parse_line('analysing: 50%|===| 50/100', None,
            lambda *args: steps.append(args), lambda *args: frames.append(args))
        self.assertEqual(frames, [])
        self.assertEqual(steps, [(1, 'active', 50)])

    def test_cuda_failure_is_not_reported_as_enabled(self):
        progress = []
        FaceFusionPipeline()._parse_line('CUDAExecutionProvider failed to load',
            lambda *args: progress.append(args))
        self.assertIn('failed', progress[-1][1])

    def test_output_names_are_unique_before_creation(self):
        with tempfile.TemporaryDirectory() as directory, patch('engine.pipeline.tempfile.gettempdir', return_value=directory):
            pipeline = FaceFusionPipeline()
            paths = {pipeline._make_output_path('target.mp4') for _ in range(100)}
            self.assertEqual(len(paths), 100)

    def run_child(self, script, *, cancel=False):
        pipeline = FaceFusionPipeline()
        pipeline._cwd = None
        progress, results, errors = [], [], []
        with tempfile.TemporaryDirectory() as directory:
            output = str(Path(directory) / 'result.png')
            def command(*args):
                return [sys.executable, '-u', '-c', script, output]
            def run():
                try:
                    results.append(pipeline.run('target.png', ['source.png'], on_progress=lambda *a: progress.append(a)))
                except Exception as exc:
                    errors.append(exc)
            with patch.object(pipeline, '_build_cmd', side_effect=command), patch.object(pipeline, '_make_output_path', return_value=output), patch.dict(sys.modules, torch=None):
                worker = threading.Thread(target=run, daemon=True)
                worker.start()
                if cancel:
                    deadline = time.monotonic() + 3
                    while pipeline._process is None and time.monotonic() < deadline:
                        time.sleep(0.01)
                    before = time.monotonic()
                    pipeline.cancel()
                    self.assertLess(time.monotonic() - before, 1)
                worker.join(8)
                if worker.is_alive():
                    pipeline.cancel()
                    worker.join(3)
                    self.fail('Child process blocked while consuming output')
            self.assertIsNone(pipeline._process)
        return progress, results, errors

    def test_large_stderr_does_not_deadlock(self):
        progress, results, errors = self.run_child(
            "import sys; from pathlib import Path; "
            "sys.stderr.write(('x'*1024+'\\n')*2048); "
            "sys.stderr.write('processing: 50%|====| 50/100\\r'); sys.stderr.flush(); "
            "Path(sys.argv[1]).write_bytes(b'result')")
        self.assertEqual(errors, [])
        self.assertEqual(len(results), 1)
        self.assertTrue(any('50/100' in message for _, message in progress))

    def test_failure_retains_diagnostic(self):
        _, results, errors = self.run_child("import sys; print('model load failed', file=sys.stderr); sys.exit(7)")
        self.assertEqual(results, [])
        self.assertIn('model load failed', str(errors[0]))

    def test_empty_output_is_rejected(self):
        _, results, errors = self.run_child("import sys; from pathlib import Path; Path(sys.argv[1]).touch()")
        self.assertEqual(results, [])
        self.assertIn('输出文件未生成', str(errors[0]))

    def test_cancel_running_process(self):
        _, results, errors = self.run_child('import time; time.sleep(60)', cancel=True)
        self.assertEqual(results, [])
        self.assertIsInstance(errors[0], ProcessingCancelled)

    def test_cancel_process_with_child_holding_log_pipe(self):
        _, results, errors = self.run_child(
            "import sys, subprocess, time; "
            "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "
            "print('child started', flush=True); time.sleep(60)", cancel=True)
        self.assertEqual(results, [])
        self.assertIsInstance(errors[0], ProcessingCancelled)

    def test_cancel_before_start_never_spawns(self):
        pipeline = FaceFusionPipeline()
        pipeline.cancel()
        with patch('engine.pipeline.subprocess.Popen') as popen:
            with self.assertRaises(ProcessingCancelled):
                pipeline.run('target.png', ['source.png'])
            popen.assert_not_called()


if __name__ == '__main__':
    unittest.main()
