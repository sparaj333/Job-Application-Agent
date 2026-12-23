"""Validated SQLite persistence with atomic audit records and duplicate protection."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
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
            if version > 1:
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
                PRAGMA user_version=1;
            ''')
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
            for job in jobs:
                job['reviews'] = history.get(job['id'], [])
            return jobs

    def job(self, job_id):
        with self.connect() as db:
            row = db.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
            if not row:
                raise LookupError('Job not found.')
            profile = json.loads(db.execute('SELECT body FROM profile WHERE id=1').fetchone()[0])
            job = self.unpack(row, profile)
            job['reviews'] = [dict(r) for r in db.execute('SELECT * FROM reviews WHERE job_id=? ORDER BY id DESC', (job_id,))]
            return job

    def transition(self, job_id, raw):
        status = choice(raw.get('status'), STATUSES)
        note = text(raw.get('note', ''), 4000)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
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
        return self.job(job_id)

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
        return {'date': today, 'new_opportunities': [j for j in jobs if str(datetime.fromisoformat(j['created']).astimezone().date()) == today],
                'prepared_applications': [],
                'preparation_note': 'Document generation starts in Phase 3; preparation approval is not a prepared application.',
                'awaiting_review': [j for j in active if j['status'] == 'awaiting_review'],
                'approved_for_preparation': [j for j in active if j['status'] == 'approved_for_preparation' and not j['screening']['expired']],
                'pending_decisions': [j for j in jobs if j['status'] in ('applied', 'interview')],
                'upcoming_deadlines': sorted([j for j in active if j['deadline'] and 0 <= (date.fromisoformat(j['deadline']) - date.today()).days <= 7 and not j['screening']['expired']], key=lambda j: j['deadline']),
                'follow_ups_due': [j for j in active if j['follow_up'] and j['follow_up'] <= today],
                'expired': [j for j in jobs if j['screening']['expired']]}
