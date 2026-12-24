# Read-only Gmail integration: design and prerequisites

Status: **connector implemented; live owner acceptance pending; disabled by default**. See [GMAIL_SETUP.md](GMAIL_SETUP.md) for local setup. The working email path is selected `.eml` import or the opt-in private-folder watcher; see [EMAIL_INTAKE.md](EMAIL_INTAKE.md). Connecting Gmail to ChatGPT does not install credentials into the local Python application. No Gmail access was exercised for this design review.

## What is needed on the owner's laptop

1. A Google account with Gmail and an owner-controlled Google Cloud project with the Gmail API enabled.
2. A configured OAuth consent screen and a **Desktop app** OAuth client. A personal account generally needs an External audience with the owner added as a test user during testing. Review Google's current console instructions when implementing; do not publish credentials to this repository or paste them into chat.
3. An explicit browser consent flow for read-only access, using Google's established Python OAuth client libraries rather than custom authentication code. This is an optional dependency increment; current offline features stay standard-library-only.
4. An available, tested OS credential store for refresh/access tokens, with revocation/disconnect and redacted failures. Do not copy a quickstart's working-directory `token.json` approach into the application. Keep even the downloaded desktop client configuration outside Git, logs, and support bundles. Reject insecure storage rather than silently falling back to plaintext token files.
5. Owner-selected Gmail labels or search/date bounds, a bounded initial import, a visible preview/count, and an explicit enable control before periodic synchronization starts. A label/search filters what the app requests; it does **not** narrow the Google OAuth grant to those messages.

The connector implements bounded one-page imports with explicit enablement and saved status/counts rather than a separate preview-count operation. These prerequisites are needed only to enable optional live Gmail. Never upload credentials into a development conversation.

## Permission boundary

Use `https://www.googleapis.com/auth/gmail.readonly` only if full-message reading is needed for the existing MIME parser. Google classifies this as a **restricted** scope. It grants mailbox-wide read capability, so the consent explanation must make that clear. `gmail.metadata` cannot supply the bodies required for job-alert parsing. Do not request send, compose, modify, or full-mailbox permissions. Applicable verification and data-use obligations need review before distributing an OAuth-enabled integration; publishing source alone does not complete that review.

## Acceptance coverage and remaining owner checks

- Test the OAuth callback/state and library-supported protections, cancellation, denied consent, expired/revoked access, account changes, and fail-closed credential storage with synthetic responses first.
- Keep provider message IDs plus account identity for checkpoint/idempotency; retain existing content-digest checks without silently dropping changed messages. Bound pagination, response bytes, timeouts and frequency, and implement retry/backoff without logging tokens or message bodies.
- Feed fetched authorized MIME messages into the existing private proposal queue. Never fetch linked pages merely because a message contains a URL; never auto-apply a status update or send a reply.
- Record redacted connection/sync/review events and show pending proposals and sync errors. Persist checkpoints only after accepted local intake. Disconnect stops scheduling and removes local credentials; retained private messages need an explicit owner-controlled deletion policy.
- Run local socket/browser/keyring tests on Ubuntu and the second laptop before enabling any real account. A unit-test pass cannot establish that a desktop consent callback or keyring works.

## Official references

Reviewed 2026-12-23; recheck at implementation time:

- [Google's Gmail Python quickstart](https://developers.google.com/workspace/gmail/api/quickstart/python): Cloud project, enabling the API, desktop OAuth client and recommended libraries. Its simplified sample is for testing.
- [Gmail authorization scopes](https://developers.google.com/workspace/gmail/api/auth/scopes): read-only and metadata scope capabilities/classification.
- [OAuth for desktop apps](https://developers.google.com/identity/protocols/oauth2/native-app): installed-app browser consent and library guidance.
