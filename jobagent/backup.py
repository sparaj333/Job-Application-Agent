"""Private, consistent SQLite snapshots; restore only into a new workspace.

Archives are NOT encrypted. Keep them in private/encrypted storage, never Git.
Only restore owner-trusted archives: checksums detect damage, not authorship.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from .store import Store, now

FORMAT = 'jobagent-backup-v1'
MAX_DATABASE = 512 * 1024 * 1024
PROJECT = Path(__file__).resolve().parent.parent


def private_path(value):
    path = Path(value).expanduser().absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Backup paths must not contain symbolic links.')
    path = path.resolve()
    if path == PROJECT or PROJECT in path.parents:
        raise ValueError('Private backups and restored data must stay outside the project.')
    return path


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(65536), b''):
            result.update(chunk)
    return result.hexdigest()


def readonly(path):
    return sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=10)


def schema(db):
    return [tuple(row) for row in db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name")]


def validate_database(path):
    if not 0 < path.stat().st_size <= MAX_DATABASE:
        raise ValueError('Backup database exceeds the supported size limit.')
    with closing(readonly(path)) as db:
        if db.execute('PRAGMA user_version').fetchone()[0] != 6:
            raise ValueError('This recovery tool requires a schema-6 backup.')
        # Reject unexpected triggers/views/table definitions before any writes.
        with tempfile.TemporaryDirectory(prefix='jobagent-schema-') as folder:
            reference = Store(Path(folder) / 'reference')
            with reference.connect() as baseline:
                expected = schema(baseline)
        if schema(db) != expected:
            raise ValueError('Backup schema does not match this application version.')
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('Backup integrity check failed.')
        if db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('Backup contains broken record references.')


def create_backup(store, output):
    output = private_path(output)
    if output.exists() or not output.parent.is_dir():
        raise ValueError('Choose a new backup filename in an existing private directory.')
    with store.connect() as db:
        store.audit(db, 'backup_requested', 'workspace', '', 'Private snapshot; no credentials or external messages.')
    # SQLite backup API includes committed WAL content and never copies a live
    # database file directly. Intermediate files stay private and are cleaned.
    with tempfile.TemporaryDirectory(prefix='.jobagent-backup-', dir=output.parent) as folder:
        folder = Path(folder)
        snapshot = folder / 'jobs.sqlite3'
        fd = os.open(snapshot, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        started = time.monotonic()
        source = readonly(store.path)
        page_size = source.execute('PRAGMA page_size').fetchone()[0]

        def progress(status, remaining, total):
            if time.monotonic() - started > 60 or total * page_size > MAX_DATABASE:
                raise ValueError('Database snapshot exceeded its time or size limit; retry while idle.')

        destination = sqlite3.connect(snapshot)
        try:
            source.backup(destination, pages=256, progress=progress, sleep=0.05)
        finally:
            destination.close()
            source.close()
        validate_database(snapshot)
        manifest = {'format': FORMAT, 'schema_version': 6, 'created': now(),
                    'database_sha256': digest(snapshot), 'encrypted': False}
        archive = folder / 'snapshot.zip'
        with ZipFile(archive, 'w', ZIP_DEFLATED) as bundle:
            bundle.writestr('manifest.json', json.dumps(manifest))
            bundle.write(snapshot, 'jobs.sqlite3')
        archive.chmod(0o600)
        with archive.open('rb') as stream:
            os.fsync(stream.fileno())
        # Exclusive publication: never replace a backup or follow a final link.
        os.link(archive, output)
        sync_directory(output.parent)
    with store.connect() as db:
        store.audit(db, 'backup_created', 'workspace', '', 'Private schema-6 snapshot created; archive path omitted.')
    return manifest


def unpack_backup(archive, folder):
    archive = private_path(archive)
    if not archive.is_file() or archive.stat().st_size > MAX_DATABASE + 2_000_000:
        raise ValueError('Select a supported private backup archive.')
    with ZipFile(archive) as bundle:
        if sorted(bundle.namelist()) != ['jobs.sqlite3', 'manifest.json']:
            raise ValueError('Backup must contain exactly its database and manifest.')
        if bundle.getinfo('manifest.json').file_size > 4096 or not 0 < bundle.getinfo('jobs.sqlite3').file_size <= MAX_DATABASE:
            raise ValueError('Backup contents exceed supported limits.')
        manifest = json.loads(bundle.read('manifest.json'))
        if not isinstance(manifest, dict) or manifest.get('format') != FORMAT or manifest.get('schema_version') != 6 or manifest.get('encrypted') is not False:
            raise ValueError('Unsupported backup format.')
        snapshot = Path(folder) / 'jobs.sqlite3'
        with snapshot.open('xb') as stream, bundle.open('jobs.sqlite3') as incoming:
            snapshot.chmod(0o600)
            size = 0
            while True:
                chunk = incoming.read(65536)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_DATABASE:
                    raise ValueError('Backup expansion exceeded its limit.')
                stream.write(chunk)
        if digest(snapshot) != manifest.get('database_sha256'):
            raise ValueError('Backup checksum failed; the original workspace was not changed.')
        validate_database(snapshot)
        return snapshot, manifest


def inspect_backup(archive):
    with tempfile.TemporaryDirectory(prefix='jobagent-verify-') as folder:
        _, manifest = unpack_backup(archive, folder)
        return manifest


def restore_backup(archive, data_dir):
    target = private_path(data_dir)
    if target.exists() or not target.parent.is_dir():
        raise ValueError('Restore requires a NEW directory in an existing private parent; existing data is never overwritten.')
    with tempfile.TemporaryDirectory(prefix='.jobagent-restore-', dir=target.parent) as folder:
        snapshot, manifest = unpack_backup(archive, folder)
        # Prepare the private copy before publishing it. No keyring operations,
        # workers, network requests or saved approvals are enabled on recovery.
        restored = Store(folder)
        stamp = now()
        with restored.connect() as db:
            for table in ('discovery_config', 'email_settings', 'digest_settings', 'gmail_settings'):
                config = json.loads(db.execute('SELECT body FROM '+table+' WHERE id=1').fetchone()[0])
                config['enabled'] = False
                if 'scheduled' in config:
                    config['scheduled'] = False
                if table == 'email_settings':
                    config['folder'] = ''
                db.execute('UPDATE '+table+' SET body=? WHERE id=1', (json.dumps(config),))
            db.execute("UPDATE gmail_settings SET connected=0,account='',credential_key='',claim='',run_id=NULL,lease_until='',cursor='',upper_ms=0 WHERE id=1")
            for table in ('gmail_runs', 'discovery_runs'):
                db.execute('UPDATE '+table+" SET status='interrupted',finished=? WHERE status='running'", (stamp,))
            db.execute("UPDATE application_packages SET status='stale' WHERE status IN ('approved','draft')")
            db.execute("UPDATE jobs SET status='awaiting_review',updated=? WHERE status='approved_for_preparation'", (stamp,))
            restored.audit(db, 'backup_restored', 'workspace', '', 'New workspace; automation off, Gmail disconnected, document approvals require review.')
        validate_database(snapshot)
        target.mkdir(mode=0o700)  # Atomic reservation; fails if it now exists.
        try:
            os.link(snapshot, target / 'jobs.sqlite3')
        except BaseException:
            # Remove only our empty reservation; never remove another process's files.
            try:
                target.rmdir()
            except OSError:
                pass
            raise
        with (target / 'jobs.sqlite3').open('rb') as stream:
            os.fsync(stream.fileno())
        sync_directory(target)
        sync_directory(target.parent)
        return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description='Private backup/recovery. Archives are NOT encrypted; never upload them to GitHub or chat.')
    sub = parser.add_subparsers(dest='action', required=True)
    create = sub.add_parser('create')
    create.add_argument('--data-dir', default=str(Path(os.environ.get('XDG_DATA_HOME', Path.home()/'.local/share'))/'job-agent'))
    create.add_argument('--output', required=True)
    verify = sub.add_parser('verify')
    verify.add_argument('--archive', required=True)
    restore = sub.add_parser('restore')
    restore.add_argument('--archive', required=True)
    restore.add_argument('--data-dir', required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == 'create':
            source = private_path(args.data_dir)
            if not (source/'jobs.sqlite3').is_file():
                raise ValueError('No existing job-agent database found; nothing was created.')
            create_backup(Store(source), args.output)
            print('Private backup created and checked. It contains sensitive records and is NOT encrypted. Keep it out of GitHub and chat.')
        elif args.action == 'verify':
            inspect_backup(args.archive)
            print('Backup checksum, schema, SQLite integrity and record references passed. No live data changed.')
        else:
            restore_backup(args.archive, args.data_dir)
            print('Restored into a new private workspace. Automation is off, Gmail is disconnected, and document approvals require review. Original data unchanged.')
        return 0
    except (ValueError, OSError, sqlite3.Error, BadZipFile, KeyError, TypeError, RuntimeError):
        print('Backup/recovery failed. Check private paths, available space, archive integrity and schema version. No existing workspace was replaced; private details omitted.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
