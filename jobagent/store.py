"""Validated SQLite persistence with atomic audit records and duplicate protection."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .screening import norm, screen

STATUSES = ('new', 'shortlisted', 'awaiting_review', 'approved_for_preparation',
            'applied', 'interview', 'rejected', 'withdrawn', 'offer')
SOURCES = ('Manual', 'Indeed', 'LinkedIn', 'Handshake', 'Gmail', 'Keysight',
           'Sonoma County Job Link', 'CalJOBS', 'Other')

def now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')

def text(value, limit=20000):
    if not isinstance(value, str) or len(value) > limit or '\x00' in value:
        raise ValueError('Invalid text or maximum length exceeded.')
    return value.strip()

def day(value):
    value = text(value, 10)
    if value:
        if date.fromisoformat(value).isoformat() != value:
            raise ValueError('Use dates in YYYY-MM-DD format.')
    return value

def choice(value, options):
    if value not in options:
        raise ValueError('Invalid option.')
    return value

def boolean(value):
    if not isinstance(value, bool):
        raise ValueError('Expected true or false.')
    return value

def lines(value):
    if not isinstance(value, list) or len(value) > 100:
        raise ValueError('Expected a list of at most 100 entries.')
    return list(dict.fromkeys(text(x, 1000) for x in value if text(x, 1000)))

def canonical_url(value):
    value = text(value, 4000)
    p = urlsplit(value)
    if p.scheme not in ('https', 'http') or not p.hostname or p.username or p.password:
        raise ValueError('Use a public HTTP(S) listing URL without credentials.')
    # Keep job identifiers (including LinkedIn currentJobId); discard only known trackers.
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('trk', 'trackingid', 'fbclid', 'gclid')]
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip('/') or '/', urlencode(sorted(query)), ''))

def validate_profile(raw):
    profile = {'name': text(raw.get('name', ''), 200), 'email': text(raw.get('email', ''), 300),
               'locations': lines(raw.get('locations', [])), 'private_notes': text(raw.get('private_notes', '')),
               'work_authorization': choice(raw.get('work_authorization', 'unknown'), ('yes', 'no', 'unknown')),
               'authorization_expires': day(raw.get('authorization_expires', '')),
               'authorization_evidence': text(raw.get('authorization_evidence', ''), 2000), 'facts': []}
    facts = raw.get('facts', [])
    if not isinstance(facts, list) or len(facts) > 200:
        raise ValueError('Expected at most 200 profile facts.')
    for item in facts:
        if not isinstance(item, dict):
            raise ValueError('Each fact must be an object.')
        fact = {'category': choice(item.get('category'), ('education', 'skill', 'experience', 'certification', 'other')),
                'value': text(item.get('value', ''), 2000),
                'verified': boolean(item.get('verified', False)), 'evidence': text(item.get('evidence', ''), 2000)}
        if not fact['value'] or (fact['verified'] and not fact['evidence']):
            raise ValueError('Facts need a value; verified facts also need evidence or an explicit attestation.')
        profile['facts'].append(fact)
    if profile['work_authorization'] != 'unknown' and not profile['authorization_evidence']:
        raise ValueError('Authorization answers require private evidence or an explicit attestation.')
    return profile

def validate_job(raw):
    job = {key: text(raw.get(key, ''), limit) for key, limit in (
        ('employer', 300), ('title', 300), ('location', 500), ('salary', 1000),
        ('description', 50000), ('requisition_id', 300), ('recruiter', 2000),
        ('eligibility_evidence', 4000), ('incompatibility_reason', 4000))}
    if not job['employer'] or not job['title']:
        raise ValueError('Employer and position are required.')
    job.update(url=canonical_url(raw.get('url', '')), source=text(raw.get('source', 'Manual'), 200),
               mandatory=lines(raw.get('mandatory', [])), preferred=lines(raw.get('preferred', [])),
               deadline=day(raw.get('deadline', '')), follow_up=day(raw.get('follow_up', '')),
               closed=boolean(raw.get('closed', False)),
               requirements_reviewed=boolean(raw.get('requirements_reviewed', False)),
               export_review=choice(raw.get('export_review', 'unknown'), ('unknown', 'clear')))
    if job['export_review'] == 'clear' and not job['eligibility_evidence']:
        raise ValueError('Eligibility clearance requires a private review note with source/evidence.')
    return job

class Store:
    def __init__(self, data_dir):
        self.directory = Path(data_dir).expanduser().resolve()
        project = Path(__file__).resolve().parent.parent
        if self.directory == project or project in self.directory.parents:
            raise ValueError('Private data must be outside the project directory.')
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.directory.chmod(0o700)
        self.path = self.directory / 'jobs.sqlite3'
        if self.path.is_symlink():
            raise ValueError('Database must not be a symbolic link.')
        # Create the database with private permissions before SQLite opens it.
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        os.close(fd)
        self.path.chmod(0o600)
        with self.connect() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version > 3:
                raise ValueError('Database schema is newer than this application.')
            db.executescript('''
                CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL, updated TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS jobs (
                  id INTEGER PRIMARY KEY, body TEXT NOT NULL, canonical_url TEXT NOT NULL UNIQUE,
                  identity TEXT NOT NULL UNIQUE, status TEXT NOT NULL DEFAULT 'new',
                  submitted_at TEXT NOT NULL DEFAULT '', created TEXT NOT NULL, updated TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS audit (
                  id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, action TEXT NOT NULL,
                  entity TEXT NOT NULL, entity_id TEXT NOT NULL, detail TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS reviews (
                  id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES jobs(id),
                  decision TEXT NOT NULL, note TEXT NOT NULL, timestamp TEXT NOT NULL);
                CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT, 'audit is append-only'); END;
                CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT, 'audit is append-only'); END;
            ''')
            # Additive v1 -> v2 migration: preserve all profile/job/review/audit rows.
            db.executescript('''
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS discovery_config (
                  id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS discovery_sources (
                  source_key TEXT PRIMARY KEY, last_attempt TEXT NOT NULL DEFAULT '',
                  last_success TEXT NOT NULL DEFAULT '', next_due TEXT NOT NULL DEFAULT '',
                  last_error TEXT NOT NULL DEFAULT '');
                CREATE TABLE IF NOT EXISTS discovery_runs (
                  id INTEGER PRIMARY KEY, source_key TEXT NOT NULL, started TEXT NOT NULL,
                  finished TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'running',
                  counts TEXT NOT NULL DEFAULT '{}', error TEXT NOT NULL DEFAULT '');
                CREATE TABLE IF NOT EXISTS discovery_items (
                  source_key TEXT NOT NULL, external_id TEXT NOT NULL,
                  job_id INTEGER NOT NULL REFERENCES jobs(id), first_seen TEXT NOT NULL,
                  last_seen TEXT NOT NULL, relevance TEXT NOT NULL,
                  PRIMARY KEY(source_key,external_id));
                CREATE INDEX IF NOT EXISTS discovery_items_job ON discovery_items(job_id);
                COMMIT;
            ''')
            # Additive v2 -> v3: local email proposals; no mailbox credentials.
            db.executescript('''
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS email_settings (
                  id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL,
                  last_scan TEXT NOT NULL DEFAULT '', counts TEXT NOT NULL DEFAULT '{}',
                  last_error TEXT NOT NULL DEFAULT '');
                CREATE TABLE IF NOT EXISTS email_messages (
                  id INTEGER PRIMARY KEY, digest TEXT NOT NULL UNIQUE,
                  message_identifier TEXT NOT NULL, sender TEXT NOT NULL,
                  subject TEXT NOT NULL, message_date TEXT NOT NULL,
                  body TEXT NOT NULL, warnings TEXT NOT NULL,
                  filename TEXT NOT NULL, imported TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS email_events (
                  id INTEGER PRIMARY KEY, message_id INTEGER NOT NULL REFERENCES email_messages(id),
                  kind TEXT NOT NULL, payload TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
                  job_id INTEGER REFERENCES jobs(id), reviewed TEXT NOT NULL DEFAULT '',
                  note TEXT NOT NULL DEFAULT '');
                CREATE INDEX IF NOT EXISTS email_events_pending ON email_events(status,id);
                CREATE TABLE IF NOT EXISTS email_file_reads (
                  path TEXT PRIMARY KEY, signature TEXT NOT NULL,
                  message_id INTEGER REFERENCES email_messages(id), checked TEXT NOT NULL);
                PRAGMA user_version=3;
                COMMIT;
            ''')
            if not db.execute('SELECT 1 FROM email_settings').fetchone():
                from .mail_intake import DEFAULT_EMAIL_SETTINGS
                db.execute('INSERT INTO email_settings(id,body) VALUES(1,?)', (json.dumps(DEFAULT_EMAIL_SETTINGS),))
            if not db.execute('SELECT 1 FROM discovery_config').fetchone():
                from .discovery import DEFAULT_CONFIG
                db.execute('INSERT INTO discovery_config VALUES(1,?)', (json.dumps(DEFAULT_CONFIG),))
            if not db.execute('SELECT 1 FROM profile').fetchone():
                db.execute('INSERT INTO profile VALUES (1,?,?)', (json.dumps(validate_profile({})), now()))
                self.audit(db, 'initialized', 'workspace', '')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def audit(db, action, entity, entity_id, detail=''):
        db.execute('INSERT INTO audit(timestamp,action,entity,entity_id,detail) VALUES (?,?,?,?,?)',
                   (now(), action, entity, str(entity_id), detail))

    def profile(self):
        with self.connect() as db:
            return json.loads(db.execute('SELECT body FROM profile WHERE id=1').fetchone()[0])

    def save_profile(self, raw):
        profile = validate_profile(raw)
        with self.connect() as db:
            db.execute('UPDATE profile SET body=?,updated=? WHERE id=1', (json.dumps(profile), now()))
            changed = db.execute("SELECT id FROM jobs WHERE status='approved_for_preparation'").fetchall()
            db.execute("UPDATE jobs SET status='awaiting_review',updated=? WHERE status='approved_for_preparation'", (now(),))
            for row in changed:
                self.audit(db, 'approval_invalidated', 'job', row[0], 'Applicant profile changed.')
            self.audit(db, 'profile_updated', 'profile', 1, 'Values omitted from audit to limit sensitive copies.')
        return profile

    def save_job(self, raw, job_id=None):
        job = validate_job(raw)
        identity = norm(job['employer']) + '|' + (('req:' + norm(job['requisition_id'])) if job['requisition_id']
                    else ('role:' + norm(job['title']) + '|' + norm(job['location'])))
        with self.connect() as db:
            duplicate = db.execute('SELECT id FROM jobs WHERE (canonical_url=? OR identity=?) AND id != ?',
                                   (job['url'], identity, job_id or -1)).fetchone()
            if duplicate:
                raise ValueError(f'Possible duplicate: review existing job #{duplicate[0]} before creating another record.')
            if job_id:
                old = db.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
                if not old:
                    raise LookupError('Job not found.')
                status = 'awaiting_review' if old['status'] == 'approved_for_preparation' else old['status']
                db.execute('UPDATE jobs SET body=?,canonical_url=?,identity=?,status=?,updated=? WHERE id=?',
                           (json.dumps(job), job['url'], identity, status, now(), job_id))
                if old['status'] == 'approved_for_preparation':
                    self.audit(db, 'approval_invalidated', 'job', job_id, 'Listing changed.')
            else:
                stamp = now()
                job_id = db.execute('INSERT INTO jobs(body,canonical_url,identity,created,updated) VALUES (?,?,?,?,?)',
                                    (json.dumps(job), job['url'], identity, stamp, stamp)).lastrowid
            self.audit(db, 'job_updated' if raw.get('id') else 'job_saved', 'job', job_id)
        return self.job(job_id)

    @staticmethod
    def unpack(row, profile):
        job = json.loads(row['body'])
        job.update({key: row[key] for key in ('id', 'status', 'submitted_at', 'created', 'updated')})
        job['screening'] = screen(profile, job)
        return job

    def jobs(self):
        with self.connect() as db:
            profile = json.loads(db.execute('SELECT body FROM profile WHERE id=1').fetchone()[0])
            history = {}
            for r in db.execute('SELECT * FROM reviews ORDER BY id DESC'):
                history.setdefault(r['job_id'], []).append(dict(r))
            jobs = [self.unpack(r, profile) for r in db.execute('SELECT * FROM jobs ORDER BY created DESC')]
            discoveries = {}
            for item in db.execute('SELECT * FROM discovery_items ORDER BY last_seen DESC'):
                discoveries.setdefault(item['job_id'], self.discovery_item(item))
            for job in jobs:
                job['reviews'] = history.get(job['id'], [])
                job['discovery'] = discoveries.get(job['id'])
            return jobs

    def job(self, job_id):
        with self.connect() as db:
            row = db.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
            if not row:
                raise LookupError('Job not found.')
            profile = json.loads(db.execute('SELECT body FROM profile WHERE id=1').fetchone()[0])
            job = self.unpack(row, profile)
            job['reviews'] = [dict(r) for r in db.execute('SELECT * FROM reviews WHERE job_id=? ORDER BY id DESC', (job_id,))]
            item = db.execute('SELECT * FROM discovery_items WHERE job_id=? ORDER BY last_seen DESC LIMIT 1', (job_id,)).fetchone()
            job['discovery'] = self.discovery_item(item) if item else None
            return job

    def transition(self, job_id, raw):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self._transition(db, job_id, raw)
        return self.job(job_id)

    def _transition(self, db, job_id, raw):
        status = choice(raw.get('status'), STATUSES)
        note = text(raw.get('note', ''), 4000)
        row = db.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
        if not row:
            raise LookupError('Job not found.')
        profile = json.loads(db.execute('SELECT body FROM profile WHERE id=1').fetchone()[0])
        job = self.unpack(row, profile)
        review = job['screening']
        if status == 'approved_for_preparation':
            if job['status'] != 'awaiting_review':
                raise ValueError('Add this opportunity to the review queue first.')
            if review['expired'] or review['classification'] in ('incompatible', 'eligibility confirmation required'):
                raise ValueError('Resolve eligibility questions, conflicts, and expiry before approval.')
            if not note:
                raise ValueError('Approval needs a review note, including any qualification gaps accepted.')
        submitted_at = job['submitted_at']
        if status in ('applied', 'interview', 'rejected', 'offer') and not submitted_at:
            submitted_at = day(raw.get('submitted_at', ''))
            if not submitted_at or submitted_at > str(date.today()) or not note:
                raise ValueError('Manually recorded applications require a non-future submission date and evidence note.')
        if submitted_at and status in ('new', 'shortlisted', 'awaiting_review', 'approved_for_preparation'):
            raise ValueError('An application is already recorded; duplicate application preparation is blocked.')
        db.execute('UPDATE jobs SET status=?,submitted_at=?,updated=? WHERE id=?',
                   (status, submitted_at, now(), job_id))
        db.execute('INSERT INTO reviews(job_id,decision,note,timestamp) VALUES (?,?,?,?)', (job_id, status, note, now()))
        self.audit(db, 'status_changed', 'job', job_id, status)

    def audit_events(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 200')]

    def record_access(self, route):
        with self.connect() as db:
            self.audit(db, 'local_view', 'route', route)

    def report(self):
        jobs = self.jobs()
        today = str(date.today())
        active = [j for j in jobs if j['status'] not in ('withdrawn', 'rejected', 'offer')]
        return {'date': today, 'pending_email_reviews': self.pending_email_count(), 'discovery_runs': self.discovery_state()['runs'][:10], 'new_opportunities': [j for j in jobs if str(datetime.fromisoformat(j['created']).astimezone().date()) == today],
                'prepared_applications': [],
                'preparation_note': 'Document generation starts in Phase 3; preparation approval is not a prepared application.',
                'awaiting_review': [j for j in active if j['status'] == 'awaiting_review'],
                'approved_for_preparation': [j for j in active if j['status'] == 'approved_for_preparation' and not j['screening']['expired']],
                'pending_decisions': [j for j in jobs if j['status'] in ('applied', 'interview')],
                'upcoming_deadlines': sorted([j for j in active if j['deadline'] and 0 <= (date.fromisoformat(j['deadline']) - date.today()).days <= 7 and not j['screening']['expired']], key=lambda j: j['deadline']),
                'follow_ups_due': [j for j in active if j['follow_up'] and j['follow_up'] <= today],
                'expired': [j for j in jobs if j['screening']['expired']]}

    @staticmethod
    def discovery_item(item):
        return {'source_key': item['source_key'], 'first_seen': item['first_seen'],
                'last_seen': item['last_seen'], 'relevance': json.loads(item['relevance'])}

    def discovery_config(self):
        with self.connect() as db:
            return json.loads(db.execute('SELECT body FROM discovery_config WHERE id=1').fetchone()[0])

    def save_discovery_config(self, raw):
        from .discovery import validate_config
        config = validate_config(raw)
        with self.connect() as db:
            db.execute('UPDATE discovery_config SET body=? WHERE id=1', (json.dumps(config),))
            self.audit(db, 'discovery_settings_updated', 'discovery', 1,
                       'Public feed reading enabled.' if config['enabled'] else 'Public feed reading disabled.')
        return config

    def discovery_state(self):
        with self.connect() as db:
            config = json.loads(db.execute('SELECT body FROM discovery_config WHERE id=1').fetchone()[0])
            sources = {r['source_key']: dict(r) for r in db.execute('SELECT * FROM discovery_sources')}
            runs = []
            for row in db.execute('SELECT * FROM discovery_runs ORDER BY id DESC LIMIT 50'):
                run = dict(row)
                run['counts'] = json.loads(run['counts'])
                runs.append(run)
            return {'config': config, 'sources': sources, 'runs': runs}

    def claim_discovery_source(self, key, interval_hours):
        from .discovery import source_key
        stamp = now()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            config = json.loads(db.execute('SELECT body FROM discovery_config WHERE id=1').fetchone()[0])
            if not config['enabled'] or not any(source_key(s) == key and s['enabled'] for s in config['sources']):
                return None
            row = db.execute('SELECT * FROM discovery_sources WHERE source_key=?', (key,)).fetchone()
            if row and row['next_due'] and row['next_due'] > stamp:
                return None
            db.execute("UPDATE discovery_runs SET status='interrupted',finished=?,error='Previous run did not finish; prior imports are retained.' WHERE source_key=? AND status='running'", (stamp, key))
            due = (datetime.fromisoformat(stamp) + timedelta(hours=max(6, interval_hours))).isoformat(timespec='microseconds')
            db.execute('INSERT INTO discovery_sources(source_key,last_attempt,next_due) VALUES(?,?,?) ON CONFLICT(source_key) DO UPDATE SET last_attempt=excluded.last_attempt,next_due=excluded.next_due', (key, stamp, due))
            run_id = db.execute('INSERT INTO discovery_runs(source_key,started) VALUES(?,?)', (key, stamp)).lastrowid
            self.audit(db, 'discovery_started', 'feed', key)
            return run_id

    def finish_discovery_source(self, run_id, key, counts, error):
        stamp = now()
        with self.connect() as db:
            db.execute('UPDATE discovery_runs SET finished=?,status=?,counts=?,error=? WHERE id=?',
                       (stamp, 'failed' if error else 'completed', json.dumps(counts), error, run_id))
            if error:
                db.execute('UPDATE discovery_sources SET last_error=? WHERE source_key=?', (error, key))
            else:
                db.execute('UPDATE discovery_sources SET last_success=?,last_error=? WHERE source_key=?', (stamp, '', key))
            self.audit(db, 'discovery_failed' if error else 'discovery_completed', 'feed', key,
                       json.dumps({'counts': counts, 'error': error}))

    def import_discovered_job(self, key, external_id, raw, relevance):
        job = validate_job(raw)
        identity = norm(job['employer']) + '|' + (('req:' + norm(job['requisition_id'])) if job['requisition_id']
                    else ('role:' + norm(job['title']) + '|' + norm(job['location'])))
        stamp = now()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            previous = db.execute('SELECT job_id FROM discovery_items WHERE source_key=? AND external_id=?', (key, external_id)).fetchone()
            existing = db.execute('SELECT id FROM jobs WHERE canonical_url=? OR identity=? ORDER BY id LIMIT 1', (job['url'], identity)).fetchone()
            created = not (previous or existing)
            if previous:
                job_id = previous['job_id']
            elif existing:
                job_id = existing['id']
            else:
                job_id = db.execute('INSERT INTO jobs(body,canonical_url,identity,created,updated) VALUES(?,?,?,?,?)',
                                    (json.dumps(job), job['url'], identity, stamp, stamp)).lastrowid
            db.execute('INSERT INTO discovery_items VALUES(?,?,?,?,?,?) ON CONFLICT(source_key,external_id) DO UPDATE SET last_seen=excluded.last_seen,relevance=excluded.relevance',
                       (key, external_id, job_id, stamp, stamp, json.dumps(relevance)))
            self.audit(db, 'job_discovered' if created else 'discovery_duplicate_seen', 'job', job_id, key)
            return created

    def email_settings(self):
        with self.connect() as db:
            return json.loads(db.execute('SELECT body FROM email_settings WHERE id=1').fetchone()[0])

    def save_email_settings(self, raw):
        from .mail_intake import settings
        config = settings(raw)
        with self.connect() as db:
            db.execute('UPDATE email_settings SET body=? WHERE id=1', (json.dumps(config),))
            self.audit(db, 'email_folder_settings_updated', 'email', 1,
                       'Local email-folder reader enabled.' if config['enabled'] else 'Local email-folder reader disabled.')
        return config

    def pending_email_count(self):
        with self.connect() as db:
            return db.execute("SELECT COUNT(*) FROM email_events WHERE status='pending'").fetchone()[0]

    def email_state(self):
        with self.connect() as db:
            row = db.execute('SELECT * FROM email_settings WHERE id=1').fetchone()
            state = {'config': json.loads(row['body']), 'last_scan': row['last_scan'],
                     'counts': json.loads(row['counts']), 'last_error': row['last_error'],
                     'cached_file_failures': db.execute('SELECT COUNT(*) FROM email_file_reads WHERE message_id IS NULL').fetchone()[0]}
            events = []
            for event in db.execute("SELECT * FROM email_events ORDER BY CASE WHEN status='pending' THEN 0 ELSE 1 END, CASE WHEN status='pending' THEN id END ASC, id DESC LIMIT 200"):
                item = dict(event)
                item['payload'] = json.loads(item['payload'])
                events.append(item)
            ids = set(event['message_id'] for event in events)
            messages = []
            if ids:
                placeholders = ','.join('?' for _ in ids)
                for message in db.execute('SELECT * FROM email_messages WHERE id IN (' + placeholders + ') ORDER BY id DESC', tuple(ids)):
                    item = dict(message)
                    item.pop('digest')
                    item['warnings'] = json.loads(item['warnings'])
                    messages.append(item)
            state.update(messages=messages, events=events,
                         pending_count=db.execute("SELECT COUNT(*) FROM email_events WHERE status='pending'").fetchone()[0])
            return state

    def import_email(self, raw, filename=''):
        from .mail_intake import parse_email
        message = parse_email(raw, filename)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            existing = db.execute('SELECT id FROM email_messages WHERE digest=?', (message['digest'],)).fetchone()
            if existing:
                return {'message_id': existing['id'], 'duplicate': True, 'proposals': 0}
            if message['message_identifier'] and db.execute('SELECT 1 FROM email_messages WHERE message_identifier=?', (message['message_identifier'],)).fetchone():
                message['warnings'].append('Another imported message has the same Message-ID but different contents; both were retained for review.')
            stamp = now()
            message_id = db.execute('INSERT INTO email_messages(digest,message_identifier,sender,subject,message_date,body,warnings,filename,imported) VALUES(?,?,?,?,?,?,?,?,?)',
                (message['digest'], message['message_identifier'], message['sender'], message['subject'],
                 message['message_date'], message['body'], json.dumps(message['warnings']), message['filename'], stamp)).lastrowid
            for event in message['proposals']:
                db.execute('INSERT INTO email_events(message_id,kind,payload) VALUES(?,?,?)',
                           (message_id, event['kind'], json.dumps(event['payload'])))
            self.audit(db, 'email_imported', 'email', message_id, 'Extracted private proposals; no application status changed.')
            return {'message_id': message_id, 'duplicate': False, 'proposals': len(message['proposals'])}

    def review_email_event(self, event_id, raw):
        action = choice(raw.get('action'), ('dismiss', 'create_job', 'link', 'update_status'))
        note = text(raw.get('note', ''), 4000)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            event = db.execute('SELECT * FROM email_events WHERE id=?', (event_id,)).fetchone()
            if not event:
                raise LookupError('Email proposal not found.')
            if event['status'] != 'pending':
                return {'already_reviewed': True, 'job_id': event['job_id']}
            job_id = None
            if action == 'create_job':
                if event['kind'] != 'job_alert' or not isinstance(raw.get('job'), dict):
                    raise ValueError('Choose a job-alert proposal and review its listing fields first.')
                job = validate_job({**raw['job'], 'source': 'Email alert', 'requirements_reviewed': False,
                                    'export_review': 'unknown', 'eligibility_evidence': '', 'incompatibility_reason': ''})
                identity = norm(job['employer']) + '|' + (('req:' + norm(job['requisition_id'])) if job['requisition_id']
                            else ('role:' + norm(job['title']) + '|' + norm(job['location'])))
                existing = db.execute('SELECT id FROM jobs WHERE canonical_url=? OR identity=? ORDER BY id LIMIT 1', (job['url'], identity)).fetchone()
                if existing:
                    job_id = existing['id']  # Link only: never overwrite existing decisions or details.
                else:
                    stamp = now()
                    job_id = db.execute('INSERT INTO jobs(body,canonical_url,identity,created,updated) VALUES(?,?,?,?,?)',
                                        (json.dumps(job), job['url'], identity, stamp, stamp)).lastrowid
                    self.audit(db, 'email_job_created', 'job', job_id, 'Reviewed email proposal; listing eligibility remains unresolved.')
            elif action in ('link', 'update_status'):
                supplied = raw.get('job_id')
                if isinstance(supplied, bool) or not isinstance(supplied, int):
                    raise ValueError('Explicitly select the existing job for this message.')
                job_id = supplied
                if not db.execute('SELECT id FROM jobs WHERE id=?', (job_id,)).fetchone():
                    raise LookupError('Job not found.')
                if not note:
                    raise ValueError('Add a review/evidence note before linking or changing a job.')
                if action == 'update_status':
                    choice(raw.get('status'), ('applied', 'interview', 'rejected'))
                    self._transition(db, job_id, {'status': raw['status'], 'note': note,
                                                'submitted_at': raw.get('submitted_at', '')})
            db.execute('UPDATE email_events SET status=?,job_id=?,reviewed=?,note=? WHERE id=?',
                       ('dismissed' if action == 'dismiss' else 'accepted', job_id, now(), note, event_id))
            self.audit(db, 'email_proposal_reviewed', 'email_event', event_id, action)
            return {'already_reviewed': False, 'job_id': job_id}

    def email_file_seen(self, path, signature):
        with self.connect() as db:
            return bool(db.execute('SELECT 1 FROM email_file_reads WHERE path=? AND signature=?', (path, signature)).fetchone())

    def record_email_file(self, path, signature, message_id):
        with self.connect() as db:
            db.execute('INSERT INTO email_file_reads VALUES(?,?,?,?) ON CONFLICT(path) DO UPDATE SET signature=excluded.signature,message_id=excluded.message_id,checked=excluded.checked',
                       (path, signature, message_id, now()))

    def record_email_scan(self, counts, error):
        if counts['failed'] and not error:
            error = 'Some email files were unreadable, malformed, or over 1 MB. Unchanged files are skipped; import corrected files manually or modify them.'
        with self.connect() as db:
            db.execute('UPDATE email_settings SET last_scan=?,counts=?,last_error=? WHERE id=1', (now(), json.dumps(counts), error))
            self.audit(db, 'email_folder_checked', 'email', 1, json.dumps({'counts': counts, 'error': error}))
