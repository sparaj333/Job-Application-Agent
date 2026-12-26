"""Opt-in, read-only Gmail intake. Optional OAuth/keyring libraries load lazily."""
import argparse
import base64
import binascii
from datetime import date, datetime, time, timezone
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import threading
import time as clock
import uuid

from .mail_intake import MAX_EMAIL_BYTES

SCOPE = 'https://www.googleapis.com/auth/gmail.readonly'
API = 'https://gmail.googleapis.com/gmail/v1/users/me/'
DEFAULT_SETTINGS = {'enabled':False, 'scheduled':False, 'query':'', 'since':'',
                    'interval_minutes':30, 'read_consent':False}
PAGE_SIZE = 20
MAX_RESPONSE = 1_500_000
MISSING_DEPENDENCIES = 'Install the optional Gmail dependencies in a virtual environment first.'
REAUTH_REQUIRED = 'Gmail authorization expired or was revoked. Pause imports, disconnect locally, then run the local Gmail connect command and review consent again. No messages were sent.'


class GmailError(ValueError):
    """Only fixed, privacy-safe messages belong in this exception."""


class Cancelled(Exception):
    pass


def dependencies_available():
    return all(importlib.util.find_spec(name) is not None for name in ('google_auth_oauthlib','keyring','requests'))


def check_dependencies():
    """Verify imports before claiming a request slot; no credentials or network."""
    try:
        import keyring
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import AuthorizedSession
    except ImportError:
        raise GmailError(MISSING_DEPENDENCIES) from None


def validate_settings(raw):
    from .store import boolean, day, text
    interval = raw.get('interval_minutes',30)
    if isinstance(interval,bool) or interval not in (15,30,60,120):
        raise ValueError('Choose a Gmail interval of 15, 30, 60, or 120 minutes.')
    result = {name:boolean(raw.get(name,False)) for name in ('enabled','scheduled','read_consent')}
    result.update(query=text(raw.get('query',''),500), since=day(raw.get('since','')), interval_minutes=interval)
    if result['since'] and date.fromisoformat(result['since']) > datetime.now(timezone.utc).date():
        raise ValueError('Choose a Gmail start date no later than today (UTC).')
    if result['enabled'] and not (result['query'] and result['since'] and result['read_consent']):
        raise ValueError('Set a Gmail search, a start date, and acknowledge mailbox-wide read permission before enabling imports.')
    return result


def checked_client_config(value):
    if not isinstance(value,dict) or not isinstance(value.get('installed'),dict) or 'web' in value:
        raise GmailError('Choose a Google Desktop app OAuth client configuration.')
    config=value['installed']
    if config.get('auth_uri') not in ('https://accounts.google.com/o/oauth2/auth','https://accounts.google.com/o/oauth2/v2/auth') or config.get('token_uri') != 'https://oauth2.googleapis.com/token':
        raise GmailError('OAuth configuration must use the official Google authorization and token endpoints.')
    if not all(isinstance(config.get(k),str) and 0<len(config[k])<2000 for k in ('client_id','client_secret')):
        raise GmailError('The Google Desktop app client configuration is incomplete.')
    return {'installed':{key:config[key] for key in ('auth_uri','token_uri','client_id','client_secret')}}


def load_client_config(filename):
    path=Path(filename).expanduser()
    if path.is_symlink():
        raise GmailError('Choose a regular OAuth client file outside the project and Git repositories.')
    path=path.resolve()
    project=Path(__file__).resolve().parent.parent
    if path == project or project in path.parents or any((p/'.git').is_file() or (p/'.git'/'HEAD').is_file() for p in path.parents):
        raise GmailError('Keep the OAuth client file outside the project and all Git repositories.')
    try:
        fd=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_NONBLOCK',0))
        with os.fdopen(fd,'rb') as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise GmailError('Choose a regular Google OAuth client JSON file.')
            data=source.read(32_001)
        if len(data)>32_000:
            raise GmailError('The OAuth client file is too large.')
        return checked_client_config(json.loads(data))
    except (OSError,UnicodeError,json.JSONDecodeError):
        raise GmailError('The OAuth client file could not be read as Google Desktop app JSON.') from None


