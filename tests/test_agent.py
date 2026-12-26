"""Synthetic data only; no network requests beyond ephemeral loopback test servers."""
import concurrent.futures
import io
import http.client
import json
import os
import sqlite3
import secrets
import tempfile
import threading
import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

from jobagent.screening import expired, screen
from jobagent.server import Handler, LocalServer
from jobagent.store import Store, canonical_url, validate_profile


def profile():
    return {'name': 'Synthetic Applicant', 'work_authorization': 'yes',
            'authorization_expires': str(date.today() + timedelta(days=90)),
            'authorization_evidence': 'Synthetic attestation for tests only',
            'private_notes': 'SENSITIVE SYNTHETIC NOTE', 'locations': ['Santa Rosa', 'remote'],
            'facts': [{'category': 'skill', 'value': 'Python', 'verified': True, 'evidence': 'Synthetic project attestation'}]}


def listing(**updates):
    value = {'employer': 'Example Employer', 'title': 'Entry-level software technician',
             'source': 'Keysight', 'url': 'https://example.org/careers/123?utm_source=email',
             'location': 'Santa Rosa', 'description': 'Paid trainee role. Python required; SQL preferred.',
             'mandatory': ['Python'], 'preferred': ['SQL'], 'requirements_reviewed': True,
             'export_review': 'clear', 'eligibility_evidence': 'Synthetic listing reviewed; no unresolved restrictions.'}
    value.update(updates)
    return value


