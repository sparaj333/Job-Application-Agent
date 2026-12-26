"""Private recovery tests use disposable synthetic records, never owner data."""
from datetime import date
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from jobagent.backup import create_backup, inspect_backup, restore_backup, main
from jobagent.store import Store
from test_agent import listing
from test_materials import draft_profile
from test_gmail import settings


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = Store(self.root/'original')
        self.store.save_profile(draft_profile())
        self.job = self.store.save_job(listing())
        self.package = self.store.generate_package(self.job['id'], {})
        self.store.approve_package(self.package['id'], {'revision': 1, 'content_confirmed': True, 'note': 'Synthetic review'})
        self.store.create_reminder({'job_id': self.job['id'], 'title': 'Synthetic follow-up', 'due_date': str(date.today()), 'notes': 'PRIVATE'})
        self.archive = self.root/'private.jobagent-backup'

    def tearDown(self):
        self.tmp.cleanup()

    def test_roundtrip_preserves_private_records_and_history_without_live_actions(self):
        self.store.gmail_connected('synthetic@example.invalid', 'NOT_A_TOKEN_KEY_REFERENCE')
        self.store.save_gmail_settings(settings())
        self.store.claim_gmail()
        self.store.save_discovery_config({**self.store.discovery_config(), 'enabled':True, 'scheduled':True})
        self.store.claim_discovery_source('remotive:', 6)
        with self.store.connect() as db:
            db.execute("UPDATE email_settings SET body=?", (json.dumps({'enabled':True,'folder':'/private/old-folder'}),))
        self.store.save_digest_settings({'enabled':True,'time':'00:00'})
        create_backup(self.store, self.archive)
        self.assertEqual(inspect_backup(self.archive)['schema_version'], 6)
        self.assertEqual(self.archive.stat().st_mode & 0o777, 0o600)
        destination = self.root/'recovered'
        with patch('jobagent.gmail.Vault', side_effect=AssertionError('No keyring access')):
            restore_backup(self.archive, destination)
        recovered = Store(destination)
        self.assertEqual(recovered.profile(), self.store.profile())
        self.assertEqual(recovered.job(self.job['id'])['title'], self.job['title'])
        self.assertEqual(len(recovered.reminders()), 1)
        self.assertEqual(recovered.package(self.package['id'])['effective_status'], 'stale')
        self.assertEqual(self.store.package(self.package['id'])['effective_status'], 'approved')
        self.assertFalse(recovered.gmail_state()['connected'])
        self.assertFalse(recovered.gmail_private()['credential_key'])
        self.assertFalse(recovered.gmail_private()['claim'])
        self.assertEqual(recovered.gmail_state()['runs'][0]['status'], 'interrupted')
        self.assertEqual(recovered.discovery_state()['runs'][0]['status'], 'interrupted')
        for config in (recovered.gmail_state()['config'], recovered.discovery_state()['config'], recovered.email_state()['config'], recovered.digest_state()['config']):
            self.assertFalse(config['enabled'])
        self.assertTrue(any(e['action']=='backup_restored' for e in recovered.audit_events()))
        self.assertFalse(recovered.job(self.job['id'])['submitted_at'])
        self.assertEqual(destination.stat().st_mode & 0o777, 0o700)

    def test_existing_backup_and_workspace_are_never_overwritten(self):
        create_backup(self.store, self.archive)
        original = self.archive.read_bytes()
        with self.assertRaises(ValueError): create_backup(self.store, self.archive)
        with self.assertRaises(ValueError): restore_backup(self.archive, self.store.directory)
        empty = self.root/'empty'; empty.mkdir()
        with self.assertRaises(ValueError): restore_backup(self.archive, empty)
        self.assertEqual(self.archive.read_bytes(), original)
        self.assertEqual(self.store.package(self.package['id'])['effective_status'], 'approved')

    def test_corrupt_checksum_unexpected_entries_and_schema_are_rejected(self):
        create_backup(self.store, self.archive)
        with ZipFile(self.archive) as z: values={n:z.read(n) for n in z.namelist()}
        variants=[{**values,'jobs.sqlite3':b'broken'}, {**values,'../escape':b'no'}]
        manifest=json.loads(values['manifest.json']);manifest['schema_version']=999
        variants.append({**values,'manifest.json':json.dumps(manifest).encode()})
        for i, value in enumerate(variants):
            bad=self.root/f'bad-{i}.zip'
            with ZipFile(bad,'w') as z:
                for n,b in value.items():z.writestr(n,b)
            with self.assertRaises(ValueError): restore_backup(bad,self.root/f'not-created-{i}')
            self.assertFalse((self.root/f'not-created-{i}').exists())

    def test_committed_wal_contents_are_in_snapshot(self):
        db=sqlite3.connect(self.store.path)
        try:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute("INSERT INTO audit(timestamp,action,entity,entity_id,detail) VALUES('now','wal_committed','test','','')")
            db.commit()
            create_backup(self.store,self.archive)
        finally:db.close()
        restore_backup(self.archive,self.root/'wal-recovered')
        self.assertTrue(any(e['action']=='wal_committed' for e in Store(self.root/'wal-recovered').audit_events()))

    def test_failed_archive_write_leaves_no_backup_or_intermediate_files(self):
        with patch('jobagent.backup.ZipFile',side_effect=OSError('Synthetic disk full')):
            with self.assertRaises(OSError):create_backup(self.store,self.archive)
        self.assertFalse(self.archive.exists())
        self.assertFalse(list(self.root.glob('.jobagent-backup-*')))
        self.assertEqual(len(self.store.jobs()),1)

    def test_project_paths_and_symbolic_links_are_rejected(self):
        from jobagent.backup import PROJECT
        with self.assertRaises(ValueError):create_backup(self.store,PROJECT/'private-backup.zip')
        linked=self.root/'linked';linked.symlink_to(self.store.directory,target_is_directory=True)
        with self.assertRaises(ValueError):create_backup(self.store,linked/'backup.zip')

    def test_missing_source_cli_does_not_initialize_a_database(self):
        missing=self.root/'missing'
        self.assertEqual(main(['create','--data-dir',str(missing),'--output',str(self.archive)]),1)
        self.assertFalse(missing.exists())

    def test_unknown_triggers_are_rejected_before_restore_writes(self):
        with self.store.connect() as db:
            db.execute('CREATE TRIGGER unexpected AFTER INSERT ON profile BEGIN DELETE FROM jobs; END')
        with self.assertRaises(ValueError):create_backup(self.store,self.archive)
        self.assertFalse(self.archive.exists())

    def test_restore_publication_failure_preserves_archive_and_original_workspace(self):
        create_backup(self.store,self.archive)
        before=self.archive.read_bytes()
        target=self.root/'interrupted-restore'
        with patch('jobagent.backup.os.link',side_effect=OSError('Synthetic restore write failure')):
            with self.assertRaises(OSError):restore_backup(self.archive,target)
        self.assertEqual(before,self.archive.read_bytes())
        self.assertFalse(target.exists())
        self.assertEqual(self.store.package(self.package['id'])['effective_status'],'approved')

    def test_recorded_application_stays_recorded_after_restore(self):
        self.store.transition(self.job['id'],{'status':'applied','submitted_at':str(date.today()),'note':'SIMULATED original confirmation'})
        create_backup(self.store,self.archive)
        target=self.root/'recorded-recovery'
        restore_backup(self.archive,target)
        job=Store(target).job(self.job['id'])
        self.assertEqual(job['status'],'applied')
        self.assertEqual(job['submitted_at'],str(date.today()))


if __name__ == '__main__':
    unittest.main()
