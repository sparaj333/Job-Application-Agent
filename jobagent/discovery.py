"""Read-only public job feeds. Applicant information never enters an HTTP request."""
from html import unescape
from html.parser import HTMLParser
import ipaddress
import json
import re
import threading
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .screening import norm
from .store import canonical_url, validate_job

DEFAULT_TERMS = ['IT support', 'help desk', 'technician', 'software', 'electronics',
                 'manufacturing', 'robotics', 'automation', 'network', 'apprentice',
                 'trainee', 'junior', 'entry level']
DEFAULT_CONFIG = {'enabled': False, 'scheduled': True, 'interval_hours': 24,
                  'terms': DEFAULT_TERMS, 'locations': [], 'strict_locations': False,
                  'sources': [{'provider': 'remotive', 'board': '', 'employer': 'Remotive', 'enabled': True}]}
MAX_BYTES = 8_000_000
MAX_ROWS = 1000


def validate_config(raw):
    from .store import boolean, choice, lines, text
    if not isinstance(raw, dict):
        raise ValueError('Discovery settings must be an object.')
    config = {key: boolean(raw.get(key, DEFAULT_CONFIG[key]))
              for key in ('enabled', 'scheduled', 'strict_locations')}
    interval = raw.get('interval_hours', 24)
    if isinstance(interval, bool) or interval not in (6, 12, 24, 48):
        raise ValueError('Search interval must be 6, 12, 24, or 48 hours.')
    config['interval_hours'] = interval
    for key in ('terms', 'locations'):
        config[key] = lines(raw.get(key, DEFAULT_CONFIG[key]))
        if len(config[key]) > 30:
            raise ValueError('Use at most 30 search terms or locations.')
    if not config['terms']:
        raise ValueError('Add at least one job interest or search term.')
    sources = raw.get('sources', DEFAULT_CONFIG['sources'])
    if not isinstance(sources, list) or len(sources) > 6:
        raise ValueError('Choose at most six public job feeds.')
    config['sources'] = []
    seen = set()
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError('Each source must be an object.')
        provider = choice(source.get('provider'), ('remotive', 'greenhouse'))
        board = text(source.get('board', ''), 80).lower()
        employer = text(source.get('employer', ''), 200)
        if provider == 'remotive':
            board, employer = '', 'Remotive'
        elif not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,79}', board) or not employer:
            raise ValueError('Greenhouse sources need an employer name and the board token from its official careers link.')
        source = {'provider': provider, 'board': board, 'employer': employer,
                  'enabled': boolean(source.get('enabled', True))}
        key = source_key(source)
        if key in seen:
            raise ValueError('A job feed is listed more than once.')
        seen.add(key)
        config['sources'].append(source)
    if config['enabled'] and not any(s['enabled'] for s in config['sources']):
        raise ValueError('Enable at least one public job feed.')
    return config


def source_key(source):
    return source['provider'] + ':' + source['board']


def feed_url(source):
    # No user URLs, search queries, applicant facts, or private data are sent.
    source = validate_config({'sources': [source]})['sources'][0]
    if source['provider'] == 'remotive':
        return 'https://remotive.com/api/remote-jobs?limit=200'
    return f"https://boards-api.greenhouse.io/v1/boards/{source['board']}/jobs?content=true"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_json(source):
    request = Request(feed_url(source), headers={
        'User-Agent': 'JobApplicationAgent/0.2 (local personal job discovery)',
        'Accept': 'application/json', 'Accept-Encoding': 'identity'})
    try:
        with build_opener(NoRedirect()).open(request, timeout=12) as response:
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError('Feed exceeded the 8 MB response limit; no results imported.')
            return json.loads(raw.decode('utf-8'))
    except HTTPError as exc:
        if exc.code == 429:
            raise ValueError('Provider rate limit reached. No retry before the next scheduled interval.') from None
        raise ValueError(f'Public feed returned HTTP {exc.code}. Check the provider or employer board.') from None
    except (URLError, OSError, TimeoutError):
        raise ValueError('Public feed could not be reached. Check internet access; a later scheduled run can retry.') from None
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError('Public feed returned unreadable JSON; no results imported.') from None


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1
        if not self.hidden and tag in ('p', 'br', 'li', 'h1', 'h2', 'h3', 'h4', 'div', 'ul'):
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)
        if not self.hidden and tag in ('p', 'li', 'h1', 'h2', 'h3', 'h4', 'div'):
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain(value):
    if not isinstance(value, str):
        return ''
    parser = PlainText()
    # Greenhouse descriptions can contain entity-encoded HTML.
    parser.feed(unescape(value[:200000]))
    return '\n'.join(' '.join(line.split()) for line in ''.join(parser.parts).splitlines() if line.strip())[:50000]