class ScreeningTests(unittest.TestCase):
    def test_supported_mandatory_and_missing_preferred_is_strong(self):
        result = screen(profile(), listing())
        self.assertEqual(result['classification'], 'strong match')
        self.assertFalse(result['preferred'][0]['supported'])
        self.assertTrue(result['mandatory'][0]['supported'])

    def test_missing_mandatory_is_stretch_not_rejected(self):
        self.assertEqual(screen(profile(), listing(mandatory=['Python', 'C++']))['classification'], 'reasonable stretch')

    def test_unverified_and_substring_facts_do_not_establish_skills(self):
        p = profile()
        p['facts'][0]['verified'] = False
        result = screen(p, listing())
        self.assertFalse(result['mandatory'][0]['supported'])
        p['facts'][0].update(verified=True, value='Basic Python tutorial')
        self.assertFalse(screen(p, listing())['mandatory'][0]['supported'])

    def test_no_facts_no_strong_match(self):
        p = profile()
        p['facts'] = []
        self.assertEqual(screen(p, listing())['classification'], 'eligibility confirmation required')

    def test_ead_does_not_resolve_export_eligibility(self):
        p = profile()
        p['private_notes'] = 'Pending asylum and employment authorization'
        result = screen(p, listing(export_review='unknown', description='ITAR U.S. person required.'))
        self.assertEqual(result['classification'], 'eligibility confirmation required')
        self.assertTrue(any('export' in q for q in result['questions']))

    def test_unknown_or_expired_work_authorization_requires_review(self):
        for value in ('unknown', 'no'):
            p = profile()
            p['work_authorization'] = value
            self.assertEqual(screen(p, listing())['classification'], 'eligibility confirmation required')
        p = profile()
        p['authorization_expires'] = str(date.today() - timedelta(days=1))
        self.assertEqual(screen(p, listing())['classification'], 'eligibility confirmation required')

    def test_empty_authorization_date_requires_review(self):
        p = profile()
        p['authorization_expires'] = ''
        self.assertEqual(screen(p, listing())['classification'], 'eligibility confirmation required')

    def test_no_requirements_is_never_strong(self):
        self.assertEqual(screen(profile(), listing(mandatory=[]))['classification'], 'reasonable stretch')

    def test_link_only_and_unreviewed_requirements_require_confirmation(self):
        for changes in ({'description': ''}, {'requirements_reviewed': False}, {'location': ''}):
            self.assertEqual(screen(profile(), listing(**changes))['classification'], 'eligibility confirmation required')

    def test_location_is_reviewed_not_auto_rejected(self):
        self.assertEqual(screen(profile(), listing(location='New York on-site'))['classification'], 'reasonable stretch')

    def test_incompatible_only_when_explicitly_confirmed(self):
        self.assertEqual(screen(profile(), listing(incompatibility_reason='Verified role requires an unavailable license.'))['classification'], 'incompatible')

    def test_expiry_boundary_and_closed_listing(self):
        self.assertFalse(expired(listing(deadline=str(date.today()))))
        self.assertTrue(expired(listing(deadline=str(date.today() - timedelta(days=1)))))
        self.assertTrue(expired(listing(closed=True)))
        self.assertFalse(expired(listing()))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'private')
        self.store.save_profile(profile())

    def tearDown(self):
        self.tmp.cleanup()

    def queued(self):
        j = self.store.save_job(listing())
        self.store.transition(j['id'], {'status': 'awaiting_review'})
        return j

    def test_persistence_schema_and_private_permissions(self):
        job = self.store.save_job(listing())
        reopened = Store(self.store.directory)
        self.assertEqual(reopened.job(job['id'])['title'], job['title'])
        self.assertEqual(os.stat(reopened.path).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(reopened.directory).st_mode & 0o777, 0o700)
        with reopened.connect() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 6)

    def test_private_data_rejected_inside_project(self):
        with self.assertRaisesRegex(ValueError, 'outside'):
            Store(Path(__file__).resolve().parent.parent / 'private')

    def test_fact_evidence_and_boolean_validation(self):
        for change in ({'evidence': ''}, {'verified': 'yes'}):
            p = profile()
            p['facts'][0].update(change)
            with self.assertRaises(ValueError):
                self.store.save_profile(p)
        with self.assertRaises(ValueError):
            self.store.save_profile({'work_authorization': 'yes'})

    def test_duplicate_url_tracking_and_cross_source_role(self):
        self.store.save_job(listing())
        for raw in (listing(url='https://example.org/careers/123#apply'),
                    listing(url='https://another.example/jobs/45', source='LinkedIn')):
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                self.store.save_job(raw)
        self.assertEqual(len(self.store.jobs()), 1)

    def test_url_job_identifiers_are_not_removed(self):
        self.assertNotEqual(canonical_url('https://linkedin.com/jobs?currentJobId=1'), canonical_url('https://linkedin.com/jobs?currentJobId=2'))
        for url in ('javascript:alert(1)', 'file:///etc/passwd', 'https://user:secret@example.org/job'):
            with self.assertRaises(ValueError):
                canonical_url(url)

    def test_requisition_duplicate_even_if_title_changes(self):
        self.store.save_job(listing(requisition_id='R123'))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.store.save_job(listing(requisition_id='R123', title='Other title', url='https://example.org/other'))

    def test_parallel_duplicate_intake_is_atomic(self):
        def attempt(_):
            try:
                self.store.save_job(listing())
                return 'saved'
            except (ValueError, sqlite3.IntegrityError):
                return 'blocked'
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, range(2)))
        self.assertEqual(sorted(results), ['blocked', 'saved'])

    def test_clearance_requires_evidence_and_dates_are_validated(self):
        for changes in ({'eligibility_evidence': ''}, {'deadline': '2026-02-30'}, {'closed': 'false'}):
            with self.assertRaises(ValueError):
                self.store.save_job(listing(**changes))

    def test_preparation_approval_requires_queue_and_note(self):
        job = self.store.save_job(listing())
        with self.assertRaises(ValueError):
            self.store.transition(job['id'], {'status': 'approved_for_preparation', 'note': 'Review'})
        self.store.transition(job['id'], {'status': 'awaiting_review'})
        with self.assertRaises(ValueError):
            self.store.transition(job['id'], {'status': 'approved_for_preparation'})
        result = self.store.transition(job['id'], {'status': 'approved_for_preparation', 'note': 'Reviewed listing and evidence.'})
        self.assertEqual(result['status'], 'approved_for_preparation')
        self.assertFalse(result['submitted_at'])
        self.assertEqual(result['reviews'][0]['note'], 'Reviewed listing and evidence.')
        self.assertEqual(self.store.jobs()[0]['reviews'][0]['decision'], 'approved_for_preparation')

    def test_block_expired_unknown_or_conflicting_approval(self):
        for index, changes in enumerate(({'deadline': '2000-01-01'}, {'export_review': 'unknown'}, {'incompatibility_reason': 'Confirmed conflict'})):
            j = self.store.save_job(listing(title=f'Role {index}', url=f'https://example.org/job/{index}', **changes))
            self.store.transition(j['id'], {'status': 'awaiting_review'})
            with self.assertRaises(ValueError):
                self.store.transition(j['id'], {'status': 'approved_for_preparation', 'note': 'Review'})

    def test_profile_and_listing_edits_invalidate_approval(self):
        job = self.queued()
        approve = {'status': 'approved_for_preparation', 'note': 'Reviewed'}
        self.store.transition(job['id'], approve)
        self.store.save_profile(profile())
        self.assertEqual(self.store.job(job['id'])['status'], 'awaiting_review')
        self.store.transition(job['id'], approve)
        self.store.save_job(listing(salary='$25/hour'), job['id'])
        self.assertEqual(self.store.job(job['id'])['status'], 'awaiting_review')

    def test_manual_submission_needs_date_evidence_and_blocks_reapply(self):
        job = self.queued()
        for changes in ({}, {'submitted_at': str(date.today())}, {'submitted_at': '2999-01-01', 'note': 'evidence'}):
            with self.assertRaises(ValueError):
                self.store.transition(job['id'], {'status': 'applied', **changes})
        result = self.store.transition(job['id'], {'status': 'applied', 'submitted_at': str(date.today()), 'note': 'User-entered confirmation reference'})
        self.assertEqual(result['submitted_at'], str(date.today()))
        with self.assertRaises(ValueError):
            self.store.transition(job['id'], {'status': 'awaiting_review'})

    def test_report_buckets_and_deadline_boundaries(self):
        self.store.save_job(listing(deadline=str(date.today() + timedelta(days=7)), follow_up=str(date.today())))
        report = self.store.report()
        self.assertEqual(len(report['new_opportunities']), 1)
        self.assertEqual(len(report['upcoming_deadlines']), 1)
        self.assertEqual(len(report['follow_ups_due']), 1)
        self.assertEqual(report['prepared_applications'], [])

    def test_audit_is_atomic_append_only_and_omits_profile_values(self):
        self.store.save_job(listing())
        events = self.store.audit_events()
        self.assertTrue(any(e['entity'] == 'job' for e in events))
        self.assertNotIn('SENSITIVE SYNTHETIC NOTE', json.dumps(events))
        with self.assertRaises(sqlite3.IntegrityError):
            with self.store.connect() as db:
                db.execute('DELETE FROM audit')
        before = len(self.store.audit_events())
        with self.assertRaises(ValueError):
            self.store.save_job(listing())
        self.assertEqual(len(self.store.audit_events()), before)


