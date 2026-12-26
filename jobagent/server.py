"""Loopback dashboard with opt-in read-only public job feeds; no submissions."""
import argparse
import json
import os
import secrets
import sqlite3
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .store import SOURCES, STATUSES, Store
from .discovery import DiscoveryService
from .mail_intake import EmailWatcher, decode_upload
from .reminders import ReportScheduler
from .gmail import GmailService, dependencies_available

STATIC = Path(__file__).parent / 'static'
MAX_BODY = 256_000

class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self, port, store):
        self.store = store
        self.discovery = DiscoveryService(store)
        self.email = EmailWatcher(store)
        self.reports = ReportScheduler(store)
        self.gmail = GmailService(store)
        self.session = secrets.token_urlsafe(32)
        self.csrf = secrets.token_urlsafe(32)
        super().__init__(('127.0.0.1', port), Handler)
        self.origin = f'http://127.0.0.1:{self.server_port}'
        self.authority = f'127.0.0.1:{self.server_port}'

    def server_close(self):
        self.discovery.stop()
        self.email.stop()
        self.reports.stop()
        self.gmail.stop()
        super().server_close()

class Handler(BaseHTTPRequestHandler):
    server_version = 'LocalJobAgent'
    sys_version = ''

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, format, *args):
        # Paths, queries, tokens, and private data never go to console logs.
        pass

    def reply(self, status, body, kind='application/json; charset=utf-8', cookie=False, download=None):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        if status >= 400:
            print(f'Dashboard request failed: HTTP {status}. Request contents omitted for privacy.', flush=True)
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        if download:
            self.send_header('Content-Disposition', 'attachment; filename="' + download + '"')
        if cookie:
            self.send_header('Set-Cookie', f'jobagent_session={self.server.session}; HttpOnly; SameSite=Strict; Path=/')
        self.end_headers()
        self.wfile.write(body)

    def allowed(self, mutation=False):
        if self.headers.get('Host') != self.server.authority:
            self.reply(403, {'error': 'Only the loopback dashboard host is allowed.'})
            return False
        if self.headers.get('Sec-Fetch-Site') == 'cross-site':
            self.reply(403, {'error': 'Cross-site requests are blocked.'})
            return False
        if self.path in ('/', '/app.js', '/style.css') and not mutation:
            return True
        try:
            cookies = SimpleCookie(self.headers.get('Cookie', ''))
            supplied = cookies['jobagent_session'].value if 'jobagent_session' in cookies else ''
        except Exception:
            supplied = ''
        if not secrets.compare_digest(supplied, self.server.session):
            self.reply(401, {'error': 'Open the local dashboard first.'})
            return False
        if mutation and (self.headers.get('Origin') != self.server.origin or
                         not secrets.compare_digest(self.headers.get('X-CSRF-Token', ''), self.server.csrf)):
            self.reply(403, {'error': 'Same-origin review token required; reload the dashboard.'})
            return False
        return True

    def do_GET(self):
        if not self.allowed():
            return
        assets = {'/': ('index.html', 'text/html; charset=utf-8'),
                  '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
                  '/style.css': ('style.css', 'text/css; charset=utf-8')}
        if self.path in assets:
            file, kind = assets[self.path]
            self.reply(200, (STATIC / file).read_bytes(), kind, cookie=self.path == '/')
            self.server.store.record_access(self.path)
        elif self.path == '/api/state':
            self.server.store.record_access(self.path)
            self.reply(200, {'profile': self.server.store.profile(), 'jobs': self.server.store.jobs(),
                             'sources': SOURCES, 'statuses': STATUSES, 'csrf': self.server.csrf,
                             'live_operations': False})
        elif self.path == '/api/discovery':
            self.server.store.record_access(self.path)
            service = getattr(self.server, 'discovery', None)
            self.reply(200, service.state() if service else self.server.store.discovery_state())
        elif self.path == '/api/gmail':
            self.server.store.record_access(self.path)
            self.reply(200, {**self.server.store.gmail_state(), 'dependencies_available': dependencies_available()})
        elif self.path == '/api/health':
            from .health import workspace_health
            self.server.store.record_access(self.path)
            self.reply(200, workspace_health(self.server.store, dependencies_available()))
        elif self.path == '/api/email':
            self.server.store.record_access(self.path)
            state = self.server.store.email_state()
            watcher = getattr(self.server, 'email', None)
            state['running'] = bool(watcher and watcher.lock.locked())
            self.reply(200, state)
        elif self.path == '/api/packages':
            self.server.store.record_access(self.path)
            self.reply(200, self.server.store.package_queue())
        elif self.path.startswith('/api/packages/'):
            try:
                parsed = urlsplit(self.path)
                parts = parsed.path.strip('/').split('/')
                if len(parts) == 3:
                    self.server.store.record_access('/api/packages/detail')
                    self.reply(200, self.server.store.package(int(parts[2])))
                elif len(parts) == 4 and parts[3] == 'handoff':
                    self.reply(200, self.server.store.application_handoff(int(parts[2])))
                elif len(parts) == 4 and parts[3] == 'download':
                    kind = parse_qs(parsed.query).get('kind', [''])[0]
                    format = parse_qs(parsed.query).get('format', ['markdown'])[0]
                    content, filename = self.server.store.export_package(int(parts[2]), kind, format)
                    from .documents import MIME
                    self.reply(200, content if isinstance(content, bytes) else content.encode('utf-8'),
                               MIME if format == 'docx' else 'text/markdown; charset=utf-8', download=filename)
                else:
                    self.reply(404, {'error': 'Package route not found.'})
            except ValueError as exc:
                self.reply(400, {'error': str(exc)})
            except LookupError:
                self.reply(404, {'error': 'Package not found.'})
            except sqlite3.Error:
                self.reply(503, {'error': 'Local package storage unavailable.'})
        elif self.path == '/api/reminders':
            self.server.store.record_access(self.path)
            self.reply(200, self.server.store.reminders())
        elif self.path == '/api/reports':
            self.server.store.record_access(self.path)
            self.reply(200, self.server.store.digest_state())
        elif self.path.startswith('/api/reports/'):
            try:
                parts = self.path.strip('/').split('/')
                if len(parts) not in (3,4) or (len(parts) == 4 and parts[3] != 'download'):
                    raise LookupError('Report route not found.')
                report = self.server.store.saved_report(int(parts[2]))
                if len(parts) == 4:
                    self.reply(200,report['body'].encode('utf-8'),'text/markdown; charset=utf-8',download='daily-report-'+report['report_date']+'.md')
                else:
                    self.reply(200,report)
            except ValueError:
                self.reply(400, {'error':'Invalid saved report ID.'})
            except LookupError:
                self.reply(404, {'error':'Saved report not found.'})
            except sqlite3.Error:
                self.reply(503, {'error':'Local report storage unavailable.'})
        elif self.path == '/api/report':
            self.server.store.record_access(self.path)
            self.reply(200, self.server.store.report())
        elif self.path == '/api/audit':
            self.server.store.record_access(self.path)
            self.reply(200, self.server.store.audit_events())
        else:
            self.reply(404, {'error': 'Route not found.'})

    def do_POST(self):
        if not self.allowed(mutation=True):
            self.close_connection = True
            return
        try:
            if self.headers.get('Transfer-Encoding'):
                raise ValueError('Chunked requests are not supported.')
            if self.headers.get_content_type() != 'application/json':
                raise ValueError('Send JSON content.')
            length = int(self.headers.get('Content-Length', '0'))
            limit = 1_400_000 if self.path == '/api/email/import' else MAX_BODY
            if not 0 < length <= limit:
                raise ValueError('Request is empty or too large for this endpoint.')
            raw = json.loads(self.rfile.read(length))
            if not isinstance(raw, dict):
                raise ValueError('Expected a JSON object.')
            if self.path == '/api/profile':
                result = self.server.store.save_profile(raw)
            elif self.path == '/api/discovery/settings':
                result = self.server.store.save_discovery_config(raw)
            elif self.path == '/api/discovery/run':
                result = self.server.discovery.trigger()
            elif self.path == '/api/gmail/settings':
                result = self.server.store.save_gmail_settings(raw)
            elif self.path == '/api/gmail/check':
                result = self.server.gmail.trigger()
            elif self.path == '/api/gmail/disconnect':
                result = self.server.gmail.disconnect()
            elif self.path == '/api/email/settings':
                result = self.server.store.save_email_settings(raw)
            elif self.path == '/api/email/check':
                result = self.server.email.trigger()
            elif self.path == '/api/email/import':
                result = self.server.store.import_email(decode_upload(raw), raw.get('filename', ''), raw.get('refresh_pending',False))
            elif self.path.startswith('/api/email/events/'):
                parts = self.path.strip('/').split('/')
                if len(parts) != 5 or parts[4] not in ('review','reanalyze'):
                    self.reply(404, {'error': 'Email review route not found.'})
                    return
                result = (self.server.store.reanalyze_email_event(int(parts[3])) if parts[4] == 'reanalyze'
                          else self.server.store.review_email_event(int(parts[3]), raw))
            elif self.path.startswith('/api/packages/'):
                parts = self.path.strip('/').split('/')
                if len(parts) != 4 or parts[3] not in ('edit', 'approve'):
                    self.reply(404, {'error': 'Package action not found. Submission remains disabled.'})
                    return
                package_id = int(parts[2])
                result = (self.server.store.edit_package(package_id, raw) if parts[3] == 'edit'
                          else self.server.store.approve_package(package_id, raw))
            elif self.path == '/api/reminders':
                result = self.server.store.create_reminder(raw)
            elif self.path.startswith('/api/reminders/'):
                parts = self.path.strip('/').split('/')
                if len(parts) != 4 or parts[3] != 'action':
                    self.reply(404, {'error':'Local reminder action not found.'})
                    return
                result = self.server.store.update_reminder(int(parts[2]),raw)
            elif self.path == '/api/reports/settings':
                result = self.server.store.save_digest_settings(raw)
            elif self.path == '/api/reports/save':
                result = self.server.store.archive_report()
            elif self.path == '/api/jobs':
                result = self.server.store.save_job(raw)
            else:
                parts = self.path.strip('/').split('/')
                if len(parts) != 4 or parts[:2] != ['api', 'jobs'] or parts[3] not in ('edit', 'status', 'prepare'):
                    self.reply(404, {'error': 'Route not found. Live submission and messaging are disabled.'})
                    return
                job_id = int(parts[2])
                result = (self.server.store.save_job(raw, job_id) if parts[3] == 'edit'
                          else self.server.store.generate_package(job_id, raw) if parts[3] == 'prepare'
                          else self.server.store.transition(job_id, raw))
            self.reply(200, result)
        except (ValueError, TypeError, KeyError, AttributeError, UnicodeError) as exc:
            self.server.store.record_access('rejected_input')
            self.reply(400, {'error': str(exc) if isinstance(exc, ValueError) else 'Invalid input structure.'})
            self.close_connection = True
        except LookupError:
            self.reply(404, {'error': 'Record not found.'})
        except sqlite3.IntegrityError:
            self.reply(409, {'error': 'Duplicate or conflicting record; refresh and review the existing job.'})
        except sqlite3.Error:
            self.reply(503, {'error': 'Database unavailable; retry after checking local storage.'})


def main():
    parser = argparse.ArgumentParser(description='Local job workspace with optional public-feed discovery.')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--data-dir', default=str(Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share')) / 'job-agent'))
    args = parser.parse_args()
    os.umask(0o077)
    try:
        store = Store(args.data_dir)
        server = LocalServer(args.port, store)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f'Local dashboard: {server.origin}\nPrivate data: {store.directory}\nApplication submissions and employer messages: disabled. Ctrl+C to stop.', flush=True)
    try:
        server.discovery.start()
        server.email.start()
        server.reports.start()
        server.gmail.start()
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == '__main__':
    main()
