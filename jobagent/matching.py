"""Explainable title suggestions only; never establishes applicant qualifications."""
import re
import unicodedata

# Small, reviewable vocabulary. These are search expansions, not credentials.
ROLE_GROUPS = (
    ('it support', 'information technology support', 'desktop support', 'computer support',
     'technical support', 'service desk', 'help desk', 'helpdesk'),
    ('software', 'software development', 'developer', 'programmer', 'programming'),
    ('electronics', 'electronic', 'electronics technician', 'electrical technician'),
    ('manufacturing', 'production technician', 'assembly technician', 'assembler',
     'machine operator', 'machinist'),
    ('robotics', 'robotic', 'mechatronics'),
    ('automation', 'controls technician', 'plc technician'),
    ('network', 'networking'),
    ('apprentice', 'apprenticeship'),
    ('trainee', 'training program'),
    ('entry level', 'entrylevel', 'early career'),
    ('qa', 'quality assurance'),
    ('intern', 'internship'),
    ('cybersecurity', 'cyber security', 'information security'),
)


def normalized_title(value):
    value = unicodedata.normalize('NFKC', value).casefold()
    return ' '.join(re.sub(r'[-_/\u2010-\u2015]', ' ', value).split())


def contains_phrase(haystack, phrase):
    needle = normalized_title(phrase)
    if not needle:
        return False
    return re.search(r'(?<![\w+#])' + re.escape(needle) + r'(?![\w+#])', normalized_title(haystack)) is not None


def title_matches(title, terms):
    """Return exactly which interest/alias matched, retaining custom literal terms."""
    results = []
    for term in terms:
        if contains_phrase(title, term):
            results.append({'interest': term, 'matched': term, 'expanded': False})
            continue
        key = normalized_title(term)
        group = next((group for group in ROLE_GROUPS if key in group), ())
        match = next((alias for alias in group if contains_phrase(title, alias)), None)
        if match:
            results.append({'interest': term, 'matched': match, 'expanded': True})
    return results


def career_priority(title):
    """Title heuristic for sorting only; never a qualification or eligibility rule."""
    title = normalized_title(title)
    experienced = (r'\b(?:senior|sr|staff|principal|director|manager|lead(?!\s+free\b))\b|'
                   r'\b(?:tier|level)\s*(?:[3-9]|iii|iv|v)\b|'
                   r'\b(?:engineer|developer|technician|analyst)\s+(?:[3-9]|iii|iv|v)\b')
    entry = (r'\b(?:junior|jr|entry level|entrylevel|early career|trainee|apprentice|apprenticeship|'
             r'new grad|new graduate|graduate engineer|graduate developer|intern|internship)\b|'
             r'\b(?:tier|level)\s*(?:1|i)\b|'
             r'\b(?:engineer|developer|technician|analyst)\s+(?:1|i)\b')
    if re.search(experienced, title):
        return {'rank':2, 'label':'Experience suggested by title',
                'reason':'Title suggests a more experienced role; retained for stretch review. Read the actual requirements.'}
    if re.search(entry, title):
        return {'rank':0, 'label':'Entry-level or training title',
                'reason':'Title suggests an entry-level or training opportunity; verify pay, requirements, and eligibility.'}
    return {'rank':1, 'label':'Career level needs review',
            'reason':'The title does not establish an experience level. Read the actual requirements.'}
