"""Customer-shaped digest/ATS cases, not a mailbox or invented missing links."""
from email.message import EmailMessage
from email import policy
from email.parser import BytesParser
import json
from pathlib import Path
import tempfile
import unittest

from jobagent.mail_intake import job_link, parse_email, source_job_id
from jobagent.store import Store, validate_job
from test_agent import listing
from test_materials import draft_profile

JOBS = [
    ('101001','Software Engineer - New Grad','Example Graduate Employer','Santa Monica, CA',''),
    ('101002','Software Engineer','Example Payments','San Jose, CA',''),
    ('101003','Software Developer','Example Laboratory','Livermore, CA (Hybrid)',''),
    ('101004','Python Engineer','Example Technical Services','Cupertino, CA (Hybrid)','$74-$84 / hour'),
    ('101005','Software Engineer','Example Applications','San Mateo, CA (Hybrid)',''),
    ('101006','Software Engineer — Access','Example Networking','Santa Clara, CA (On-site)',''),
]


def digest(html=True):
    message=EmailMessage()
    message['From']='Synthetic Alerts <alerts@example.invalid>'
    message['Subject']='Software Engineer and other jobs you may be interested in'
    message['Message-ID']='<synthetic-digest@example.invalid>'
    body=['LinkedIn','Your job alert for Software Engineer']
    blocks=['<html><body><h2>Your job alert for Software Engineer</h2><table>']
    for identity,title,employer,location,salary in JOBS:
        body += [employer,title,employer+' · '+location]
        if salary:body.append(salary)
        body.append('Actively recruiting')
        blocks.append(f'<tr><td><a href="https://www.linkedin.com/comm/jobs/view/{identity}/?trackingId=SYNTHETIC&amp;refId=MAIL">\n {title}\n </a><p>{employer} · {location}</p><p>{salary}</p></td></tr>')
    body+=['See all jobs','Manage alerts','Unsubscribe']
    blocks+=['</table><a href="https://www.linkedin.com/jobs/">See all jobs</a><a href="https://www.linkedin.com/unsubscribe">Unsubscribe</a></body></html>']
    message.set_content('\n'.join(body))
    if html:
        message.add_alternative(''.join(blocks),subtype='html')
        message.set_boundary('SYNTHETIC_ACCEPTANCE_BOUNDARY')
    return message.as_bytes()


class AlertExtractionTests(unittest.TestCase):
    def test_six_job_digest_associates_each_link_title_company_location_pay_and_id(self):
        result=parse_email(digest())
        self.assertEqual(len(result['proposals']),6)
        for proposal,expected in zip(result['proposals'],JOBS):
            identity,title,employer,location,salary=expected
            p=proposal['payload']
            self.assertEqual((p['source_job_id'],p['title'],p['employer'],p['location'],p['salary']),expected)
            self.assertEqual(p['url'],'https://www.linkedin.com/jobs/view/'+identity)
            self.assertEqual(p['requisition_id'],'')
            self.assertEqual(p['missing_fields'],[])
            self.assertNotIn('trackingId',p['url'])
        self.assertNotIn('Manage alerts',str(result['proposals']))

    def test_copied_text_without_hyperlinks_yields_six_cards_but_never_fakes_ids_or_urls(self):
        result=parse_email(digest(html=False))
        self.assertEqual(len(result['proposals']),6)
        for p,expected in zip(result['proposals'],JOBS):
            self.assertEqual(p['payload']['employer'],expected[2])
            self.assertFalse(p['payload']['url'])
            self.assertFalse(p['payload']['source_job_id'])
            self.assertIn('url',p['payload']['missing_fields'])

    def test_duplicate_logo_and_title_links_do_not_duplicate_or_mispair_jobs(self):
        message=BytesParser(policy=policy.default).parsebytes(digest())
        part=message.get_body(preferencelist=('html',))
        content=part.get_content()
        for identity,*_ in JOBS:
            opening=f'<a href="https://www.linkedin.com/comm/jobs/view/{identity}/?trackingId=SYNTHETIC&amp;refId=MAIL">'
            content=content.replace(opening,opening+'<img alt="Company logo"></a>'+opening)
        part.set_content(content,subtype='html')
        proposals=parse_email(message.as_bytes())['proposals']
        self.assertEqual(len(proposals),6)
        self.assertEqual([(p['payload']['source_job_id'],p['payload']['employer']) for p in proposals],[(j[0],j[2]) for j in JOBS])

    def test_ambiguous_or_nonjob_platform_identifiers_are_rejected(self):
        for url in ('https://www.linkedin.com/jobs/?currentJobId=1&currentJobId=2',
                    'https://www.indeed.com/viewjob?jk=one&jk=two',
                    'https://www.linkedin.com/jobs/view/not-an-id'):
            self.assertIsNone(job_link(url))

    def test_salary_never_leaks_from_a_following_job_block(self):
        message=EmailMessage();message['Subject']='Your job alert for developer'
        message.set_content('Your job alert for developer\nRole One\nExample One · City, CA\nRole Two\nExample Two · City, CA\n$80/hour')
        p=parse_email(message.as_bytes())['proposals']
        self.assertEqual(p[0]['payload']['salary'],'')
        self.assertEqual(p[1]['payload']['salary'],'$80/hour')

    def test_official_ats_links_and_platform_ids_remain_distinct_from_requisitions(self):
        urls={
            'https://jobs.lever.co/example/12345678-abcd-1234-abcd-123456789abc':'12345678-abcd-1234-abcd-123456789abc',
            'https://jobs.ashbyhq.com/example/12345678-abcd-1234-abcd-123456789abc':'12345678-abcd-1234-abcd-123456789abc',
            'https://job-boards.greenhouse.io/example/jobs/12345':'12345',
            'https://school.joinhandshake.com/stu/jobs/98765':'98765',
            'https://www.indeed.com/viewjob?jk=abc123&from=mail':'abc123',
            'https://remotive.com/remote-jobs/software-dev/synthetic-role-12345':'12345',
        }
        for url,identity in urls.items():
            with self.subTest(url=url):
                self.assertTrue(job_link(url))
                self.assertEqual(source_job_id(url),identity)
                job=validate_job(listing(url=url,requisition_id='EMPLOYER-42'))
                self.assertEqual(job['source_job_id'],identity)
                self.assertEqual(job['requisition_id'],'EMPLOYER-42')
        with self.assertRaises(ValueError):validate_job(listing(url='https://www.linkedin.com/jobs/view/12345',source_job_id='99999'))

    def test_generic_apply_now_destination_is_retained_as_unverified_reference(self):
        message=EmailMessage();message['Subject']='Job alert'
        message.set_content('Employer: Example Resort\nPosition: Houseman\nRequisition ID: 9001\nApply Now')
        message.add_alternative('<p>Employer: Example Resort</p><p>Position: Houseman</p><a href="https://careers.example.org/RTI.home?r=9001">Apply Now</a><a href="https://careers.example.org/unsubscribe">Remove Me</a>',subtype='html')
        p=parse_email(message.as_bytes())['proposals'][0]['payload']
        self.assertEqual(p['requisition_id'],'9001')
        self.assertFalse(p['url'])
        self.assertEqual(p['link_candidates'],[{'url':'https://careers.example.org/RTI.home?r=9001','label':'Apply Now','type':'unrecognized_application'}])

    def test_opaque_tracking_reference_does_not_turn_into_a_direct_url_or_id(self):
        message=EmailMessage();message['Subject']='Job alert'
        message.set_content('Employer: Example Lab\nPosition: Engineer\nView job: https://cts.indeed.com/v3/SYNTHETIC_OPAQUE\nNo: https://cts.indeed.com/v3/SYNTHETIC_FEEDBACK')
        p=parse_email(message.as_bytes())['proposals'][0]['payload']
        self.assertFalse(p['url']);self.assertFalse(p['source_job_id'])
        self.assertEqual(len(p['link_candidates']),1)
        self.assertEqual(p['link_candidates'][0]['type'],'tracking')


class OriginalReprocessTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'private')
        self.raw=digest();self.imported=self.store.import_email(self.raw)
    def tearDown(self):self.tmp.cleanup()

    def legacy(self):
        with self.store.connect() as db:
            db.execute('DELETE FROM email_events WHERE message_id=?',(self.imported['message_id'],))
            db.execute("INSERT INTO email_events(message_id,kind,payload) VALUES(?,'unknown','{}')",(self.imported['message_id'],))

    def test_explicit_original_reprocess_recovers_six_pending_cards_preserving_history(self):
        self.legacy()
        before=self.store.email_state()
        self.assertEqual(self.store.import_email(self.raw)['proposals'],0)
        result=self.store.import_email(self.raw,refresh_pending=True)
        self.assertEqual(result['refreshed'],6)
        state=self.store.email_state()
        self.assertEqual(state['pending_count'],6)
        self.assertEqual(sum(e['status']=='superseded' for e in state['events']),1)
        self.assertEqual(self.store.jobs(),[])
        self.assertEqual(self.store.import_email(self.raw,refresh_pending=True)['refreshed'],0)
        self.assertEqual(len(self.store.email_state()['events']),7)

    def test_reviewed_decisions_cannot_be_overwritten_or_duplicated_by_reprocess(self):
        event=self.store.email_state()['events'][0]
        self.store.review_email_event(event['id'],{'action':'dismiss','note':'Synthetic owner decision'})
        before=self.store.email_state()
        with self.assertRaises(ValueError):self.store.import_email(self.raw,refresh_pending=True)
        self.assertEqual(self.store.email_state(),before)

    def test_reviewed_creation_retains_source_id_and_original_site_without_clearing_eligibility(self):
        event=self.store.email_state()['events'][0]
        result=self.store.review_email_event(event['id'],{'action':'create_job','job':event['payload'],'note':'Synthetic original reviewed'})
        job=self.store.job(result['job_id'])
        self.assertEqual(job['source_job_id'],'101001')
        self.assertIn('LinkedIn',job['source'])
        self.assertEqual(job['requisition_id'],'')
        self.assertEqual(job['screening']['classification'],'eligibility confirmation required')
        self.assertFalse(job['submitted_at'])

    def test_existing_saved_link_id_is_displayed_without_rewriting_records(self):
        job=self.store.save_job(listing(url='https://www.linkedin.com/jobs/view/12345'))
        with self.store.connect() as db:
            row=db.execute('SELECT body FROM jobs WHERE id=?',(job['id'],)).fetchone()
            legacy=json.loads(row['body']);legacy.pop('source_job_id')
            original=json.dumps(legacy)
            db.execute('UPDATE jobs SET body=? WHERE id=?',(original,job['id']))
        self.store.save_profile(draft_profile())
        package=self.store.generate_package(job['id'],{})
        self.store.approve_package(package['id'],{'revision':1,'content_confirmed':True,'note':'Synthetic current-source review'})
        before=self.store.audit_events()
        self.assertEqual(self.store.job(job['id'])['source_job_id'],'12345')
        self.assertEqual(self.store.jobs()[0]['source_job_id'],'12345')
        self.assertEqual(self.store.audit_events(),before)
        self.assertEqual(self.store.package(package['id'])['effective_status'],'approved')
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT body FROM jobs WHERE id=?',(job['id'],)).fetchone()[0],original)


if __name__ == '__main__':unittest.main()
