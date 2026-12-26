"""Disposable browser fixture: no owner data, credentials or real providers."""
import json
from pathlib import Path
import signal
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from jobagent.discovery import DiscoveryService
from jobagent.server import LocalServer
from jobagent.store import Store


def synthetic_feed(source):
    if source['provider'] != 'remotive':
        raise ValueError('Only the synthetic Remotive fixture is available.')
    return {'jobs': [{'id': 987654, 'company_name': 'Synthetic Acceptance Employer',
        'title': 'Junior software technician', 'url': 'https://remotive.com/remote-jobs/software-dev/synthetic-acceptance-987654',
        'candidate_required_location': 'Santa Rosa, CA (Hybrid)', 'salary': 'USD 70000-90000/year',
        'description': '<p>SYNTHETIC ACCEPTANCE ONLY. Python required; SQL preferred.</p>'}]}


def deny_external_connections(event, args):
    if event == 'socket.connect':
        address = args[1]
        if not isinstance(address, tuple) or address[0] != '127.0.0.1':
            raise PermissionError('Acceptance fixtures cannot connect externally.')
    if event == 'socket.getaddrinfo' and args[0] not in ('127.0.0.1', 'localhost'):
        raise PermissionError('Acceptance fixtures cannot resolve external hosts.')


def main():
    # Deliberately accept no --data-dir or credential arguments.
    if len(sys.argv) != 1:
        raise SystemExit('This synthetic fixture accepts no real-data paths.')
    with tempfile.TemporaryDirectory(prefix='jobagent-browser-acceptance-') as folder:
        store = Store(Path(folder)/'private')
        from test_alert_extraction import digest
        imported = store.import_email(digest())
        # Emulate an older parser's single pending unknown proposal. The browser
        # must recover the original's six links through the real upload form.
        with store.connect() as db:
            db.execute('DELETE FROM email_events WHERE message_id=?',(imported['message_id'],))
            db.execute("INSERT INTO email_events(message_id,kind,payload) VALUES(?,'unknown','{}')",(imported['message_id'],))
        server = LocalServer(0, store)
        server.discovery = DiscoveryService(store, synthetic_feed)
        # No scheduler starts. Explicit discovery uses only the fixture above.
        sys.addaudithook(deny_external_connections)
        signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
        print(json.dumps({'origin': server.origin, 'synthetic_only': True}), flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()


if __name__ == '__main__':
    main()