class HTTPTests(unittest.TestCase):
    def test_health_requires_local_session_and_exposes_no_credentials(self):
        self.assertEqual(self.request('GET','/api/health')[0],401)
        _,headers,_=self.request('GET','/')
        self.cookie=headers['Set-Cookie'].split(';')[0]
        status,_,body=self.request('GET','/api/health')
        self.assertEqual(status,200)
        value=json.loads(body)
        self.assertIn('sources',value)
        for secret in ('credential_key','refresh_token','client_secret'):
            self.assertNotIn(secret,body.decode())

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'private')
        try:
            self.server = LocalServer(0, self.store)
        except PermissionError:
            self.tmp.cleanup()
            if os.environ.get('JOBAGENT_REQUIRE_HTTP_TESTS') == '1':
                raise
            self.skipTest('Environment blocks sockets; run on the laptop for real HTTP integration.')
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.cookie = ''
        self.csrf = ''

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()

    def request(self, method, path, raw=None, extra=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        headers = {'Cookie': self.cookie}
        if method == 'POST':
            headers.update({'Origin': self.server.origin, 'X-CSRF-Token': self.csrf, 'Content-Type': 'application/json'})
        headers.update(extra or {})
        conn.request(method, path, json.dumps(raw) if raw is not None else None, headers)
        response = conn.getresponse()
        body = response.read()
        result = response.status, dict(response.getheaders()), body
        conn.close()
        return result

    def login(self):
        status, headers, body = self.request('GET', '/')
        self.assertEqual(status, 200)
        self.cookie = headers['Set-Cookie'].split(';')[0]
        status, _, body = self.request('GET', '/api/state')
        self.csrf = json.loads(body)['csrf']

    def test_no_session_cannot_read_private_data(self):
        self.assertEqual(self.request('GET', '/api/state')[0], 401)

    def test_assets_and_security_headers(self):
        self.login()
        for path in ('/', '/app.js', '/style.css'):
            status, headers, body = self.request('GET', path)
            self.assertEqual(status, 200)
            self.assertTrue(body)
            self.assertEqual(headers['Cache-Control'], 'no-store')
            self.assertIn("frame-ancestors 'none'", headers['Content-Security-Policy'])

    def test_host_origin_csrf_and_cross_site_protection(self):
        self.login()
        for headers in ({'Origin': 'https://evil.example'}, {'X-CSRF-Token': ''}, {'Host': 'evil.example'}, {'Sec-Fetch-Site': 'cross-site'}):
            self.assertEqual(self.request('POST', '/api/profile', profile(), headers)[0], 403)
        self.assertEqual(self.request('GET', '/', extra={'Host': 'evil.example'})[0], 403)

    def test_no_filesystem_traversal_or_live_routes(self):
        self.login()
        self.assertEqual(self.request('GET', '/../store.py')[0], 404)
        for path in ('/api/submit', '/api/email/send', '/api/jobs/1/submit'):
            self.assertEqual(self.request('POST', path, {})[0], 404)

    def test_malformed_requests_fail_without_changes(self):
        self.login()
        for raw in ([], {'facts': ['invalid']}, {'work_authorization': 'invented'}):
            self.assertEqual(self.request('POST', '/api/profile', raw)[0], 400)
        self.assertEqual(self.request('POST', '/api/profile', {}, {'Content-Type': 'text/plain'})[0], 400)
        self.assertEqual(self.store.profile()['name'], '')

    def test_discovery_routes_defaults_validation_and_request_protection(self):
        self.login()
        code, _, body = self.request('GET', '/api/discovery')
        self.assertEqual(code, 200)
        self.assertFalse(json.loads(body)['config']['enabled'])
        self.assertEqual(self.request('POST', '/api/discovery/run', {})[0], 400)
        self.assertEqual(self.request('POST', '/api/discovery/run', {}, {'X-CSRF-Token': ''})[0], 403)
        self.assertEqual(self.request('POST', '/api/discovery/settings', {'interval_hours': 1})[0], 400)
        from jobagent.discovery import DEFAULT_CONFIG
        self.assertEqual(self.request('POST', '/api/discovery/settings', DEFAULT_CONFIG)[0], 200)

    def test_email_routes_require_session_csrf_and_explicit_review(self):
        import base64
        from test_mail_intake import mail
        self.login()
        self.assertEqual(self.request('GET', '/api/email')[0], 200)
        self.assertEqual(self.request('POST', '/api/email/check', {})[0], 400)
        raw = {'content_base64': base64.b64encode(mail()).decode(), 'filename': 'synthetic.eml'}
        self.assertEqual(self.request('POST', '/api/email/import', raw, {'X-CSRF-Token': ''})[0], 403)
        self.assertEqual(self.request('POST', '/api/email/import', raw)[0], 200)
        self.assertEqual(self.store.jobs(), [])
        event = self.store.email_state()['events'][0]
        self.assertEqual(self.request('POST', f"/api/email/events/{event['id']}/review", {'action': 'dismiss'})[0], 200)
        self.assertEqual(self.store.pending_email_count(), 0)

    def test_pending_email_reanalysis_routes_require_csrf_and_preserve_review(self):
        from test_mail_intake import mail, employer_notice
        self.login()
        self.store.import_email(mail(subject='Re: 9001-HOUSEMAN', body=employer_notice()))
        event_id = self.store.email_state()['events'][0]['id']
        with self.store.connect() as db:
            db.execute("UPDATE email_events SET kind='unknown' WHERE id=?", (event_id,))
        path = f'/api/email/events/{event_id}/reanalyze'
        self.assertEqual(self.request('POST', path, {}, {'X-CSRF-Token':''})[0], 403)
        code, _, body = self.request('POST', path, {})
        self.assertEqual(code, 200)
        self.assertTrue(json.loads(body)['changed'])
        self.assertEqual(self.store.jobs(), [])
        self.store.review_email_event(event_id, {'action':'dismiss'})
        self.assertEqual(self.request('POST', path, {})[0], 400)

    def test_gmail_routes_require_session_consent_and_connection(self):
        self.assertEqual(self.request('GET', '/api/gmail')[0], 401)
        self.login()
        code, _, body = self.request('GET', '/api/gmail')
        self.assertEqual(code, 200)
        value = json.loads(body)
        self.assertFalse(value['connected'])
        self.assertFalse(value['config']['enabled'])
        self.assertNotIn('credential_key', value)
        self.assertEqual(self.request('POST', '/api/gmail/check', {})[0], 400)
        self.assertEqual(self.request('POST', '/api/gmail/settings', {'enabled': True})[0], 400)
        self.assertEqual(self.request('POST', '/api/gmail/settings', {})[0], 200)
        self.assertEqual(self.request('POST', '/api/gmail/disconnect', {})[0], 200)
        self.assertEqual(self.request('POST', '/api/gmail/send', {})[0], 404)

    def test_application_draft_routes_require_review_and_protect_downloads(self):
        from test_materials import draft_profile
        self.login()
        self.assertEqual(self.request('POST', '/api/profile', draft_profile())[0], 200)
        code, _, body = self.request('POST', '/api/jobs', listing())
        job = json.loads(body)
        path = f"/api/jobs/{job['id']}/prepare"
        self.assertEqual(self.request('POST', path, {}, {'X-CSRF-Token': ''})[0], 403)
        code, _, body = self.request('POST', path, {})
        self.assertEqual(code, 200)
        package = json.loads(body)
        download = f"/api/packages/{package['id']}/download?kind=resume"
        self.assertEqual(self.request('GET', download)[0], 400)
        self.assertEqual(self.request('POST', f"/api/packages/{package['id']}/approve", {'revision': 1, 'content_confirmed': True, 'note': 'Synthetic review'})[0], 200)
        code, headers, body = self.request('GET', download)
        self.assertEqual(code, 200)
        self.assertIn('attachment;', headers['Content-Disposition'])
        self.assertNotIn(b'PRIVATE', body)
        from io import BytesIO
        from zipfile import ZipFile
        code, headers, body = self.request('GET', download + '&format=docx')
        self.assertEqual(code, 200)
        self.assertEqual(headers['Content-Type'], 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')
        self.assertIn('.docx', headers['Content-Disposition'])
        with ZipFile(BytesIO(body)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertNotIn(b'PRIVATE', archive.read('word/document.xml'))
        self.assertEqual(self.request('GET', download + '&format=html')[0], 400)
        code, _, body = self.request('GET', f"/api/packages/{package['id']}/handoff")
        self.assertEqual(code, 200)
        handoff = json.loads(body)
        self.assertEqual(handoff['mode'], 'manual')
        self.assertNotIn('PRIVATE', body.decode())
        self.assertFalse(self.store.job(handoff['job_id'])['submitted_at'])
        self.assertEqual(self.request('GET', '/api/packages')[0], 200)

    def test_local_reminder_and_report_routes_never_send_messages(self):
        from datetime import date
        self.login()
        _, _, body = self.request('POST', '/api/jobs', listing())
        job = json.loads(body)
        task = {'job_id': job['id'], 'title': 'Synthetic local follow-up', 'due_date': str(date.today())}
        self.assertEqual(self.request('POST', '/api/reminders', task, {'X-CSRF-Token': ''})[0], 403)
        self.assertEqual(self.request('POST', '/api/reminders', task)[0], 200)
        self.assertEqual(self.request('GET', '/api/reminders')[0], 200)
        self.assertEqual(self.request('POST', '/api/reports/settings', {'enabled': True, 'time': '18:00'})[0], 200)
        code, _, body = self.request('POST', '/api/reports/save', {})
        self.assertEqual(code, 200)
        report_id = json.loads(body)['id']
        code, headers, body = self.request('GET', f'/api/reports/{report_id}/download')
        self.assertEqual(code, 200)
        self.assertIn('attachment;', headers['Content-Disposition'])
        self.assertIn(b'Synthetic local follow', body)
        self.assertFalse(self.store.job(job['id'])['submitted_at'])

    def test_complete_offline_workflow_and_no_submission(self):
        self.login()
        self.assertEqual(self.request('POST', '/api/profile', profile())[0], 200)
        code, _, body = self.request('POST', '/api/jobs', listing())
        self.assertEqual(code, 200)
        job = json.loads(body)
        self.assertEqual(job['screening']['classification'], 'strong match')
        self.assertEqual(self.request('POST', '/api/jobs', listing())[0], 400)
        for status in ('awaiting_review', 'approved_for_preparation'):
            self.assertEqual(self.request('POST', f"/api/jobs/{job['id']}/status", {'status': status, 'note': 'Synthetic review'})[0], 200)
        code, _, body = self.request('GET', '/api/report')
        self.assertEqual(code, 200)
        self.assertEqual(len(json.loads(body)['approved_for_preparation']), 1)
        code, _, body = self.request('GET', '/api/audit')
        self.assertEqual(code, 200)
        self.assertTrue(any(e['action'] == 'status_changed' for e in json.loads(body)))
        self.assertFalse(self.store.job(job['id'])['submitted_at'])

class InMemoryHTTPTests(HTTPTests):
    """Run the same HTTP parser, routing, and workflow checks without OS sockets."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'private')
        self.server = SimpleNamespace(store=self.store, session=secrets.token_urlsafe(32),
                                      csrf=secrets.token_urlsafe(32), server_port=8765,
                                      authority='127.0.0.1:8765', origin='http://127.0.0.1:8765')
        from jobagent.discovery import DiscoveryService
        self.server.discovery = DiscoveryService(self.store)
        from jobagent.mail_intake import EmailWatcher
        self.server.email = EmailWatcher(self.store)
        from jobagent.gmail import GmailService
        self.server.gmail = GmailService(self.store)
        self.cookie = ''
        self.csrf = ''

    def tearDown(self):
        self.tmp.cleanup()

    def request(self, method, path, raw=None, extra=None):
        headers = {'Host': self.server.authority, 'Cookie': self.cookie}
        if method == 'POST':
            headers.update({'Origin': self.server.origin, 'X-CSRF-Token': self.csrf, 'Content-Type': 'application/json'})
        headers.update(extra or {})
        payload = json.dumps(raw).encode() if raw is not None else b''
        headers['Content-Length'] = str(len(payload))
        packet = (f'{method} {path} HTTP/1.0\r\n' + ''.join(f'{k}: {v}\r\n' for k, v in headers.items()) + '\r\n').encode() + payload
        class MemorySocket:
            def __init__(self, source):
                self.source = io.BytesIO(source)
                self.output = io.BytesIO()
            def makefile(self, *args):
                return self.source
            def settimeout(self, timeout):
                pass
            def sendall(self, data):
                self.output.write(data)
        connection = MemorySocket(packet)
        Handler(connection, ('127.0.0.1', 10000), self.server)
        response = http.client.HTTPResponse(MemorySocket(connection.output.getvalue()))
        response.begin()
        return response.status, dict(response.getheaders()), response.read()


if __name__ == '__main__':
    unittest.main()
