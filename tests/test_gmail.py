"""Read-only Gmail tests use synthetic data and fake OAuth, transport and vaults."""
import base64
from copy import deepcopy
from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace, ModuleType
import unittest
from unittest.mock import Mock, patch

from jobagent.gmail import (API, Cancelled, Client, DEFAULT_SETTINGS, GmailError,
    GmailService, MAX_RESPONSE, SCOPE, Vault, checked_client_config, connect,
    load_client_config, validate_settings, dependencies_available, MISSING_DEPENDENCIES)
from jobagent.store import Store

RAW=b'From: recruiter@example.invalid\nSubject: Job alert\nMessage-ID: <synthetic@example.invalid>\n\nEmployer: Synthetic\nPosition: IT support\nhttps://example.invalid/jobs/123\n'
ACCOUNT='synthetic@example.invalid'


def settings(**updates):
    return {**deepcopy(DEFAULT_SETTINGS),'enabled':True,'query':'label:JobAgent','since':'2020-01-01',
            'read_consent':True,**updates}


def config():
    return {'installed':{'client_id':'synthetic.apps.googleusercontent.com','client_secret':'SYNTHETIC_NOT_REAL',
        'auth_uri':'https://accounts.google.com/o/oauth2/auth','token_uri':'https://oauth2.googleapis.com/token'}}


class FakeVault:
    def __init__(self):
        self.saved=[]; self.deleted=[]
    def save(self,key,credentials): self.saved.append(key)
    def delete(self,key): self.deleted.append(key)


class FakeClient:
    credentials=SimpleNamespace()
    def __init__(self, ids=None, cursor='', fail=None, account=ACCOUNT):
        self.ids=['mail1'] if ids is None else ids
        self.cursor=cursor; self.fail=fail; self.account=account; self.calls=[]; self.closed=False
    def get(self,path,params=None):
        self.calls.append((path,params))
        if self.fail and self.fail(path,params):
            raise GmailError('Synthetic safe provider failure.')
        if path=='profile': return {'emailAddress':self.account}
        if path=='messages': return {'messages':[{'id':i} for i in self.ids],'nextPageToken':self.cursor}
        external_id=path.split('/')[-1]
        if params['format']=='metadata':
            return {'id':external_id,'internalDate':str(int(datetime.now(timezone.utc).timestamp()*1000)-2000),'sizeEstimate':len(RAW)}
        return {'id':external_id,'raw':base64.urlsafe_b64encode(RAW).decode().rstrip('=')}
    def close(self): self.closed=True


class GmailTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.store=Store(Path(self.tmp.name)/'private')
        self.vault=FakeVault()
    def tearDown(self): self.tmp.cleanup()
    def ready(self,**updates):
        self.store.gmail_connected(ACCOUNT,'synthetic-key')
        self.store.save_gmail_settings(settings(**updates))
    def service(self,client): return GmailService(self.store,lambda vault,key:client,lambda:self.vault,preflight=lambda:None)
    def due(self):
        with self.store.connect() as db:
            db.execute("UPDATE gmail_settings SET next_due='' WHERE id=1")

    def test_default_off_and_no_secret_fields_in_public_state(self):
        state=self.store.gmail_state()
        self.assertFalse(state['connected']); self.assertFalse(state['config']['enabled'])
        for key in ('credential_key','claim','cursor'): self.assertNotIn(key,state)
        client=FakeClient()
        with self.assertRaises(ValueError): self.service(client).run_once()
        self.assertEqual(client.calls,[])
        with self.assertRaises(ValueError): self.store.save_gmail_settings(settings())

    def test_missing_dependencies_fail_before_claim_or_provider_read(self):
        self.ready()
        client = FakeClient()
        service = self.service(client)
        service.preflight = Mock(side_effect=GmailError(MISSING_DEPENDENCIES))
        for operation in (service.run_once, service.trigger):
            with self.assertRaises(GmailError):
                operation()
            self.assertFalse(service.lock.locked())
        self.assertFalse(self.store.gmail_state()['next_due'])
        self.assertFalse(self.store.gmail_state()['last_attempt'])
        self.assertEqual(self.store.gmail_state()['runs'], [])
        self.assertEqual(client.calls, [])

    def test_legacy_missing_dependency_failure_can_retry_after_readiness(self):
        self.ready()
        claim = self.store.claim_gmail()
        counts = {'imported':0, 'existing':0, 'skipped':0, 'filtered':0}
        self.store.finish_gmail(claim, counts, MISSING_DEPENDENCIES)
        with self.assertRaises(ValueError):
            self.store.claim_gmail()
        client = FakeClient()
        self.assertEqual(self.service(client).run_once()['imported'], 1)
        self.assertEqual([run['status'] for run in self.store.gmail_state()['runs']], ['completed','failed'])
        with self.store.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE action='gmail_local_dependency_retry'").fetchone()[0], 1)
        with self.assertRaises(ValueError):
            self.service(FakeClient()).run_once()

    def test_retry_never_clears_provider_cooldowns_or_nonzero_failure(self):
        for error, imported in [('Synthetic provider denial',0),(MISSING_DEPENDENCIES,1)]:
            with self.subTest(error=error, imported=imported):
                with self.store.connect() as db:
                    db.execute("UPDATE gmail_settings SET claim='',next_due='',run_id=NULL WHERE id=1")
                if not self.store.gmail_state()['connected']:
                    self.ready()
                claim = self.store.claim_gmail()
                self.store.finish_gmail(claim, {'imported':imported,'existing':0,'skipped':0,'filtered':0}, error)
                client = FakeClient()
                with self.assertRaises(ValueError):
                    self.service(client).run_once()
                self.assertEqual(client.calls, [])

    def test_filter_date_consent_interval_validation(self):
        for changes in ({'query':''},{'since':''},{'since':'2999-01-01'},{'read_consent':False},
                        {'interval_minutes':True},{'interval_minutes':7},{'enabled':'yes'}):
            with self.assertRaises(ValueError): validate_settings(settings(**changes))
        self.assertEqual(validate_settings(settings())['query'],'label:JobAgent')

    def test_sync_creates_proposals_only_with_atomic_provider_dedup(self):
        self.ready(); client=FakeClient()
        counts=self.service(client).run_once()
        self.assertEqual(counts['imported'],1)
        self.assertEqual(self.store.jobs(),[])
        self.assertGreater(self.store.pending_email_count(),0)
        self.assertEqual(self.vault.saved,['synthetic-key']); self.assertTrue(client.closed)
        state=self.store.gmail_state(); self.assertTrue(state['last_success'])
        self.assertEqual(state['runs'][0]['status'],'completed')
        self.due(); second=FakeClient(); counts=self.service(second).run_once()
        self.assertEqual(counts['existing'],1)
        self.assertEqual([p for p,_ in second.calls],['profile','messages'])
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM gmail_items').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM email_messages').fetchone()[0],1)

    def test_content_duplicate_from_file_is_linked_without_new_proposals(self):
        existing=self.store.import_email(RAW)
        self.ready(); counts=self.service(FakeClient()).run_once()
        self.assertEqual(counts['existing'],1)
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT message_id FROM gmail_items').fetchone()[0],existing['message_id'])

    def test_cooldown_persists_and_parallel_claims_are_blocked(self):
        self.ready(); claim=self.store.claim_gmail()
        with self.assertRaises(ValueError): Store(self.store.directory).claim_gmail()
        self.store.finish_gmail(claim,{},'Synthetic failure')
        with self.assertRaises(ValueError): Store(self.store.directory).claim_gmail()
        self.assertGreaterEqual(self.store.gmail_private()['failures'],1)

    def test_page_checkpoint_only_advances_after_success(self):
        self.ready(); client=FakeClient(['mail1','mail2'],cursor='page-two',fail=lambda p,q:p=='messages/mail2')
        counts=self.service(client).run_once()
        self.assertEqual(counts['imported'],1)
        state=self.store.gmail_private(); self.assertEqual(state['cursor'],''); self.assertTrue(state['last_error'])
        self.due(); client=FakeClient(['mail1','mail2'],cursor='page-two'); self.service(client).run_once()
        self.assertEqual(self.store.gmail_private()['cursor'],'page-two')
        upper=self.store.gmail_private()['upper_ms']
        self.due(); client=FakeClient([],cursor=''); self.service(client).run_once()
        params=[q for p,q in client.calls if p=='messages'][0]
        self.assertEqual(params['pageToken'],'page-two')
        self.assertIn(str(upper//1000+1),params['q']); self.assertFalse(self.store.gmail_state()['more_pending'])

    def test_filter_change_cancels_claim_and_never_bypasses_cooldown(self):
        self.ready(); claim=self.store.claim_gmail(); due=self.store.gmail_private()['next_due']
        self.store.save_gmail_settings(settings(query='label:OtherJobs'))
        self.assertFalse(self.store.gmail_active(claim))
        with self.assertRaises(Cancelled): self.store.accept_gmail_item(claim,'old',RAW)
        self.assertEqual(self.store.gmail_private()['next_due'],due)
        self.assertEqual(self.store.gmail_state()['runs'][0]['status'],'cancelled')

    def test_midflight_disable_prevents_import_and_credential_resurrection(self):
        self.ready(); client=FakeClient(); original=client.get
        def get(path,params=None):
            result=original(path,params)
            if params and params.get('format')=='raw': self.store.save_gmail_settings(settings(enabled=False))
            return result
        client.get=get; self.service(client).run_once()
        self.assertEqual(self.store.email_state()['messages'],[]); self.assertEqual(self.vault.saved,[])

    def test_shutdown_retains_checkpoint_and_retries_page(self):
        self.ready(); client=FakeClient(['mail1','mail2'],cursor='page-two'); service=self.service(client); original=client.get
        def get(path,params=None):
            result=original(path,params)
            if params and params.get('format')=='raw': service.stop_event.set()
            return result
        client.get=get; service.run_once()
        self.assertEqual(self.store.gmail_private()['cursor'],'')
        self.assertEqual(self.store.gmail_state()['runs'][0]['status'],'failed')

    def test_disconnect_blocks_inflight_import_and_secret_save_retains_proposals(self):
        self.ready(); self.store.import_email(RAW); claim=self.store.claim_gmail()
        service=self.service(FakeClient()); service.disconnect()
        self.assertEqual(self.vault.deleted,['synthetic-key'])
        state=self.store.gmail_state(); self.assertFalse(state['connected']); self.assertFalse(state['config']['enabled'])
        with self.assertRaises(Cancelled): self.store.accept_gmail_item(claim,'mail1',RAW)
        save=Mock()
        with self.assertRaises(Cancelled): self.store.save_gmail_credentials(claim,save)
        save.assert_not_called(); self.assertEqual(len(self.store.email_state()['messages']),1)

    def test_failed_credential_removal_leaves_connection_disabled_for_retry(self):
        self.ready(); self.vault.delete=Mock(side_effect=GmailError('Synthetic vault locked'))
        with self.assertRaises(GmailError): self.service(FakeClient()).disconnect()
        state=self.store.gmail_state(); self.assertTrue(state['connected']); self.assertFalse(state['config']['enabled'])

    def test_wrong_account_rejected_before_message_reads(self):
        self.ready(); client=FakeClient(account='other@example.invalid'); self.service(client).run_once()
        self.assertEqual([p for p,_ in client.calls],['profile'])
        self.assertIn('differs',self.store.gmail_state()['last_error'])

    def test_date_bounds_and_oversize_checked_before_reading_bodies(self):
        self.ready(); client=FakeClient(['too-old','too-large']); original=client.get
        def get(path,params=None):
            result=original(path,params)
            if path.endswith('too-old') and params['format']=='metadata': result['internalDate']='1'
            if path.endswith('too-large') and params['format']=='metadata': result['sizeEstimate']=1_000_001
            return result
        client.get=get; counts=self.service(client).run_once()
        self.assertEqual(counts['filtered'],1); self.assertEqual(counts['skipped'],1)
        self.assertFalse(any(q and q.get('format')=='raw' for _,q in client.calls))
        self.assertEqual(self.store.gmail_state()['skipped_large'],1)

    def test_unexpected_provider_exception_is_redacted_and_page_not_advanced(self):
        self.ready(); client=FakeClient(); client.get=Mock(side_effect=RuntimeError('PRIVATE_TOKEN_AND_MESSAGE'))
        self.service(client).run_once()
        self.assertNotIn('PRIVATE_TOKEN',json.dumps(self.store.gmail_state()))
        self.assertEqual(self.store.gmail_state()['runs'][0]['status'],'failed')

    def test_migration_v5_retains_records_and_disables_new_connection(self):
        self.store.import_email(RAW)
        with self.store.connect() as db:
            for table in ('gmail_items','gmail_runs','gmail_settings'): db.execute('DROP TABLE '+table)
            db.execute('PRAGMA user_version=5')
        store=Store(self.store.directory)
        self.assertEqual(len(store.email_state()['messages']),1)
        self.assertFalse(store.gmail_state()['connected'])
        with store.connect() as db: self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],6)


