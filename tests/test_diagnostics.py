import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest

from start import run_logged


class DiagnosticsTests(unittest.TestCase):
    def test_failure_and_stderr_are_saved_and_logs_survive_next_run(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / 'logs'
            terminal = io.StringIO()
            def failure():
                import sys
                print('Synthetic startup notice')
                print('Synthetic stderr notice', file=sys.stderr)
                raise PermissionError('Synthetic access failure')
            with contextlib.redirect_stdout(terminal), contextlib.redirect_stderr(terminal):
                self.assertEqual(run_logged(failure, directory), 1)
                self.assertEqual(run_logged(lambda: 0, directory), 0)
            logs = sorted(directory.glob('*.log'))
            self.assertEqual(len(logs), 2)
            body = logs[0].read_text()
            self.assertIn('Synthetic startup notice', body)
            self.assertIn('Synthetic stderr notice', body)
            self.assertIn('PermissionError: Synthetic access failure', body)
            self.assertIn('exit code 1', body)
            self.assertIn('exit code 0', logs[1].read_text())
            self.assertEqual(os.stat(logs[0]).st_mode & 0o777, 0o600)
            self.assertEqual(os.stat(directory).st_mode & 0o777, 0o700)

    def test_argparse_exit_is_recorded(self):
        with tempfile.TemporaryDirectory() as temporary:
            def usage_error():
                raise SystemExit(2)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(run_logged(usage_error, temporary), 2)
            self.assertIn('exit code 2', next(Path(temporary).glob('*.log')).read_text())

    def test_logs_cannot_be_written_inside_project(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(run_logged(lambda: 0, Path(__file__).parent.parent / 'logs'), 1)
