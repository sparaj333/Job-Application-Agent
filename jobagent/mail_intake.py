"""Local, explicitly supplied .eml intake. No mailbox login, network, or sending."""
import base64
import binascii
from email import policy
from email.parser import BytesParser
import hashlib
import os
import stat as stat_types
from pathlib import Path
import re
import threading
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .discovery import PlainText, plain, safe_listing_url
from .screening import norm
from .matching import contains_phrase

MAX_EMAIL_BYTES = 1_000_000
MAX_BODY_CHARS = 12_000
DEFAULT_EMAIL_SETTINGS = {'enabled': False, 'folder': ''}


def settings(raw):
    from .store import boolean, text
    if not isinstance(raw, dict):
        raise ValueError('Email settings must be an object.')
    enabled = boolean(raw.get('enabled', False))
    folder = text(raw.get('folder', ''), 2000)
    if folder:
        path = Path(folder).expanduser()
        if not path.is_absolute():
            raise ValueError('Use an absolute folder path or ~/folder-name.')
        path = path.resolve()
        project = Path(__file__).resolve().parent.parent
        if path == project or project in path.parents or any((p / '.git').is_file() or (p / '.git' / 'HEAD').is_file() for p in (path, *path.parents)):
            raise ValueError('Keep real email files outside project and Git repository directories.')
        folder = str(path)
    if enabled and not folder:
        raise ValueError('Choose a private folder before enabling automatic email-file checks.')
    return {'enabled': enabled, 'folder': folder}


