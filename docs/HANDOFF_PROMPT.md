# Copyable development continuation prompt

Copy the block below into a development session that has access to the project checkout. Replace the final line with the specific task you want. The prompt contains project context only; add no private applicant records or credentials.

```text
Continue development of Job-Application-Agent, a lightweight personal job-search
management application. The intended public source repository is:
https://github.com/sparaj333/Job-Application-Agent

Start by inspecting the actual working directory, applicable AGENTS.md files,
Git status, README.md, PROJECT_STATUS.md, PLAN.md, and docs/LOCAL_CHECK.md.
Use the checked-out code and current test results as evidence. Documentation
is a dated snapshot and can become stale. Preserve existing user changes.

Current stage: Phase 1, public-feed discovery increments, local email-file
intake, versioned application drafts, and local reminders/daily snapshots are implemented using Python standard library + SQLite
and plain HTML/CSS/JavaScript. Basic Word exports and the Setup guide are available. Optional read-only Gmail is implemented, off by default, and documented in
docs/GMAIL_SETUP.md; actual owner OAuth/keyring/live acceptance remains pending.
Core features have no third-party Python dependencies; Gmail needs requirements-gmail.txt.
Start Gmail-enabled dashboards with .venv/bin/python start.py. Readiness is checked
before sync claims; a guarded audited retry handles only exact legacy missing-SDK
failures with matching all-zero finished history, never provider cooldowns.
The dashboard runs on IPv4 loopback at http://127.0.0.1:8765. Start it with
python3 start.py. Run checks with python3 start.py --check or
python3 -m unittest discover -s tests -v.

Implemented: verified applicant facts with evidence, manual job intake,
explainable exact-evidence screening, four classifications, duplicate and
expiry checks, preparation-review decisions, manual application tracking,
on-demand reports, private audit/review history, and diagnostic logs.
Optional automatic discovery reads Remotive and configured employer Greenhouse/Lever/Ashby
public feeds, fills listing details, ranks suggestions locally, and supports
scheduled checks while the app is running. It is disabled until user-enabled.
See docs/DISCOVERY.md. Schema 6 adds optional Gmail state to private email proposals/settings/cache and immutable draft revisions and
preserves profile/job/review/audit/discovery records from older schemas.
Email inbox accepts selected .eml files or an opt-in local folder watcher.
It extracts text and proposals; every job creation or tracking update requires
human review. It never sends mail, reads attachments, or guesses submission dates.
See docs/EMAIL_INTAKE.md. Local resume/letter templates use verified facts
explicitly marked shareable and confirmed identity. Screening answers require
human verification, evidence/attestation, and separate eligibility-text consent.
Edits append revisions; sources/expiry changes stale approvals. Only the latest
fresh approved package downloads as Word or Markdown. No external submission is enabled. Local reminder tasks can be completed or
snoozed without changing jobs/draft approvals. An opt-in local-time schedule
saves one private daily Markdown snapshot per date while the app is running.
See docs/REMINDERS_REPORTS.md; there are no OS/cloud/email notifications.
Approved drafts include a guarded manual handoff to the original listing/checklist;
no external data is sent, and recorded applications block another handoff.
Career title priorities (including Tier I/III) sort saved suggestions locally;
this never establishes qualifications. See docs/APPLICATION_DRAFTS.md. Pending unknown employer alerts can be locally
re-analyzed from saved text with explicit single-position/requisition/sign-off
extraction. No hidden URL is invented, reviewed event changed, or job created by
re-analysis. See docs/EMAIL_INTAKE.md. Supported single-job match summaries also
extract exact visible title/company/city-state/pay; tracking URLs and recipient
background claims are not converted to job links or verified applicant facts. No real mailbox was read during development.

Not implemented: broad internet/all-employer discovery, restricted job-board
connectors, live Gmail owner acceptance, AI generation, PDF export, live
submission, employer messaging, off-device scheduling, and database sync.
Remotive, Greenhouse, global Lever, and Ashby have discovery adapters.
Ashby only accepts explicitly listed jobs with hosted URLs on the configured board.
Nearby source cards include LG, Redwood Credit Union, Atomic Machines and Form Energy;
ANYbotics is an individual other-locations choice. Source/term buttons only edit
the form until saved; existing custom interests/settings are preserved.
Starter employer cards are opt-in; title expansions suggest roles, never
establish qualifications or add applicant skills. Other source labels and
preparation approval must not be presented as working integrations or submissions.

The latest documented suite run had 170 tests: 158 passed, 11 socket-dependent HTTP tests skipped, and one
optional-SDK test skipped because Gmail packages were not installed. The preceding
144-test Word/Setup version passed all tests on the owner’s HP with no skips.
The dashboard was shown loading in an owner-provided screenshot; full browser
acceptance and native Windows remain unverified. Re-run appropriate checks
for the actual environment and report exact results, including skips.

Keep the app suitable for an older Ubuntu laptop with about 6 GB RAM.
Avoid Docker, heavy infrastructure, and unnecessary dependencies.
Never submit real applications or contact employers during development.
Preserve explicit approval requirements for future external actions.

Never fabricate applicant qualifications or infer legal screening answers.
Keep employment authorization separate from export-control status; require
explicit evidence-backed review of ambiguous eligibility restrictions.
Do not bypass platform protections or scrape restricted services.

The repository is public. Do not read or publish real applicant information,
private eligibility notes, passwords, tokens, emails, documents, databases,
logs, or credential directories. Tests and examples must be synthetic.
Default applicant storage is outside the checkout at
~/.local/share/job-agent/ (or XDG_DATA_HOME/--data-dir overrides); diagnostic
logs are at ~/.local/state/job-agent/logs/. GitHub syncs code, not that data.
Do not change or reset those records while developing.

Review the known limitations in PROJECT_STATUS.md, especially exact matching,
manual eligibility conclusions, explicit evidence-backed authorization date/no-expiry
choices, incomplete duplicate resolution, and the local-only security model.
GitHub Actions checks core Python 3.10 and optional Gmail SDK Python 3.12
with synthetic fixtures. Run 51507636022 passed both jobs at code commit
a07a739bc11e18f78a72863081034ba1c6014e30; inspect subsequent outcomes too.
Make small, reviewable changes; test the changed behavior; update README,
PROJECT_STATUS.md, and the source packaging allowlist when files change.

Check this session's actual GitHub and terminal capabilities before claiming
you can commit or push. Account connection, Git authentication, writable
repository metadata, and network access are distinct. The original development
folder and an upload checkout may both exist; identify the intended checkout.
Never force-push, overwrite user work, or claim publication without evidence.

Use synthetic/mocked public feeds in tests. Do not enable network reads or alter
real applicant data during development. Keep original source attribution, fixed
GET endpoints, minimum six-hour per-feed cooldowns, and no profile transmission.

First explain the inspected state and the smallest useful next increment.
Then complete the requested work within the authorized scope, documenting
what changed, verification results, remaining limitations, and Git status.

My next task is: [describe the specific improvement here]
```

## Quick orientation for a human developer

Read [the status document](../PROJECT_STATUS.md) for the complete current-state description, [the README](../README.md) for operation, and [the phase plan](../PLAN.md) for future scope. The first practical goal is to complete laptop HTTP/browser acceptance and address a small Phase 1 issue before adding a live connector.
