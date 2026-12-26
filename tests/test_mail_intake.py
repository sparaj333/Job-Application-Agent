"""Synthetic .eml messages only. No mailbox, network, or employer activity."""
import base64
from datetime import date
from email.message import EmailMessage
from pathlib import Path
import tempfile
import unittest

from jobagent.mail_intake import (EmailWatcher, MAX_EMAIL_BYTES, decode_upload,
                                 job_link, parse_email, settings)
from jobagent.store import Store
from test_agent import listing


def mail(subject='Job alert', body=None, html=None, identifier='<synthetic@example.invalid>'):
    message = EmailMessage()
    message['From'] = 'Synthetic Recruiter <alerts@example.invalid>'
    message['To'] = 'synthetic-applicant@example.invalid'
    message['Subject'] = subject
    message['Message-ID'] = identifier
    message['Date'] = 'Wed, 23 Dec 2026 10:00:00 -0800'
    message.set_content(body or 'Employer: Synthetic Employer\nPosition: Desktop Support Technician\nLocation: California\nSalary: $25/hour\nhttps://example.org/jobs/123\n')
    if html:
        message.add_alternative(html, subtype='html')
    return message.as_bytes()


def employer_notice():
    return ('Dear applicant:\nYou requested that we notify you of new employment opportunities that match your requirements.\n'
            'The following new position is available for your consideration:\nHOUSEMAN-9001.\n'
            'To view this opening, click on the link below:\nApply Now\nSincerely,\n'
            "Example Resort & Casino's Recruitment\nStop Notifications\nRemove Me\n")


def match_notice():
    return ('Hi APPLICANT,\nYour technical background could be a good match. '
            "If interested, you can apply now or view the job description for more details.\n\n"
            'Engineering Service Representative 1\nExample Lab\nSampletown, CA\n'
            'Salary: $70,000 - $118,000 a year\nJob type: Full-time\nSchedule: Flextime\n'
            'Work setting: Industrial laboratory\nView job: https://cts.indeed.com/v3/SYNTHETIC_NOT_A_REAL_LINK\n'
            'No: https://cts.indeed.com/v3/SYNTHETIC_NO\nEdit profile: https://cts.indeed.com/v3/SYNTHETIC_PROFILE\n'
            'This job match email is sponsored by the employer.\n')


