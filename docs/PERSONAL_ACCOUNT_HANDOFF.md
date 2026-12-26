# Continue this project from a personal account

Prepared **2026-12-25** for the owner and any future developer. This document contains project context only. It deliberately excludes applicant facts, private eligibility details, email contents, credentials, and diagnostic logs.

Repository: <https://github.com/sparaj333/Job-Application-Agent>

## What to do in your personal ChatGPT account

1. Save this document's GitHub link somewhere you control. The repository is public; its source and documentation can be read without this chat's history.
2. Open a new conversation in your personal account and paste the continuation prompt below. Ask it to read the repository before making changes. A new conversation does not automatically inherit this conversation, its files, or connected tools.
3. If that conversation cannot access GitHub, run `python3 package_source.py` in the Ubuntu project folder and attach **only** `dist/Job-Application-Agent-source.zip`. This ZIP contains reviewed source, tests, and documentation. Do not upload the whole project folder, your database, logs, or credentials.
4. To let that account publish changes, authorize your own GitHub connection if available, or use authenticated local Git. Repository reading and permission to write are separate. Never paste a password, access token, OAuth JSON, or credential-store contents into chat.

The local application requires **no ChatGPT subscription, OpenAI API key, or AI model**. Changing ChatGPT accounts does not remove the installed application or its database. Access to school-managed chat history and tools depends on the institution; this document does not assume continued access. This file also does not transfer private records between computers.

## Current practical limitation — job-alert extraction

Controlled acceptance passed, but the owner reported real alerts missing IDs/links. The 2026-12-26 increment addresses known digest/link shapes and explicit original-file reprocessing; see [the alert guide](ALERT_REVIEW_GUIDE.md). Expanded Chromium/Firefox original-file reprocessing and reviewed-job creation passed in run 51941358857; it also exposed/fixed a fast-search refresh bug. Keep distinguishing fixture success from a verified private original. Do not mark all email formats complete or read private mailbox/database contents without specific authorization. Source posting IDs and employer requisitions are separate. Reviewed decisions are protected; opaque tracking and absent hyperlinks cannot be reconstructed.

## Copyable continuation prompt

```text
Help me continue my existing Job-Application-Agent project:
https://github.com/sparaj333/Job-Application-Agent

Read docs/PERSONAL_ACCOUNT_HANDOFF.md, README.md, PROJECT_STATUS.md,
PLAN.md, docs/HANDOFF_PROMPT.md and applicable AGENTS.md instructions.
Inspect the actual code, Git status and available tools before editing.
Preserve existing work. Report honestly if you cannot access files or GitHub.
Treat documentation as a snapshot and verify current behavior against code.

The goal is a local job-search assistant that automatically discovers realistic
technical jobs, compares them with verified applicant facts, prepares truthful
materials for review, and tracks applications. It is not limited to Gmail.
Use lightweight Python 3.10+, SQLite and plain browser assets for an older
Ubuntu laptop with about 6 GB RAM. No Docker or required hosted AI service.
The local dashboard is http://127.0.0.1:8765.

Implemented: opt-in Remotive and employer Greenhouse/Lever/Ashby public feeds;
manual jobs; verified profile and four-way qualification/eligibility screening;
reviewed .eml and optional read-only Gmail proposals; deterministic verified-fact
resume/letter and screening-answer drafts; revision-bound approvals; Word and
Markdown exports; guarded manual application handoff; manual tracking; local
reminders, daily reports/snapshots, audit records and private diagnostic logs.
Gmail and direct discovery have worked on the owner's laptop, but broader
acceptance and failure recovery remain. No automatic employer communication
or application submission exists. Never enable either during development.

The repository is PUBLIC. Publish only reviewed source/tests/docs using the
package_source.py allowlist. Never commit applicant data, email bodies, private
eligibility details, credentials, generated documents or diagnostic logs.
Do not read private records merely to understand the software. Never invent
qualifications, legal answers or applicant information. Authorization to work
does not establish export-control U.S.-person status. Keep unresolved eligibility
questions private and pending review. Use authorized APIs/permitted workflows;
never bypass login restrictions, CAPTCHAs, anti-bot protections or source rules.
Application submission and employer communication always require explicit
owner approval and a permitted method; do not add live operations implicitly.

On my existing Gmail-enabled HP installation, Ubuntu terminal commands are:
cd ~/Job-Application-Agent
.venv/bin/python start.py
Stop the old process with Ctrl+C before restarting. Use the same .venv Python
for Gmail setup, startup and checks. Private data normally lives outside Git at
~/.local/share/job-agent; launcher logs at ~/.local/state/job-agent/logs.
Do not delete or reset the database, credentials, .venv, or existing checkout.
The original workspace may use a separate publication checkout under
dist/github-upload-8g1ddu4q; inspect before Git actions. Normal clones need not.

Reliability update: private snapshot/verify/new-workspace restore, synthetic
discovery-to-approved-Word/manual-tracking coverage, saved connection health,
actionable Gmail renewal errors and daily shortlist/pay/arrangement/commute
preferences are implemented. Read docs/BACKUP_RECOVERY.md and
docs/RELEASE_ACCEPTANCE.md. Real Chromium/Firefox, mobile, LibreOffice rendering/
pagination and synthetic recovery acceptance passed in hosted run 51882041352;
see docs/ACCEPTANCE_RESULTS.md. Next: optional environment-specific review or
targeted alert formats, source coverage and layout preferences.
Do not assume all listing links, descriptions or qualifications are verified.

Work incrementally: implement one bounded feature, test and fix failures,
update docs, commit reviewed source changes, and continue independent work
within my authorized scope. Preserve meaningful logs privately. Never force
push, discard unrelated work, expose the local server publicly, or claim a
test/publication succeeded without checking its result.

Start by inspecting the current repository and identifying the next unfinished
priority. Explain the proposed change in plain language, then carry it through
implementation, appropriate tests, documentation and a source-only commit.
```

