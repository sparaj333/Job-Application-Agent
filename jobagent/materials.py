"""Local, deterministic application drafts. No AI calls or external disclosure."""
import hashlib
import html
import json
import re

from .matching import contains_phrase

CATEGORIES = ('skill', 'education', 'experience', 'certification')


def job_stamp(job):
    # Application status/timestamps are outside the source listing body.
    return hashlib.sha256(json.dumps(job, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def markdown(value):
    value = html.escape(value, quote=False)
    return re.sub(r'([\\`*_{}\[\]()#+.!|>~])', r'\\\1', value)


def generate(profile, job, questions=None):
    from .store import boolean, choice, text
    claims = []
    context = job['title'] + '\n' + job['description'] + '\n' + '\n'.join(job.get('mandatory', []))
    for index, fact in enumerate(profile.get('facts', [])):
        if fact.get('verified') and fact.get('shareable') and fact['category'] in CATEGORIES:
            claims.append({'id': f'fact-{index}', 'category': fact['category'], 'value': fact['value'],
                           'evidence': fact['evidence'], 'relevant': contains_phrase(context, fact['value'])})
    claims.sort(key=lambda fact: not fact['relevant'])
    selected, budget = [], 30000
    for claim in claims:
        if len(selected) < 40 and len(claim['value']) <= budget:
            selected.append(claim)
            budget -= len(claim['value'])
    claims = selected
    if not claims:
        raise ValueError('Mark at least one verified fact as allowed in application drafts in Applicant profile.')
    ready = bool(profile.get('identity_confirmed') and profile.get('name') and profile.get('email'))
    name = markdown(profile['name']) if ready else '[Confirm applicant name and contact details]'
    contact = markdown(profile['email']) if ready else '[Contact details awaiting confirmation]'
    resume = [f'# {name}', contact, '', '## Application focus',
              markdown(job['title']), markdown(job['employer'])]
    for category, label in (('skill', 'Technical skills'), ('education', 'Education'),
                            ('experience', 'Experience'), ('certification', 'Certifications')):
        facts = [fact for fact in claims if fact['category'] == category]
        if facts:
            resume.extend(['', '## ' + label, *('- ' + markdown(fact['value']) for fact in facts)])
    letter = ['Dear Hiring Team,', '',
              'I am applying for the ' + markdown(job['title']) + ' position at ' + markdown(job['employer']) + '.',
              '', 'My background includes:', *('- ' + markdown(fact['value']) for fact in claims[:6]),
              '', 'Thank you for considering my application.', '', name]
    questions = questions or []
    if not isinstance(questions, list) or len(questions) > 20:
        raise ValueError('Use at most 20 screening questions.')
    answers = []
    for question in questions:
        if not isinstance(question, dict):
            raise ValueError('Each screening question must include its exact wording and type.')
        wording = text(question.get('question', ''), 1000)
        if not wording:
            raise ValueError('Screening questions need their exact wording.')
        answers.append({'question': wording, 'kind': choice(question.get('kind', 'qualification'),
                        ('qualification', 'eligibility', 'other')), 'answer': '', 'fact_refs': [],
                        'evidence_note': '', 'confirmed': False, 'disclosure_approved': False})
    return {'template': 'verified-facts-v1', 'resume': '\n'.join(resume),
            'cover_letter': '\n'.join(letter), 'answers': answers, 'claims': claims,
            'identity_ready': ready,
            'notices': ['Drafts use only verified facts explicitly allowed for application drafts.',
                        'Evidence notes and private profile/eligibility notes are not part of downloads.',
                        'Review all wording and confirm actual screening answers; legal answers are never inferred.']}


def edits(raw, previous):
    from .store import boolean, choice, text
    body = dict(previous)
    body['resume'] = text(raw.get('resume', ''), 50000)
    body['cover_letter'] = text(raw.get('cover_letter', ''), 20000)
    if not body['resume'] or not body['cover_letter']:
        raise ValueError('Resume and cover letter must not be empty.')
    answers = raw.get('answers', [])
    if not isinstance(answers, list) or len(answers) > 20:
        raise ValueError('Use at most 20 screening questions.')
    body['answers'] = []
    claim_ids = {fact['id'] for fact in previous['claims']}
    for value in answers:
        if not isinstance(value, dict):
            raise ValueError('Invalid screening answer.')
        refs = value.get('fact_refs', [])
        if not isinstance(refs, list) or not all(isinstance(ref, str) and ref in claim_ids for ref in refs):
            raise ValueError('Screening answers can reference only the saved verified draft facts.')
        answer = {key: text(value.get(key, ''), limit) for key, limit in
                  (('question', 1000), ('answer', 4000), ('evidence_note', 2000))}
        if not answer['question']:
            raise ValueError('Each answer needs the exact question wording.')
        answer.update(kind=choice(value.get('kind', 'qualification'), ('qualification', 'eligibility', 'other')),
                      fact_refs=list(dict.fromkeys(refs)), confirmed=boolean(value.get('confirmed', False)),
                      disclosure_approved=boolean(value.get('disclosure_approved', False)))
        if answer['confirmed'] and (not answer['answer'] or not (answer['fact_refs'] or answer['evidence_note'])):
            raise ValueError('Confirmed answers need text and a verified fact reference or private evidence/attestation.')
        body['answers'].append(answer)
    body['user_edited'] = True
    return body


def answer_problems(body):
    problems = []
    for index, answer in enumerate(body['answers'], 1):
        if not answer['answer'] or not answer['confirmed']:
            problems.append(f'Screening answer {index} needs your verified answer and confirmation.')
        if answer['kind'] == 'eligibility' and answer['answer'] and not answer['disclosure_approved']:
            problems.append(f'Eligibility answer {index} needs separate consent to include that exact text in a local download.')
    return problems


def exported(body, kind):
    if kind in ('resume', 'cover_letter'):
        return body[kind]
    if kind == 'answers':
        output = ['# Reviewed screening answers', '']
        for answer in body['answers']:
            output.extend(['## ' + markdown(answer['question']), markdown(answer['answer']), ''])
        return '\n'.join(output)
    raise ValueError('Choose resume, cover_letter, or answers.')
