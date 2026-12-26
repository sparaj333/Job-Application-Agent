"""Preference ranking must never upgrade legal or qualification evidence."""
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest

from jobagent.shortlist import advertised_pay, daily_shortlist, validate_preferences
from jobagent.store import Store, validate_profile
from test_agent import listing, profile


class ShortlistTests(unittest.TestCase):
    def candidate(self, ident=1, **changes):
        from jobagent.screening import screen
        j={**listing(), 'id':ident, 'status':'new', 'submitted_at':'', 'deadline':'', **changes}
        j['screening']=screen(profile(),j)
        return j

    def test_entry_level_prioritized_and_stretch_is_retained(self):
        entry=self.candidate(1)
        senior=self.candidate(2,title='Senior Software Engineer')
        result=daily_shortlist([senior,entry],profile())
        self.assertEqual([j['id'] for j in result],[1,2])
        self.assertTrue(result[0]['shortlist_reasons'])

    def test_unknown_eligibility_is_visible_and_never_upgraded(self):
        job=self.candidate(requirements_reviewed=False,export_review='unknown')
        before=deepcopy(job)
        result=daily_shortlist([job],profile())[0]
        self.assertEqual(result['screening']['classification'],'eligibility confirmation required')
        self.assertIn('eligibility confirmation required',result['shortlist_note'])
        self.assertEqual(job,before)

    def test_closed_expired_incompatible_and_submitted_are_excluded(self):
        jobs=[self.candidate(1,closed=True), self.candidate(2,deadline=str(date.today()-timedelta(days=1))), self.candidate(3,status='applied',submitted_at=str(date.today())), self.candidate(4,incompatibility_reason='Synthetic explicit conflict')]
        self.assertEqual(daily_shortlist(jobs,profile()),[])

    def test_explicit_usd_pay_and_period_only_no_assumed_currency_or_hours(self):
        self.assertEqual(advertised_pay('US$70,000 - $118,000 a year'),{'low':70000,'high':118000,'period':'year'})
        self.assertEqual(advertised_pay('USD 74-84 / hour')['low'],74)
        self.assertEqual(advertised_pay('USD 70k–118k/year')['high'],118000)
        for text in ('70000/year','€70,000/year','$5k/month','$80k/year plus bonus','Competitive','salary $70k and stock $10k','USD7,,000/year','USD70-118k/year','$70,000/year'):
            self.assertIsNone(advertised_pay(text),text)
        p={**profile(),'job_preferences':{'minimum_pay':70000,'pay_period':'year'}}
        result=daily_shortlist([self.candidate(salary='$40/hour')],p)[0]
        self.assertTrue(any('no currency or hours assumed' in x for x in result['shortlist_reasons']))

    def test_preferences_rank_pay_and_commute_without_excluding_low_pay(self):
        p={**profile(),'job_preferences':{'minimum_pay':70000,'pay_period':'year','commute_locations':['Santa Rosa']}}
        high=self.candidate(1,salary='USD80k/year')
        low=self.candidate(2,salary='USD40k/year',location='Other city')
        result=daily_shortlist([low,high],p)
        self.assertEqual([j['id'] for j in result],[1,2])
        self.assertTrue(any('below' in x for x in result[1]['shortlist_reasons']))

    def test_remote_sensing_title_does_not_establish_remote_work(self):
        p={**profile(),'job_preferences':{'arrangement':'remote'}}
        job=self.candidate(title='Remote Sensing Engineer',location='Santa Rosa')
        result=daily_shortlist([job],p)[0]
        self.assertTrue(any('arrangement is unknown' in x for x in result['shortlist_reasons']))

    def test_validation_rejects_nonfinite_pay_wrong_types_and_unknown_arrangements(self):
        for raw in ({'minimum_pay':float('nan')},{'minimum_pay':float('inf')},{'minimum_pay':True},{'minimum_pay':-1},{'arrangement':'anywhere'},{'commute_locations':'guess travel time'}):
            with self.assertRaises(ValueError):validate_preferences(raw)

    def test_old_profiles_remain_valid_and_preferences_persist_in_reports(self):
        p=validate_profile(profile())
        self.assertEqual(p['job_preferences']['minimum_pay'],0)
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'private')
            p['job_preferences']={'arrangement':'remote','minimum_pay':30,'pay_period':'hour','commute_locations':[]}
            store.save_profile(p);store.save_job(listing())
            reopened=Store(store.directory)
            self.assertEqual(reopened.profile()['job_preferences'],p['job_preferences'])
            self.assertEqual(len(reopened.report()['daily_shortlist']),1)
            saved=reopened.saved_report(reopened.archive_report()['id'])
            self.assertIn('Daily shortlist',saved['body'])
            self.assertNotIn('SENSITIVE SYNTHETIC NOTE',saved['body'])


if __name__ == '__main__':unittest.main()
