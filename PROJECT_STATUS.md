# Project status and developer handoff

Last reviewed: **2026-12-23**. This is a description of the inspected code, not a guarantee about an arbitrary checkout. Update it when behavior, tests, dependencies, or deployment assumptions change.

## Purpose and current stage

Job-Application-Agent is a personal job-search management application for one local user. It is intended to reduce work involved in finding realistic technical opportunities, comparing requirements with verified applicant facts, preparing truthful applications, and tracking progress.

**The current implementation is Phase 1: an offline, rule-based workspace.** It provides a Python/SQLite backend and a browser dashboard. It does not currently use an AI model, discover jobs automatically, connect to job boards, read Gmail, generate resumes, submit applications, or communicate with employers.

The source repository is intended to be **public** at <https://github.com/sparaj333/Job-Application-Agent>. The owner reported seeing the initial uploaded files. The developer environment could inspect the local upload checkout, but could not independently query GitHub because terminal network access was unavailable. Public source does not make the local database or dashboard public.

The main use case is an older Ubuntu laptop with approximately 6 GB RAM. Keep the implementation lightweight. There are no third-party Python dependencies, containers, cloud backend, API keys, or required account connections for Phase 1.

## Capability status

| Area | Implemented now | Remaining work |
| --- | --- | --- |
| Applicant profile | Editable facts, verification markers, evidence, locations, private authorization information | Document-backed fact extraction, richer preferences, evidence versioning |
| Intake | Manually entered URLs, listing text, employer, title, location, pay, requirements, dates, recruiter notes | Permitted discovery adapters, authorized APIs, email intake |
| Sources | Manual source labels for Indeed, LinkedIn, Handshake, Gmail, Keysight, Sonoma County Job Link, CalJOBS, others | Real provider integrations; labels are not integrations |
| Qualification matching | Exact normalized verified claims; separate mandatory/preferred lists; explanations | Reviewed semantic matching and richer education/experience comparisons |
| Prioritization | Target-field keyword indicator and dashboard ordering by classification/target field | Structured pay, commute, training, and career-preference ranking |
| Eligibility | Private user-attested work authorization and explicit listing-specific review | Qualified human review remains necessary; no legal determination |
| Classification | Strong match, reasonable stretch, eligibility confirmation required, incompatible | Better handling of ambiguity without automatic rejection |
| Review queue | Awaiting review and approval for preparation, with notes/history | Review of actual generated application documents and answers |
| Application materials | None; prepared-applications report is deliberately empty | Tailored resumes, cover letters, verified screening answers |
| Tracking | Manual application status, external submission date/evidence, recruiter and follow-up fields | Confirmation-email ingestion, scheduled reminders |
| Duplicates/expiry | URL and employer/role identity checks; deadline and manual closure flags | Fuzzy employer/posting resolution and permitted availability checks |
| Daily report | On-demand dashboard report with deadlines and follow-ups | Scheduling, durable report exports |
| Diagnostics | Private per-run startup/test transcripts; audit events and review records | Broader failure recovery and operational diagnostics |
| Distribution | Reviewed source-only ZIP/folder builder; GitHub and second-laptop guide | Automatic release workflow, encrypted backup/restore, database merge |

## Run, test, and stop

Run these commands in a Terminal from the checkout you intend to use:

```bash
python3 start.py
```

Keep that Terminal open and visit **http://127.0.0.1:8765** on the same computer. Stop with **Ctrl+C**. Restart after a reboot or power loss; there is no automatic startup service.

Useful commands:

```bash
# Run checks and retain a private transcript; exits without starting the app.
python3 start.py --check

# Run tests directly without creating a permanent transcript.
python3 -m unittest discover -s tests -v

# Use an alternative port or a disposable database outside the source tree.
python3 start.py --port 8766 --data-dir /tmp/job-agent-demo

# Produce a fresh reviewed source-only folder and ZIP under dist/.
python3 package_source.py
```