def requirements(description):
    mandatory, preferred = [], []
    current = None
    for line in description.splitlines():
        heading = norm(line).rstrip(':')
        if heading in ('requirements', 'required qualifications', 'minimum qualifications', 'must have'):
            current = mandatory
        elif heading in ('preferred qualifications', 'nice to have', 'nice-to-have', 'preferred skills'):
            current = preferred
        elif heading in ('benefits', 'responsibilities', 'about us', 'what we offer', 'compensation'):
            current = None
        elif current is not None and len(line) <= 1000 and len(current) < 30:
            current.append(line)
    return mandatory, preferred


def safe_listing_url(value):
    url = canonical_url(value)
    host = urlsplit(url).hostname
    try:
        if not ipaddress.ip_address(host).is_global:
            raise ValueError('Private listing URL rejected.')
    except ValueError:
        # A hostname is normal; reject private IP literals and local hostnames.
        if re.fullmatch(r'[0-9.:]+', host) or ':' in host:
            raise ValueError('Private or invalid listing URL rejected.') from None
    if '.' not in host or host.endswith(('.local', '.localhost', '.internal')):
        raise ValueError('Local listing URL rejected.')
    return url


def parse_feed(source, payload):
    if not isinstance(payload, dict) or not isinstance(payload.get('jobs'), list):
        raise ValueError('Unexpected public feed format: expected a jobs list.')
    rows = payload['jobs']
    if len(rows) > MAX_ROWS:
        raise ValueError('Feed exceeded the 1,000 listing safety limit; nothing imported.')
    results, invalid = [], 0
    for row in rows:
        try:
            if not isinstance(row, dict):
                raise ValueError('Invalid listing.')
            external_id = str(row.get('id', ''))
            if not external_id or len(external_id) > 200:
                raise ValueError('Missing provider listing ID.')
            if source['provider'] == 'remotive':
                url = safe_listing_url(row.get('url', ''))
                if urlsplit(url).hostname not in ('remotive.com', 'www.remotive.com'):
                    raise ValueError('Remotive attribution URL is missing.')
                employer = row.get('company_name', '')
                location = row.get('candidate_required_location', '')
                if location:
                    location += ' · Remote (geographic restrictions may apply)'
                salary = row.get('salary', '') or ''
                description = plain(row.get('description', ''))
                source_name = 'Remotive'
            else:
                url = safe_listing_url(row.get('absolute_url', ''))
                employer = source['employer']
                location = (row.get('location') or {}).get('name', '')
                salary = ''  # Preserve unknowns; do not invent a range.
                description = plain(row.get('content', ''))
                source_name = 'Greenhouse · ' + source['employer']
            mandatory, preferred = requirements(description)
            job = validate_job({'employer': employer, 'title': row.get('title', ''),
                'url': url, 'source': source_name, 'location': location, 'salary': salary,
                'description': description, 'mandatory': mandatory, 'preferred': preferred,
                'requisition_id': str(row.get('requisition_id') or '') if source['provider'] == 'greenhouse' else '',
                'requirements_reviewed': False, 'export_review': 'unknown'})
            results.append((external_id, job))
        except (ValueError, TypeError, AttributeError):
            invalid += 1
    return results, invalid


def relevance(job, profile, config):
    title, description = norm(job['title']), norm(job['description'])
    matched = [term for term in config['terms'] if norm(term) in title]
    if not matched:
        return None
    score = 10 + min(len(matched), 5)
    reasons = ['Title matches your job interests: ' + ', '.join(matched)]
    locations = config['locations'] or profile.get('locations', [])
    matches_location = any(norm(value) in norm(job['location']) for value in locations)
    if matches_location:
        score += 5
        reasons.append('Location text matches a saved preference; verify the actual work arrangement.')
    elif locations:
        reasons.append('Location or remote geographic eligibility needs review.')
        if config['strict_locations'] and job['location']:
            return None
    else:
        reasons.append('No location preferences saved; location needs review.')
    supported = [f['value'] for f in profile.get('facts', []) if f.get('verified') and norm(f['value']) in description]
    if supported:
        score += min(len(supported), 5)
        reasons.append('Description mentions verified profile facts: ' + ', '.join(supported[:5]) + '. This is not proof of meeting full requirements.')
    if re.search(r'\b(senior|staff|principal|director|lead|manager)\b', title):
        score -= 8
        reasons.append('Title suggests a more experienced role; retained for stretch review.')
    if re.search(r'\b(junior|trainee|apprentice|entry.level)\b', title):
        score += 5
        reasons.append('Title includes an entry-level or training term; verify pay and requirements.')
    return {'score': score, 'reasons': reasons}


