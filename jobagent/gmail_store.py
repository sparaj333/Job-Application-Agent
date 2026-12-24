"""Private Gmail synchronization state. OAuth secrets never enter SQLite."""
import json
from datetime import datetime, timedelta, timezone
import uuid


class GmailStore:
    def init_gmail(self, db):
        from .gmail import DEFAULT_SETTINGS
        db.executescript('''
            BEGIN IMMEDIATE;
            CREATE TABLE IF NOT EXISTS gmail_settings (
              id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL,
              account TEXT NOT NULL DEFAULT '', credential_key TEXT NOT NULL DEFAULT '',
              connected INTEGER NOT NULL DEFAULT 0, claim TEXT NOT NULL DEFAULT '',
              run_id INTEGER, lease_until TEXT NOT NULL DEFAULT '',
              cursor TEXT NOT NULL DEFAULT '', upper_ms INTEGER NOT NULL DEFAULT 0,
              last_attempt TEXT NOT NULL DEFAULT '', last_success TEXT NOT NULL DEFAULT '',
              next_due TEXT NOT NULL DEFAULT '', last_error TEXT NOT NULL DEFAULT '',
              failures INTEGER NOT NULL DEFAULT 0, counts TEXT NOT NULL DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS gmail_items (
              account TEXT NOT NULL, external_id TEXT NOT NULL,
              message_id INTEGER REFERENCES email_messages(id), reason TEXT NOT NULL,
              recorded TEXT NOT NULL, PRIMARY KEY(account,external_id));
            CREATE TABLE IF NOT EXISTS gmail_runs (
              id INTEGER PRIMARY KEY, started TEXT NOT NULL, finished TEXT NOT NULL DEFAULT '',
              status TEXT NOT NULL DEFAULT 'running', counts TEXT NOT NULL DEFAULT '{}',
              error TEXT NOT NULL DEFAULT '');
            PRAGMA user_version=6;
            COMMIT;
        ''')
        db.execute('INSERT OR IGNORE INTO gmail_settings(id,body) VALUES(1,?)', (json.dumps(DEFAULT_SETTINGS),))

    def gmail_private(self):
        with self.connect() as db:
            row = dict(db.execute('SELECT * FROM gmail_settings WHERE id=1').fetchone())
            row['config'] = json.loads(row.pop('body'))
            row['counts'] = json.loads(row['counts'])
            return row

    def gmail_state(self):
        from .store import now
        row = self.gmail_private()
        result = {key: row[key] for key in ('config','account','connected','last_attempt','last_success','next_due','last_error','counts')}
        result.update(connected=bool(row['connected']), running=bool(row['claim'] and row['lease_until'] > now()),
                      more_pending=bool(row['cursor']))
        with self.connect() as db:
            result['runs'] = [{**dict(r), 'counts': json.loads(r['counts'])} for r in
                              db.execute('SELECT * FROM gmail_runs ORDER BY id DESC LIMIT 20')]
            result['skipped_large'] = db.execute("SELECT COUNT(*) FROM gmail_items WHERE account=? AND reason='too_large'", (row['account'],)).fetchone()[0]
        return result

    @staticmethod
    def _gmail_cancel(db):
        from .store import now
        db.execute("UPDATE gmail_runs SET status='cancelled',finished=? WHERE status='running'", (now(),))
        db.execute("UPDATE gmail_settings SET claim='',run_id=NULL,lease_until='' WHERE id=1")

    def save_gmail_settings(self, raw):
        from .gmail import validate_settings
        config = validate_settings(raw)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM gmail_settings WHERE id=1').fetchone()
            if config['enabled'] and not row['connected']:
                raise ValueError('Connect Gmail locally before enabling imports.')
            if json.loads(row['body']) != config:
                self._gmail_cancel(db)
                db.execute("UPDATE gmail_settings SET body=?,cursor='',upper_ms=0 WHERE id=1", (json.dumps(config),))
                self.audit(db, 'gmail_settings_updated', 'gmail', 1, 'Filter values omitted; no mailbox request made.')
        return config

    def gmail_connected(self, account, credential_key):
        from .gmail import DEFAULT_SETTINGS
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT connected FROM gmail_settings WHERE id=1').fetchone()[0]:
                raise ValueError('Disconnect the existing Gmail connection before connecting another account.')
            db.execute("UPDATE gmail_settings SET account=?,credential_key=?,connected=1,body=?,cursor='',upper_ms=0,last_error='' WHERE id=1",
                       (account, credential_key, json.dumps(DEFAULT_SETTINGS)))
            self.audit(db, 'gmail_connected', 'gmail', 1, 'Owner completed local read-only OAuth; imports remain disabled.')

    def gmail_pause_for_disconnect(self):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM gmail_settings WHERE id=1').fetchone()
            config = json.loads(row['body']); config.update(enabled=False, scheduled=False)
            self._gmail_cancel(db)
            db.execute('UPDATE gmail_settings SET body=? WHERE id=1', (json.dumps(config),))
            self.audit(db, 'gmail_paused_for_disconnect', 'gmail', 1)
            return row['credential_key']

    def gmail_disconnected(self, credential_key):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute("UPDATE gmail_settings SET connected=0,account='',credential_key='',cursor='',upper_ms=0,last_error='' WHERE id=1 AND credential_key=?", (credential_key,))
            self.audit(db, 'gmail_local_credentials_removed', 'gmail', 1, 'Local imports stopped; imported proposals retained; Google grant is managed by owner.')

    def claim_gmail(self, readiness_checked=False):
        from .gmail import validate_settings, MISSING_DEPENDENCIES
        from .store import now
        moment = datetime.now(timezone.utc); stamp = moment.isoformat(timespec='microseconds')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = dict(db.execute('SELECT * FROM gmail_settings WHERE id=1').fetchone())
            config = validate_settings(json.loads(row['body']))
            if not config['enabled'] or not row['connected']:
                raise ValueError('Connect Gmail and explicitly enable its filtered imports first.')
            if row['claim'] and row['lease_until'] > stamp:
                raise ValueError('A Gmail check is already running.')
            if row['next_due'] and row['next_due'] > stamp:
                # Earlier versions claimed a slot before importing optional SDKs.
                # Only that exact, proven pre-network failure may be retried after
                # readiness succeeds. Provider errors and real requests retain
                # their original cooldown/backoff, including zero-import checks.
                latest = db.execute('SELECT * FROM gmail_runs ORDER BY id DESC LIMIT 1').fetchone()
                counts = json.loads(latest['counts']) if latest else {}
                local_failure = (readiness_checked and row['last_error'] == MISSING_DEPENDENCIES
                    and latest and latest['status'] == 'failed' and latest['error'] == MISSING_DEPENDENCIES
                    and latest['started'] == row['last_attempt'] and latest['finished']
                    and set(counts) == {'imported','existing','skipped','filtered'}
                    and all(type(value) is int and value == 0 for value in counts.values())
                    and counts == json.loads(row['counts']))
                if not local_failure:
                    raise ValueError('Gmail is cooling down. Check the next available time in its status.')
                self.audit(db, 'gmail_local_dependency_retry', 'gmail_run', latest['id'],
                           'SDK imports now available; previous failure occurred before any provider request.')
            if row['run_id']:
                db.execute("UPDATE gmail_runs SET status='interrupted',finished=? WHERE id=? AND status='running'", (stamp,row['run_id']))
            run_id = db.execute('INSERT INTO gmail_runs(started) VALUES(?)', (stamp,)).lastrowid
            claim = uuid.uuid4().hex
            upper_ms = row['upper_ms'] if row['cursor'] else int(moment.timestamp()*1000)
            # Lease is longer than the bounded request batch; cooldown survives restarts.
            next_due = (moment+timedelta(minutes=config['interval_minutes'])).isoformat(timespec='microseconds')
            lease = (moment+timedelta(minutes=20)).isoformat(timespec='microseconds')
            db.execute('UPDATE gmail_settings SET claim=?,run_id=?,lease_until=?,last_attempt=?,next_due=?,upper_ms=? WHERE id=1',
                       (claim,run_id,lease,stamp,next_due,upper_ms))
            self.audit(db, 'gmail_check_started', 'gmail_run', run_id, 'Bounded read-only message intake.')
            return {**row, 'config': config, 'claim': claim, 'run_id':run_id, 'upper_ms':upper_ms}

    @staticmethod
    def _gmail_active(db, claim):
        row = db.execute('SELECT * FROM gmail_settings WHERE id=1').fetchone()
        return bool(row['claim'] == claim['claim'] and row['connected'] and json.loads(row['body'])['enabled'])

    def gmail_active(self, claim):
        with self.connect() as db:
            return self._gmail_active(db, claim)

    def gmail_seen(self, account, external_id):
        with self.connect() as db:
            return bool(db.execute('SELECT 1 FROM gmail_items WHERE account=? AND external_id=?', (account, external_id)).fetchone())

    def accept_gmail_item(self, claim, external_id, raw=None):
        from .gmail import Cancelled
        from .mail_intake import parse_email
        from .store import now
        message = parse_email(raw, '') if raw is not None else None
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if not self._gmail_active(db, claim):
                raise Cancelled()
            if db.execute('SELECT 1 FROM gmail_items WHERE account=? AND external_id=?', (claim['account'],external_id)).fetchone():
                return 'existing'
            result = self._insert_email(db, message) if message is not None else None
            reason = 'imported' if result else 'too_large'
            db.execute('INSERT INTO gmail_items VALUES(?,?,?,?,?)',
                       (claim['account'],external_id,result['message_id'] if result else None,reason,now()))
            self.audit(db, 'gmail_message_imported' if result else 'gmail_message_skipped_size', 'gmail_run', claim['run_id'],
                       'Private proposal only.' if result else 'Message exceeded the 1 MB intake limit; original remains in Gmail.')
            return ('existing' if result['duplicate'] else 'imported') if result else 'skipped'

    def save_gmail_credentials(self, claim, save):
        # Serialize vault writes with disconnect so an in-flight refresh cannot
        # recreate credentials after the owner disconnects.
        from .gmail import Cancelled
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if not self._gmail_active(db, claim):
                raise Cancelled()
            save()

    def finish_gmail(self, claim, counts, error='', cursor=''):
        from .store import now
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if not self._gmail_active(db, claim):
                return
            row = db.execute('SELECT * FROM gmail_settings WHERE id=1').fetchone()
            failures = min(row['failures']+1, 5) if error else 0
            retry = (datetime.now(timezone.utc)+timedelta(minutes=min(360,30*2**(failures-1)))).isoformat(timespec='microseconds') if error else row['next_due']
            db.execute("UPDATE gmail_settings SET claim='',lease_until='',run_id=NULL,last_error=?,failures=?,counts=?,next_due=?,cursor=?,last_success=? WHERE id=1",
                       (error, failures, json.dumps(counts), max(row['next_due'],retry), row['cursor'] if error else cursor, row['last_success'] if error else now()))
            db.execute('UPDATE gmail_runs SET finished=?,status=?,counts=?,error=? WHERE id=?',
                       (now(),'failed' if error else 'completed',json.dumps(counts),error,claim['run_id']))
            self.audit(db, 'gmail_check_finished', 'gmail_run', claim['run_id'], json.dumps({'counts':counts,'error':error}))
