"""Read-only adapter for published Ashby job boards; no account credentials."""
import re
from urllib.parse import urlsplit


def parse_ashby(source, payload):
    from .discovery import MAX_ROWS, plain, requirements, safe_listing_url
    from .store import validate_job
    if not isinstance(payload, dict) or not isinstance(payload.get('jobs'), list):
        raise ValueError('Unexpected Ashby feed format: expected a jobs list.')
    if payload.get('apiVersion') not in (None, '1'):
        raise ValueError('Unsupported Ashby public feed version.')
    if len(payload['jobs']) > MAX_ROWS:
        raise ValueError('Feed exceeded the 1,000 listing safety limit; nothing imported.')
    results, invalid = [], 0
    for row in payload['jobs']:
        try:
            if not isinstance(row, dict):
                raise ValueError('Invalid listing.')
            if row.get('isListed') is False:
                continue  # Respect link-only/unlisted posting visibility.
            if row.get('isListed') is not True:
                raise ValueError('Ashby listing public status is missing or invalid.')
            url = safe_listing_url(row.get('jobUrl', ''))
            link = urlsplit(url)
            path = link.path.strip('/').split('/')
            if (link.scheme != 'https' or link.hostname != 'jobs.ashbyhq.com' or len(path) != 2
                    or path[0] != source['board'] or not re.fullmatch(r'[A-Za-z0-9_-]{1,200}', path[1])):
                raise ValueError('Ashby job URL does not match the configured public board.')
            external_id = path[1]  # Stable public identity when optional id is absent.
            secondary = row.get('secondaryLocations') or []
            if not isinstance(secondary, list) or len(secondary) > 20:
                raise ValueError('Invalid Ashby locations.')
            locations = [row.get('location', '')]
            for item in secondary:
                if not isinstance(item, dict):
                    raise ValueError('Invalid Ashby location.')
                locations.append(item.get('location', ''))
            if not all(isinstance(value, str) for value in locations):
                raise ValueError('Invalid Ashby location text.')
            location = '; '.join(dict.fromkeys(value for value in locations if value))
            workplace = row.get('workplaceType', '')
            if workplace not in ('', None, 'OnSite', 'Remote', 'Hybrid'):
                raise ValueError('Invalid Ashby workplace type.')
            arrangement = {'OnSite':'On-site','Remote':'Remote (geographic restrictions may apply)','Hybrid':'Hybrid'}.get(workplace, '')
            if not arrangement and row.get('isRemote') is True:
                arrangement = 'Remote or hybrid; confirm arrangement'
            if arrangement and location:
                location += ' · ' + arrangement  # Unknown geographic location stays blank.
            description = plain(row['descriptionHtml']) if row.get('descriptionHtml') else row.get('descriptionPlain', '')
            if not isinstance(description, str):
                raise ValueError('Invalid Ashby job description.')
            description = description.replace('\x00', '')[:50000]
            compensation = row.get('compensation') or {}
            if not isinstance(compensation, dict):
                raise ValueError('Invalid Ashby compensation.')
            salary = compensation.get('scrapeableCompensationSalarySummary') or compensation.get('compensationTierSummary') or ''
            salary = plain(salary)[:1000]
            mandatory, preferred = requirements(description)
            job = validate_job({'employer':source['employer'], 'title':row.get('title',''),
                'url':url, 'source':'Ashby · '+source['employer'], 'location':location, 'salary':salary,
                'description':description, 'mandatory':mandatory, 'preferred':preferred,
                'requirements_reviewed':False, 'export_review':'unknown'})
            results.append((external_id, job))
        except (ValueError, TypeError, AttributeError):
            invalid += 1
    return results, invalid
