"""Public-feed discovery tests use synthetic payloads and mocked HTTP only."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from jobagent.discovery import (DEFAULT_CONFIG, MAX_BYTES, DiscoveryService,
    NoRedirect, feed_url, fetch_json, parse_feed, plain, relevance,
    safe_listing_url, validate_config)
from jobagent.store import Store


def config(**updates):
    value = deepcopy(DEFAULT_CONFIG)
    value.update(enabled=True, scheduled=False, terms=['technician', 'software'], locations=['California'])
    value.update(updates)
    return value


def remotive(**updates):
    job = {'id': 123, 'company_name': 'Synthetic Employer', 'title': 'Junior software technician',
           'url': 'https://remotive.com/remote-jobs/software-dev/synthetic-123',
           'candidate_required_location': 'California, USA', 'salary': '$25–30/hour',
           'description': '<p>Python and electronics.</p><h3>Requirements</h3><ul><li>Python</li></ul><h3>Preferred qualifications</h3><ul><li>SQL</li></ul><h3>Benefits</h3><p>Training</p>'}
    job.update(updates)
    return job


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.source = deepcopy(DEFAULT_CONFIG['sources'][0])

    def test_remotive_details_require_review_and_keep_attribution(self):
        rows, invalid = parse_feed(self.source, {'jobs': [remotive()]})
        self.assertEqual(invalid, 0)
        external_id, job = rows[0]
        self.assertEqual(external_id, '123')
        self.assertEqual(job['employer'], 'Synthetic Employer')
        self.assertEqual(job['salary'], '$25–30/hour')
        self.assertEqual(job['mandatory'], ['Python'])
        self.assertEqual(job['preferred'], ['SQL'])
        self.assertFalse(job['requirements_reviewed'])
        self.assertEqual(job['export_review'], 'unknown')
        self.assertEqual(job['source'], 'Remotive')
        self.assertTrue(job['url'].startswith('https://remotive.com/'))
        self.assertEqual(job['deadline'], '')

    def test_greenhouse_details_and_encoded_html(self):
        source = {'provider': 'greenhouse', 'board': 'synthetic', 'employer': 'Synthetic Robotics', 'enabled': True}
        rows, invalid = parse_feed(source, {'jobs': [{'id': 10, 'title': 'Manufacturing technician',
            'location': {'name': 'Santa Rosa, California'}, 'requisition_id': 'R-20',
            'absolute_url': 'https://job-boards.greenhouse.io/synthetic/jobs/10',
            'content': '&lt;p&gt;Paid training&lt;/p&gt;'}]})
        self.assertEqual(invalid, 0)
        self.assertEqual(rows[0][1]['employer'], 'Synthetic Robotics')
        self.assertEqual(rows[0][1]['description'], 'Paid training')
        self.assertEqual(rows[0][1]['requisition_id'], 'R-20')
        self.assertEqual(rows[0][1]['salary'], '')

    def test_bad_rows_are_counted_without_losing_valid_rows(self):
        rows, invalid = parse_feed(self.source, {'jobs': [None, remotive(url='javascript:evil()'), remotive()]})
        self.assertEqual((len(rows), invalid), (1, 2))
        with self.assertRaises(ValueError):
            parse_feed(self.source, {'error': 'unexpected'})

    def test_remotive_cannot_replace_the_source_attribution_link(self):
        rows, invalid = parse_feed(self.source, {'jobs': [remotive(url='https://another.example/job')]})
        self.assertEqual((rows, invalid), ([], 1))

    def test_strip_active_html_and_keep_text(self):
        value = plain('<h3>Requirements</h3><script>privateAttack()</script><style>hide</style><li>Python &amp; SQL</li>')
        self.assertIn('Python & SQL', value)
        self.assertNotIn('privateAttack', value)
        self.assertNotIn('<', value)

    def test_listing_links_reject_private_addresses_and_credentials(self):
        for url in ('http://127.0.0.1/jobs', 'http://169.254.169.254/latest',
                    'http://localhost/jobs', 'http://x.internal/jobs', 'https://user:secret@example.com/jobs'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                safe_listing_url(url)

    def test_configuration_restricts_requests_to_supported_feed_shapes(self):
        for board in ('../../private', 'example?x=1', 'https://localhost', 'a/b'):
            with self.assertRaises(ValueError):
                validate_config(config(sources=[{'provider': 'greenhouse', 'employer': 'Example', 'board': board}]))
        for hours in (1, 0, True, '24'):
            with self.assertRaises(ValueError):
                validate_config(config(interval_hours=hours))
        self.assertEqual(feed_url(self.source), 'https://remotive.com/api/remote-jobs?limit=200')

    def test_local_relevance_uses_profile_but_never_calls_network(self):
        rows, _ = parse_feed(self.source, {'jobs': [remotive()]})
        profile = {'facts': [{'value': 'Python', 'verified': True}], 'locations': ['California'],
                   'private_notes': 'DO NOT TRANSMIT', 'email': 'private@example.invalid'}
        match = relevance(rows[0][1], profile, config())
        self.assertGreater(match['score'], 10)
        self.assertTrue(any('Python' in reason for reason in match['reasons']))
        self.assertNotIn('DO NOT TRANSMIT', json.dumps(match))
        self.assertIsNone(relevance({**rows[0][1], 'title': 'Accountant'}, profile, config()))

    def test_location_preferences_are_soft_by_default_and_remote_is_not_eligibility(self):
        rows, _ = parse_feed(self.source, {'jobs': [remotive(candidate_required_location='United Kingdom')]})
        self.assertIsNotNone(relevance(rows[0][1], {}, config()))
        self.assertIsNone(relevance(rows[0][1], {}, config(strict_locations=True)))

    def test_http_request_contains_no_applicant_data_and_redirects_are_blocked(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = b'{"jobs":[]}'
        opener = Mock()
        opener.open.return_value = response
        with patch('jobagent.discovery.build_opener', return_value=opener):
            self.assertEqual(fetch_json(self.source), {'jobs': []})
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), 'GET')
        self.assertIsNone(request.data)
        self.assertEqual(request.full_url, feed_url(self.source))
        self.assertEqual(opener.open.call_args.kwargs['timeout'], 12)
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, '', {}, 'http://localhost/'))

    def test_rate_limit_and_oversized_responses_are_not_retried(self):
        opener = Mock()
        opener.open.side_effect = HTTPError('https://remotive.com', 429, 'slow down', {}, None)
        with patch('jobagent.discovery.build_opener', return_value=opener), self.assertRaisesRegex(ValueError, 'rate limit'):
            fetch_json(self.source)
        self.assertEqual(opener.open.call_count, 1)
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = b' ' * (MAX_BYTES + 1)
        opener.open.side_effect = None
        opener.open.return_value = response
        with patch('jobagent.discovery.build_opener', return_value=opener), self.assertRaisesRegex(ValueError, '8 MB'):
            fetch_json(self.source)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'private')
        self.fetcher = Mock(return_value={'jobs': [remotive()]})
        self.service = DiscoveryService(self.store, self.fetcher)

    def tearDown(self):
        self.service.stop()
        self.tmp.cleanup()

    def enable(self, **updates):
        self.store.save_discovery_config(config(**updates))

    def make_due(self):
        with self.store.connect() as db:
            db.execute("UPDATE discovery_sources SET next_due='2000-01-01T00:00:00+00:00'")

    def test_disabled_by_default_no_request_or_job(self):
        self.assertFalse(self.store.discovery_config()['enabled'])
        self.assertEqual(self.service.run_once(), {'disabled': True})
        self.fetcher.assert_not_called()
        self.assertEqual(self.store.jobs(), [])
        with self.assertRaises(ValueError):
            self.service.trigger()

    def test_automatic_import_populates_details_and_audit(self):
        self.enable()
        total = self.service.run_once()
        self.assertEqual(total['added'], 1)
        job = self.store.jobs()[0]
        self.assertEqual(job['employer'], 'Synthetic Employer')
        self.assertEqual(job['status'], 'new')
        self.assertFalse(job['submitted_at'])
        self.assertEqual(job['discovery']['source_key'], 'remotive:')
        self.assertEqual(job['screening']['classification'], 'eligibility confirmation required')
        self.assertTrue(any(e['action'] == 'job_discovered' for e in self.store.audit_events()))
        self.assertEqual(self.store.report()['discovery_runs'][0]['status'], 'completed')

    def test_repeat_button_and_restart_respect_persisted_source_interval(self):
        self.enable(interval_hours=6)
        self.service.run_once()
        self.assertEqual(self.service.run_once()['skipped'], 1)
        reopened = DiscoveryService(Store(self.store.directory), self.fetcher)
        self.assertEqual(reopened.run_once()['skipped'], 1)
        self.assertEqual(self.fetcher.call_count, 1)
        state = self.store.discovery_state()['sources']['remotive:']
        self.assertGreaterEqual((datetime.fromisoformat(state['next_due']) - datetime.fromisoformat(state['last_attempt'])).total_seconds(), 6 * 3600)

    def test_deduplication_preserves_manual_edits_reviews_and_submission(self):
        self.enable()
        self.service.run_once()
        job = self.store.jobs()[0]
        job['salary'] = 'Manually reviewed salary'
        self.store.save_job(job, job['id'])
        self.store.transition(job['id'], {'status': 'awaiting_review', 'note': 'My private note'})
        self.make_due()
        result = self.service.run_once()
        self.assertEqual(result['duplicates'], 1)
        jobs = self.store.jobs()
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]['salary'], 'Manually reviewed salary')
        self.assertEqual(jobs[0]['status'], 'awaiting_review')
        self.assertEqual(jobs[0]['reviews'][0]['note'], 'My private note')

    def test_failures_are_persisted_and_do_not_tight_retry(self):
        self.enable()
        self.fetcher.side_effect = ValueError('Untrusted payload might contain private text')
        result = self.service.run_once()
        self.assertEqual(result['failed'], 1)
        run = self.store.discovery_state()['runs'][0]
        self.assertEqual(run['status'], 'failed')
        self.assertNotIn('Untrusted payload', run['error'])
        self.assertEqual(self.service.run_once()['skipped'], 1)
        self.assertEqual(self.fetcher.call_count, 1)

    def test_one_failed_feed_does_not_lose_another_feeds_results(self):
        source2 = {'provider': 'greenhouse', 'board': 'synthetic', 'employer': 'Synthetic Robotics', 'enabled': True}
        self.enable(sources=[DEFAULT_CONFIG['sources'][0], source2])
        self.fetcher.side_effect = [ValueError('failed'), {'jobs': [{'id': 8, 'title': 'Electronics technician',
            'absolute_url': 'https://job-boards.greenhouse.io/synthetic/jobs/8', 'content': '<p>Paid training.</p>',
            'location': {'name': 'California'}}]}]
        result = self.service.run_once()
        self.assertEqual((result['failed'], result['added']), (1, 1))
        self.assertEqual(len(self.store.discovery_state()['runs']), 2)

    def test_disabling_during_fetch_stops_imports(self):
        self.enable()
        def fetch(source):
            self.store.save_discovery_config(config(enabled=False))
            return {'jobs': [remotive()]}
        self.service.fetcher = fetch
        self.service.run_once()
        self.assertEqual(self.store.jobs(), [])
        self.assertEqual(self.store.discovery_state()['runs'][0]['status'], 'failed')

    def test_atomic_claims_across_service_instances(self):
        self.enable()
        first = self.store.claim_discovery_source('remotive:', 24)
        self.assertIsInstance(first, int)
        second = Store(self.store.directory).claim_discovery_source('remotive:', 24)
        self.assertIsNone(second)
        self.make_due()
        self.store.claim_discovery_source('remotive:', 24)
        runs = self.store.discovery_state()['runs']
        self.assertEqual(runs[1]['status'], 'interrupted')

    def test_worker_rejects_overlapping_searches_and_returns_promptly(self):
        self.enable()
        entered, release = threading.Event(), threading.Event()
        def fetch(source):
            entered.set()
            release.wait(3)
            return {'jobs': []}
        self.service.fetcher = fetch
        self.assertTrue(self.service.trigger()['started'])
        self.assertTrue(entered.wait(2))
        self.assertFalse(self.service.trigger()['started'])
        self.assertTrue(self.service.state()['running'])
        release.set()
        self.service.worker.join(timeout=3)
        self.assertFalse(self.service.state()['running'])

    def test_scheduler_only_triggers_when_both_options_are_enabled(self):
        for enabled, scheduled, expected in ((False, True, False), (True, False, False), (True, True, True)):
            service = DiscoveryService(self.store, self.fetcher)
            self.store.save_discovery_config(config(enabled=enabled, scheduled=scheduled))
            service.trigger = Mock()
            service.stop_event.wait = lambda seconds: service.stop_event.set()
            service._schedule()
            self.assertEqual(service.trigger.called, expected)

    def test_v1_migration_preserves_profile_jobs_audit_and_stays_disabled(self):
        self.store.save_profile({'name': 'Synthetic migration fixture'})
        from test_agent import listing
        job = self.store.save_job(listing())
        before = len(self.store.audit_events())
        with self.store.connect() as db:
            for table in ('discovery_items', 'discovery_runs', 'discovery_sources', 'discovery_config'):
                db.execute('DROP TABLE '+table)
            db.execute('PRAGMA user_version=1')
        migrated = Store(self.store.directory)
        self.assertEqual(migrated.profile()['name'], 'Synthetic migration fixture')
        self.assertEqual(migrated.job(job['id'])['title'], job['title'])
        self.assertEqual(len(migrated.audit_events()), before)
        self.assertFalse(migrated.discovery_config()['enabled'])
        with migrated.connect() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 6)


class LeverFeedTests(unittest.TestCase):
    def setUp(self):
        self.source = {'provider': 'lever', 'board': 'synthetic', 'employer': 'Synthetic Robotics', 'enabled': True}
        self.row = {'id': 'post-123', 'text': 'Desktop Support Technician',
                    'hostedUrl': 'https://jobs.lever.co/synthetic/post-123',
                    'applyUrl': 'https://jobs.lever.co/synthetic/post-123/apply',
                    'categories': {'location': 'California', 'allLocations': ['California', 'California', 'Nevada']},
                    'workplaceType': 'hybrid', 'description': '<p>Maintain computers.</p>',
                    'lists': [{'text': 'Requirements', 'content': '<li>Python</li>'},
                              {'text': 'Preferred qualifications', 'content': '<li>SQL</li>'}],
                    'salaryRange': {'currency': 'USD', 'interval': 'per-hour', 'min': 25, 'max': 30},
                    'additional': '<p>Training provided.</p>'}

    def test_lever_uses_only_fixed_public_get_endpoint(self):
        self.assertEqual(feed_url(self.source), 'https://api.lever.co/v0/postings/synthetic?mode=json&limit=500')
        self.assertNotIn('apply', feed_url(self.source))
        for board in ('../../etc', 'example?key=secret', 'http://localhost', 'x#fragment'):
            with self.assertRaises(ValueError):
                feed_url({**self.source, 'board': board})

    def test_parse_lever_details_salary_and_list_sections(self):
        rows, invalid = parse_feed(self.source, [self.row])
        self.assertEqual(invalid, 0)
        external_id, job = rows[0]
        self.assertEqual(external_id, 'post-123')
        self.assertEqual(job['title'], 'Desktop Support Technician')
        self.assertEqual(job['location'], 'California; Nevada · hybrid')
        self.assertEqual(job['salary'], 'USD 25–30 / per-hour')
        self.assertEqual(job['url'], self.row['hostedUrl'])
        self.assertNotEqual(job['url'], self.row['applyUrl'])
        self.assertEqual(job['mandatory'], ['Python'])
        self.assertEqual(job['preferred'], ['SQL'])
        self.assertIn('Training provided.', job['description'])
        self.assertFalse(job['requirements_reviewed'])
        self.assertEqual(job['export_review'], 'unknown')

    def test_lever_sections_do_not_turn_benefits_or_closing_text_into_requirements(self):
        row = {**self.row, 'lists': [
            {'text': 'Requirements', 'content': '<li>Python</li>'},
            {'text': 'Equipment provided', 'content': '<li>Company laptop</li>'},
            {'text': 'Preferred qualifications', 'content': '<li>SQL</li>'},
            {'text': 'Benefits', 'content': '<li>Paid training</li>'}]}
        rows, _ = parse_feed(self.source, [row])
        self.assertEqual(rows[0][1]['mandatory'], ['Python'])
        self.assertEqual(rows[0][1]['preferred'], ['SQL'])
        self.assertIn('Company laptop', rows[0][1]['description'])

    def test_lever_missing_salary_and_location_are_not_invented(self):
        row = {**self.row, 'categories': {}, 'workplaceType': 'remote', 'salaryRange': None}
        rows, invalid = parse_feed(self.source, [row])
        self.assertEqual(invalid, 0)
        self.assertEqual(rows[0][1]['salary'], '')
        self.assertEqual(rows[0][1]['location'], '')

    def test_lever_rejects_wrong_format_board_links_and_invalid_ids(self):
        with self.assertRaises(ValueError):
            parse_feed(self.source, {'jobs': []})
        for updates in ({'hostedUrl': 'https://evil.example/job'},
                        {'hostedUrl': 'https://jobs.lever.co/other/post-123'}, {'id': None}, {'id': True}):
            rows, invalid = parse_feed(self.source, [{**self.row, **updates}])
            self.assertEqual((rows, invalid), ([], 1))

    def test_config_roundtrip_keeps_lever_and_preserves_v2_data(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / 'private')
            value = config(sources=[self.source])
            self.assertEqual(store.save_discovery_config(value)['sources'][0]['provider'], 'lever')
            self.assertEqual(Store(store.directory).discovery_config()['sources'][0], self.source)
            with store.connect() as db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 6)

    def test_lever_import_and_repeat_do_not_overwrite_manual_reviews(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / 'private')
            store.save_discovery_config(config(sources=[self.source], terms=['IT support']))
            fetcher = Mock(return_value=[self.row])
            service = DiscoveryService(store, fetcher)
            self.assertEqual(service.run_once()['added'], 1)
            job = store.jobs()[0]
            self.assertIn('IT support → desktop support', ' '.join(job['discovery']['relevance']['reasons']))
            store.transition(job['id'], {'status': 'awaiting_review', 'note': 'Synthetic review'})
            with store.connect() as db:
                db.execute("UPDATE discovery_sources SET next_due='2000-01-01T00:00:00+00:00'")
            self.assertEqual(service.run_once()['duplicates'], 1)
            self.assertEqual(store.jobs()[0]['reviews'][0]['note'], 'Synthetic review')

    def test_empty_lever_feed_is_success_not_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / 'private')
            store.save_discovery_config(config(sources=[self.source]))
            self.assertEqual(DiscoveryService(store, Mock(return_value=[])).run_once()['failed'], 0)
            self.assertEqual(store.discovery_state()['runs'][0]['status'], 'completed')

    def test_catalog_is_opt_in_and_contains_only_supported_public_boards(self):
        from jobagent.discovery import STARTER_SOURCES
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / 'private')
            service = DiscoveryService(store, Mock())
            self.assertEqual(len(service.state()['catalog']), 5)
            self.assertEqual(sum(entry['nearby'] for entry in service.state()['catalog']), 4)
            self.assertEqual(len(store.discovery_config()['sources']), 1)
            self.assertFalse(store.discovery_config()['enabled'])
            for entry in STARTER_SOURCES:
                source = {key: entry[key] for key in ('provider', 'board', 'employer')}
                self.assertTrue(feed_url(source).startswith('https://'))
                self.assertTrue(entry['careers_url'].startswith('https://'))


if __name__ == '__main__':
    unittest.main()