class Vault:
    """Reject fallback, plaintext, null, and unreviewed third-party backends."""
    SERVICE='Job-Application-Agent.Gmail'
    TRUSTED={('keyring.backends.SecretService','Keyring'),('keyring.backends.macOS','Keyring'),
             ('keyring.backends.Windows','WinVaultKeyring')}

    def __init__(self):
        try:
            import keyring
            backend=keyring.get_keyring()
            if (type(backend).__module__,type(backend).__name__) not in self.TRUSTED:
                raise GmailError('A supported OS credential store is required; plaintext, fallback, and chained keyrings are refused.')
            self.backend=backend
        except ImportError:
            raise GmailError(MISSING_DEPENDENCIES) from None
        except GmailError:
            raise
        except Exception:
            raise GmailError('The OS credential store is unavailable. Unlock it locally and retry.') from None

    def load(self,key):
        try:
            value=self.backend.get_password(self.SERVICE,key)
            if not value or len(value)>32_000:
                raise ValueError()
            result=json.loads(value)
            if not isinstance(result,dict) or result.get('token_uri')!='https://oauth2.googleapis.com/token' or set(result.get('scopes',[]))!={SCOPE}:
                raise ValueError()
            return result
        except Exception:
            raise GmailError('Stored Gmail authorization is unavailable or invalid. Disconnect and reconnect locally.') from None

    def save(self,key,credentials):
        try:
            value=credentials.to_json()
            if len(value)>32_000 or not credentials.refresh_token:
                raise ValueError()
            self.backend.set_password(self.SERVICE,key,value)
            if self.backend.get_password(self.SERVICE,key)!=value:
                raise ValueError()
        except Exception:
            raise GmailError('Gmail authorization could not be saved in the OS credential store. Imports remain stopped.') from None

    def delete(self,key):
        if not key:
            return
        try:
            if self.backend.get_password(self.SERVICE,key) is not None:
                self.backend.delete_password(self.SERVICE,key)
            if self.backend.get_password(self.SERVICE,key) is not None:
                raise ValueError()
        except Exception:
            raise GmailError('Imports are paused, but local credential removal failed. Unlock the OS keyring and retry; manage the grant in your Google account.') from None


class Client:
    def __init__(self,credentials):
        try:
            from google.auth.transport.requests import AuthorizedSession
            self.session=AuthorizedSession(credentials,refresh_timeout=15,max_refresh_attempts=1)
            self.credentials=credentials
        except ImportError:
            raise GmailError(MISSING_DEPENDENCIES) from None

    @classmethod
    def from_vault(cls,vault,key):
        try:
            from google.oauth2.credentials import Credentials
            return cls(Credentials.from_authorized_user_info(vault.load(key),scopes=[SCOPE]))
        except GmailError:
            raise
        except Exception:
            raise GmailError('Stored Gmail authorization could not be loaded. Reconnect locally.') from None

    def get(self,path,params=None):
        if not re.fullmatch(r'profile|messages(?:/[A-Za-z0-9_-]{1,200})?',path):
            raise GmailError('Unsupported Gmail read operation.')
        try:
            start=clock.monotonic()
            with self.session.get(API+path,params=params or {},timeout=(10,15),max_allowed_time=30,
                                  stream=True,allow_redirects=False) as response:
                if response.status_code == 401:
                    raise GmailError(REAUTH_REQUIRED)
                if response.status_code == 403:
                    raise GmailError('Gmail denied read access. Check API/consent settings or reconnect locally.')
                if response.status_code==429 or response.status_code>=500:
                    raise GmailError('Gmail is temporarily unavailable or rate-limited. A later check will retry with backoff.')
                if response.status_code!=200:
                    raise GmailError('Gmail did not accept the request. Check the filter or reconnect; request details are omitted.')
                chunks=[]; size=0
                for chunk in response.iter_content(16_384):
                    size+=len(chunk)
                    if size>MAX_RESPONSE or clock.monotonic()-start>45:
                        raise GmailError('Gmail response exceeded the bounded intake limit.')
                    chunks.append(chunk)
                result=json.loads(b''.join(chunks))
                if not isinstance(result,dict):
                    raise ValueError()
                return result
        except GmailError:
            raise
        except Exception as exc:
            # Never expose refresh responses, tokens, or provider error bodies.
            try:
                from google.auth.exceptions import RefreshError
            except ImportError:
                RefreshError = ()
            if isinstance(exc, RefreshError):
                if getattr(exc, 'retryable', False):
                    raise GmailError('Gmail authorization refresh is temporarily unavailable. Wait for the next allowed check; saved credentials and provider backoff are retained.') from None
                raise GmailError(REAUTH_REQUIRED) from None
            raise GmailError('Gmail could not be read. Check network access, consent, and the local credential store; private provider details are omitted.') from None

    def close(self):
        self.session.close()


def account_from_profile(value):
    account=value.get('emailAddress','')
    if not isinstance(account,str) or len(account)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',account):
        raise GmailError('Gmail did not return a usable account identity.')
    return account.casefold()