## What has been built

| Area | Current behavior |
| --- | --- |
| Dashboard | Opportunities, Find jobs, Email inbox, Application drafts, Applicant profile, Reminders, Daily report, Audit log and Setup guide. Local browser interface to Python and SQLite. |
| Finding jobs | Opt-in scheduled public feeds: Remotive and configured Greenhouse, global Lever and Ashby employer boards. Listings fill automatically; manual entry is an alternative. |
| Nearby sources | Opt-in starter cards for LG Electronics, Redwood Credit Union, Atomic Machines and Form Energy; ANYbotics is a separate optional source. No account login is needed for these public adapters. |
| Matching | Locally ranks technical/entry-level suggestions. Exact normalized verified facts support qualifications; search aliases do not verify skills. Separates mandatory and preferred requirements and retains reasonable stretches. |
| Eligibility | Strong match, reasonable stretch, eligibility confirmation required, or incompatible. Private work-authorization evidence and separate listing-specific restrictions review; no legal determination. |
| Email | Selected `.eml` files, optional private-folder watcher, optional read-only Gmail. Extracts proposals for owner review; imported messages are not automatically applications or jobs. |
| Materials | Local templates using verified, explicitly shareable facts; editable versioned resume/letter and owner-confirmed screening answers. Fresh approval is required before Word/Markdown download. |
| Tracking | Guarded original-listing handoff, owner-recorded submissions, duplicate checks, deadlines/manual closure, follow-ups and local reminders. No submission or employer-message endpoint. |
| Reporting | Live daily report and opt-in private daily Markdown snapshots while running. Audit records and private startup/test transcripts. |

The original four phases were: (1) profile/database/manual intake/screening/dashboard; (2) authorized email; (3) materials and review queue; (4) permitted application assistance/tracking/follow-ups. All four now have working increments, plus direct public discovery. This is a usable local foundation, not a finished universal autonomous job-search service.

Indeed, LinkedIn, Handshake, Keysight, Sonoma County Job Link and CalJOBS are supported as manual source labels or through reviewed authorized alerts where applicable. Those labels **do not mean direct automated integrations**. New adapters require a permitted source and their own tests. There is no general-purpose web crawler.

## Where everything lives

| Item | Normal location | Published? |
| --- | --- | --- |
| Source and documentation | `~/Job-Application-Agent` and the GitHub repository | Reviewed allowlist only |
| Profile, jobs, email previews, reviews, audit and report snapshots | `~/.local/share/job-agent/jobs.sqlite3` | No |
| Launcher/test logs | `~/.local/state/job-agent/logs/` | No |
| Optional Google Desktop client configuration | Example: `~/.config/job-agent/google-desktop-client.json` | No |
| Gmail access/refresh credentials | Supported native OS credential store | No |
| Downloaded resumes/letters and personal evidence | Owner-controlled private locations | No |
| Clean source ZIP | `dist/Job-Application-Agent-source.zip` | Safe source distribution after allowlist review |