def decode_upload(raw):
    encoded = raw.get('content_base64')
    if not isinstance(encoded, str) or len(encoded) > 4 * ((MAX_EMAIL_BYTES + 2) // 3):
        raise ValueError('Choose one .eml file no larger than 1 MB.')
    try:
        return base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError('The uploaded email is not valid base64 data.') from None


class EmailHTML(PlainText):
    def __init__(self):
        super().__init__()
        self.links = []
        self.anchor = None
        self.preformatted = 0

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag == 'pre':
            self.preformatted += 1
        if not self.hidden and tag in ('a', 'tr', 'td', 'table'):
            self.parts.append('\n')
        if tag == 'a' and not self.hidden:
            self.anchor = {'url': dict(attrs).get('href', ''), 'label': '', 'start': len(self.parts)}

    def handle_data(self, data):
        if not self.preformatted:
            data = re.sub(r'\s+', ' ', data)
        super().handle_data(data)
        if self.anchor is not None and not self.hidden:
            self.anchor['label'] += data[:500]

    def handle_endtag(self, tag):
        if tag == 'pre':
            self.preformatted = max(0,self.preformatted-1)
        if tag == 'a' and self.anchor is not None:
            self.anchor['end'] = len(self.parts)
            self.links.append(self.anchor)
            self.anchor = None
        super().handle_endtag(tag)
        if not self.hidden and tag in ('a', 'tr', 'td', 'table'):
            self.parts.append('\n')


def job_link(value):
    try:
        url = safe_listing_url(value)
        p = urlsplit(url)
        if p.scheme != 'https':
            return None
        if any(key.casefold() in ('token', 'access_token', 'password', 'secret', 'signature', 'sig', 'auth', 'jwt', 'code') for key, _ in parse_qsl(p.query)):
            return None
        path = p.path.casefold()
        if any(word in path for word in ('unsubscribe', 'preferences', '/login', '/signin', '/oauth', '/redirect', '/track', '/reset-password')):
            return None
        host = p.hostname
        if host == 'linkedin.com' or host.endswith('.linkedin.com'):
            identity = source_job_id(url)
            return f'https://www.linkedin.com/jobs/view/{identity}' if identity else None
        if host == 'indeed.com' or host.endswith('.indeed.com'):
            identity = source_job_id(url)
            return urlunsplit(('https', p.netloc, '/viewjob', urlencode({'jk':identity}), '')) if identity else None
        if host.endswith('joinhandshake.com') and (host == 'joinhandshake.com' or host.endswith('.joinhandshake.com')):
            return url if re.search(r'/(?:stu/)?jobs/[^/]+', path) else None
        if host in ('jobs.lever.co', 'jobs.ashbyhq.com'):
            return url if re.fullmatch(r'/[A-Za-z0-9_-]+/[A-Za-z0-9_-]{8,100}/?', p.path) else None
        if host in ('remotive.com','www.remotive.com'):
            return url if source_job_id(url) else None
        # Direct public employer/ATS job paths only. No redirects are followed.
        return url if re.search(r'/(?:jobs?|careers|positions?|openings?)/[^/]+', path) else None
    except (ValueError, TypeError):
        return None


def source_job_id(value):
    """Literal platform identifier, never an inferred employer requisition ID."""
    try:
        p = urlsplit(value)
        host = p.hostname or ''
        pairs = parse_qsl(p.query)
        def parameter(key, pattern):
            values = [v for k,v in pairs if k == key]
            return values[0] if len(values) == 1 and re.fullmatch(pattern, values[0]) else ''
        if host == 'linkedin.com' or host.endswith('.linkedin.com'):
            match = re.fullmatch(r'/(?:comm/)?jobs/view/(?:[^/]*-)?([0-9]{1,30})/?', p.path)
            return match[1] if match else parameter('currentJobId', r'[0-9]{1,30}') if p.path.startswith('/jobs/') else ''
        if host == 'indeed.com' or host.endswith('.indeed.com'):
            return parameter('jk', r'[A-Za-z0-9_-]{1,100}') if p.path == '/viewjob' else ''
        if host == 'joinhandshake.com' or host.endswith('.joinhandshake.com'):
            match = re.fullmatch(r'/(?:stu/)?jobs/([0-9]{1,30})/?',p.path)
            return match[1] if match else ''
        if host in ('boards.greenhouse.io','job-boards.greenhouse.io'):
            match = re.fullmatch(r'/[^/]+/jobs/([0-9]{1,30})/?',p.path)
            return match[1] if match else ''
        if host in ('jobs.lever.co','jobs.ashbyhq.com'):
            match = re.fullmatch(r'/[^/]+/([A-Za-z0-9_-]{8,100})/?',p.path)
            return match[1] if match else ''
        if host in ('remotive.com','www.remotive.com'):
            match = re.fullmatch(r'/remote-jobs/[^/]+/[^/]+-([0-9]{1,30})/?',p.path)
            return match[1] if match else ''
    except (ValueError, TypeError):
        pass
    return ''


def listing_source(value):
    try:
        host = urlsplit(value).hostname or ''
        for domain,label in (('linkedin.com','LinkedIn'),('indeed.com','Indeed'),('joinhandshake.com','Handshake'),
                             ('greenhouse.io','Greenhouse'),('lever.co','Lever'),('ashbyhq.com','Ashby'),('remotive.com','Remotive')):
            if host == domain or host.endswith('.'+domain):
                return label
    except ValueError:
        pass
    return 'Employer / other'


def linkedin_digest(body):
    """Visible title + employer·location blocks; no identity/link guessing."""
    if not re.search(r'your job alert for|your job alert:', body, re.I):
        return []
    rows = [line.strip() for line in body.splitlines() if line.strip()]
    results = []
    positions = []
    for index, line in enumerate(rows):
        match = re.fullmatch(r'([^<>]{1,300}?)\s+[·•]\s+([^<>]{1,500})',line)
        if not match or index == 0 or '://' in line:
            continue
        title = rows[index-1]
        if (len(title)>300 or '://' in title or len(title.split())>30
                or re.match(r'^(?:see all|manage|unsubscribe|your job alert|messaging|actively recruiting)\b',title,re.I)):
            continue
        if not (',' in match[2] or re.search(r'\b(?:remote|hybrid|on-site|worldwide)\b',match[2],re.I)):
            continue
        results.append({'title':title,'employer':match[1].strip(),'location':match[2].strip(),'salary':''})
        positions.append(index)
        if len(results) == 30:
            break
    for offset,card in enumerate(results):
        index = positions[offset]
        end = min(index+4,positions[offset+1]-1 if offset+1<len(positions) else len(rows))
        card['salary'] = next((row for row in rows[index+1:end] if re.match(r'^(?:[$€£]|USD\b)',row)), '')
    return results


def application_candidate(link):
    """Keep a labelled application reference without trusting it as a job URL."""
    if norm(link.get('label','')) not in ('apply','apply now','view job','view opening','view position','view job description'):
        return None
    try:
        value = safe_listing_url(link['url'])
        p = urlsplit(value)
        if p.scheme != 'https' or any(k.casefold() in ('token','access_token','password','secret','signature','sig','auth','jwt','code') for k,_ in parse_qsl(p.query)):
            return None
        if re.search(r'unsubscribe|notifications|preferences|remove|login|signin|reset-password',p.path,re.I):
            return None
        return {'url':value, 'label':link['label'][:100],
                'type':'tracking' if p.hostname == 'cts.indeed.com' or re.search(r'/(?:track|redirect)',p.path,re.I) else 'unrecognized_application'}
    except (ValueError, TypeError):
        return None


def classify(subject, body):
    rules = (
        ('rejection', r'not (?:moving|move) forward|not selected|unsuccessful|unfortunately|position (?:has been |is )?filled'),
        ('interview', r'interview invitation|invite.{0,60}interview|schedule.{0,60}interview|interview availability'),
        ('confirmation', r'application (?:received|confirmation)|thank(?:s| you) for applying|received your application'),
        ('job_alert', r'job alerts?|new jobs|recommended jobs|jobs for you|job recommendations|new employment opportunities|new position is available for your consideration|job match email|you can apply now or view the job description'),
        ('recruiter', r'recruiter|talent acquisition|reaching out|opportunity.{0,40}discuss'),
    )
    def matches(value):
        value = ' '.join(value.split())  # Mail clients may hard-wrap phrases.
        return [kind for kind, pattern in rules if re.search(pattern, value, re.I | re.S)]
    candidates = matches(subject) or matches(body[:5000])
    kind = candidates[0] if candidates else 'unknown'
    return kind, candidates




def job_match_summary(body):
    """One visible city/state job summary; never decodes/follows tracking links."""
    if not re.search(r'job match email|you can apply now or view the job description', ' '.join(body.split()), re.I):
        return {}
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    salaries = [index for index,line in enumerate(lines) if re.match(r'^Salary\s*:',line,re.I)]
    if len(salaries) != 1 or salaries[0] < 3:
        return {}  # Multiple jobs/ambiguous blocks need a separate digest parser.
    index = salaries[0]
    title, employer, location = lines[index-3:index]
    if not re.fullmatch(r'[^:<>]{1,250},[ \t]*[A-Za-z]{2}(?:[ \t]+[^<>]{1,200})?', location):
        return {}
    for value in (title,employer):
        if (not value or len(value)>300 or len(value.split())>20 or '://' in value
                or value.endswith((':','.','?','!')) or re.match(r'^(?:hi|dear|hello)\b',value,re.I)
                or norm(value) in ('apply now','view job','view job description','benefits','edit profile')):
            return {}
    salary = lines[index].split(':',1)[1].strip()
    return {'title':title, 'employer':employer, 'location':location, 'salary':salary}


def text_fields(subject, body, allow_announcement=False):
    """Extract explicit unverified details; repeated fields stay ambiguous."""
    fields = {}
    for line in body.splitlines():
        match = re.match(r'^\s*(Employer|Company|Position|Job title|Role|Location|Salary|Requisition ID)\s*:\s*(.+)$', line, re.I)
        if match:
            key = {'company':'employer', 'position':'title', 'job title':'title',
                   'role':'title', 'requisition id':'requisition_id'}.get(match[1].casefold(), match[1].casefold())
            fields[key] = match[2].strip() if key not in fields else ''
    if not allow_announcement:
        return fields
    # A narrow employer-alert template. Do not infer a role from a sender,
    # footer, generic Apply button, or an arbitrary email subject.
    announced = re.findall(r'following new position is available for your consideration:[ \t]*\r?\n[ \t]*([^\r\n]{1,340})', body, re.I)
    if not announced:
        summary = job_match_summary(body)
        if any(fields.get(key) and norm(fields[key]) != norm(value) for key,value in summary.items()):
            return fields
        for key,value in summary.items():
            fields.setdefault(key,value)
        return fields
    if len(announced) != 1:
        return fields
    role = announced[0].strip().rstrip('.')
    identity = re.fullmatch(r'(.{1,300})-([0-9]{1,20})', role)
    title, requisition = (identity.group(1).strip(), identity.group(2)) if identity else (role, '')
    if not title or len(title)>300 or norm(title) in ('apply now','view job','click here','sincerely,'):
        return fields
    subject_identity = re.fullmatch(r'\s*(?:re:\s*)?([0-9]{1,20})-(.{1,300})\s*', subject, re.I)
    if subject_identity and (not requisition or subject_identity.group(1) != requisition or norm(subject_identity.group(2)) != norm(title)):
        return fields  # Conflicting subject/body identifiers need human review.
    fields.setdefault('title', title)
    if requisition:
        fields.setdefault('requisition_id', requisition)
    employers = []
    for line in body.splitlines():
        signoff = re.fullmatch(r"\s*(.{1,300}?)(?:['’]s)\s+Recruitment\s*", line, re.I)
        if signoff:
            employers.append(signoff.group(1).strip())
    if len(set(employers)) == 1:
        fields.setdefault('employer', employers[0])
    return fields


def parse_email(raw, filename=''):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_EMAIL_BYTES:
        raise ValueError('Choose one .eml file no larger than 1 MB.')
    try:
        message = BytesParser(policy=policy.default).parsebytes(raw)
    except (ValueError, RecursionError):
        raise ValueError('Malformed or overly nested email file.') from None
    if not any(message.get(key) for key in ('From', 'Subject', 'To', 'Message-ID')):
        raise ValueError('This file has no recognizable email headers.')
    header = lambda key, maximum: ' '.join(str(message.get(key, '')).split())[:maximum]
    text_parts, html_parts = [], []
    attachments = 0
    def visit(part, depth=0):
        nonlocal attachments
        if depth > 20:
            return
        if part.get_content_disposition() == 'attachment' or part.get_filename() or part.get_content_maintype() == 'message':
            attachments += 1
            return
        if part.is_multipart():
            for child in part.iter_parts():
                visit(child, depth + 1)
            return
        if part.get_content_type() not in ('text/plain', 'text/html'):
            return
        content = part.get_payload(decode=True) or b''
        try:
            content = content.decode(part.get_content_charset() or 'utf-8', errors='replace')
        except LookupError:
            content = content.decode('utf-8', errors='replace')
        (html_parts if part.get_content_type() == 'text/html' else text_parts).append(content)
    visit(message)
    html = '\n'.join(html_parts)
    parser = EmailHTML()
    parser.feed(html)
    html_text = ''.join(parser.parts)
    body = '\n'.join(text_parts).strip() or html_text.strip()
    body = body.replace('\x00', '')
    links = list(parser.links[:300])
    for match in re.finditer(r'https?://[^\s<>"\']+', body):
        if len(links) >= 600:
            break
        prefix = re.search(r'(view job|apply now|view opening)\s*:\s*$',body[max(0,match.start()-50):match.start()],re.I)
        links.append({'url': match[0].rstrip('.,;!?)>]'), 'label': prefix[1] if prefix else ''})
    unique = {}
    references = []
    for index,link in enumerate(links):
        url = job_link(link['url'])
        if url and (url in unique or len(unique) < 30):
            label = ' '.join(link['label'].split())[:300]
            if norm(label) in ('apply', 'apply now', 'view job', 'view details', 'learn more'):
                label = ''
            if url in unique and (not label or unique[url]['label']):
                continue
            end = next((later['start'] for later in links[index+1:] if 'start' in later and job_link(later['url']) not in (None,url)), len(parser.parts))
            context = ''.join(parser.parts[link['end']:end])[:3000] if 'end' in link else ''
            if url not in unique or (label and not unique[url]['label']):
                unique[url] = {'label':label, 'context':context}
        elif not url and len(references) < 10:
            candidate = application_candidate(link)
            if candidate and candidate not in references:
                references.append(candidate)
    subject = header('Subject', 300)
    kind, signals = classify(subject, body)
    if kind == 'unknown' and unique:
        kind = 'job_alert'
    warnings = ['Email sender and content are unverified. Review the original before acting.']
    if attachments:
        warnings.append(f'{attachments} attachment(s) or attached messages ignored; none opened or saved.')
    if len(body) > MAX_BODY_CHARS:
        warnings.append('Email preview was truncated; review the original for complete information.')
    if len(signals) > 1:
        warnings.append('Multiple message-type patterns found; the suggested type may be wrong.')
    if (links or kind == 'job_alert') and not unique:
        warnings.append('No direct job links recognized. Tracking, account, and non-job links are not followed.')
    fields = text_fields(subject, body, allow_announcement=kind == 'job_alert')
    cards = (linkedin_digest(html_text) or linkedin_digest(body)) if kind == 'job_alert' else []
    proposals = []
    used_cards = set()
    if kind == 'job_alert':
        for url, link in unique.items():
            label = link['label']
            employer, title = '', label
            if ' at ' in label:
                title, employer = label.rsplit(' at ', 1)
            matched = [i for i,card in enumerate(cards) if norm(card['title']) == norm(title)
                       and (sum(norm(other['title']) == norm(title) for other in cards) == 1
                            or norm(card['employer']) == norm(employer) or contains_phrase(link['context'],card['employer']))]
            card = cards[matched[0]] if len(matched) == 1 else {}
            if len(matched) == 1:
                used_cards.add(matched[0])
            if len(unique) == 1 and not cards:
                title, employer = fields.get('title') or title, fields.get('employer') or employer
            proposals.append({'kind': 'job_alert', 'payload': {
                'url': url, 'title': card.get('title',title)[:300], 'employer': card.get('employer',employer)[:300],
                'source_job_id': source_job_id(url),
                'listing_source': listing_source(url),
                'requisition_id': fields.get('requisition_id', '') if len(unique) == 1 and not cards else '',
                'location': card.get('location', fields.get('location','') if len(unique)==1 and not cards else '')[:500],
                'salary': card.get('salary',fields.get('salary','') if len(unique)==1 and not cards else '')[:1000],
                'suggested_status': '', 'reason': 'Direct job link found; listing details and eligibility require review.'}})
        for index,card in enumerate(cards):
            if index not in used_cards:
                proposals.append({'kind':'job_alert','payload':{**card,'url':'','source_job_id':'','requisition_id':'',
                    'suggested_status':'','reason':'Visible job block found, but its direct link is missing. Re-import the original .eml to recover embedded links; no URL or job ID was guessed.'}})
    if not proposals:
        proposals.append({'kind': kind, 'payload': {'url': next(iter(unique), ''),
            'title': fields.get('title', '')[:300], 'employer': fields.get('employer', '')[:300],
            'source_job_id': source_job_id(next(iter(unique), '')),
            'requisition_id': fields.get('requisition_id', ''),
            'location': fields.get('location', '')[:500] if kind == 'job_alert' else '',
            'salary': fields.get('salary', '')[:1000] if kind == 'job_alert' else '',
            'suggested_status': {'confirmation': 'applied', 'interview': 'interview', 'rejection': 'rejected'}.get(kind, ''),
            'reason': 'Suggested message type from text patterns only; choose the correct job and confirm any change.'}})
    if len(proposals) == 1 and references:
        proposals[0]['payload']['link_candidates'] = references
    for proposal in proposals:
        if proposal['kind'] == 'job_alert':
            payload = proposal['payload']
            payload['missing_fields'] = [key for key in ('employer','title','url') if not payload.get(key)]
            if cards or len(proposals)>1:
                payload['excerpt'] = '\n'.join(['Unverified email job summary; full listing and requirements were not fetched.',
                    *[label+': '+payload[key] for key,label in (('title','Position'),('employer','Employer'),('location','Location'),('salary','Pay'),('source_job_id','Source job ID'),('url','Job URL')) if payload.get(key)]])
    if len(proposals)>30:
        proposals = proposals[:30]
        warnings.append('Only the first 30 job proposals were retained; review the original for additional openings.')
    return {'digest': hashlib.sha256(raw).hexdigest(), 'message_identifier': header('Message-ID', 500),
            'sender': header('From', 500), 'subject': subject, 'message_date': header('Date', 200),
            'body': body[:MAX_BODY_CHARS], 'warnings': warnings,
            'filename': Path(filename).name[:160] if isinstance(filename, str) else '', 'proposals': proposals}


class EmailWatcher:
    """Reads only an explicitly enabled local .eml folder. Files stay untouched."""
    def __init__(self, store):
        self.store = store
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.thread = None
        self.worker = None

    def start(self):
        self.thread = threading.Thread(target=self._loop, daemon=True, name='email-file-scheduler')
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=1)

    def _loop(self):
        while not self.stop_event.is_set():
            try:
                if self.store.email_settings()['enabled']:
                    self.trigger()
            except Exception:
                print('Email folder check unavailable; no mailbox or employer action taken.', flush=True)
            self.stop_event.wait(60)

    def trigger(self):
        if not self.store.email_settings()['enabled']:
            raise ValueError('Enable a private email folder before checking it.')
        if not self.lock.acquire(blocking=False):
            return {'started': False, 'message': 'An email folder check is already running.'}
        self.worker = threading.Thread(target=self._run_locked, daemon=True, name='email-file-reader')
        self.worker.start()
        return {'started': True, 'message': 'Checking the authorized local email folder.'}

    def scan_once(self):
        if not self.lock.acquire(blocking=False):
            raise ValueError('An email folder check is already running.')
        return self._run_locked()

    def _run_locked(self):
        counts = {'imported': 0, 'duplicates': 0, 'failed': 0}
        error = ''
        try:
            config = self.store.email_settings()
            if not config['enabled']:
                return counts
            folder = Path(config['folder'])
            if not folder.is_dir():
                raise ValueError('Selected email folder is unavailable. Check its path and permissions.')
            eligible = 0
            for path in sorted(folder.iterdir()):
                if eligible >= 50 or self.stop_event.is_set() or not self.store.email_settings()['enabled']:
                    break
                if path.suffix.casefold() != '.eml' or path.is_symlink() or not path.is_file():
                    continue
                stat = path.stat()
                signature = f'{stat.st_mtime_ns}:{stat.st_size}'
                if self.store.email_file_seen(str(path), signature):
                    continue
                eligible += 1
                message_id = None
                try:
                    if stat.st_size > MAX_EMAIL_BYTES:
                        raise ValueError('Email file exceeds 1 MB.')
                    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
                    with os.fdopen(descriptor, 'rb') as source:
                        if not stat_types.S_ISREG(os.fstat(source.fileno()).st_mode):
                            raise ValueError('Only regular email files are supported.')
                        raw = source.read(MAX_EMAIL_BYTES + 1)
                    if not self.store.email_settings()['enabled']:
                        break
                    result = self.store.import_email(raw, path.name)
                    counts['duplicates' if result['duplicate'] else 'imported'] += 1
                    message_id = result['message_id']
                except (ValueError, OSError):
                    counts['failed'] += 1
                self.store.record_email_file(str(path), signature, message_id)
        except (ValueError, OSError):
            error = 'Email folder could not be read. Check its path, permissions, and file sizes.'
        except Exception:
            error = 'Email folder processing stopped after a local error. Already imported messages are retained.'
        finally:
            try:
                self.store.record_email_scan(counts, error)
            finally:
                self.lock.release()
        return counts
