"""Local-only tasks, immutable daily snapshots, and scheduling decisions."""
from datetime import date, datetime, timedelta
from pathlib import Path
import tempfile
import unittest

from jobagent.reminders import ReportScheduler, due, validate_digest_settings
from jobagent.store import Store
from test_agent import listing
from test_materials import draft_profile


class ReminderReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'private')
        self.job = self.store.save_job(listing())

    def tearDown(self):
        self.tmp.cleanup()

    def task(self, **changes):
        return self.store.create_reminder({'job_id': self.job['id'], 'title': 'Review follow-up',
            'due_date': str(date.today()), 'notes': 'PRIVATE TASK NOTE', **changes})

    def test_creation_is_idempotent_and_does_not_change_job(self):
        original = self.store.job(self.job['id'])
        first, second = self.task(), self.task()
        self.assertFalse(first['duplicate'])
        self.assertTrue(second['duplicate'])
        self.assertEqual(len(self.store.reminders()), 1)
        self.assertEqual(self.store.job(self.job['id']), original)
        self.assertFalse(self.store.job(self.job['id'])['submitted_at'])

    def test_due_overdue_done_snooze_and_restore(self):
        task = self.task(due_date=str(date.today() - timedelta(days=1)))
        self.assertTrue(self.store.reminders()[0]['overdue'])
        self.assertEqual(len(self.store.report()['reminder_tasks_due']), 1)
        self.store.update_reminder(task['id'], {'action': 'done', 'revision': 1})
        self.assertEqual(self.store.report()['reminder_tasks_due'], [])
        self.store.update_reminder(task['id'], {'action': 'open', 'revision': 2})
        tomorrow = str(date.today() + timedelta(days=1))
        self.store.update_reminder(task['id'], {'action': 'snooze', 'revision': 3, 'due_date': tomorrow})
        self.assertEqual(self.store.reminders()[0]['due_date'], tomorrow)
        self.assertEqual(self.store.report()['reminder_tasks_due'], [])

    def test_invalid_dates_unknown_jobs_and_stale_updates_are_rejected(self):
        for changes in ({'job_id': True}, {'job_id': 999}, {'due_date': ''}, {'due_date': '2026-02-30'}, {'title': ''}):
            with self.assertRaises((ValueError, LookupError)):
                self.task(**changes)
        task = self.task()
        self.store.update_reminder(task['id'], {'action': 'done', 'revision': 1})
        with self.assertRaises(ValueError):
            self.store.update_reminder(task['id'], {'action': 'open', 'revision': 1})
        with self.assertRaises(ValueError):
            self.store.update_reminder(task['id'], {'action': 'snooze', 'revision': 2, 'due_date': '2000-01-01'})

    def test_task_changes_do_not_invalidate_approved_application_package(self):
        self.store.save_profile(draft_profile())
        package = self.store.generate_package(self.job['id'], {})
        self.store.approve_package(package['id'], {'revision': 1, 'content_confirmed': True, 'note': 'Reviewed synthetic package'})
        task = self.task()
        self.store.update_reminder(task['id'], {'action': 'done', 'revision': 1})
        self.assertEqual(self.store.package(package['id'])['effective_status'], 'approved')

    def test_scheduler_is_off_by_default_and_validates_time(self):
        self.assertFalse(self.store.digest_state()['config']['enabled'])
        self.assertIsNone(ReportScheduler(self.store).run_once())
        for value in ('25:00', '9:00', '12:70', '', '12:00:01'):
            with self.assertRaises(ValueError):
                validate_digest_settings({'enabled': True, 'time': value})

    def test_daily_due_logic_uses_local_time_and_prevents_repeat(self):
        config = {'enabled': True, 'time': '18:00'}
        self.assertFalse(due(config, False, datetime(2026, 12, 23, 17, 59)))
        self.assertTrue(due(config, False, datetime(2026, 12, 23, 18, 0)))
        self.assertFalse(due(config, True, datetime(2026, 12, 23, 20, 0)))
        self.assertFalse(due({'enabled': False, 'time': '18:00'}, False, datetime(2026, 12, 23, 20, 0)))

    def test_scheduled_report_is_saved_once_across_service_restart(self):
        self.store.save_digest_settings({'enabled': True, 'time': '00:00'})
        first = ReportScheduler(self.store).run_once()
        self.assertFalse(first['duplicate'])
        self.assertIsNone(ReportScheduler(Store(self.store.directory)).run_once())
        self.assertEqual(len(self.store.digest_state()['reports']), 1)

    def test_saved_snapshot_does_not_change_when_live_data_changes(self):
        self.task()
        first = self.store.archive_report()
        before = self.store.saved_report(first['id'])
        self.store.save_job(listing(employer='Second Employer', title='Second job', url='https://example.org/jobs/second'))
        second = self.store.archive_report()
        self.assertTrue(second['duplicate'])
        self.assertEqual(before, self.store.saved_report(first['id']))
        self.assertNotIn('Second Employer', before['body'])
        self.assertEqual(len(self.store.report()['new_opportunities']), 2)

    def test_snapshot_excludes_private_profile_evidence_and_task_notes(self):
        self.store.save_profile(draft_profile())
        self.task()
        saved = self.store.saved_report(self.store.archive_report()['id'])
        self.assertIn('Review follow-up', saved['body'])
        self.assertIn(self.job['employer'], saved['body'])
        self.assertNotIn('PRIVATE', saved['body'])
        self.assertNotIn('PRIVATE TASK NOTE', str(self.store.audit_events()))

    def test_schema4_migration_keeps_job_profile_and_draft(self):
        self.store.save_profile(draft_profile())
        package = self.store.generate_package(self.job['id'], {})
        with self.store.connect() as db:
            for table in ('reminder_tasks', 'daily_reports', 'digest_settings'):
                db.execute('DROP TABLE '+table)
            db.execute('PRAGMA user_version=4')
        reopened = Store(self.store.directory)
        self.assertEqual(reopened.job(self.job['id'])['title'], self.job['title'])
        self.assertEqual(reopened.package(package['id'])['body'], package['body'])
        self.assertTrue(reopened.package(package['id'])['fresh'])
        self.assertFalse(reopened.digest_state()['config']['enabled'])
        with reopened.connect() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 5)


if __name__ == '__main__':
    unittest.main()