class DiscoveryService:
    """One small background worker. Persistent source claims prevent duplicate polling."""
    def __init__(self, store, fetcher=fetch_json):
        self.store, self.fetcher = store, fetcher
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.scheduler = None
        self.worker = None

    def state(self):
        state = self.store.discovery_state()
        state['running'] = self.lock.locked()
        return state

    def start(self):
        self.scheduler = threading.Thread(target=self._schedule, daemon=True, name='job-discovery-scheduler')
        self.scheduler.start()

    def stop(self):
        self.stop_event.set()
        if self.scheduler:
            self.scheduler.join(timeout=1)

    def _schedule(self):
        while not self.stop_event.is_set():
            try:
                config = self.store.discovery_config()
                if config['enabled'] and config['scheduled']:
                    self.trigger()
            except Exception:
                print('Discovery scheduler could not check local settings; it will retry later.', flush=True)
            self.stop_event.wait(60)

    def trigger(self):
        if not self.store.discovery_config()['enabled']:
            raise ValueError('Enable public job discovery in Search settings first.')
        if not self.lock.acquire(blocking=False):
            return {'started': False, 'message': 'A job search is already running.'}
        self.worker = threading.Thread(target=self._run_locked, daemon=True, name='job-discovery-worker')
        self.worker.start()
        return {'started': True, 'message': 'Searching public job feeds. Results and errors will appear here.'}

    def run_once(self):
        if not self.lock.acquire(blocking=False):
            raise ValueError('A job search is already running.')
        return self._run_locked()

    def _run_locked(self):
        try:
            return self._run()
        except Exception:
            # No private profile details or untrusted remote payloads in diagnostics.
            print('Discovery stopped after an unexpected local error. Check private run history and local storage.', flush=True)
            return {'error': 'Unexpected local discovery error.'}
        finally:
            self.lock.release()

    def _run(self):
        config = self.store.discovery_config()
        if not config['enabled']:
            return {'disabled': True}
        profile = self.store.profile()
        total = {'added': 0, 'duplicates': 0, 'filtered': 0, 'invalid': 0, 'failed': 0, 'skipped': 0}
        for source in config['sources']:
            if self.stop_event.is_set() or not self.store.discovery_config()['enabled']:
                break
            if not source['enabled']:
                continue
            key = source_key(source)
            claim = self.store.claim_discovery_source(key, config['interval_hours'])
            if claim is None:
                total['skipped'] += 1
                continue
            counts = dict(added=0, duplicates=0, filtered=0, invalid=0)
            error = ''
            try:
                payload = self.fetcher(source)
                rows, counts['invalid'] = parse_feed(source, payload)
                if payload['jobs'] and not rows:
                    raise ValueError('Feed contained no valid readable listings. Nothing imported.')
                candidates = []
                for external_id, job in rows:
                    match = relevance(job, profile, config)
                    if match:
                        candidates.append((external_id, job, match))
                    else:
                        counts['filtered'] += 1
                candidates.sort(key=lambda item: item[2]['score'], reverse=True)
                for external_id, job, match in candidates:
                    # A user may disable discovery during a request.
                    if self.stop_event.is_set() or not self.store.discovery_config()['enabled']:
                        raise ValueError('Search cancelled; any already imported listings are retained.')
                    created = self.store.import_discovered_job(key, external_id, job, match)
                    counts['added' if created else 'duplicates'] += 1
            except ValueError as exc:
                # Keep diagnostics bounded. Production errors here are our own
                # validation/fetch messages, never remote response bodies.
                error = str(exc) if self.fetcher is fetch_json else 'Feed retrieval or parsing failed; check the source settings.'
                if len(error) > 300:
                    error = 'Feed retrieval or parsing failed.'
                total['failed'] += 1
            except Exception:
                error = 'Public feed processing failed; check internet access, source settings, and local storage.'
                total['failed'] += 1
            self.store.finish_discovery_source(claim, key, counts, error)
            for field, value in counts.items():
                total[field] += value
        return total