Use `/tmp` only for disposable data. See [README.md](README.md) for normal operation, [the local acceptance checklist](docs/LOCAL_CHECK.md) for browser checks, and [GitHub setup](docs/GITHUB_SETUP.md) for another laptop.

## Architecture and ownership of data

```text
Browser on the same laptop
        |
        | loopback HTTP + JSON
        v
jobagent/server.py ---- fixed HTML/CSS/JS assets
        |
        v
jobagent/store.py ----- validation, SQLite, audit, reviews, reports
        |
        v
jobagent/screening.py - deterministic classification and explanations
```

| File | Responsibility |
| --- | --- |
| `start.py` | Runs the app or tests while saving stdout/stderr to a private transcript |
| `jobagent/__main__.py` | Supports `python3 -m jobagent` |
| `jobagent/server.py` | Loopback server, fixed routes/assets, browser session and request protection |
| `jobagent/store.py` | Input validation, schema initialization, transactions, duplicate checks, tracking, reports |
| `jobagent/screening.py` | Verified-evidence comparison, review questions, classification, expiry |
| `jobagent/static/index.html` | Dashboard markup and forms |
| `jobagent/static/app.js` | Profile/job editing, filtering, review decisions, report and audit views |
| `jobagent/static/style.css` | Responsive dashboard styling |
| `tests/test_agent.py` | Screening, persistence, validation, audit, HTTP protection/workflow checks |
| `tests/test_diagnostics.py` | Transcript retention, exit/error handling, private permissions |
| `package_source.py` | Explicit publication allowlist; creates a clean upload folder and ZIP |
| `PLAN.md` | Four-phase implementation roadmap |
| `docs/HANDOFF_PROMPT.md` | Copyable instructions for continuing in another development session |

### Persistent storage

SQLite schema version: **1**, recorded with `PRAGMA user_version`. Startup initializes an absent schema and refuses newer schema versions. This is not a general migration framework; future schema changes need an explicit migration and backup plan.

| Table | Contents |
| --- | --- |
| `profile` | One JSON applicant profile and its update timestamp |
| `jobs` | JSON listing details, unique canonical URL and identity, status, submission date, timestamps |
| `reviews` | Job-linked status decisions and private review/evidence notes |
| `audit` | Timestamped action metadata; append-only through application triggers |

Most business fields live in validated JSON bodies, not individual SQL columns. Stored job details include salary text, mandatory/preferred lists, deadline, recruiter notes, follow-up date, closure flag, and private eligibility review evidence. Profile facts have category, value, verification flag, and evidence. No real applicant facts are seeded.

The default database is `~/.local/share/job-agent/jobs.sqlite3`, or `$XDG_DATA_HOME/job-agent/jobs.sqlite3` when that variable is set. `--data-dir` overrides it. Logs from the launcher go to `~/.local/state/job-agent/logs/`. The app rejects private storage inside its source directory. Audit timestamps use UTC; calendar deadlines and reports use the laptop's local date.

On Ubuntu, database directories are restricted to mode 0700 and database files to 0600. SQLite is not encrypted. GitHub synchronizes source only: each laptop has separate applicant data, jobs, reviews, and audit history. There is no automatic database synchronization or merge.

### HTTP API overview

| Method | Route | Behavior |
| --- | --- | --- |
| GET | `/`, `/app.js`, `/style.css` | Fixed dashboard assets; root establishes a browser session |
| GET | `/api/state` | Local profile, jobs with current screening/history, choices, CSRF token |
| GET | `/api/report` | On-demand daily report |
| GET | `/api/audit` | Latest 200 audit events |
| POST | `/api/profile` | Validate/save profile and invalidate preparation approvals |
| POST | `/api/jobs` | Validate/save a manually supplied job |
| POST | `/api/jobs/{id}/edit` | Edit listing and invalidate its preparation approval |
| POST | `/api/jobs/{id}/status` | Record review/tracking decision with validation |

