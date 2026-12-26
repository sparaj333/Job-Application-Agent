"""Validated SQLite persistence with atomic audit records and duplicate protection."""
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .screening import norm, screen
from .gmail_store import GmailStore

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
    from .shortlist import validate_preferences
    profile = {'name': text(raw.get('name', ''), 200), 'email': text(raw.get('email', ''), 300),
               'locations': lines(raw.get('locations', [])), 'private_notes': text(raw.get('private_notes', '')),
               'work_authorization': choice(raw.get('work_authorization', 'unknown'), ('yes', 'no', 'unknown')),
               'authorization_expires': day(raw.get('authorization_expires', '')),
               'authorization_no_expiry': boolean(raw.get('authorization_no_expiry', False)),
               'authorization_evidence': text(raw.get('authorization_evidence', ''), 2000),
               'identity_confirmed': boolean(raw.get('identity_confirmed', False)), 'facts': []}
    profile['job_preferences'] = validate_preferences(raw.get('job_preferences', {}))
    facts = raw.get('facts', [])
    if not isinstance(facts, list) or len(facts) > 200:
        raise ValueError('Expected at most 200 profile facts.')
    for item in facts:
        if not isinstance(item, dict):
            raise ValueError('Each fact must be an object.')
        fact = {'category': choice(item.get('category'), ('education', 'skill', 'experience', 'certification', 'other')),
                'value': text(item.get('value', ''), 2000),
                'verified': boolean(item.get('verified', False)),
                'shareable': boolean(item.get('shareable', False)), 'evidence': text(item.get('evidence', ''), 2000)}
        if not fact['value'] or (fact['verified'] and not fact['evidence']):
            raise ValueError('Facts need a value; verified facts also need evidence or an explicit attestation.')
        if fact['shareable'] and not fact['verified']:
            raise ValueError('Only verified facts can be allowed in application drafts.')
        profile['facts'].append(fact)
    if profile['authorization_no_expiry'] and (profile['work_authorization'] != 'yes' or profile['authorization_expires'] or not profile['authorization_evidence']):
        raise ValueError('A confirmed no-expiry record requires current authorization, private evidence, and an empty expiry-date field. Do not select both options.')
    if profile['identity_confirmed'] and (not profile['name'] or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', profile['email'])):
        raise ValueError('Confirm your name and a valid contact email before marking identity details confirmed.')
    if profile['work_authorization'] != 'unknown' and not profile['authorization_evidence']:
        raise ValueError('Authorization answers require private evidence or an explicit attestation.')
    return profile

def validate_job(raw):
    from .mail_intake import source_job_id
    job = {key: text(raw.get(key, ''), limit) for key, limit in (
        ('employer', 300), ('title', 300), ('location', 500), ('salary', 1000),
        ('description', 50000), ('requisition_id', 300), ('source_job_id', 200), ('recruiter', 2000),
        ('eligibility_evidence', 4000), ('incompatibility_reason', 4000))}
    if not job['employer'] or not job['title']:
        raise ValueError('Employer and position are required.')
    job.update(url=canonical_url(raw.get('url', '')), source=text(raw.get('source', 'Manual'), 200),
               mandatory=lines(raw.get('mandatory', [])), preferred=lines(raw.get('preferred', [])),
               deadline=day(raw.get('deadline', '')), follow_up=day(raw.get('follow_up', '')),
               closed=boolean(raw.get('closed', False)),
               requirements_reviewed=boolean(raw.get('requirements_reviewed', False)),
               export_review=choice(raw.get('export_review', 'unknown'), ('unknown', 'clear')))
    identifier = source_job_id(job['url'])
    if identifier and job['source_job_id'] and identifier != job['source_job_id']:
        raise ValueError('The source job ID conflicts with the posting link. Review both before saving.')
    job['source_job_id'] = job['source_job_id'] or identifier
    if job['export_review'] == 'clear' and not job['eligibility_evidence']:
        raise ValueError('Eligibility clearance requires a private review note with source/evidence.')
    return job

class Store(GmailStore):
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
            if version > 6:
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
                COMMIT;
            ''')
            db.executescript('''
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS application_packages (
                  id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES jobs(id),
                  revision INTEGER NOT NULL, body TEXT NOT NULL,
                  profile_stamp TEXT NOT NULL, job_stamp TEXT NOT NULL,
                  status TEXT NOT NULL DEFAULT 'draft', created TEXT NOT NULL,
                  approved_at TEXT NOT NULL DEFAULT '', review_note TEXT NOT NULL DEFAULT '',
                  UNIQUE(job_id,revision));
                CREATE TRIGGER IF NOT EXISTS package_content_immutable
                  BEFORE UPDATE OF body,profile_stamp,job_stamp,revision,job_id ON application_packages
                  BEGIN SELECT RAISE(ABORT, 'Package revisions are immutable'); END;
                COMMIT;
            ''')
            db.executescript('''
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS reminder_tasks (
                  id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES jobs(id),
                  title TEXT NOT NULL, due_date TEXT NOT NULL, notes TEXT NOT NULL,
                  status TEXT NOT NULL DEFAULT 'open', revision INTEGER NOT NULL DEFAULT 1,
                  created TEXT NOT NULL, updated TEXT NOT NULL,
                  UNIQUE(job_id,title,due_date));
                CREATE TABLE IF NOT EXISTS digest_settings (
                  id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS daily_reports (
                  id INTEGER PRIMARY KEY, report_date TEXT NOT NULL UNIQUE,
                  generated TEXT NOT NULL, body TEXT NOT NULL);
                COMMIT;
            ''')
            self.init_gmail(db)
            if not db.execute('SELECT 1 FROM digest_settings').fetchone():
                from .reminders import DEFAULT_DIGEST_SETTINGS
                db.execute('INSERT INTO digest_settings VALUES(1,?)', (json.dumps(DEFAULT_DIGEST_SETTINGS),))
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
            db.execute("UPDATE application_packages SET status='stale' WHERE status IN ('draft','approved')")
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
                db.execute("UPDATE application_packages SET status='stale' WHERE job_id=? AND status IN ('draft','approved')", (job_id,))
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
        from .mail_intake import source_job_id
        job = json.loads(row['body'])
        job['source_job_id'] = job.get('source_job_id') or source_job_id(job['url'])
        job.update({key: row[key] for key in ('id', 'status', 'submitted_at', 'created', 'updated')})
        job['screening'] = screen(profile, job)
        from .matching import career_priority
        job['career_priority'] = career_priority(job['title'])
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
        from .shortlist import daily_shortlist
        jobs = self.jobs()
        today = str(date.today())
        active = [j for j in jobs if j['status'] not in ('withdrawn', 'rejected', 'offer')]
        approved_jobs = {p['job_id'] for p in self.package_queue() if p['effective_status'] == 'approved'}
        return {'date': today, 'daily_shortlist': daily_shortlist(jobs, self.profile()), 'reminder_tasks_due': [task for task in self.reminders() if task['status'] == 'open' and task['due_date'] <= today], 'pending_email_reviews': self.pending_email_count(), 'discovery_runs': self.discovery_state()['runs'][:10], 'new_opportunities': [j for j in jobs if str(datetime.fromisoformat(j['created']).astimezone().date()) == today],
                'prepared_applications': [j for j in jobs if j['id'] in approved_jobs],
                'preparation_note': 'Counts include only current approved local packages; no application has been sent by this app.',
                'awaiting_review': [j for j in active if j['status'] == 'awaiting_review'],
                'approved_for_preparation': [j for j in active if j['status'] == 'approved_for_preparation' and not j['screening']['expired']],
                'pending_decisions': [j for j in jobs if j['status'] in ('applied', 'interview')],
                'upcoming_deadlines': sorted([j for j in active if j['deadline'] and 0 <= (date.fromisoformat(j['deadline']) - date.today()).days <= 7 and not j['screening']['expired']], key=lambda j: j['deadline']),
                'follow_ups_due': [j for j in active if j['follow_up'] and j['follow_up'] <= today],
                'expired': [j for j in jobs if j['screening']['expired']]}

    @staticmethod
    def discovery_item(item):
        return {'source_key': item['source_key'], 'external_id': item['external_id'], 'first_seen': item['first_seen'],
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

    def import_email(self, raw, filename='', refresh_pending=False):
        from .mail_intake import parse_email
        boolean(refresh_pending)
        message = parse_email(raw, filename)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if refresh_pending:
                existing = db.execute('SELECT id FROM email_messages WHERE digest=?', (message['digest'],)).fetchone()
                if existing:
                    return self._refresh_email(db, existing['id'], message)
            return self._insert_email(db, message)

    def _refresh_email(self, db, message_id, message):
        rows = db.execute('SELECT * FROM email_events WHERE message_id=? ORDER BY id', (message_id,)).fetchall()
        if any(row['status'] not in ('pending','superseded') for row in rows):
            raise ValueError('This message has reviewed decisions. They are preserved; pending proposals must be reviewed manually rather than replaced from the original.')
        pending = [row for row in rows if row['status'] == 'pending']
        current = [{'kind':row['kind'],'payload':json.loads(row['payload'])} for row in pending]
        db.execute('UPDATE email_messages SET body=?,warnings=? WHERE id=?',
                   (message['body'],json.dumps(message['warnings']),message_id))
        if current == message['proposals']:
            self.audit(db, 'email_original_reparsed', 'email', message_id, 'Same original bytes; preview refreshed, pending proposals unchanged. No job/status changed.')
            return {'message_id':message_id,'duplicate':True,'proposals':0,'refreshed':0}
        db.execute("UPDATE email_events SET status='superseded' WHERE message_id=? AND status='pending'", (message_id,))
        for event in message['proposals']:
            db.execute('INSERT INTO email_events(message_id,kind,payload) VALUES(?,?,?)',
                       (message_id,event['kind'],json.dumps(event['payload'])))
        self.audit(db, 'email_original_reparsed', 'email', message_id, 'Same original bytes; pending proposals superseded, history retained. No job/status changed.')
        return {'message_id':message_id,'duplicate':True,'proposals':len(message['proposals']),'refreshed':len(message['proposals'])}

    def _insert_email(self, db, message):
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

    def reanalyze_email_event(self, event_id):
        from .mail_intake import classify, text_fields
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            event = db.execute('SELECT * FROM email_events WHERE id=?', (event_id,)).fetchone()
            if not event:
                raise LookupError('Email proposal not found.')
            if event['status'] != 'pending':
                raise ValueError('Reviewed proposals are preserved; only pending unknown proposals can be re-analyzed.')
            if event['kind'] != 'unknown':
                return {'changed':False, 'message':'This proposal already has a suggested type; its saved details were preserved.'}
            message = db.execute('SELECT subject,body FROM email_messages WHERE id=?', (event['message_id'],)).fetchone()
            kind, _ = classify(message['subject'], message['body'])
            fields = text_fields(message['subject'], message['body'], allow_announcement=kind == 'job_alert')
            changed = kind == 'job_alert'
            if changed:
                payload = json.loads(event['payload'])
                for key, limit in (('title',300),('employer',300),('requisition_id',300),('location',500),('salary',1000)):
                    if not payload.get(key) and fields.get(key):
                        payload[key] = fields[key][:limit]
                payload.update(suggested_status='', reason='Job-alert wording recognized in saved email text. Details are unverified; check the original and supply its job URL if missing.')
                db.execute('UPDATE email_events SET kind=?,payload=? WHERE id=?', ('job_alert',json.dumps(payload),event_id))
            self.audit(db, 'email_proposal_reanalyzed', 'email_event', event_id,
                       'Saved text only; unknown to job_alert; no job/status changed.' if changed else 'Saved text only; no supported change found.')
            return {'changed':changed, 'message':'Job-alert proposal updated from saved text. Review its fields and original job link.' if changed else 'No additional supported job-alert details found in the saved preview.'}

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
                from .mail_intake import listing_source
                source = listing_source(raw['job'].get('url',''))
                job = validate_job({**raw['job'], 'source': 'Email alert · '+source, 'requirements_reviewed': False,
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

    @staticmethod
    def _package_expect(raw, revision):
        supplied = raw.get('revision')
        if isinstance(supplied, bool) or not isinstance(supplied, int) or supplied != revision:
            raise ValueError('This record changed. Reload it before editing or approving.')

    def _package_sources(self, db, job_id):
        profile = db.execute('SELECT * FROM profile WHERE id=1').fetchone()
        job = db.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
        if not job:
            raise LookupError('Job not found.')
        return profile, job

    def _package_view(self, db, row, include_body=True):
        from .materials import answer_problems, job_stamp
        profile, source = self._package_sources(db, row['job_id'])
        current = json.loads(profile['body'])
        job = json.loads(source['body'])
        body = json.loads(row['body'])
        latest = db.execute('SELECT MAX(revision) FROM application_packages WHERE job_id=?', (row['job_id'],)).fetchone()[0]
        fresh = row['profile_stamp'] == profile['updated'] and row['job_stamp'] == job_stamp(job)
        review = screen(current, job)
        problems = answer_problems(body)
        if not fresh:
            problems.append('Applicant profile or listing changed; regenerate from current sources.')
        if row['revision'] != latest:
            problems.append('A newer package revision exists.')
        if not body['identity_ready']:
            problems.append('Confirm applicant name/contact in the profile and regenerate.')
        if review['expired'] or review['classification'] in ('incompatible', 'eligibility confirmation required'):
            problems.append('Resolve listing expiry, conflicts, and eligibility/qualification confirmation questions.')
        effective = row['status']
        if not fresh or (row['status'] == 'approved' and problems):
            effective = 'stale'
        result = {key: row[key] for key in ('id','job_id','revision','status','created','approved_at','review_note')}
        result.update(employer=job['employer'], title=job['title'], url=job['url'],
                      effective_status=effective, fresh=fresh, latest_revision=latest,
                      problems=problems, classification=review['classification'])
        if include_body:
            result['body'] = body
            result['history'] = [dict(item) for item in db.execute('SELECT id,revision,status,created,approved_at FROM application_packages WHERE job_id=? ORDER BY revision DESC', (row['job_id'],))]
        return result

    def package_queue(self):
        with self.connect() as db:
            rows = db.execute('SELECT p.* FROM application_packages p WHERE revision=(SELECT MAX(revision) FROM application_packages WHERE job_id=p.job_id) ORDER BY p.id DESC').fetchall()
            return [self._package_view(db, row, False) for row in rows]

    def package(self, package_id):
        with self.connect() as db:
            row = db.execute('SELECT * FROM application_packages WHERE id=?', (package_id,)).fetchone()
            if not row:
                raise LookupError('Application package not found.')
            return self._package_view(db, row)

    def _insert_package(self, db, job_id, body, profile_stamp, listing_stamp):
        revision = db.execute('SELECT COALESCE(MAX(revision),0)+1 FROM application_packages WHERE job_id=?', (job_id,)).fetchone()[0]
        db.execute("UPDATE application_packages SET status='superseded' WHERE job_id=? AND status IN ('draft','approved')", (job_id,))
        package_id = db.execute('INSERT INTO application_packages(job_id,revision,body,profile_stamp,job_stamp,created) VALUES(?,?,?,?,?,?)',
                               (job_id,revision,json.dumps(body),profile_stamp,listing_stamp,now())).lastrowid
        self.audit(db, 'package_revision_created', 'package', package_id, 'Content/evidence omitted from audit.')
        return package_id

    def generate_package(self, job_id, raw):
        from .materials import generate, job_stamp
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            profile, source = self._package_sources(db, job_id)
            job = json.loads(source['body'])
            if source['submitted_at']:
                raise ValueError('An application is already recorded; review saved history instead of preparing a duplicate.')
            if screen(json.loads(profile['body']), job)['expired']:
                raise ValueError('This listing is expired or closed.')
            body = generate(json.loads(profile['body']), job, raw.get('questions', []))
            package_id = self._insert_package(db,job_id,body,profile['updated'],job_stamp(job))
        return self.package(package_id)

    def edit_package(self, package_id, raw):
        from .materials import edits
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM application_packages WHERE id=?', (package_id,)).fetchone()
            if not row:
                raise LookupError('Application package not found.')
            self._package_expect(raw, row['revision'])
            current = self._package_view(db, row)
            if not current['fresh'] or current['latest_revision'] != row['revision']:
                raise ValueError('Sources or draft changed. Regenerate or open the latest revision.')
            body = edits(raw, json.loads(row['body']))
            new_id = self._insert_package(db,row['job_id'],body,row['profile_stamp'],row['job_stamp'])
        return self.package(new_id)

    def approve_package(self, package_id, raw):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM application_packages WHERE id=?', (package_id,)).fetchone()
            if not row:
                raise LookupError('Application package not found.')
            self._package_expect(raw, row['revision'])
            current = self._package_view(db, row)
            if current['effective_status'] not in ('draft','approved') or current['problems']:
                raise ValueError('Resolve the displayed source, identity, screening, and answer issues before approval.')
            _, job = self._package_sources(db, row['job_id'])
            if job['submitted_at']:
                raise ValueError('An application is already recorded; new preparation approval is blocked.')
            if current['effective_status'] == 'approved':
                return current
            if not boolean(raw.get('content_confirmed', False)):
                raise ValueError('Confirm that you reviewed the exact documents and every claim is supported.')
            if current['classification'] == 'reasonable stretch' and not boolean(raw.get('stretch_confirmed', False)):
                raise ValueError('Explicitly acknowledge the qualification gaps for this stretch opportunity.')
            note = text(raw.get('note', ''), 4000)
            if not note:
                raise ValueError('Approval requires a private review note.')
            db.execute("UPDATE application_packages SET status='approved',approved_at=?,review_note=? WHERE id=?", (now(),note,package_id))
            self.audit(db, 'package_approved_for_local_export', 'package', package_id, f"Revision {row['revision']}; no submission authorized.")
        return self.package(package_id)

    def _approved_package(self, db, package_id):
        row = db.execute('SELECT * FROM application_packages WHERE id=?', (package_id,)).fetchone()
        if not row:
            raise LookupError('Application package not found.')
        package = self._package_view(db, row)
        if package['effective_status'] != 'approved' or package['problems'] or package['revision'] != package['latest_revision']:
            raise ValueError('Only the current approved package with resolved checks can be downloaded or used for a handoff.')
        return row, package

    def application_handoff(self, package_id):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row, package = self._approved_package(db, package_id)
            _, job = self._package_sources(db, row['job_id'])
            if job['submitted_at']:
                raise ValueError('An application is already recorded for this opportunity. Review tracking before applying again.')
            listing = json.loads(job['body'])
            self.audit(db, 'manual_application_handoff_viewed', 'package', package_id, 'Original listing and local checklist only; nothing sent.')
            return {'mode':'manual', 'job_id':row['job_id'], 'package_id':package_id,
                    'revision':row['revision'], 'employer':listing['employer'], 'title':listing['title'],
                    'url':listing['url'], 'source':listing['source'],
                    'steps':[
                        'Open the original listing and confirm it is current. Check the employer, role, pay, location, requirements, and destination before sharing information.',
                        'Download and inspect the approved resume, letter, and answers for this revision. Changes to source facts or the listing require a new review.',
                        'Complete the application yourself using the platform’s permitted browser workflow. Verify every answer; leave new legal or eligibility questions unresolved until confirmed.',
                        'Review the exact documents and any sensitive disclosure on the destination site before you choose to submit there. This app does not submit or approve external disclosure.',
                        'Only after actual submission, return to opportunity tracking and record the real original submission date and private confirmation evidence. Add a local follow-up task if useful.']}

    def export_package(self, package_id, kind, format="markdown"):
        from .materials import exported
        from .documents import word_document
        choice(format, ("markdown", "docx"))
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row, package = self._approved_package(db, package_id)
            content = exported(package['body'], kind)
            if format == 'docx':
                content = word_document(content)
            self.audit(db, 'package_downloaded_locally', 'package', package_id, kind + ':' + format)
            extension = 'docx' if format == 'docx' else 'md'
            return content, f"{kind}-job-{row['job_id']}-revision-{row['revision']}.{extension}"

    def reminders(self):
        with self.connect() as db:
            result = []
            for row in db.execute("SELECT r.*,j.body AS job_body FROM reminder_tasks r JOIN jobs j ON j.id=r.job_id ORDER BY CASE WHEN r.status='open' THEN 0 ELSE 1 END,r.due_date,r.id"):
                task = dict(row)
                job = json.loads(task.pop('job_body'))
                task.update(employer=job['employer'], position=job['title'], overdue=task['status']=='open' and task['due_date'] < str(date.today()))
                result.append(task)
            return result

    def create_reminder(self, raw):
        job_id = raw.get('job_id')
        if isinstance(job_id, bool) or not isinstance(job_id, int):
            raise ValueError('Select the job for this local reminder.')
        title = text(raw.get('title',''), 300)
        due_date = day(raw.get('due_date',''))
        notes = text(raw.get('notes',''), 3000)
        if not title or not due_date:
            raise ValueError('A local reminder needs a title and due date.')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM jobs WHERE id=?', (job_id,)).fetchone():
                raise LookupError('Job not found.')
            existing = db.execute('SELECT id FROM reminder_tasks WHERE job_id=? AND title=? AND due_date=?', (job_id,title,due_date)).fetchone()
            if existing:
                return {'id':existing['id'], 'duplicate':True}
            stamp = now()
            task_id = db.execute('INSERT INTO reminder_tasks(job_id,title,due_date,notes,created,updated) VALUES(?,?,?,?,?,?)', (job_id,title,due_date,notes,stamp,stamp)).lastrowid
            self.audit(db, 'local_reminder_created', 'reminder', task_id, 'No employer communication scheduled.')
            return {'id':task_id, 'duplicate':False}

    def update_reminder(self, task_id, raw):
        action = choice(raw.get('action'), ('done','dismissed','open','snooze'))
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            task = db.execute('SELECT * FROM reminder_tasks WHERE id=?', (task_id,)).fetchone()
            if not task:
                raise LookupError('Reminder not found.')
            self._package_expect(raw,task['revision'])
            due_date = task['due_date']
            status = action
            if action == 'snooze':
                due_date = day(raw.get('due_date',''))
                if not due_date or due_date < str(date.today()):
                    raise ValueError('Choose today or a future date to snooze this reminder.')
                status = 'open'
            db.execute('UPDATE reminder_tasks SET status=?,due_date=?,revision=revision+1,updated=? WHERE id=?', (status,due_date,now(),task_id))
            self.audit(db, 'local_reminder_updated', 'reminder', task_id, action)
        return {'id':task_id}

    def digest_state(self):
        with self.connect() as db:
            config = json.loads(db.execute('SELECT body FROM digest_settings WHERE id=1').fetchone()[0])
            reports = [dict(row) for row in db.execute('SELECT id,report_date,generated FROM daily_reports ORDER BY report_date DESC LIMIT 30')]
            return {'config':config,'reports':reports}

    def save_digest_settings(self, raw):
        from .reminders import validate_digest_settings
        config = validate_digest_settings(raw)
        with self.connect() as db:
            db.execute('UPDATE digest_settings SET body=? WHERE id=1',(json.dumps(config),))
            self.audit(db, 'daily_report_settings_updated', 'report', 1, 'Local-only schedule updated.')
        return config

    def archive_report(self):
        from .reminders import render_report
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            existing = db.execute('SELECT id FROM daily_reports WHERE report_date=?',(str(date.today()),)).fetchone()
            if existing:
                return {'id':existing['id'],'duplicate':True}
            report = self.report()
            report_id = db.execute('INSERT INTO daily_reports(report_date,generated,body) VALUES(?,?,?)', (report['date'],now(),render_report(report))).lastrowid
            self.audit(db, 'daily_report_saved_locally', 'report', report_id, report['date'])
            return {'id':report_id,'duplicate':False}

    def saved_report(self, report_id):
        with self.connect() as db:
            row = db.execute('SELECT * FROM daily_reports WHERE id=?',(report_id,)).fetchone()
            if not row:
                raise LookupError('Saved report not found.')
            self.audit(db, 'daily_report_viewed_locally', 'report', report_id)
            return dict(row)
