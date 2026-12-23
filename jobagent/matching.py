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