API reads require the local browser session. Mutations also require the expected Origin and CSRF token. Other hosts and cross-site requests are blocked. No routes submit applications, send messages, fetch arbitrary URLs, or serve arbitrary local files.

## Screening and review rules

1. Normalize verified fact values and requirements by case and whitespace. Only exact matching claims support a requirement. Evidence is supplied/attested by the user; the program does not verify source documents.
2. Preferred gaps do not disqualify applicants. Unsupported mandatory requirements generally result in a stretch when no other confirmation questions remain.
3. Missing verified facts, full listing text, requirement review, location, current authorization confirmation/validity, or unresolved listing-specific eligibility produce confirmation questions. The classification label includes general incomplete-evidence checks as well as legal eligibility checks.
4. Listing keywords can highlight export, citizenship, or clearance wording, but their meaning must be reviewed in context. Employment authorization never establishes export-control person status in the program.
5. An explicitly entered incompatibility reason takes precedence; otherwise open questions precede stretch/strong classification. Incompatibility is a recorded user conclusion, not an independently verified legal finding.
6. With no open questions, missing mandatory evidence, no mandatory list, or a location preference mismatch leads to a reasonable stretch. A strong match requires the remaining conditions to be satisfied. A strong match is not a guarantee of qualification, availability, or hiring.
7. Expiration is tracked separately from match classification. A deadline is inclusive through the local date; a passed date or explicit closure marks the listing expired. Unknown deadlines do not establish that a listing is still open.

The dashboard orders active strong matches and stretches ahead of lower-priority classifications, with a target-field indicator based on listing keywords. This is not semantic ranking and does not reliably establish entry-level seniority, paid training, commute feasibility, or salary suitability.

### Review and application tracking

Supported status values are `new`, `shortlisted`, `awaiting_review`, `approved_for_preparation`, `applied`, `interview`, `rejected`, `withdrawn`, and `offer`.

These are validated status updates, not a complete workflow engine. Preparation approval requires the job to be awaiting review, an explanatory note, no expiry/closure, and no incompatible or unresolved-confirmation classification. Editing the profile invalidates preparation approvals; editing a listing invalidates that listing's approval.

Preparation approval does not create documents or authorize submission. To record a first external application-related stage (`applied`, `interview`, `rejected`, or `offer`), the user supplies a non-future submission date and evidence note. Once a submission is recorded, returning to preparation stages is blocked. Dates and notes are user records, not externally verified confirmations. Review history remains local.

## Verification evidence

Most recent completed suite run in the development environment: **2026-12-23**, executed against the 18-file source-only package before this documentation update.

| Check | Result | Limit |
| --- | --- | --- |
| Python tests | 41 discovered; 35 passed, 6 explicitly skipped, 0 failures/errors | Six real localhost HTTP tests could not create sockets in the development sandbox |
| In-memory HTTP workflow | Passed as part of the suite | Exercises request parsing/routes/protections without a real listening socket |
| SQLite, screening, diagnostics | Passed as part of the suite | Synthetic data only; not independent verification of applicant facts |
| Python compilation | Passed in development | Does not establish browser behavior or production readiness |
| Dashboard JavaScript syntax | Passed in an earlier development check | No automated browser interaction coverage |
| Dashboard rendering | Owner supplied a screenshot showing the dashboard loaded | Does not establish completion of all forms/workflows |
| Source package | Exact allowlist, ZIP integrity, exclusion and byte comparisons checked | No general-purpose secret scanner or audit certification |
| GitHub upload | Owner reported seeing the initial source files and folders | This running environment could not independently query the remote |

A skipped test is not a passed test. Run all tests and complete the local acceptance checklist on the actual laptop before future live integrations. Raw validation transcripts and local troubleshooting history are intentionally omitted from public packages.

## Known limitations and outstanding work

