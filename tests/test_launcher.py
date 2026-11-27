import subprocess
import unittest
from unittest.mock import patch

import launch


class LauncherTests(unittest.TestCase):
    def test_windows_python_list_preserves_unicode_paths(self):
        path = 'C:\\Users\\测试用户\\Python313\\python.exe'
        result = subprocess.CompletedProcess([], 0, stdout=f' -V:3.13 *  {path}\n'.encode('utf-8'), stderr=b'')
        with patch('launch.os.name', 'nt'), patch('launch.shutil.which', return_value='py.exe'), patch('launch.subprocess.run', return_value=result), patch('launch.Path.is_file', return_value=True):
            candidates = list(launch.python_candidates())
        self.assertIn(path, candidates)

    def test_skips_broken_environment_and_uses_available_python(self):
        failed = subprocess.CompletedProcess([], 1)
        passed = subprocess.CompletedProcess([], 0)
        with patch('launch.python_candidates', return_value=['broken-python', 'working-python']), patch('launch.subprocess.run', side_effect=[failed, passed]):
            self.assertEqual(launch.find_python(), 'working-python')

    def test_check_mode_does_not_start_app(self):
        with patch('launch.find_python', return_value='existing-python'), patch('launch.sys.argv', ['launch.py', '--check']), patch('launch.subprocess.call') as start:
            self.assertEqual(launch.main(), 0)
            start.assert_not_called()


if __name__ == '__main__':
    unittest.main()