class MailParserTests(unittest.TestCase):
    def test_plain_alert_extracts_explicit_details_and_direct_job_link(self):
        parsed = parse_email(mail(), 'alert.eml')
        self.assertEqual(len(parsed['proposals']), 1)
        proposal = parsed['proposals'][0]
        self.assertEqual(proposal['kind'], 'job_alert')
        self.assertEqual(proposal['payload']['employer'], 'Synthetic Employer')
        self.assertEqual(proposal['payload']['title'], 'Desktop Support Technician')
        self.assertEqual(proposal['payload']['url'], 'https://example.org/jobs/123')
        self.assertTrue(any('unverified' in value for value in parsed['warnings']))

    def test_html_digest_extracts_multiple_titles_without_reusing_global_employer(self):
        parsed = parse_email(mail(body='Job recommendations', html='<a href="https://example.org/jobs/1">Junior Developer at Example One</a><a href="https://example.org/jobs/2">Electronics Technician at Example Two</a>'))
        self.assertEqual(len(parsed['proposals']), 2)
        self.assertEqual(parsed['proposals'][0]['payload']['employer'], 'Example One')
        self.assertEqual(parsed['proposals'][1]['payload']['employer'], 'Example Two')

    def test_employer_notice_without_retained_link_is_a_job_alert_not_a_confirmation(self):
        parsed = parse_email(mail(subject='Re: 9001-HOUSEMAN', body=employer_notice()))
        event = parsed['proposals'][0]
        self.assertEqual(event['kind'], 'job_alert')
        self.assertEqual(event['payload']['title'], 'HOUSEMAN')
        self.assertEqual(event['payload']['requisition_id'], '9001')
        self.assertEqual(event['payload']['employer'], 'Example Resort & Casino')
        self.assertEqual(event['payload']['url'], '')
        self.assertEqual(event['payload']['suggested_status'], '')
        self.assertTrue(any('No direct job links' in warning for warning in parsed['warnings']))

    def test_visible_job_match_block_extracts_details_without_tracking_url(self):
        parsed = parse_email(mail(subject='A new match for you', body=match_notice()))
        payload = parsed['proposals'][0]['payload']
        self.assertEqual(parsed['proposals'][0]['kind'], 'job_alert')
        self.assertEqual(payload['title'], 'Engineering Service Representative 1')
        self.assertEqual(payload['employer'], 'Example Lab')
        self.assertEqual(payload['location'], 'Sampletown, CA')
        self.assertEqual(payload['salary'], '$70,000 - $118,000 a year')
        self.assertEqual(payload['url'], '')
        self.assertNotIn('technical background', str(payload))
        self.assertNotIn('SYNTHETIC_PROFILE', str(payload))

    def test_job_match_intro_can_wrap_without_needing_the_footer(self):
        body = match_notice().replace('you can apply now or view the job description', 'you can apply now\nor view the job description')
        body = body.replace('This job match email is sponsored by the employer.', '')
        event = parse_email(mail(subject='A new match for you', body=body))['proposals'][0]
        self.assertEqual(event['kind'], 'job_alert')
        self.assertEqual(event['payload']['title'], 'Engineering Service Representative 1')

    def test_multiple_job_match_blocks_and_conflicting_explicit_fields_are_not_merged(self):
        parsed = parse_email(mail(subject='Job match email', body=match_notice()+match_notice().replace('Example Lab','Other Lab')))
        self.assertEqual(parsed['proposals'][0]['payload']['title'], '')
        self.assertEqual(parsed['proposals'][0]['payload']['employer'], '')
        parsed = parse_email(mail(subject='Job match email', body='Position: A conflicting title\n'+match_notice()))
        self.assertEqual(parsed['proposals'][0]['payload']['title'], 'A conflicting title')
        self.assertEqual(parsed['proposals'][0]['payload']['employer'], '')

    def test_conflicting_or_multiple_announcements_do_not_choose_a_role(self):
        for subject, body in [('Re: 9002-HOUSEMAN', employer_notice()),
                              ('New employment opportunities', employer_notice()+employer_notice().replace('HOUSEMAN-9001','TECHNICIAN-9002'))]:
            event = parse_email(mail(subject=subject, body=body))['proposals'][0]
            self.assertEqual(event['payload']['title'], '')
            self.assertEqual(event['payload']['employer'], '')
            self.assertFalse(event['payload']['url'])

    def test_rejection_subject_does_not_become_a_new_alert_from_quoted_template(self):
        event = parse_email(mail(subject='Unfortunately not selected', body=employer_notice()))['proposals'][0]
        self.assertEqual(event['kind'], 'rejection')
        self.assertEqual(event['payload']['title'], '')

    def test_attachments_attached_messages_and_html_scripts_are_ignored(self):
        message = EmailMessage()
        message['Subject'] = 'Job alert'
        message.set_content('A job alert with no direct links.')
        message.add_alternative('<script>doNotExecute()</script><p>Readable notice</p>', subtype='html')
        message.add_attachment(b'CONFIDENTIAL ATTACHMENT', maintype='application', subtype='octet-stream', filename='private.bin')
        parsed = parse_email(message.as_bytes())
        self.assertNotIn('CONFIDENTIAL ATTACHMENT', parsed['body'])
        self.assertNotIn('doNotExecute', parsed['body'])
        self.assertTrue(any('attachment' in warning for warning in parsed['warnings']))

    def test_encoded_headers_and_html_only_text_are_decoded(self):
        message = EmailMessage()
        message['Subject'] = 'Job alert – technician'
        message.set_content('<p>Employer: Example</p><p>Position: Technician</p><a href="https://example.org/jobs/3">Technician</a>', subtype='html')
        result = parse_email(message.as_bytes())
        self.assertIn('technician', result['subject'])
        self.assertNotIn('<p>', result['body'])
        self.assertEqual(result['proposals'][0]['payload']['title'], 'Technician')

    def test_tracking_private_auth_and_non_job_links_are_never_followed(self):
        for url in ('https://example.org/unsubscribe', 'https://example.org/redirect?url=https://example.org/jobs/2',
                    'http://127.0.0.1/jobs/1', 'https://example.org/jobs/1?token=private',
                    'https://linkedin.com/login',
                    'javascript:alert(1)', 'https://example.org/about'):
            with self.subTest(url=url):
                self.assertIsNone(job_link(url))
        self.assertIsNotNone(job_link('https://www.linkedin.com/jobs/view/123'))
        self.assertIsNotNone(job_link('https://www.indeed.com/viewjob?jk=123'))
        self.assertIsNotNone(job_link('https://school.joinhandshake.com/stu/jobs/123'))

    def test_status_types_are_proposals_and_message_dates_are_not_submission_dates(self):
        for subject, expected in (('Application received', 'confirmation'), ('Interview invitation', 'interview'), ('Unfortunately not selected', 'rejection'), ('A recruiter reaching out', 'recruiter')):
            result = parse_email(mail(subject=subject, body='A synthetic message.'))
            event = result['proposals'][0]
            self.assertEqual(event['kind'], expected)
            self.assertNotIn('submitted_at', event['payload'])

    def test_same_id_changed_body_has_different_fingerprint(self):
        first = parse_email(mail(body='First message'))
        second = parse_email(mail(body='Changed message'))
        self.assertEqual(first['message_identifier'], second['message_identifier'])
        self.assertNotEqual(first['digest'], second['digest'])

    def test_size_bad_base64_and_non_email_inputs_are_rejected(self):
        for raw in (b'', b'not an email', b'x' * (MAX_EMAIL_BYTES + 1)):
            with self.assertRaises(ValueError):
                parse_email(raw)
        with self.assertRaises(ValueError):
            decode_upload({'content_base64': '%%%invalid'})
        self.assertEqual(decode_upload({'content_base64': base64.b64encode(mail()).decode()}), mail())

    def test_repeated_structured_fields_are_not_silently_assigned(self):
        result = parse_email(mail(body='Employer: One\nEmployer: Two\nPosition: Technician\nhttps://example.org/jobs/1'))
        self.assertEqual(result['proposals'][0]['payload']['employer'], '')


class MailStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'private')

    def tearDown(self):
        self.tmp.cleanup()

    def first_event(self):
        return self.store.email_state()['events'][0]

    def test_import_is_idempotent_and_creates_no_jobs_or_status_changes(self):
        first = self.store.import_email(mail())
        second = self.store.import_email(mail())
        self.assertFalse(first['duplicate'])
        self.assertTrue(second['duplicate'])
        self.assertEqual(self.store.jobs(), [])
        self.assertEqual(self.store.pending_email_count(), 1)
        self.assertEqual(self.store.report()['pending_email_reviews'], 1)

    def legacy_notice(self):
        self.store.import_email(mail(subject='Re: 9001-HOUSEMAN', body=employer_notice()))
        event = self.first_event()
        with self.store.connect() as db:
            db.execute("UPDATE email_events SET kind='unknown',payload=? WHERE id=?", ('{"url":"","title":"","employer":"","suggested_status":""}',event['id']))
        return event['id']

    def test_pending_unknown_can_reanalyze_saved_text_without_new_job_or_duplicate(self):
        event_id = self.legacy_notice()
        self.assertTrue(self.store.reanalyze_email_event(event_id)['changed'])
        event = self.first_event()
        self.assertEqual(event['id'], event_id)
        self.assertEqual(event['kind'], 'job_alert')
        self.assertEqual(event['payload']['requisition_id'], '9001')
        self.assertEqual(event['payload']['employer'], 'Example Resort & Casino')
        self.assertEqual(self.store.jobs(), [])
        self.assertEqual(self.store.pending_email_count(), 1)
        self.assertFalse(self.store.reanalyze_email_event(event_id)['changed'])
        with self.assertRaises(ValueError):
            self.store.review_email_event(event_id, {'action':'create_job','job':{'employer':event['payload']['employer'],'title':event['payload']['title'],'url':''}})
        self.assertEqual(self.store.pending_email_count(), 1)

    def test_saved_unknown_match_reanalysis_fills_fields_without_reading_profile(self):
        self.store.import_email(mail(subject='A new match for you', body=match_notice()))
        event_id = self.first_event()['id']
        with self.store.connect() as db:
            db.execute("UPDATE email_events SET kind='unknown',payload=? WHERE id=?", ('{"url":"","title":"","employer":"","location":"","salary":""}',event_id))
        before = self.store.profile()
        self.assertTrue(self.store.reanalyze_email_event(event_id)['changed'])
        payload = self.first_event()['payload']
        self.assertEqual(payload['employer'], 'Example Lab')
        self.assertEqual(payload['location'], 'Sampletown, CA')
        self.assertEqual(payload['salary'], '$70,000 - $118,000 a year')
        self.assertEqual(payload['url'], '')
        self.assertEqual(self.store.profile(), before)
        self.assertEqual(self.store.jobs(), [])

    def test_reanalysis_preserves_reviewed_events_and_unrelated_unknown_text(self):
        event_id = self.legacy_notice()
        self.store.review_email_event(event_id, {'action':'dismiss'})
        with self.assertRaises(ValueError):
            self.store.reanalyze_email_event(event_id)
        self.store.import_email(mail(subject='A personal greeting', body='Hello, see you soon.', identifier='<other@example.invalid>'))
        event = self.first_event()
        self.assertFalse(self.store.reanalyze_email_event(event['id'])['changed'])
        self.assertEqual(self.first_event()['kind'], 'unknown')

    def test_conflicting_message_id_is_retained_with_warning(self):
        self.store.import_email(mail(body='First message'))
        self.store.import_email(mail(body='Another message'))
        self.assertEqual(len(self.store.email_state()['messages']), 2)
        self.assertTrue(any('same Message-ID' in value for value in self.store.email_state()['messages'][0]['warnings']))

    def test_review_creates_unreviewed_job_and_is_one_use(self):
        self.store.import_email(mail())
        event = self.first_event()
        raw = {'action': 'create_job', 'job': listing()}
        result = self.store.review_email_event(event['id'], raw)
        self.assertFalse(result['already_reviewed'])
        job = self.store.jobs()[0]
        self.assertEqual(job['source'], 'Email alert · Employer / other')
        self.assertFalse(job['requirements_reviewed'])
        self.assertEqual(job['export_review'], 'unknown')
        self.assertEqual(job['status'], 'new')
        self.assertFalse(job['submitted_at'])
        self.assertTrue(self.store.review_email_event(event['id'], raw)['already_reviewed'])
        self.assertEqual(len(self.store.jobs()), 1)

    def test_existing_duplicate_is_linked_without_overwriting_review_or_fields(self):
        job = self.store.save_job(listing(salary='Verified private pay note'))
        self.store.transition(job['id'], {'status': 'awaiting_review', 'note': 'Existing review'})
        self.store.import_email(mail())
        self.store.review_email_event(self.first_event()['id'], {'action': 'create_job', 'job': listing()})
        self.assertEqual(len(self.store.jobs()), 1)
        existing = self.store.job(job['id'])
        self.assertEqual(existing['salary'], 'Verified private pay note')
        self.assertEqual(existing['status'], 'awaiting_review')

    def test_status_change_needs_explicit_job_date_note_and_is_atomic(self):
        job = self.store.save_job(listing())
        self.store.import_email(mail(subject='Interview invitation', body='Please schedule an interview.'))
        event = self.first_event()
        for data in ({'action': 'update_status', 'status': 'interview'},
                     {'action': 'update_status', 'status': 'interview', 'job_id': job['id'], 'note': 'Reviewed original'}):
            with self.assertRaises(ValueError):
                self.store.review_email_event(event['id'], data)
            self.assertEqual(self.store.job(job['id'])['status'], 'new')
            self.assertEqual(self.first_event()['status'], 'pending')
        result = self.store.review_email_event(event['id'], {'action': 'update_status', 'status': 'interview',
            'job_id': job['id'], 'note': 'Confirmed job and original application date', 'submitted_at': str(date.today())})
        self.assertEqual(result['job_id'], job['id'])
        self.assertEqual(self.store.job(job['id'])['status'], 'interview')
        self.assertEqual(self.first_event()['status'], 'accepted')

    def test_email_cannot_approve_preparation_or_submit_an_application(self):
        job = self.store.save_job(listing())
        self.store.import_email(mail(subject='Application confirmation', body='Application received.'))
        event = self.first_event()
        with self.assertRaises(ValueError):
            self.store.review_email_event(event['id'], {'action': 'update_status', 'status': 'approved_for_preparation', 'job_id': job['id'], 'note': 'Untrusted email says approve'})
        self.assertEqual(self.store.job(job['id'])['status'], 'new')

    def test_dismiss_keeps_message_and_audit_omits_private_content(self):
        self.store.import_email(mail(body='PRIVATE SYNTHETIC MESSAGE CONTENT'))
        self.store.review_email_event(self.first_event()['id'], {'action': 'dismiss', 'note': 'Not relevant'})
        self.assertEqual(self.store.pending_email_count(), 0)
        self.assertEqual(len(self.store.email_state()['messages']), 1)
        self.assertNotIn('PRIVATE SYNTHETIC', str(self.store.audit_events()))

    def test_schema2_migration_preserves_existing_profile_jobs_and_discovery_settings(self):
        self.store.save_profile({'name': 'Synthetic migration'})
        job = self.store.save_job(listing())
        before = self.store.discovery_config()
        with self.store.connect() as db:
            for table in ('email_file_reads', 'email_events', 'email_messages', 'email_settings'):
                db.execute('DROP TABLE ' + table)
            db.execute('PRAGMA user_version=2')
        reopened = Store(self.store.directory)
        self.assertEqual(reopened.profile()['name'], 'Synthetic migration')
        self.assertEqual(reopened.job(job['id'])['title'], job['title'])
        self.assertEqual(reopened.discovery_config(), before)
        self.assertFalse(reopened.email_settings()['enabled'])
        with reopened.connect() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 6)


class FolderWatcherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.folder = self.root / 'mail'
        self.folder.mkdir()
        self.store = Store(self.root / 'private')
        self.watcher = EmailWatcher(self.store)

    def tearDown(self):
        self.watcher.stop()
        self.tmp.cleanup()

    def enable(self):
        self.store.save_email_settings({'enabled': True, 'folder': str(self.folder)})

    def test_disabled_default_never_reads_folder(self):
        (self.folder / 'one.eml').write_bytes(mail())
        self.assertEqual(self.watcher.scan_once()['imported'], 0)
        self.assertEqual(self.store.email_state()['messages'], [])

    def test_enabled_folder_imports_once_keeps_original_and_ignores_non_mail_and_symlinks(self):
        self.enable()
        path = self.folder / 'one.eml'
        path.write_bytes(mail())
        (self.folder / 'not-mail.txt').write_bytes(mail())
        (self.folder / 'link.eml').symlink_to(path)
        self.assertEqual(self.watcher.scan_once()['imported'], 1)
        self.assertEqual(self.watcher.scan_once()['imported'], 0)
        self.assertEqual(path.read_bytes(), mail())
        self.assertEqual(len(self.store.email_state()['messages']), 1)

    def test_bad_files_are_recorded_without_repeated_processing(self):
        self.enable()
        path = self.folder / 'bad.eml'
        path.write_bytes(b'not an email')
        self.assertEqual(self.watcher.scan_once()['failed'], 1)
        self.assertIn('malformed', self.store.email_state()['last_error'])
        self.assertEqual(self.watcher.scan_once()['failed'], 0)
        self.assertEqual(self.store.email_state()['cached_file_failures'], 1)
        path.write_bytes(mail())
        self.assertEqual(self.watcher.scan_once()['imported'], 1)
        self.assertEqual(self.store.email_state()['cached_file_failures'], 0)

    def test_missing_folder_failure_is_visible(self):
        self.store.save_email_settings({'enabled': True, 'folder': str(self.root / 'missing')})
        self.watcher.scan_once()
        self.assertIn('could not be read', self.store.email_state()['last_error'])

    def test_git_project_and_relative_paths_are_rejected(self):
        for folder in ('relative/folder', str(Path(__file__).resolve().parent.parent / 'emails')):
            with self.assertRaises(ValueError):
                settings({'enabled': True, 'folder': folder})
        with self.assertRaises(ValueError):
            settings({'enabled': True, 'folder': ''})
        repo = self.root / 'other-repo'
        (repo / '.git').mkdir(parents=True)
        (repo / '.git' / 'HEAD').write_text('ref: refs/heads/main\n')
        with self.assertRaises(ValueError):
            settings({'enabled': True, 'folder': str(repo / 'mail')})


if __name__ == '__main__':
    unittest.main()