- Phase 2–4 functionality is absent. Source labels and review controls must not be presented as working provider integrations or submission automation.
- Exact qualification matching misses paraphrases, degrees with alternate names, compound requirements, and implicit experience. User review is essential.
- The authorization form expects a validity date. Screening mentions an evidence-backed exemption, but there is currently no exemption field or implemented way for that wording to clear the date check. This is a known UI/rule inconsistency, not an instruction to invent an expiry date.
- Duplicate protection is conservative and incomplete: changing employer names, missing/inconsistent requisition IDs, or different representations of the same role can bypass identity matching. Separate reposts without IDs can also be flagged as duplicates. No fuzzy or cross-provider identity resolution exists.
- Availability is never checked remotely. The report is on demand, not a scheduler, and the prepared-applications list stays empty until document generation exists.
- Form/status validation is not a complete state machine. Manual mistakes and unusual recruiting sequences need review. There is no dedicated UI to correct a previously recorded submission date, delete/export records, or reconcile two databases.
- All jobs and review history are loaded into the dashboard; there is no pagination. Audit display is limited to the latest 200 events. Large datasets have not been load-tested.
- Private storage is unencrypted. The local browser session is not OS-user authentication, and the audit log is not tamper-proof against an account owner. Do not expose this HTTP service to a public network or use it on an untrusted shared computer.
- Request diagnostics omit normal request contents, but unexpected tracebacks can include local paths. Logs require review before sharing.
- A power loss can interrupt the process and lose recent filesystem writes. There is no automatic restart, encrypted backup workflow, or tested power-loss recovery procedure.
- Native Windows is not validated and has different permission semantics; several tests assert POSIX permissions. Ubuntu is the tested development platform.
- There is no bundled CI workflow, model/provider integration, or chosen open-source license. A future release needs a deliberate licensing decision by the owner.

## Privacy and integration boundaries for contributors

Use synthetic fixtures, never real applicant information, in source, tests, examples, screenshots, commits, or prompts shared with a public repository. Do not read local applicant storage unless the owner explicitly authorizes it for a specific task. Do not commit databases, raw emails, documents, logs, tokens, passwords, private eligibility notes, or machine credential directories.

Never fabricate applicant experience or infer answers to legal screening questions. Future export or eligibility answers require verified information and explicit review. Do not transmit sensitive personal information externally without specific consent.

Future connectors must use documented, permitted APIs/workflows. Do not bypass CAPTCHAs, platform restrictions, or access controls. Treat listing and email contents as untrusted data. Employer communications and submissions need explicit approval tied to the exact destination and reviewed content. Keep live operations disabled while developing and testing.

## Suggested next development sequence

1. Complete the real localhost HTTP and browser acceptance checks on Ubuntu; retain the results privately and update this status summary.
2. Resolve the authorization-expiry wording/field inconsistency using explicit, evidence-backed profile choices. Do not guess legal answers or broaden legal conclusions.
3. Decide the primary working Git checkout, verify clean source-only commits, and add lightweight CI using synthetic fixtures. Choose a license if external reuse is intended.
4. Implement Phase 2 in a small increment, starting with manually exported synthetic `.eml` fixtures and an idempotent proposal/review workflow. Add live read-only email authorization only after offline tests and explicit user setup.
5. Implement Phase 3 with per-claim provenance, versioned documents and answers, and review/approval bound to exact content.
6. Implement Phase 4 only for documented permitted methods, with explicit per-action approval, duplicate-submission controls, and confirmation evidence. Add local scheduling without automatic employer messages.

See [PLAN.md](PLAN.md) for the full phase plan and [the continuation prompt](docs/HANDOFF_PROMPT.md) to transfer this context.

## Keep this document accurate

For each meaningful change, update the capability table, relevant architecture/rules, known limitations, and validation evidence. Record the date, commands run, pass/fail/skip counts, environment limitations, and manual checks actually completed. Distinguish local edits, local commits, attempted pushes, and confirmed remote publication. Keep logs private and summarize their results here. Never turn roadmap items into completed features without implementation and evidence.
