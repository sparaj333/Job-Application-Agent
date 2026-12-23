"""Start the local app (or tests) and retain a private diagnostic transcript."""
import argparse
import contextlib
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import traceback


class Transcript:
    def __init__(self, terminal, logfile):
        self.terminal = terminal
        self.logfile = logfile

    def write(self, message):
        self.terminal.write(message)
        self.logfile.write(message)
        self.flush()
        return len(message)

    def flush(self):
        self.terminal.flush()
        self.logfile.flush()


def run_logged(operation, directory=None, label='startup'):
    directory = Path(directory) if directory is not None else Path.home() / '.local/state/job-agent/logs'
    directory = directory.expanduser().resolve()
    project = Path(__file__).resolve().parent
    if directory == project or project in directory.parents:
        print('Diagnostic logs must be stored outside the project.', file=sys.stderr)
        return 1
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        directory.chmod(0o700)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        path = directory / f'{label}-{stamp}-{os.getpid()}.log'
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except OSError as exc:
        print(f'Cannot create the diagnostic log: {exc}', file=sys.stderr)
        return 1
    print(f'Diagnostic log: {path}', flush=True)
    with os.fdopen(fd, 'w', encoding='utf-8') as logfile:
        with contextlib.redirect_stdout(Transcript(sys.stdout, logfile)), contextlib.redirect_stderr(Transcript(sys.stderr, logfile)):
            print(f'Job Agent {label} — {datetime.now(timezone.utc).isoformat()}')
            print(f'Python: {sys.version.split()[0]}')
            print('No external applications or messages will be sent.')
            try:
                result = operation()
                code = result if isinstance(result, int) else 0
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else (1 if exc.code else 0)
                if isinstance(exc.code, str):
                    print(exc.code, file=sys.stderr)
            except KeyboardInterrupt:
                print('\nStopped with Ctrl+C.')
                code = 130
            except Exception:
                traceback.print_exc()
                code = 1
            print(f'Finished — exit code {code} — {datetime.now(timezone.utc).isoformat()}')
            print('An abrupt power loss may leave a log without this final line.')
    return code


def main():
    parser = argparse.ArgumentParser(description='Start Job Agent with a saved diagnostic log.', add_help=False)
    parser.add_argument('--check', action='store_true')
    args, remaining = parser.parse_known_args()

    def operation():
        if args.check:
            import unittest
            suite = unittest.defaultTestLoader.discover(str(Path(__file__).parent / 'tests'))
            result = unittest.TextTestRunner(verbosity=2).run(suite)
            print(f'Checks: {result.testsRun} total; {len(result.skipped)} skipped; '
                  f'{len(result.failures)} failures; {len(result.errors)} errors.')
            if result.skipped:
                print('Skipped tests remain unverified; see their reasons above.')
            return 0 if result.wasSuccessful() else 1
        from jobagent.server import main as serve
        original = sys.argv
        try:
            sys.argv = ['jobagent', *remaining]
            serve()
        finally:
            sys.argv = original
    return run_logged(operation, label='checks' if args.check else 'startup')


if __name__ == '__main__':
    raise SystemExit(main())