XDG variables and an explicit `--data-dir` can change defaults. The current database schema is **6**. Private directories/files have restrictive permissions, but the SQLite database is **not encrypted**. GitHub is not a backup of private job-search records. There is no implemented encrypted backup/restore helper or database merge/synchronization service. Each laptop has independent data and Gmail authorization. Never overwrite one laptop's database with another's casually; use the implemented [private snapshot and recovery workflow](BACKUP_RECOVERY.md). Restores never overwrite existing workspaces and require renewed integration/approval review.

## Running and checking the existing HP installation

These commands go in the **Ubuntu Terminal**, not the GitHub website or a browser address bar. The existing installation already has a virtual environment; do not recreate it just to restart.

```bash
cd ~/Job-Application-Agent
.venv/bin/python start.py
```

Leave that terminal open and visit **http://127.0.0.1:8765** on that laptop. Stop with **Ctrl+C**. Restart after code changes or a reboot; refresh the browser with **Ctrl+Shift+R**. Closing ChatGPT does not stop the app. Sleeping/shutting down the laptop or stopping Python pauses scheduled discovery, email checks and reports. No operating-system autostart service is installed.

For a logged test run, stop the running server first and use:

```bash
cd ~/Job-Application-Agent
.venv/bin/python start.py --check
```

For a new Ubuntu clone, follow [GitHub and second-laptop setup](GITHUB_SETUP.md) and [Gmail setup](GMAIL_SETUP.md). The core runs with `python3 start.py` without pip packages. Optional Gmail needs a virtual environment and `requirements-gmail.txt`; Ubuntu may first require the matching `python3-venv` or `python3.12-venv` system package. Start the Gmail-enabled app with that environment's Python. Installing libraries into one interpreter does not install them into every interpreter.

## Important lessons from setup and use

- A successful Gmail connection is separate from enabling imports. Read-only OAuth grants mailbox-wide read capability; the app's saved query/date bounds limit its fetches. Do not describe it as a label-limited Google permission.
- A personal Gmail OAuth setup uses External/Testing with the owner added as a test user, a Desktop client, and Gmail API enabled in the **same** Cloud project. The Cloud project's display name does not need to match the app name. Keep downloaded configuration private. Google consent and credentials must be handled locally, not pasted into chat.
- An exact Gmail label search looks like `label:JobAgent`. A bare word searches message text. Earliest-date filtering uses receipt timestamps in UTC; older labeled messages may be intentionally excluded. See [the Gmail guide](GMAIL_SETUP.md) for current setup and renewal details.
- Gmail polling respects saved cooldowns. Repeated clicks do not force another provider request. A completed check with zero messages is different from a failed check. Library preflight now avoids spending a provider cooldown solely on missing optional libraries.
- An imported message count is not an opportunity count: one message may contain multiple jobs, a tracking update, or no recognized job links. Review proposals under Email inbox. Digest parsing remains incomplete.
- Saved-text re-analysis never recovers hidden HTML links or fetches a website. Opaque Indeed tracking links are not decoded/followed. For unsupported alerts, review the original in your normal browser and supply the actual opening link. Never substitute unsubscribe or account-management links.
- Discovery has persisted per-source cooldowns, including failures/manual runs, and a six-feed configuration limit. Public feeds have bounded result sizes. Missing listings are not proof of closure, and old saved descriptions are not automatically overwritten by repeat sightings.
- A suggestion score is not verified qualification or legal eligibility. Remote labels may still have country/state restrictions. Imported claims and recruiter assertions never become verified applicant facts automatically.
- A dashboard 401 may reflect a stale/missing local browser session; reopen the numeric local address and refresh. Keep the server terminal running. Report persistent sanitized errors; do not share private request bodies or credentials.

## Reliability and acceptance status

