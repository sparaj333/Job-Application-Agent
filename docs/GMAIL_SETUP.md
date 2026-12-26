# Optional read-only Gmail setup on Ubuntu

The connector is implemented with synthetic tests. It is **off by default**; actual browser consent, credential-store access, and real-mail intake still need owner acceptance on the laptop. Existing job discovery, `.eml` intake, drafts and reports work without Gmail libraries or an account connection.

Use an **Ubuntu terminal** for commands below and your **browser** for Google Cloud/consent. Do not upload passwords, OAuth client files, tokens, private messages or raw logs to GitHub/chat.

## 1. Install optional libraries locally

From the working source folder:

```bash
cd ~/Job-Application-Agent
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-gmail.txt
```

If Ubuntu reports that `venv`/`ensurepip` is unavailable, install its system support, then repeat the commands above:

```bash
sudo apt update
sudo apt install python3-venv
```

This does not install Docker or a database server. Run the dashboard with `.venv/bin/python start.py` after stopping the old copy with Ctrl+C. Running system `python3` will not use packages installed only in this virtual environment.

The connector accepts the OS keyring's native Secret Service backend on Ubuntu, Keychain on macOS, or Windows Credential Locker. Ubuntu normally supplies GNOME Keyring in the desktop login session. Unlock the login keyring if prompted. Plaintext, null, chained and third-party fallback backends are refused; no token-file fallback exists. Other platforms remain acceptance work. If a supported native backend is not selected or unlocked, connection fails safely; do not work around that with a plaintext keyring.

## 2. Create your Google desktop client in the browser

