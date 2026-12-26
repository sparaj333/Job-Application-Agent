"""Complete synthetic discovery-to-tracking workflow, with no real submission."""
from datetime import date
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from zipfile import ZipFile
from xml.etree import ElementTree

from jobagent.discovery import DiscoveryService
from jobagent.store import Store
from test_discovery import config, remotive
from test_materials import draft_profile


class WorkflowAcceptanceTests(unittest.TestCase):
    def test_discovery_review_approval_word_manual_tracking_and_duplicate_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'private')
            store.save_profile(draft_profile())
            fetch=Mock(return_value={'jobs':[remotive()]})
            store.save_discovery_config(config())
            self.assertEqual(DiscoveryService(store,fetch).run_once()['added'],1)
            job=store.jobs()[0]
            self.assertEqual(job['screening']['classification'],'eligibility confirmation required')
            # A synthetic owner's explicit review supplies facts the feed cannot.
            reviewed={**job,'mandatory':['Python'],'preferred':['SQL'],
                'requirements_reviewed':True,'export_review':'clear',
                'eligibility_evidence':'Synthetic original listing reviewed; no unresolved restrictions.'}
            store.save_job(reviewed,job['id'])
            store.transition(job['id'],{'status':'awaiting_review','note':'Synthetic owner review'})
            store.transition(job['id'],{'status':'approved_for_preparation','note':'Reviewed mandatory/preferred and restrictions; synthetic stretch accepted.'})
            package=store.generate_package(job['id'],{})
            with self.assertRaises(ValueError):store.export_package(package['id'],'resume','docx')
            store.approve_package(package['id'],{'revision':1,'content_confirmed':True,
                'stretch_confirmed':True,'note':'Reviewed exact synthetic claims and gaps.'})
            word,name=store.export_package(package['id'],'resume','docx')
            self.assertTrue(name.endswith('.docx'))
            with ZipFile(BytesIO(word)) as bundle:
                xml=bundle.read('word/document.xml')
                ElementTree.fromstring(xml)
                self.assertIn(b'Python',xml)
                self.assertNotIn(b'PRIVATE',xml)
            handoff=store.application_handoff(package['id'])
            self.assertEqual(handoff['mode'],'manual')
            self.assertFalse(store.job(job['id'])['submitted_at'])
            # Record a simulated, owner-performed submission; no send is made.
            store.transition(job['id'],{'status':'applied','submitted_at':str(date.today()),'note':'SIMULATED confirmation for synthetic acceptance only'})
            with self.assertRaises(ValueError):store.application_handoff(package['id'])
            self.assertEqual(len(store.report()['pending_decisions']),1)
            self.assertEqual(store.report()['daily_shortlist'],[])
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(len(store.jobs()),1)


if __name__ == '__main__':unittest.main()