class GmailService:
    def __init__(self,store,client_factory=None,vault_factory=None,preflight=None):
        self.store=store
        self.client_factory=client_factory or Client.from_vault
        self.vault_factory=vault_factory or Vault
        self.preflight=preflight or check_dependencies
        self.lock=threading.Lock(); self.stop_event=threading.Event(); self.thread=None

    def start(self):
        self.thread=threading.Thread(target=self._loop,daemon=True,name='gmail-scheduler'); self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread: self.thread.join(timeout=1)

    def _loop(self):
        while not self.stop_event.is_set():
            try:
                row=self.store.gmail_private()
                from .store import now
                if row['connected'] and row['config']['enabled'] and row['config']['scheduled'] and row['next_due']<=now():
                    self.trigger()
            except Exception:
                # Details remain in private, redacted database run records.
                pass
            self.stop_event.wait(60)

    def trigger(self):
        if not self.lock.acquire(blocking=False):
            return {'started':False,'message':'A Gmail check is already running.'}
        try:
            try:
                self.preflight()
            except GmailError:
                self.store.record_access('gmail_dependency_preflight_failed')
                raise
            claim=self.store.claim_gmail(readiness_checked=True)
            threading.Thread(target=self._run,args=(claim,),daemon=True,name='gmail-reader').start()
        except Exception:
            self.lock.release(); raise
        return {'started':True,'message':'Reading at most 20 selected Gmail messages into private review.'}

    def run_once(self):
        if not self.lock.acquire(blocking=False):
            raise ValueError('A Gmail check is already running.')
        try:
            try:
                self.preflight()
            except GmailError:
                self.store.record_access('gmail_dependency_preflight_failed')
                raise
            claim=self.store.claim_gmail(readiness_checked=True)
        except Exception:
            self.lock.release(); raise
        return self._run(claim)

    def _active(self,claim):
        if self.stop_event.is_set() or not self.store.gmail_active(claim):
            raise Cancelled()

    def _run(self,claim):
        counts={'imported':0,'existing':0,'skipped':0,'filtered':0}; error=''; cursor=''; client=None
        try:
            self._active(claim)
            vault=self.vault_factory(); client=self.client_factory(vault,claim['credential_key'])
            if account_from_profile(client.get('profile'))!=claim['account']:
                raise GmailError('The authorized Gmail account differs from this workspace connection. Disconnect and reconnect.')
            self._active(claim)
            since_ms=int(datetime.combine(date.fromisoformat(claim['config']['since']),time.min,timezone.utc).timestamp()*1000)
            query=f"({claim['config']['query']}) after:{since_ms//1000-1} before:{claim['upper_ms']//1000+1}"
            params={'q':query,'maxResults':PAGE_SIZE,'includeSpamTrash':False}
            if claim['cursor']: params['pageToken']=claim['cursor']
            page=client.get('messages',params)
            rows=page.get('messages',[]); cursor=page.get('nextPageToken','')
            if not isinstance(rows,list) or len(rows)>PAGE_SIZE or not isinstance(cursor,str) or len(cursor)>2048 or (cursor and cursor==claim['cursor']):
                raise GmailError('Gmail returned an unsupported message page. Saved imports are retained.')
            started=clock.monotonic()
            for item in rows:
                self._active(claim)
                if clock.monotonic()-started>180:
                    raise GmailError('Gmail batch time limit reached; a later check will resume safely.')
                external_id=item.get('id','') if isinstance(item,dict) else ''
                if not isinstance(external_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,200}',external_id):
                    raise GmailError('Gmail returned an invalid message reference.')
                if self.store.gmail_seen(claim['account'],external_id):
                    counts['existing']+=1; continue
                metadata=client.get('messages/'+external_id,{'format':'metadata','fields':'id,internalDate,sizeEstimate'})
                if metadata.get('id') != external_id:
                    raise GmailError('Gmail returned mismatched message metadata.')
                timestamp=int(metadata['internalDate']); size=int(metadata['sizeEstimate'])
                if timestamp<since_ms or timestamp>claim['upper_ms']:
                    counts['filtered']+=1; continue
                if size<0:
                    raise GmailError('Gmail returned invalid message size metadata.')
                self._active(claim)
                if size>MAX_EMAIL_BYTES:
                    counts[self.store.accept_gmail_item(claim,external_id)]+=1; continue
                content=client.get('messages/'+external_id,{'format':'raw','fields':'id,raw'})
                if content.get('id') != external_id:
                    raise GmailError('Gmail returned a mismatched message body.')
                encoded=content.get('raw')
                if not isinstance(encoded,str) or len(encoded)>4*((MAX_EMAIL_BYTES+2)//3):
                    raise GmailError('Gmail message data exceeded the allowed intake size or was malformed.')
                try:
                    raw=base64.b64decode(encoded+'='*(-len(encoded)%4),altchars=b'-_',validate=True)
                except (ValueError,binascii.Error):
                    raise GmailError('Gmail returned malformed message data; this page will be retried.') from None
                if len(raw)>MAX_EMAIL_BYTES:
                    counts[self.store.accept_gmail_item(claim,external_id)]+=1; continue
                counts[self.store.accept_gmail_item(claim,external_id,raw)]+=1
            self._active(claim)
            self.store.save_gmail_credentials(claim,lambda:vault.save(claim['credential_key'],client.credentials))
        except Cancelled:
            error="Gmail check was interrupted or cancelled; this page has not been advanced."
            return counts
        except GmailError as exc:
            error=str(exc)
        except Exception:
            error='Gmail intake stopped after a local or malformed-response error. Saved proposals remain; this page will be retried.'
        finally:
            try:
                if client:
                    client.close()
            finally:
                try:
                    self.store.finish_gmail(claim,counts,error,cursor)
                finally:
                    self.lock.release()
        return counts

    def disconnect(self):
        key=self.store.gmail_pause_for_disconnect()
        if key:
            self.vault_factory().delete(key)
        self.store.gmail_disconnected(key)
        return {'disconnected':True,'message':'Local credentials removed. Imported proposals are retained. Manage the separate Google account grant in your Google account.'}


def connect(store,filename):
    if store.gmail_private()['connected']:
        raise GmailError('Disconnect the existing Gmail connection first.')
    config=load_client_config(filename)
    vault=Vault()  # Fail before opening consent if secure storage is unavailable.
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        flow=InstalledAppFlow.from_client_config(config,scopes=[SCOPE],autogenerate_code_verifier=True)
        print('A Google consent page will open. This grants mailbox-wide read-only access; imports stay off until you configure and enable them in the dashboard.',flush=True)
        credentials=flow.run_local_server(host='127.0.0.1',bind_addr='127.0.0.1',port=0,
            authorization_prompt_message='',success_message='Gmail authorization completed. You can close this tab and return to the local dashboard.',
            open_browser=True,timeout_seconds=180,prompt='consent',access_type='offline')
        if credentials.granted_scopes and set(credentials.granted_scopes)!={SCOPE}:
            raise GmailError('Google returned unexpected permissions. Review the Google grant before reconnecting.')
        client=Client(credentials)
        try: account=account_from_profile(client.get('profile'))
        finally: client.close()
        key=uuid.uuid4().hex
        try:
            vault.save(key,credentials)
            store.gmail_connected(account,key)
        except Exception:
            vault.delete(key); raise
    except GmailError:
        raise
    except Exception:
        raise GmailError('Gmail connection did not complete. Check consent, local callback access, and the OS keyring. No credential or callback details were logged.') from None
    print('Gmail connection saved in the OS credential store. Configure the search/date and enable imports under Email inbox. No messages have been imported.',flush=True)


def main():
    parser=argparse.ArgumentParser(description='Optional owner-authorized read-only Gmail connection. Never sends mail.')
    parser.add_argument('action',choices=('connect','disconnect','check','status'))
    parser.add_argument('--client-file',help='Private Desktop OAuth client JSON outside all Git directories (connect only).')
    parser.add_argument('--data-dir',default=str(Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'job-agent'))
    args=parser.parse_args()
    from .store import Store
    try:
        store=Store(args.data_dir)
        if args.action=='connect':
            if not args.client_file: raise GmailError('Connect needs --client-file pointing to your private Google Desktop app client JSON.')
            connect(store,args.client_file)
        elif args.action=='disconnect':
            print(GmailService(store).disconnect()['message'])
        elif args.action=='check':
            print(json.dumps(GmailService(store).run_once()))
            if store.gmail_state()['last_error']:
                print(store.gmail_state()['last_error']); return 1
        else:
            state=store.gmail_state()
            print(json.dumps({key:state[key] for key in ('connected','last_attempt','last_success','next_due','last_error','counts')}))
        return 0
    except GmailError as exc:
        print(str(exc)); return 1
    except ValueError:
        # No raw exceptions, tokens, callback URLs, or account values in console.
        print('Gmail action could not complete. Check optional dependencies, private Desktop client configuration, consent, OS keyring, settings, and the dashboard status. No secrets were logged.')
        return 1
    except Exception:
        print('Gmail action stopped after a local error. No credentials or message contents were logged.')
        return 1


if __name__=='__main__':
    raise SystemExit(main())
