"""Health is saved-state guidance, not a credential or provider probe."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from jobagent.gmail import Client, GmailError, REAUTH_REQUIRED, dependencies_available
from jobagent.health import gmail_guidance, workspace_health
from jobagent.store import Store


class HealthTests(unittest.TestCase):
    def state(self, **changes):
        return {'connected':True,'config':{'enabled':True},'last_error':'','running':False,**changes}

    def test_guidance_distinguishes_missing_libraries_paused_and_reconnect(self):
        self.assertEqual(gmail_guidance(self.state(),False)['status'],'setup_required')
        self.assertEqual(gmail_guidance(self.state(connected=False),True)['status'],'disconnected')
        self.assertEqual(gmail_guidance(self.state(config={'enabled':False}),True)['status'],'paused')
        result=gmail_guidance(self.state(last_error=REAUTH_REQUIRED),True)
        self.assertEqual(result['status'],'attention_required')
        self.assertIn('Disconnect',result['action'])
        self.assertEqual(gmail_guidance(self.state(),True)['status'],'configured')

    def test_health_does_not_contact_provider_or_modify_saved_configuration(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'private')
            before=(store.discovery_config(),store.gmail_state(),store.audit_events())
            with patch('jobagent.gmail.Vault',side_effect=AssertionError('No credential reads')):
                result=workspace_health(store,True)
            self.assertEqual(result['sources'][0]['source_key'],'remotive:')
            self.assertEqual((store.discovery_config(),store.gmail_state(),store.audit_events()),before)

    def test_401_and_403_have_distinct_safe_guidance(self):
        for status,expected in ((401,REAUTH_REQUIRED),(403,'Gmail denied read access. Check API/consent settings or reconnect locally.')):
            client=Client.__new__(Client)
            response=Mock(status_code=status)
            context=Mock();context.__enter__=Mock(return_value=response);context.__exit__=Mock(return_value=False)
            client.session=SimpleNamespace(get=Mock(return_value=context))
            with self.assertRaises(GmailError) as error:client.get('profile')
            self.assertEqual(str(error.exception),expected)

    @unittest.skipUnless(dependencies_available(),'Optional SDK check runs in Gmail CI environment.')
    def test_refresh_error_has_actionable_guidance_without_provider_payload(self):
        from google.auth.exceptions import RefreshError
        client=Client.__new__(Client)
        client.session=SimpleNamespace(get=Mock(side_effect=RefreshError('PRIVATE invalid_grant TOKEN')))
        with self.assertRaises(GmailError) as error:client.get('profile')
        self.assertEqual(str(error.exception),REAUTH_REQUIRED)
        self.assertNotIn('PRIVATE',str(error.exception))

    @unittest.skipUnless(dependencies_available(),'Optional SDK check runs in Gmail CI environment.')
    def test_retryable_refresh_failure_does_not_request_credential_removal(self):
        from google.auth.exceptions import RefreshError
        class TemporaryRefreshError(RefreshError):
            @property
            def retryable(self):return True
        client=Client.__new__(Client)
        client.session=SimpleNamespace(get=Mock(side_effect=TemporaryRefreshError('PRIVATE temporary error')))
        with self.assertRaises(GmailError) as error:client.get('profile')
        self.assertIn('temporarily unavailable',str(error.exception))
        self.assertNotIn('disconnect',str(error.exception).lower())
        self.assertNotIn('PRIVATE',str(error.exception))


if __name__ == '__main__':unittest.main()
