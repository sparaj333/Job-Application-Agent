"""Published Ashby jobs and discovery expansion; synthetic payloads only."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from jobagent.discovery import DEFAULT_CONFIG, DiscoveryService, feed_url, parse_feed, relevance, validate_config
from jobagent.store import Store
from test_agent import listing, profile

SOURCE = {'provider':'ashby','board':'ExampleLab','employer':'Synthetic Lab','enabled':True}


def row(**updates):
    value = {'title':'Junior Test Technician', 'isListed':True, 'location':'Berkeley, CA',
        'secondaryLocations':[{'location':'Santa Rosa, CA'}], 'isRemote':True, 'workplaceType':'Hybrid',
        'jobUrl':'https://jobs.ashbyhq.com/ExampleLab/post-123',
        'applyUrl':'https://jobs.ashbyhq.com/ExampleLab/post-123/application',
        'descriptionHtml':'<p>Test equipment.</p><h3>Requirements</h3><ul><li>Python</li></ul><h3>Preferred qualifications</h3><ul><li>SQL</li></ul><script>UNTRUSTED_SCRIPT</script>',
        'compensation':{'scrapeableCompensationSalarySummary':'$25 - $30 / hour'}}
    value.update(updates)
    return value


class AshbyTests(unittest.TestCase):
    def test_fixed_get_endpoint_and_case_preserved_board(self):
        self.assertEqual(feed_url(SOURCE), 'https://api.ashbyhq.com/posting-api/job-board/ExampleLab?includeCompensation=true')
        self.assertEqual(validate_config({'sources':[SOURCE]})['sources'][0]['board'],'ExampleLab')
        for token in ('../other','a?token=secret','https://evil.invalid','a/b','a#fragment'):
            with self.assertRaises(ValueError): feed_url({**SOURCE,'board':token})

    def test_public_fields_and_stable_job_url_identity_without_optional_id(self):
        rows, invalid = parse_feed(SOURCE, {'apiVersion':'1','jobs':[row()]})
        self.assertEqual(invalid,0)
        identity,job = rows[0]
        self.assertEqual(identity,'post-123')
        self.assertEqual(job['employer'],'Synthetic Lab')
        self.assertEqual(job['url'],row()['jobUrl'])
        self.assertNotEqual(job['url'],row()['applyUrl'])
        self.assertEqual(job['location'],'Berkeley, CA; Santa Rosa, CA · Hybrid')
        self.assertEqual(job['salary'],'$25 - $30 / hour')
        self.assertEqual(job['mandatory'],['Python']); self.assertEqual(job['preferred'],['SQL'])
        self.assertNotIn('UNTRUSTED_SCRIPT',job['description'])
        self.assertFalse(job['requirements_reviewed']); self.assertEqual(job['export_review'],'unknown')

    def test_unlisted_rows_never_import_and_unknown_visibility_is_invalid(self):
        rows, invalid = parse_feed(SOURCE, {'jobs':[row(isListed=False),row(isListed='true')]})
        self.assertEqual(rows,[]); self.assertEqual(invalid,1)

    def test_url_must_be_https_hosted_job_on_this_board(self):
        for url in ('https://evil.invalid/ExampleLab/post-123','https://jobs.ashbyhq.com/other/post-123',
                    'http://jobs.ashbyhq.com/ExampleLab/post-123','https://jobs.ashbyhq.com/ExampleLab/post-123/application',
                    'https://127.0.0.1/ExampleLab/post-123'):
            rows, invalid = parse_feed(SOURCE, {'jobs':[row(jobUrl=url)]})
            self.assertEqual(rows,[]); self.assertEqual(invalid,1)

    def test_plain_description_unknown_pay_and_ambiguous_remote_flag_preserved(self):
        rows,_ = parse_feed(SOURCE, {'jobs':[row(descriptionHtml='',descriptionPlain='C++ <literal> test equipment',
            compensation=None,workplaceType='',secondaryLocations=[])]})
        job=rows[0][1]
        self.assertEqual(job['salary'],'')
        self.assertEqual(job['description'],'C++ <literal> test equipment')
        self.assertIn('Remote or hybrid; confirm',job['location'])
        self.assertEqual(job['requisition_id'],'')

    def test_missing_geographic_location_is_not_replaced_with_workplace_type(self):
        rows,invalid=parse_feed(SOURCE, {'jobs':[row(location='',secondaryLocations=[],workplaceType='OnSite')]})
        self.assertEqual(invalid,0)
        self.assertEqual(rows[0][1]['location'],'')

    def test_invalid_envelope_version_and_safety_cap(self):
        for payload in ([], {'jobs':{}}, {'apiVersion':'2','jobs':[]}, {'jobs':[row()]*1001}):
            with self.assertRaises(ValueError): parse_feed(SOURCE,payload)

    def test_location_title_can_match_preference_without_substring_false_positive(self):
        config={'terms':['technician'],'locations':['Santa Rosa'],'strict_locations':True}
        match=relevance(listing(title='Field Service Technician - Santa Rosa, CA',location='California'),profile(),config)
        self.assertIsNotNone(match)
        self.assertTrue(any('title' in reason for reason in match['reasons']))
        self.assertIsNone(relevance(listing(title='Technician',location='Santa Rosalia'),profile(),config))
        remote={'terms':['engineer'],'locations':['remote'],'strict_locations':True}
        self.assertIsNone(relevance(listing(title='Remote Sensing Engineer',location='Berkeley, CA · On-site'),profile(),remote))

    def test_default_terms_expand_but_existing_saved_interests_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            store=Store(Path(directory)/'private')
            value={**deepcopy(DEFAULT_CONFIG),'terms':['custom interest'],'sources':[SOURCE]}
            store.save_discovery_config(value)
            state=DiscoveryService(Store(store.directory),Mock()).state()
            self.assertEqual(state['config']['terms'],['custom interest'])
            self.assertIn('devops',state['starter_terms'])
            self.assertIn('validation',state['starter_terms'])
            self.assertFalse(state['config']['enabled'])

    def test_import_duplicate_and_failure_history_use_existing_guarded_worker(self):
        with tempfile.TemporaryDirectory() as directory:
            store=Store(Path(directory)/'private')
            store.save_profile(profile())
            store.save_discovery_config({**deepcopy(DEFAULT_CONFIG),'enabled':True,'scheduled':False,'terms':['technician'],'sources':[SOURCE]})
            fetch=Mock(return_value={'jobs':[row()]})
            result=DiscoveryService(store,fetch).run_once()
            self.assertEqual(result['added'],1)
            saved=store.jobs()[0]
            self.assertEqual(saved['source'],'Ashby · Synthetic Lab')
            self.assertFalse(saved['requirements_reviewed']); self.assertFalse(saved['submitted_at'])
            self.assertEqual(DiscoveryService(store,fetch).run_once()['skipped'],1)
            self.assertEqual(fetch.call_count,1)
            with store.connect() as db: db.execute("UPDATE discovery_sources SET next_due='' WHERE source_key='ashby:ExampleLab'")
            fetch.return_value={'jobs':[row(descriptionHtml='<p>Changed provider text</p>')]}
            result=DiscoveryService(store,fetch).run_once()
            self.assertEqual(result['duplicates'],1)
            self.assertEqual(store.jobs()[0]['description'],saved['description'])