class GmailBoundaries(unittest.TestCase):
    @unittest.skipUnless(dependencies_available(), 'Optional Gmail SDKs are not installed; run the optional dependency CI/laptop check.')
    def test_installed_sdk_configuration_and_vault_round_trip_without_network(self):
        import inspect
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.oauth2.credentials import Credentials
        flow = InstalledAppFlow.from_client_config(config(), scopes=[SCOPE], autogenerate_code_verifier=True)
        self.assertEqual(flow.client_type, 'installed')
        parameters = inspect.signature(flow.run_local_server).parameters
        for name in ('bind_addr', 'timeout_seconds', 'authorization_prompt_message'):
            self.assertIn(name, parameters)
        credentials = Credentials(token='SYNTHETIC_TOKEN', refresh_token='SYNTHETIC_REFRESH',
            token_uri='https://oauth2.googleapis.com/token', client_id='synthetic',
            client_secret='SYNTHETIC_CLIENT', scopes=[SCOPE])
        secrets = {}
        vault = Vault.__new__(Vault)
        vault.backend = SimpleNamespace(set_password=lambda service,key,value:secrets.update({key:value}),
                                        get_password=lambda service,key:secrets.get(key))
        vault.save('synthetic', credentials)
        client = Client.from_vault(vault, 'synthetic')
        try:
            self.assertEqual(client.credentials.refresh_token, 'SYNTHETIC_REFRESH')
            self.assertEqual(client.credentials.scopes, [SCOPE])
        finally:
            client.close()

    def test_official_desktop_endpoints_and_private_file_only(self):
        self.assertEqual(checked_client_config(config()),config())
        for value in ({'web':config()['installed']},{'installed':{**config()['installed'],'token_uri':'https://evil.invalid/token'}}):
            with self.assertRaises(GmailError): checked_client_config(value)
        with self.assertRaises(GmailError): load_client_config(Path(__file__).resolve().parent/'credentials.json')

    def test_vault_refuses_plaintext_backend_and_redacts_backend_errors(self):
        module=ModuleType('keyring'); module.get_keyring=lambda:SimpleNamespace()
        with patch.dict('sys.modules',{'keyring':module}):
            with self.assertRaises(GmailError): Vault()
        vault=Vault.__new__(Vault); vault.backend=SimpleNamespace(get_password=Mock(side_effect=RuntimeError('PRIVATE_SECRET')))
        with self.assertRaises(GmailError) as exc: vault.load('key')
        self.assertNotIn('PRIVATE_SECRET',str(exc.exception))

    def test_http_is_fixed_host_get_only_bounded_and_no_redirects(self):
        client=Client.__new__(Client); response=Mock(); response.status_code=200
        response.iter_content.return_value=[b'{"messages":[]}']; response.__enter__=Mock(return_value=response); response.__exit__=Mock(return_value=False)
        client.session=Mock(); client.session.get.return_value=response
        self.assertEqual(client.get('messages'),{'messages':[]})
        args,kwargs=client.session.get.call_args
        self.assertEqual(args[0],API+'messages'); self.assertFalse(kwargs['allow_redirects']); self.assertTrue(kwargs['stream'])
        client.session.get.reset_mock()
        with self.assertRaises(GmailError): client.get('https://evil.invalid')
        client.session.get.assert_not_called()
        response.iter_content.return_value=[b'x'*(MAX_RESPONSE+1)]
        with self.assertRaises(GmailError): client.get('messages')
        response.status_code=429
        with self.assertRaises(GmailError) as exc: client.get('messages')
        self.assertIn('backoff',str(exc.exception))

    def test_oauth_library_flow_and_secure_save_with_imports_left_off(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); file=root/'client.json'; file.write_text(json.dumps(config()))
            store=Store(root/'private'); vault=FakeVault(); client=FakeClient()
            credentials=SimpleNamespace(granted_scopes=[SCOPE])
            flow=Mock(); flow.run_local_server.return_value=credentials
            flowtype=Mock(); flowtype.from_client_config.return_value=flow
            module=ModuleType('google_auth_oauthlib.flow'); module.InstalledAppFlow=flowtype
            parent=ModuleType('google_auth_oauthlib'); parent.flow=module
            with patch.dict('sys.modules',{'google_auth_oauthlib':parent,'google_auth_oauthlib.flow':module}), patch('jobagent.gmail.Vault',return_value=vault), patch('jobagent.gmail.Client',return_value=client):
                connect(store,file)
            kwargs=flowtype.from_client_config.call_args.kwargs
            self.assertEqual(kwargs['scopes'],[SCOPE]); self.assertTrue(kwargs['autogenerate_code_verifier'])
            kwargs=flow.run_local_server.call_args.kwargs
            self.assertEqual(kwargs['host'],'127.0.0.1'); self.assertEqual(kwargs['port'],0)
            self.assertEqual(kwargs['authorization_prompt_message'],''); self.assertGreater(kwargs['timeout_seconds'],0)
            self.assertTrue(store.gmail_state()['connected']); self.assertFalse(store.gmail_state()['config']['enabled'])
            self.assertEqual(store.email_state()['messages'],[])


if __name__=='__main__': unittest.main()
