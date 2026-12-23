"""Conservative, deterministic triage; never makes a legal determination."""
import re
from datetime import date

TARGETS = ('entry level', 'entry-level', 'apprentice', 'trainee', 'it support',
           'help desk', 'software', 'electronics', 'manufacturing', 'robotics',
           'automation', 'network', 'technician')
EXPORT = re.compile(r'\b(itar|ear|export[ -]control\w*|u\.?s\.?[ -]persons?|citizenship|security clearance|citizens? only)\b', re.I)

def norm(value):
    return ' '.join(value.casefold().split())

def expired(job, today=None):
    return bool(job.get('closed') or (job.get('deadline') and
                job['deadline'] < str(today or date.today())))

def screen(profile, job, today=None):
    today = today or date.today()
    facts = [f for f in profile.get('facts', []) if f.get('verified')]
    # Exact user-verified claims only: fuzzy/token matching can invent competence.
    evidence = {norm(f['value']): f['evidence'] for f in facts}
    mandatory = [{'requirement': r, 'supported': norm(r) in evidence,
                  'evidence': evidence.get(norm(r), '')} for r in job.get('mandatory', [])]
    preferred = [{'requirement': r, 'supported': norm(r) in evidence,
                  'evidence': evidence.get(norm(r), '')} for r in job.get('preferred', [])]
    reasons, questions = [], []
    if not facts:
        questions.append('Add verified applicant facts before relying on a match.')
    if not job.get('description'):
        questions.append('Paste the listing text; a link alone cannot establish qualifications or eligibility.')
    if not job.get('requirements_reviewed'):
        questions.append('Review the full listing and separate mandatory from preferred qualifications.')
    auth = profile.get('work_authorization', 'unknown')
    auth_date = profile.get('authorization_expires', '')
    if auth != 'yes':
        questions.append('Confirm current employment authorization privately; do not guess application answers.')
    elif auth_date and auth_date < str(today):
        questions.append('Recorded authorization date has passed; confirm current authorization.')
    elif not auth_date and not profile.get('authorization_no_expiry', False):
        questions.append('Confirm the current authorization validity date, or explicitly verify and document a no-expiry authorization record in the profile.')
    flags = EXPORT.findall(job.get('description', '') + ' ' + ' '.join(job.get('mandatory', []) + job.get('preferred', [])))
    export = job.get('export_review', 'unknown')
    if export == 'unknown':
        questions.append('Confirm citizenship, clearance, and export-control requirements with the listing or authorized reviewer.')
    if flags:
        reasons.append('Listing contains eligibility-related wording; read the original context.')
    if export == 'clear' and flags:
        reasons.append('Eligibility wording has a recorded manual review; no U.S. person status is inferred.')
    location = job.get('location', '')
    locations = profile.get('locations', [])
    if not location:
        questions.append('Confirm job location and remote/on-site requirements.')
    elif locations and not any(norm(x) in norm(location) for x in locations):
        reasons.append('Location differs from recorded preferences; review commute or relocation.')
    missing = [x['requirement'] for x in mandatory if not x['supported']]
    if missing:
        reasons.append('Mandatory requirements without exact verified evidence: ' + '; '.join(missing))
    reasons.append('Preferred qualifications do not disqualify an applicant.')
    target = any(x in norm(job.get('title', '') + ' ' + job.get('description', '')) for x in TARGETS)
    if target:
        reasons.append('Listing contains a target technical or entry-level field.')
    if job.get('incompatibility_reason'):
        classification = 'incompatible'
        reasons.append('User-confirmed conflict: ' + job['incompatibility_reason'])
    elif questions:
        classification = 'eligibility confirmation required'
    elif missing or not facts or not mandatory or (locations and not any(norm(x) in norm(location) for x in locations)):
        classification = 'reasonable stretch'
    else:
        classification = 'strong match'
    return {'classification': classification, 'mandatory': mandatory, 'preferred': preferred,
            'reasons': reasons, 'questions': questions, 'priority': 'target field' if target else 'review',
            'expired': expired(job, today), 'availability': 'expired/closed' if expired(job, today) else 'not independently checked'}
