# Copyable development continuation prompt

For a standalone account-transfer guide, use [Personal-account handoff](PERSONAL_ACCOUNT_HANDOFF.md). It includes a self-contained continuation prompt, operational lessons, private-data boundaries, and remaining priorities.

This file is project context, not applicant data. It can be used in a new development session or by another developer if the original chat/account is unavailable. Read [PROJECT_STATUS.md](../PROJECT_STATUS.md), [PLAN.md](../PLAN.md) and the relevant guides too; verify the actual checkout and test results rather than assuming every note is current.

```text
Continue Job-Application-Agent, a local personal job-search manager:
https://github.com/sparaj333/Job-Application-Agent

Inspect the actual directory, applicable AGENTS.md files, Git status, README,
PROJECT_STATUS.md, PLAN.md and docs/LOCAL_CHECK.md. Preserve existing work.
On the original HP development workspace, source may be at ~/Job-Application-Agent
and a separate publication checkout at dist/github-upload-8g1ddu4q. Inspect both
before Git actions; ordinary clones may not use that layout. Preserve user work.
The code repository is public; private applicant data, emails, credentials,
documents and diagnostic logs must never be committed or packaged.

Current usability focus: job-alert extraction. Read docs/ALERT_REVIEW_GUIDE.md.
Supported digest/link forms now extract source IDs separately from employer
requisitions. Explicit original-byte reprocessing replaces pending proposals
only, keeps superseded history, and protects reviewed decisions. Expanded
Chromium/Firefox acceptance passed in run 51941358857 and found/fixed stale
Opportunities after fast discovery. No private original was inspected; never
claim every real email format works or fabricate missing links/IDs.

Runtime: Python 3.10+ / SQLite / plain HTML-CSS-JavaScript, one local user,
127.0.0.1:8765 only. Core features need no third-party Python dependencies.
Optional read-only Gmail needs requirements-gmail.txt in a virtual environment
and a supported native OS keyring. No OpenAI/ChatGPT runtime, model API key,
Docker, cloud backend or ChatGPT subscription is required by this version.
Keep it suitable for an older Ubuntu laptop with about 6 GB RAM.

For the Gmail-enabled HP installation, start from its project directory:
.venv/bin/python start.py
Use .venv/bin/python start.py --check for a logged test run, or
.venv/bin/python -m unittest discover -s tests -v directly.
A core-only checkout can run with python3 start.py. Restart the old server
with Ctrl+C first, then reload the browser. Scheduling pauses when the app or
laptop stops/sleeps. Closing the chat does not stop the local app.

Implemented:
- Verified applicant facts with private evidence, explicit identity/shareability,
  four screening classes, mandatory/preferred separation, explicit authorization
  date or evidence-backed no-expiry record, manual listing eligibility review.
- Direct opt-in Remotive, Greenhouse, global Lever and Ashby public feeds.
  Nearby cards: LG Electronics, Redwood Credit Union, Atomic Machines, Form Energy.
  ANYbotics is a separate other-locations choice. Source/technical-term buttons
  edit the form until saved; existing interests and settings are preserved.
  Fixed GET hosts, six-source/8 MB/1,000-row limits, persisted 6-hour minimum
  source cooldown, no redirects or applicant data in outbound requests.
  Ashby imports explicitly listed jobs only and checks hosted board/job URLs.
- Local title/location/profile-fact suggestions; exact evidence screening is
  separate. Career-title priority retains stretch jobs. Location preferences
  can match place words in titles; remote/hybrid preference uses location text.
- Selected .eml intake, optional private-folder watcher, optional Gmail OAuth.
  Gmail uses selected search/date, bounded batches, provider-account IDs,
  local proposal review, cooldown/backoff, safe disconnect and cancellation.
  Dependency preflight precedes claims; only the exact legacy missing-SDK,
  zero-count finished failure can retry after successful readiness.
- Email proposal re-analysis uses saved text only on pending unknown events.
  Supported one-role employer notices and match summaries yield unverified
  title/employer/requisition/location/pay when explicit. Multiple/conflicting
  blocks stay unresolved. Reviewed proposals and existing fields are preserved.
  Tracking links are not decoded/fetched; no missing job URL is invented.
  Recipient names/background claims never become verified applicant facts.
- Local resume/letter templates and screening answers from verified/shareable
  facts, immutable revisions, stale-source checks, revision-bound local approval,
  Word/Markdown export, and a guarded manual original-listing/checklist handoff.
  Recorded submissions block another handoff; viewing one never sends data.
- Evidence-backed manual application tracking; duplicate/expiry guards, private
  audit history, local follow-up tasks, daily reports and optional saved snapshots.
- Setup guide, private startup/error transcripts, source-only packaging allowlist,
  GitHub Actions on Python 3.10 core and 3.12 with optional Gmail SDKs, local HTTP
  tests required in CI. Tests use synthetic records and mocked remote providers.

SQLite schema is 6; migrations preserve prior records. Default private data:
~/.local/share/job-agent (or XDG_DATA_HOME/--data-dir override).
Launcher logs: ~/.local/state/job-agent/logs.
Gmail tokens: native OS keyring; desktop client JSON stays privately outside Git.
GitHub transfers source/docs, not the database, logs or credential store.
A second laptop needs its own setup and Gmail authorization; database sync is
not implemented. SQLite is permission-restricted but unencrypted.

Owner has reported working browser/localhost checks, native Gmail connection,
filtered email imports and substantially expanded direct-source intake. These
reports do not establish every provider's ongoing availability or every UI path.
Latest code hosted validation: run 51554215437 passed both CI jobs at
94bdc44ba10094089118e905904cb109058f13f4. Inspect newer runs before work.
Local focused checks: ten Ashby, 31 prior discovery and ten title-matching tests
passed; protected discovery route passed in-memory with real-socket variant
blocked in the sandbox. The owner previously reported 144/144 laptop tests.
Word visual layout, end-to-end personal draft acceptance, token renewal,
backup/restore, cross-device data transfer and broader load/browser checks remain.

Known gaps: exact qualification matching, no tested private backup/restore
utility, no database synchronization, no OS startup service, no daily best-jobs
shortlist or rich pay/commute preferences, basic email/digest templates, limited
provider catalog, no PDF export or AI generation, no automatic submission or
employer messaging. Do not turn plans into implemented capabilities.
Gmail External/Testing refresh-token expiry requires a renewal/reconnect plan;
review current Google documentation rather than silently changing app audience.

Reliability increments implemented 2026-12-25: private SQLite snapshot/verify/
new-workspace-only restore CLI, synthetic discovery-to-reviewed-Word/manual-
tracking workflow, saved source/Gmail health with actionable refresh errors,
and an explainable daily shortlist with pay/arrangement/commute preferences.
Read docs/BACKUP_RECOVERY.md and docs/RELEASE_ACCEPTANCE.md. Backups contain
private data and are NOT encrypted; never include them in Git or chat. Restores
start with automation off, Gmail disconnected and approvals requiring review.
Objective Chromium/Firefox, mobile, actual LibreOffice rendering/pagination
and synthetic recovery acceptance have now passed; see docs/ACCEPTANCE_RESULTS.md
and run 51882041352. No owner records were used. Next work is optional
target-desktop review or targeted source/email/layout improvements. Never read/reset real applicant storage
without the owner's specific authorization. No real submissions in development.
Optional later work: OS startup, PDF/layout polish, reviewed sources/adapters,
and additional digest formats. No need to finish every parser before useful triage.

Keep immigration/authorization information private; EAD is not proof of export-
control U.S.-person status. Never invent qualifications or legal answers.
Use permitted public sources/workflows; no CAPTCHA/access-control bypass.
All external submissions/messages require separate explicit destination/content
approval and a documented permitted method. They remain disabled in this version.

Make each increment concrete: implement, run meaningful checks/fix failures,
update docs/source allowlist, commit, then continue with independent authorized
work. Report local versus remote publication accurately. Do not overwrite user work.

My next task: implement and test private backup/restore first, then validate one
reviewed draft workflow and build the daily shortlist. Preserve all existing data.
```