1. **Private backup and recovery is implemented:** consistent snapshots, checksum/schema/integrity checks, synthetic recovery coverage and private second-laptop instructions. Archives are unencrypted. Owner recovery exercises and physical power-loss testing remain separate; never reset real data for testing.
2. **Synthetic end-to-end coverage is implemented:** discovered listing → explicit source review → exact draft approval → Word XML/privacy checks → manual handoff → simulated tracking and duplicate guards. Real Chromium/Firefox workflow and LibreOffice text/page-boundary/pagination checks have also passed in hosted acceptance. Personal desktop appearance preferences remain environment-specific.
3. **Saved health and renewal guidance is implemented:** Setup guide displays local source/Gmail state without probing; revoked/expired refresh errors give safe reconnect guidance. Broader live provider/revocation acceptance remains.
4. **Daily shortlist is implemented:** transparent career, explicit USD pay, work arrangement and acceptable commute-area preferences. Eligibility remains a separate visible classification; no travel-time/hours/currency/legal assumptions.
5. Later extensions: more permitted sources and digest formats, layout/PDF, optional OS startup, encrypted backup UX, multi-device merging or consented model assistance. Automatic submissions remain disabled.

See [completed acceptance results](ACCEPTANCE_RESULTS.md), [backup/recovery](BACKUP_RECOVERY.md) and the repeatable [release acceptance](RELEASE_ACCEPTANCE.md) method. Hosted synthetic tests do not claim an owner-data restore or exact HP/Dell desktop check.

Do not invent a completion percentage. Discovery and intake are working, but quality, recovery and complete user acceptance matter more than raw listing counts.

## Evidence, architecture and development rules

Historical baseline before the reliability update: the prior code/discovery increment was `94bdc44ba10094089118e905904cb109058f13f4`; the documentation baseline before this document was `ea3c2dd2864cf792dbd7793a358bd3775542c949`. Hosted checks for those baselines succeeded (runs `51554215437` and `51556174196`). Use GitHub Actions for the latest commit's actual result. Some development sandboxes cannot bind local sockets; skipped HTTP tests there are not equivalent to passing HTTP tests. CI requires HTTP tests and covers Python 3.10 core plus Python 3.12 with optional Gmail libraries. It uses synthetic records/fake credentials and does not contact employers or read the owner's mailbox.

Owner reports established basic dashboard, direct discovery and Gmail import use. That does not verify every source, every email format, legal eligibility, document layout or recovery path. Word ZIP/XML structure has automated checks; final appearance still needs a real word processor. No Windows parity or power-loss recovery guarantee has been established.

Important files:

- `start.py`: private startup/check transcripts; `jobagent/server.py`: loopback HTTP, sessions, routes.
- `jobagent/store.py` and `screening.py`: persistence, validation, audit, screening and approval guards.
- `discovery.py`, `ashby.py`, `matching.py`: bounded public adapters and local ranking.
- `mail_intake.py`, `gmail.py`, `gmail_store.py`: private MIME proposals and optional OAuth/read-only polling.
- `materials.py`, `documents.py`, `reminders.py`: verified-fact drafts, Word output and local schedules.
- `jobagent/static/`: browser interface; `tests/`: automated coverage; `.github/workflows/checks.yml`: CI.
- `backup.py`, `shortlist.py`, `health.py` under `jobagent/`: private recovery, explained review ranking and saved-state guidance.
- `package_source.py`: explicit publication allowlist. Add new safe documentation here so future source ZIPs include it.

Keep the dashboard bound to loopback; no public hosting/tunnels, account passwords in configuration, arbitrary URL fetching, CAPTCHA bypass or employer contact. All application facts must come from owner-verified evidence. Private immigration information must never be shared externally without specific consent. Exporting a reviewed local document is not permission to submit it. Audit actions without logging sensitive payloads.

For development, inspect Git state first; implement a bounded change, run appropriate tests, fix failures, update relevant docs and commit reviewed source. Preserve unrelated work and existing records. Never force-push or use destructive reset/clean commands to make publication convenient. The original HP workspace may have an unwritable root Git marker and a separate clean publication checkout under `dist/github-upload-8g1ddu4q`; inspect rather than assuming that layout in a new clone. If terminal networking is unavailable, an authorized connected GitHub integration may publish a reviewed tree; verify remote head and CI afterward.

For deeper detail, read [current status](../PROJECT_STATUS.md), [roadmap](../PLAN.md), [local acceptance](LOCAL_CHECK.md), [discovery](DISCOVERY.md), [email](EMAIL_INTAKE.md), [drafts](APPLICATION_DRAFTS.md), and [reminders/reports](REMINDERS_REPORTS.md). Update this handoff as behavior changes. It is project continuity, not a copy of private application records or a promise of future account access.
