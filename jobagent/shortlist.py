"""Explainable preferences for review order; never qualification or legal facts."""
from datetime import date
import re

from .matching import career_priority, contains_phrase

DEFAULT_PREFERENCES = {'arrangement': 'any', 'commute_locations': [], 'minimum_pay': 0, 'pay_period': 'year'}


def validate_preferences(raw):
    from .store import choice, lines
    if not isinstance(raw, dict):
        raise ValueError('Job preferences must be an object.')
    minimum = raw.get('minimum_pay', 0)
    if type(minimum) not in (int, float) or not 0 <= minimum <= 10_000_000:
        raise ValueError('Minimum pay must be a finite USD amount between 0 and 10000000.')
    locations = lines(raw.get('commute_locations', []))
    if len(locations) > 30:
        raise ValueError('Use at most 30 acceptable commute locations.')
    return {'arrangement': choice(raw.get('arrangement', 'any'), ('any', 'remote', 'hybrid', 'onsite')),
            'commute_locations': locations, 'minimum_pay': minimum,
            'pay_period': choice(raw.get('pay_period', 'year'), ('year', 'hour'))}


def advertised_pay(value):
    # Only a complete, explicit USD amount/range and period are comparable.
    # Never infer currency, convert hourly work to full-time annual earnings,
    # or mix salaries with bonuses, equity, monthly pay or ambiguous prose.
    number = r'((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)'
    match = re.fullmatch(
        r'\s*(?:USD\s*|US\$\s*)' + number + r'\s*([kK]?)\s*'
        r'(?:(?:-|–|—|to)\s*(?:USD\s*|US\$\s*|\$\s*)?' + number + r'\s*([kK]?)\s*)?'
        r'(?:/\s*|per\s+|a\s+)?(year|yr|annually|annual|hour|hr|hourly)\s*', value, re.I)
    if not match:
        return None
    low = float(match[1].replace(',', '')) * (1000 if match[2] else 1)
    high = float(match[3].replace(',', '')) * (1000 if match[4] else 1) if match[3] else low
    if match[3] and bool(match[2]) != bool(match[4]) and min(low, high) < 1000 <= max(low, high):
        return None
    if high < low or low > 10_000_000 or high > 10_000_000:
        return None
    return {'low': low, 'high': high, 'period': 'hour' if match[5].lower() in ('hour', 'hr', 'hourly') else 'year'}


def workplace(location):
    if any(contains_phrase(location, wording) for wording in ('not remote', 'no remote', 'remote not available')):
        return ''
    if contains_phrase(location, 'hybrid'):
        return 'hybrid'
    if contains_phrase(location, 'remote'):
        return 'remote'
    if contains_phrase(location, 'on-site') or contains_phrase(location, 'onsite'):
        return 'onsite'
    return ''


def daily_shortlist(jobs, profile, limit=10):
    prefs = validate_preferences(profile.get('job_preferences', {}))
    results = []
    for job in jobs:
        review = job['screening']
        if job['status'] not in ('new', 'shortlisted', 'awaiting_review', 'approved_for_preparation') or job['submitted_at'] or review['expired'] or review['classification'] == 'incompatible':
            continue
        level = career_priority(job['title'])
        score = {0: 6, 1: 2, 2: -2}[level['rank']]
        reasons = [level['reason']]
        if review['priority'] == 'target field':
            score += 3
            reasons.append('Title/description matches a target technical field.')
        arrangement = workplace(job.get('location', ''))
        if prefs['arrangement'] != 'any':
            if arrangement == prefs['arrangement']:
                score += 4
                reasons.append('Location text matches your work-arrangement preference; confirm geographic restrictions.')
            elif arrangement:
                score -= 2
                reasons.append('Advertised work arrangement differs from your preference; retained for review.')
            else:
                reasons.append('Work arrangement is unknown; no remote or on-site status inferred.')
        if prefs['commute_locations'] and arrangement != 'remote':
            if any(contains_phrase(job.get('location', ''), place) for place in prefs['commute_locations']):
                score += 4
                reasons.append('Location text matches an acceptable commute area; no travel time was calculated.')
            else:
                reasons.append('Commute area needs review; missing or different location does not exclude this job.')
        if prefs['minimum_pay']:
            pay = advertised_pay(job.get('salary', ''))
            if not pay or pay['period'] != prefs['pay_period']:
                reasons.append('Pay cannot be compared with your preference; no currency or hours assumed.')
            elif pay['high'] < prefs['minimum_pay']:
                score -= 3
                reasons.append('Advertised USD pay is below your preference; retained for review.')
            elif pay['low'] >= prefs['minimum_pay']:
                score += 3
                reasons.append('Advertised USD pay range meets your minimum preference; compensation is unverified.')
            else:
                reasons.append('Your minimum falls within the advertised USD range; actual offer needs confirmation.')
        if job.get('deadline') and 0 <= (date.fromisoformat(job['deadline']) - date.today()).days <= 3:
            score += 2
            reasons.append('Recorded deadline is within three days; confirm it on the original listing.')
        results.append({**job, 'shortlist_score': score, 'shortlist_reasons': reasons,
                        'shortlist_note': 'Review priority only. Qualification and eligibility classification remains: ' + review['classification'] + '.'})
    classes = {'strong match': 0, 'reasonable stretch': 1, 'eligibility confirmation required': 2}
    results.sort(key=lambda j: (-j['shortlist_score'], classes[j['screening']['classification']], j.get('deadline') or '9999-12-31', j['id']))
    return results[:limit]