Follow [Google's current Gmail Python quickstart](https://developers.google.com/workspace/gmail/api/quickstart/python) for the Cloud project/API/client setup, but use this application's commands below instead of copying its sample token-file code.

1. In your own Google Cloud project, enable the **Gmail API**.
2. Configure Google Auth platform branding, audience, and data access. For a personal Gmail account, use an **External** test audience and add your own account as a test user. Workspace policies may restrict available choices.
3. Request only `https://www.googleapis.com/auth/gmail.readonly`. Google classifies this as a restricted scope. It can read the mailbox; the app's filter is not a Google-enforced restriction on which messages the credential can access. No send/compose/modify scope is needed. Review Google's verification/data-use requirements before distributing an OAuth-enabled app to other users.
4. Create an OAuth client of type **Desktop app**, and download its JSON into a private folder outside every Git repository, for example `~/.config/job-agent/google-desktop-client.json`. Keep that file private and do not commit it. No file is automatically downloaded by the connector.

## 3. Connect locally, then choose what to import

In the Ubuntu terminal, use your actual private client-file path:

```bash
cd ~/Job-Application-Agent
.venv/bin/python -m jobagent.gmail connect --client-file ~/.config/job-agent/google-desktop-client.json
```

A system-browser Google consent page opens with an ephemeral loopback callback and a three-minute timeout. The established OAuth library handles state and PKCE. Never paste authorization codes into chat or a terminal. This command verifies the account identity and saves credentials in the OS keyring; it does not import any messages or enable a schedule. If the app uses `--data-dir`, pass the identical private directory to this command too.

In Gmail's browser UI, optionally create a label such as **JobAgent** and label the messages you want considered. Then open the local dashboard's **Email inbox → Read job-alert emails directly from Gmail**:

1. Set a search such as `label:JobAgent` and an earliest date (UTC). The search is sent to Google; no applicant profile is included.
2. Read/acknowledge the mailbox-wide permission explanation.
3. Enable filtered imports. Enable automatic checks only if wanted; otherwise use **Check Gmail now** after saving settings.
4. Review imported proposals in the existing email queue. A proposal cannot approve a package, submit an application, or send a reply.

Each check handles one page of at most 20 messages, with a persistent 15/30/60/120-minute cooldown. Additional pages resume on later checks, and a new scan starts when a cycle finishes. Repeating a failed page skips already recorded provider IDs and preserves earlier imports. This bounded scan is not a complete real-time mailbox mirror; high-volume mailboxes/filter changes can need multiple checks. The date bound is checked against message metadata before a raw body is fetched, even if search syntax uses OR operators. Upper dates are frozen while paginating a cycle.

Messages over 1 MB are skipped with a retained count/audit event; originals remain untouched in Gmail. Attachments are not processed. Read requests do not mark messages read, edit labels, delete mail, follow embedded links, or send anything. Filters cannot turn email contents into executable instructions. Partial failures and rate limits retain the old page and use capped backoff. Checks only run while the app/laptop is on.

## 4. Disconnect and retained data

Use **Disconnect and remove local credentials**, or:

```bash
.venv/bin/python -m jobagent.gmail disconnect
```

This cancels imports and removes local credentials. If the keyring is locked/unavailable, imports stay disabled and the UI reports that removal must be retried. It does not revoke the separate Google account grant: manage that through your Google account's third-party connections if desired. Already imported private previews/proposals, provider IDs, and audit/history remain in SQLite; there is no dedicated message-deletion UI yet. Do not enable this connector unless that retention is acceptable. Changing accounts requires an explicit disconnect/reconnect; imports remain off after a new connection.

Useful private diagnostics:

```bash
.venv/bin/python -m jobagent.gmail status
.venv/bin/python -m unittest discover -s tests -p test_gmail.py -v
```

The first command omits account identity, filters, and credentials from output. Error text is sanitized. Review dashboard history locally rather than sharing entire mail records. See [the design and limitations](GMAIL_INTEGRATION_PLAN.md) and [the laptop acceptance checklist](LOCAL_CHECK.md).


## Connected in the terminal, but dashboard says libraries are missing

The terminal connection and dashboard can run under different Python environments. If connection succeeded with `.venv/bin/python` but the dashboard says Gmail libraries are missing, stop the dashboard's existing terminal process with Ctrl+C and restart from the project folder:

```bash
cd ~/Job-Application-Agent
.venv/bin/python start.py
```

Keep that terminal open and refresh the browser with Ctrl+Shift+R. Saved credentials and settings remain; no reconnect or reinstall is needed when the virtual environment already has the dependencies. Check Gmail manually after saving the correct label/date filters.

Dependency imports are now checked before a sync slot is claimed, so a missing-library setup failure does not start a new cooldown or create a provider attempt. An older failed attempt with the exact missing-dependency error, a matching finished run, and all-zero counts can be retried after readiness succeeds. That narrowly scoped retry is audited and retains the original failed run. Successful/empty provider checks, provider access errors and rate limits keep their regular cooldown/backoff. No general reset button or database edit is needed.


## Testing-mode authorization renewal

Google documents that an External OAuth app in Testing receives refresh tokens that expire after seven days unless only basic identity scopes are requested. This connector uses Gmail read-only, so that exception does not apply. A later reconnect may be necessary even though the job database/source is intact. This is separate from any ChatGPT subscription. Review [Google's current token-expiration rules](https://developers.google.com/identity/protocols/oauth2#expiration) when diagnosing renewal; do not silently publish the Google app or change consent settings as a workaround. Clear, owner-controlled renewal/reconnect handling is planned hardening work.


## Saved health and authorization renewal guidance (2026-12-25)

Open **Setup guide → Saved connection health** for local next steps and the last saved public-source success/error/check times. Opening health does not read the OS keyring, poll Gmail, enable sources, or reset cooldowns. An enabled saved configuration is not proof the current provider connection works.

HTTP 401 or an SDK refresh failure now gives a fixed, privacy-safe expired/revoked authorization message. Pause imports, use **Disconnect and remove local credentials** under Email inbox, then reconnect from your Ubuntu terminal using the documented local Desktop client file. Review the account, label/date bounds and read consent before enabling imports again. This does not delete saved proposals, tracking or profiles. Provider errors and consent responses are never logged verbatim. HTTP 403 still calls for checking Gmail API/consent settings in the correct Cloud project; it does not prove token expiry. Do not change the Google app's audience/publication status or request broader scopes just to clear an error. Retryable SDK refresh failures instead advise waiting for the next allowed check and keep credentials/backoff; they do not request unnecessary disconnection. Existing Testing-mode renewal limits still apply.
