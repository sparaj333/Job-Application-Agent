# Project status and developer handoff

Last reviewed: **2026-12-26**. This is a description of the inspected code, not a guarantee about an arbitrary checkout. Update it when behavior, tests, dependencies, or deployment assumptions change.

## Completed release acceptance — 2026-12-25

[Hosted run 51882041352](https://github.com/sparaj333/Job-Application-Agent/actions/runs/51882041352) passed Python 3.10 core, Python 3.12 with optional Gmail libraries, and isolated real Chromium/Firefox + LibreOffice acceptance. The browsers exercised forms, discovery/review, revision approval, Word downloads, manual handoff, simulated tracking, health, mobile layout and source-edit download protection. LibreOffice rendered four downloaded documents plus a 120-row fixture; expected Unicode/text, private-proof exclusions, page boundaries and complete pagination passed. Recovery tests also passed. Read [the evidence and boundaries](docs/ACCEPTANCE_RESULTS.md). Test tools run only in CI/development; runtime dependencies remain unchanged. No owner records or real employer/mailbox operations were used. Exact HP/Dell desktop preferences and physical power failure are not claimed as tested.

## Alert usability increment — 2026-12-26

The previous acceptance results describe controlled fixtures, not every real alert format. Missing job IDs, rejected supported ATS links, multi-job digest pairing and recovery of original embedded links are now explicit regression cases. The parser separates platform posting IDs from employer requisitions; recognizes supported LinkedIn/Indeed/Handshake/Greenhouse/Lever/Ashby link shapes; pairs supported digest cards with their own fields; and uses per-job excerpts rather than the full digest. Original .eml reprocessing is an explicit pending-only action, retains superseded history and blocks replacement when the message has reviewed decisions. Source jobs remain unreviewed until owner review. Tracking destinations are references only, never fetched or decoded. Read [the practical alert guide](docs/ALERT_REVIEW_GUIDE.md). Run [51941358857](https://github.com/sparaj333/Job-Application-Agent/actions/runs/51941358857) passed the expanded original-file/email-to-opportunity workflow in Chromium and Firefox, both Python environments and document rendering. The browser checks also exposed/fixed stale Opportunities after very fast discovery; completed searches and entering the tab now refresh state. These changes do not claim the owner's exact private .eml was read or that all templates work.

## Purpose and current stage

Job-Application-Agent is a personal job-search management application for one local user. It is intended to reduce work involved in finding realistic technical opportunities, comparing requirements with verified applicant facts, preparing truthful applications, and tracking progress.

**The current implementation includes Phase 1, two public job-discovery increments, local email-file intake, optional read-only Gmail, versioned application drafts, and local reminders/scheduled report snapshots.** It provides a Python/SQLite backend and a browser dashboard. Opt-in public feeds fill listing details automatically and produce locally ranked suggestions. It does not use an AI model, search every job board/employer, submit applications, or communicate with employers. See [the discovery guide](docs/DISCOVERY.md).

The source repository is intended to be **public** at <https://github.com/sparaj333/Job-Application-Agent>. Public repository visibility was verified through the connected GitHub service on 2026-12-23. Terminal GitHub DNS remains blocked; publication can use the connected service while preserving a source-only tree. Public source does not make the local database or dashboard public.

The main use case is an older Ubuntu laptop with approximately 6 GB RAM. Keep the implementation lightweight. There are no third-party Python dependencies, containers, cloud backend, API keys, or required account connections for Phase 1.

The dashboard **Setup guide** explains the ordered workflow, saved profile/job counts, background-process limits, restart commands, and private data versus source. It only refreshes local records; it does not enable integrations. See [SETUP_GUIDE.md](docs/SETUP_GUIDE.md). Approved packages also offer a guarded original-listing/checklist handoff; it sends nothing and blocks previously recorded submissions. Career-level title badges/current local ordering prioritize entry-level suggestions while retaining stretches.

The [read-only Gmail design](docs/GMAIL_INTEGRATION_PLAN.md) records the connector design and remaining owner acceptance; [GMAIL_SETUP.md](docs/GMAIL_SETUP.md) gives local setup. The optional connector uses separate OAuth/keyring libraries and remains off until explicitly enabled.

## Reliability release — 2026-12-25

Private snapshot/recovery, a synthetic complete workflow, saved connection health and explained daily shortlists are implemented. See the reliability completion section below and [release acceptance](docs/RELEASE_ACCEPTANCE.md). Earlier validation rows below describe their historical test scope; consult the latest GitHub Actions run for current code. Local SDK availability can differ from earlier sandbox notes.

## Capability status

| Area | Implemented now | Remaining work |
| --- | --- | --- |
| Applicant profile | Editable facts, verification markers, evidence, locations, private authorization information | Document-backed fact extraction, richer preferences, evidence versioning |
| Intake | Automatic public feeds, selected .eml import, opt-in private email-folder reader, manual URLs/details | Expanded employer coverage, renewal/reconnect hardening and broader Gmail-format acceptance |
| Sources | Remotive, configured Greenhouse/Lever/Ashby boards, and opt-in starter employer cards; manual labels for other sources | Indeed/LinkedIn/Handshake/Keysight/CalJOBS/Job Link integrations and authorized email |
| Qualification matching | Exact normalized verified claims; separate mandatory/preferred lists; explanations | Reviewed semantic matching and richer education/experience comparisons |
| Prioritization | Boundary-aware technical/career cues, explained daily shortlist, explicit USD pay-period preferences, work arrangement and acceptable commute-area text | Semantic matching, actual travel-time estimates and richer training ranking |
| Eligibility | Private user-attested work authorization and explicit listing-specific review | Qualified human review remains necessary; no legal determination |
| Classification | Strong match, reasonable stretch, eligibility confirmation required, incompatible | Better handling of ambiguity without automatic rejection |
| Review queue | Preparation status plus revision-bound document/answer review, private proof, source freshness, explicit local-export approval | Destination/payload-specific submission approval and interoperability |
| Application materials | Local verified/shareable-fact resume/letter templates, user-verified screening answers, Word/Markdown downloads | Richer tailoring, approved optional model adapters, PDF, platform question import |
| Tracking | Manual tracking, email proposals, local due-task completion/snooze and daily snapshots | Gmail live acceptance, stronger message linking, external notification integrations |
| Duplicates/expiry | URL and employer/role identity checks; deadline and manual closure flags | Fuzzy employer/posting resolution and permitted availability checks |
| Daily report | Live report plus opt-in daily local snapshots, history, and private Markdown download | Off-device execution/notifications and richer report querying |
| Diagnostics | Private transcripts/audit, discovery history, saved connection health, actionable Gmail renewal and transient-refresh guidance | Broader live-provider acceptance and physical recovery testing |
| Distribution | Reviewed source-only packaging, private snapshot/verify/new-workspace restore, private Dell transfer instructions | Encrypted backup UX, automatic releases, database merge |

## Automatic job-finding workflow

Open **Find jobs**, review job interests and location preferences, choose public sources, and select **Save and find jobs**. Remotive supplies up to 200 recent remote listings. Greenhouse, global Lever and Ashby support employer boards. **Add North Bay & Bay Area employers** adds LG Electronics, Redwood Credit Union, Atomic Machines and Form Energy to the form; ANYbotics remains an individual source choice. **Add technical search terms** preserves existing interests while suggesting broader technical titles. Other employers still need one-time board setup. Lever reads up to 500 public postings per configured board without pagination. Listing details are filled automatically and appear under Opportunities with source links and local suggestion explanations. You do not need to paste each job URL. The manual form remains optional.

Discovery starts disabled for existing and new databases. The search action explicitly enables public reading and the selected schedule. Requests are GET-only to fixed provider endpoints and contain no profile information. Matching happens locally. Checks default to every 24 hours and respect a persisted minimum of six hours per source, including manual runs and failures. Scheduling works only while the app/laptop is on; overdue checks can run after restart. Uncheck discovery and save to stop future imports.

Imported qualifications and eligibility remain unreviewed. A suggestion score is not proof of qualification or remote/country eligibility. Repeat sightings preserve saved job text, edits, decisions, and submissions; changed descriptions are not automatically merged. Missing feed items are not assumed closed. See [DISCOVERY.md](docs/DISCOVERY.md) for provider attribution, coverage, limits, and acceptance checks.

## Local job-alert email workflow

Open **Email inbox** and import selected `.eml` files (up to 1 MB each), or explicitly enable a private local folder outside Git. The folder reader checks approximately once per minute while the app is on. It never connects to an online mailbox or modifies the original files.

The parser extracts text/direct job links and suggests job-alert, confirmation, interview, rejection, or recruiter proposals. Attachments and attached messages are ignored; HTML is not executed and links are not fetched. All proposed job creation, linking, and status changes require an explicit review decision. The selected job, evidence note, and actual submission date (when missing from existing tracking) must be supplied by the reviewer. Imported legal/qualification claims remain unreviewed.

Repeated raw messages are idempotent. Reused Message-IDs with different contents are retained with warnings. Review actions and any tracking change are committed atomically and cannot be repeated by double-clicking. Duplicate jobs are linked without overwriting existing fields/status/reviews. Headers, previews, proposals, and folder-cache metadata remain in the private SQLite database; raw uploaded files and attachment bytes are not retained by the app. See [EMAIL_INTAKE.md](docs/EMAIL_INTAKE.md).

## Application drafts and revision review

In Applicant profile, confirm identity/contact and choose **Use in drafts** for individual verified facts. Existing facts default to not shareable for drafting. Under **Application drafts**, generate templates for a saved job, review/edit the documents, add any exact screening questions, and save a new revision after edits. No model/API or applicant-data transmission is involved.

The generator preserves selected fact wording; it does not invent achievements, dates, years, missing identity, or eligibility answers. Private evidence remains in the local proof list and does not appear in downloads. Manual edits require user verification. Approval needs current sources, resolved eligibility/expiry checks, confirmed identity and answers, a review note, and explicit acceptance of any stretch gaps. Eligibility answer text requires separate consent for local export. Only the latest fresh approved revision can be downloaded as Word or Markdown. This is not submission approval. See [APPLICATION_DRAFTS.md](docs/APPLICATION_DRAFTS.md).

## Local reminders and daily snapshots

The **Reminders** tab supports applicant-controlled due tasks, private notes, completion/dismiss/reopen, and snoozing. Tasks do not change listing fields, application status, or document approvals and never send messages. Existing follow-up dates on jobs remain separate and visible in the live report.

The **Daily report** offers an opt-in local-time schedule and a manual snapshot action. One private Markdown snapshot per local date is retained in SQLite; later data changes do not overwrite it. The scheduler runs only while the app/laptop is on and can catch up for today after startup, not reconstruct earlier missed days. The live report remains current on refresh. See [REMINDERS_REPORTS.md](docs/REMINDERS_REPORTS.md).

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
| `jobagent/backup.py` | Private consistent SQLite snapshots, validation and new-directory-only recovery; no credential transfer |
| `jobagent/shortlist.py` | Soft pay/arrangement/commute preferences and explained review-order ranking |
| `jobagent/health.py` | Saved-state provider guidance without network or credential access |
| `jobagent/server.py` | Loopback server, fixed routes/assets, browser session and request protection |
| `jobagent/gmail.py` | Optional OAuth via established library, native OS vault, bounded fixed-host GET client, periodic read-only intake, local CLI |
| `jobagent/gmail_store.py` | Schema-6 sync state, account/provider IDs, atomic proposals, persisted claims/cooldowns, cancellation-safe credentials |
| `jobagent/store.py` | Input validation, schema initialization, transactions, duplicate checks, tracking, reports |
| `jobagent/reminders.py` | Local report formatting and daily scheduler; no employer messaging |
| `jobagent/documents.py` | Dependency-free Word ZIP/XML export; headings, bullets, literal text; no active content |
| `jobagent/materials.py` | Shareable-fact templates, Markdown escaping, answer validation, content-only exports |
| `jobagent/mail_intake.py` | Local MIME parsing, direct job-link proposals, message-type suggestions, and opt-in .eml folder watcher |
| `jobagent/matching.py` | Small, explainable title-expansion vocabulary for suggestions, separate from qualification screening |
| `jobagent/discovery.py` | Public GET adapters, HTML-to-text extraction, local suggestion scoring, background worker/scheduler |
| `jobagent/screening.py` | Verified-evidence comparison, review questions, classification, expiry |
| `jobagent/static/index.html` | Dashboard markup and forms |
| `jobagent/static/app.js` | Profile/job editing, filtering, review decisions, report and audit views |
| `jobagent/static/style.css` | Responsive dashboard styling |
| `tests/test_agent.py` | Screening, persistence, validation, audit, HTTP protection/workflow checks |
| `tests/test_reminders.py` | Local tasks, schedule/restart idempotency, report privacy/history, unchanged approvals, schema migration |
| `tests/test_materials.py` | Draft provenance/privacy, revisions, approvals, answers/consent, download protection, schema migration |
| `tests/test_mail_intake.py` | Synthetic MIME, deduplication, review, tracking atomicity, folder-reader, and schema-upgrade checks |
| `tests/test_matching.py` | Related title, boundary, symbol, and qualification-noninference regression tests |
| `tests/test_discovery.py` | Mock feed/transport, import, interval, scheduler, migration, and failure tests |
| `tests/test_diagnostics.py` | Transcript retention, exit/error handling, private permissions |
| `package_source.py` | Explicit publication allowlist; creates a clean upload folder and ZIP |
| `PLAN.md` | Four-phase implementation roadmap |
| `docs/HANDOFF_PROMPT.md` | Copyable instructions for continuing in another development session |

### Persistent storage

SQLite schema version: **6**, recorded with `PRAGMA user_version`. Additive migrations preserve schema-1/2 profile, jobs, reviews, audit, and discovery data/settings and add local email tables immutable-content application package revisions, local tasks, daily snapshots, and Gmail connection/checkpoint/item/run metadata (no tokens). Gmail defaults off on upgrade. New discovery and email-folder settings default to disabled; existing discovery settings are preserved. Newer schemas are refused. Stop the app and back up private storage before upgrades. Future migrations still need explicit tests and a verified private snapshot; see docs/BACKUP_RECOVERY.md.

| Table | Contents |
| --- | --- |
| `profile` | One JSON applicant profile and its update timestamp |
| `jobs` | JSON listing details, unique canonical URL and identity, status, submission date, timestamps |
| `reviews` | Job-linked status decisions and private review/evidence notes |
| `audit` | Timestamped action metadata; append-only through application triggers |
| `discovery_config` | One locally stored JSON search/source/schedule configuration |
| `discovery_sources` | Persisted per-source attempt/success/next-due timestamps and last error |
| `discovery_runs` | Source search status, counts, safe errors, and start/finish timestamps |
| `discovery_items` | Provider ID to job mapping, first/last seen, local relevance reasons |
| `email_settings` | Opt-in private folder configuration, scan counts/timestamp/error |
| `email_messages` | Raw-byte fingerprint, unverified headers, text preview, warnings, original filename |
| `email_events` | Pending/reviewed proposals, linked job, reviewer note and timestamp |
| `email_file_reads` | Local file path/mtime/size signature, import reference, checked timestamp |
| `application_packages` | Immutable-content revisions, private proof, source stamps, local-export approval and notes |
| `reminder_tasks` | Applicant-controlled local tasks/dates, notes, state, revision |
| `digest_settings` | Opt-in local-time report schedule |
| `gmail_settings` | Filters, connection/keyring lookup identifier, lease/cursor/timing/counts; no tokens |
| `gmail_items` | Account plus provider ID linked to private imported email or recorded oversized skip |
| `gmail_runs` | Redacted attempt history, counts, status, errors |
| `daily_reports` | One private dated Markdown snapshot per day and its generation timestamp |

Most business fields live in validated JSON bodies, not individual SQL columns. Stored job details include salary text, mandatory/preferred lists, deadline, recruiter notes, follow-up date, closure flag, and private eligibility review evidence. Profile facts have category, value, verification flag, and evidence. No real applicant facts are seeded.

The default database is `~/.local/share/job-agent/jobs.sqlite3`, or `$XDG_DATA_HOME/job-agent/jobs.sqlite3` when that variable is set. `--data-dir` overrides it. Logs from the launcher go to `~/.local/state/job-agent/logs/`. The app rejects private storage inside its source directory. Audit timestamps use UTC; calendar deadlines and reports use the laptop's local date.

On Ubuntu, database directories are restricted to mode 0700 and database files to 0600. SQLite is not encrypted. GitHub synchronizes source only: each laptop has separate applicant data, jobs, reviews, and audit history. There is no automatic database synchronization or merge.

### HTTP API overview

| Method | Route | Behavior |
| --- | --- | --- |
| GET | `/`, `/app.js`, `/style.css` | Fixed dashboard assets; root establishes a browser session |
| GET | `/api/state` | Local profile, jobs with current screening/history, choices, CSRF token |
| GET | `/api/report` | On-demand daily report |
| GET | `/api/discovery` | Search settings, per-source check state, recent runs, worker state |
| GET | `/api/packages` and `/api/packages/{id}` | Local revision queue, document/proof detail and history |
| GET | `/api/packages/{id}/download?kind=...&format=docx` (format defaults to Markdown) | Current fresh approved resume/letter/answer Word or Markdown, with private proof excluded |
| GET | `/api/reminders` and `/api/reports` | Local tasks, schedule settings, and saved report metadata |
| GET | `/api/reports/{id}` and `/download` | Session-protected snapshot view/Markdown download |
| GET | `/api/gmail` | Redacted connection/config/check status and history; no token data |
| POST | `/api/gmail/settings`, `/check`, `/disconnect` | Explicit filters/enable, bounded read-only trigger, cancel/delete local credentials |
| GET | `/api/health` | Authenticated saved Gmail/source guidance; no provider/keyring probing |
| GET | `/api/email` | Private proposals/message previews, folder scan state, pending/failure counts |
| GET | `/api/audit` | Latest 200 audit events |
| POST | `/api/profile` | Validate/save profile and invalidate preparation approvals |
| POST | `/api/discovery/settings` | Validate/save local feed/search/schedule configuration |
| POST | `/api/discovery/run` | Start a background read-only public-feed search when enabled/due |
| POST | `/api/email/import` | Parse a user-selected base64 .eml file, maximum decoded size 1 MB |
| POST | `/api/email/settings` | Save explicit local-folder reading settings |
| POST | `/api/email/check` | Start a configured local-folder check |
| POST | `/api/email/events/{id}/review` | One-use reviewed job creation/linking/status update or dismissal |
| POST | `/api/jobs/{id}/prepare` | Generate a local draft from allowed verified facts |
| POST | `/api/packages/{id}/edit` and `/approve` | Append a revision or approve the exact saved version for local download |
| POST | `/api/reminders` and `/api/reminders/{id}/action` | Local task create/complete/snooze/reopen/dismiss |
| POST | `/api/reports/settings` and `/api/reports/save` | Local schedule settings and one-per-date snapshot |
| POST | `/api/jobs` | Validate/save a manually supplied job |
| POST | `/api/jobs/{id}/edit` | Edit listing and invalidate its preparation approval |
| POST | `/api/jobs/{id}/status` | Record review/tracking decision with validation |

API reads require the local browser session. Mutations also require the expected Origin and CSRF token. Other hosts and cross-site requests are blocked. No routes submit applications, send messages, fetch arbitrary URLs, or serve arbitrary local files.

## Screening and review rules

The profile supports an optional `authorization_no_expiry` boolean, default false. It is accepted only with explicitly confirmed current authorization, private evidence, and an empty expiry-date field; date and no-expiry cannot be selected together. This records the user’s verified assertion, never a conclusion inferred from an EAD, document name, or private note. Listing-specific export/citizenship/clearance review remains independent. Existing profile records are unchanged until the owner edits/saves them.

1. Normalize verified fact values and requirements by case and whitespace. Only exact matching claims support a requirement. Evidence is supplied/attested by the user; the program does not verify source documents.
2. Preferred gaps do not disqualify applicants. Unsupported mandatory requirements generally result in a stretch when no other confirmation questions remain.
3. Missing verified facts, full listing text, requirement review, location, current authorization confirmation/validity, or unresolved listing-specific eligibility produce confirmation questions. The classification label includes general incomplete-evidence checks as well as legal eligibility checks.
4. Listing keywords can highlight export, citizenship, or clearance wording, but their meaning must be reviewed in context. Employment authorization never establishes export-control person status in the program.
5. An explicitly entered incompatibility reason takes precedence; otherwise open questions precede stretch/strong classification. Incompatibility is a recorded user conclusion, not an independently verified legal finding.
6. With no open questions, missing mandatory evidence, no mandatory list, or a location preference mismatch leads to a reasonable stretch. A strong match requires the remaining conditions to be satisfied. A strong match is not a guarantee of qualification, availability, or hiring.
7. Expiration is tracked separately from match classification. A deadline is inclusive through the local date; a passed date or explicit closure marks the listing expired. Unknown deadlines do not establish that a listing is still open.

The dashboard orders by screening classification/target-field status, then automatic-discovery suggestion score. That score uses boundary-aware title interests/related-title expansions, location text, mentions of verified facts, and seniority keywords. This is not semantic ranking and does not reliably establish actual seniority, paid training, commute feasibility, or salary suitability.

### Review and application tracking

Supported status values are `new`, `shortlisted`, `awaiting_review`, `approved_for_preparation`, `applied`, `interview`, `rejected`, `withdrawn`, and `offer`.

These are validated status updates, not a complete workflow engine. Preparation approval requires the job to be awaiting review, an explanatory note, no expiry/closure, and no incompatible or unresolved-confirmation classification. Editing the profile invalidates preparation approvals; editing a listing invalidates that listing's approval.

Preparation status approval is separate from actual draft generation and document approval. None authorizes submission. To record a first external application-related stage (`applied`, `interview`, `rejected`, or `offer`), the user supplies a non-future submission date and evidence note. Once a submission is recorded, returning to preparation stages is blocked. Dates and notes are user records, not externally verified confirmations. Review history remains local.

## Verification evidence

The 2026-12-25 release adds focused backup, shortlist, health and synthetic end-to-end workflow coverage. Current CI runs Python 3.10 core and Python 3.12 with optional Gmail libraries, requires real loopback HTTP tests, checks JavaScript syntax and verifies source-only packaging. Read [the latest Actions results](https://github.com/sparaj333/Job-Application-Agent/actions) for the exact checked commit. Earlier counts below are historical, not the current total.

Owner-reported HP acceptance of the preceding Word/Setup version: **144 tests passed, zero skips/failures/errors**, finished 2026-12-24T03:49:23Z. A supplied screenshot showed four imported Remotive jobs. This is evidence for the earlier version and basic discovery/browser operation, not the new Gmail connector. Developer tests below are separate.


Historical development baseline: **2026-12-23**, after adding the optional Gmail connector, title career priority, and guided manual application handoff. No real mailbox or applicant database was read during development. Application tests used temporary storage and mocked provider responses; no real applicant database or live feed was used.

| Check | Result | Limit |
| --- | --- | --- |
| Python tests | 170 discovered; 158 passed, 12 explicitly skipped, 0 failures/errors | Eleven real localhost HTTP tests could not create sockets; one installed-SDK check skipped because optional Gmail packages are absent |
| In-memory HTTP workflow | Passed as part of the suite | Exercises request parsing/routes/protections without a real listening socket |
| Public-feed discovery | Passed synthetic adapter, transport, import, duplicate-preservation, source interval, scheduler, failure, and v1-to-v2 migration tests | Live provider/network/browser checks remain unverified |
| Optional Gmail | 19 synthetic tests for OAuth configuration, vault refusal/redaction, transport bounds, claim/retry/cancel/account/idempotency/migration plus protected routes and one optional SDK configuration/credential-roundtrip test | Optional libraries are absent in the sandbox; actual SDK/keyring/browser/mail acceptance is pending |
| Local email intake | Synthetic MIME, duplicate-message/job, approval/dismissal, atomic tracking, folder failure/cache, route, and schema-2-to-3 checks passed | No online mailbox connection or full browser acceptance |
| SQLite, screening, diagnostics | Passed as part of the suite | Synthetic data only; not independent verification of applicant facts |
| Word exports | Synthetic ZIP/XML structure, readable Unicode/escaped text, privacy exclusions, approval/staleness and HTTP format checks | LibreOffice headless conversion produced no output in the sandbox; desktop layout acceptance remains required |
| Python compilation | Passed in development | Does not establish browser behavior or production readiness |
| Dashboard JavaScript syntax | Passed in an earlier development check | No automated browser interaction coverage |
| Dashboard rendering | Owner supplied a screenshot showing the dashboard loaded | Does not establish completion of all forms/workflows |
| Source package | Exact allowlist, ZIP integrity, exclusion and byte comparisons checked | No general-purpose secret scanner or audit certification |
| GitHub upload | Source-only publication verified through the connected service with exact tree comparisons | Terminal GitHub DNS is restricted; the connected GitHub service was used |

A skipped test is not a passed test. Run all tests and complete the local acceptance checklist on the actual laptop before future live integrations. Raw validation transcripts and local troubleshooting history are intentionally omitted from public packages.

## Known limitations and outstanding work

- Discovery is limited to Remotive and configured Greenhouse/global Lever/Ashby boards; five employer cards include a four-source nearby subset. Broad job-board search, PDF generation and submissions remain absent; optional read-only Gmail is implemented but basic owner-reported OAuth/keyring/import operation is working; renewal and broader format acceptance remain; local .eml intake is available. Do not present other manual source labels as integrations.
- Exact qualification matching misses paraphrases, degrees with alternate names, compound requirements, and implicit experience. User review is essential.
- Authorization validity is an explicit private record: supply a date, or deliberately confirm a no-fixed-expiry record with evidence. Neither option is inferred from document names/notes or treated as export-control person status. Missing/unknown records still require confirmation.
- Duplicate protection is conservative and incomplete: changing employer names, missing/inconsistent requisition IDs, or different representations of the same role can bypass identity matching. Separate reposts without IDs can also be flagged as duplicates. No fuzzy or cross-provider identity resolution exists.
- Public feeds supply published postings but do not certify current availability. Saved descriptions are not refreshed/merged on repeat sightings, and absent jobs are not assumed closed. The live report refreshes on demand, daily snapshots have an opt-in in-process schedule, and prepared applications count only fresh approved local packages. Public-feed discovery and the optional local email-folder reader also have in-process schedulers. None runs while the app/laptop is off.
- Form/status validation is not a complete state machine. Manual mistakes and unusual recruiting sequences need review. There is no dedicated UI to correct a previously recorded submission date, delete/export records or email messages, or reconcile two databases.
- All jobs and review history are loaded into the dashboard; there is no pagination. Audit display is limited to the latest 200 events. Email proposals are limited to 200 displayed items, pending first, with an explicit total pending count; previews are capped at 12,000 characters and message size at 1 MB. Large datasets have not been load-tested.
- Private storage is unencrypted. The local browser session is not OS-user authentication, and the audit log is not tamper-proof against an account owner. Do not expose this HTTP service to a public network or use it on an untrusted shared computer.
- Request diagnostics omit normal request contents, but unexpected tracebacks can include local paths. Logs require review before sharing.
- A power loss can interrupt the process and lose recent filesystem writes. Discovery claims survive restarts; an unfinished run is marked interrupted at its next due claim. There is no OS automatic restart, encrypted backup workflow, or tested power-loss recovery guarantee.
- Native Windows is not validated and has different permission semantics; several tests assert POSIX permissions. Ubuntu is the tested development platform.
- GitHub Actions checks are implemented and hosted runs have passed. There is no model integration or chosen open-source license. A future release needs a deliberate licensing decision by the owner.

## Privacy and integration boundaries for contributors

Use synthetic fixtures, never real applicant information, in source, tests, examples, screenshots, commits, or prompts shared with a public repository. Do not read local applicant storage unless the owner explicitly authorizes it for a specific task. Do not commit databases, raw emails, documents, logs, tokens, passwords, private eligibility notes, or machine credential directories.

Never fabricate applicant experience or infer answers to legal screening questions. Future export or eligibility answers require verified information and explicit review. Do not transmit sensitive personal information externally without specific consent.

Future connectors must use documented, permitted APIs/workflows. Do not bypass CAPTCHAs, platform restrictions, or access controls. Treat listing and email contents as untrusted data. Employer communications and submissions need explicit approval tied to the exact destination and reviewed content. Keep live operations disabled while developing and testing.

## Reliability completion and next acceptance

Implemented 2026-12-25: private SQLite backup/verify/restore CLI; synthetic full discovery-to-approved-Word/manual-tracking test; authenticated saved health view and actionable Gmail refresh/reconnect errors; explainable daily shortlist with USD pay, work arrangement and commute-area preferences. No new dependency or schema migration is required. Existing profiles without preferences use neutral defaults; saving preferences follows the existing profile-approval invalidation rule.

- [Backup and recovery](docs/BACKUP_RECOVERY.md): consistent SQLite snapshots with checksum/schema/integrity/reference verification, exclusive archive publication, new-workspace-only restore, schedules off, Gmail disconnected, approvals requiring renewed review. Backups contain private data and are **not encrypted**. They are never source-package files.
- [Release acceptance](docs/RELEASE_ACCEPTANCE.md): automated synthetic pipeline plus owner browser/Word/restore checks. No claim of physical power-loss or complete live-provider acceptance.
- Daily report now contains up to ten active unsubmitted review candidates with ranking reasons and unchanged eligibility classifications. Applicant profile has explicit shortlist preferences. Pay compares only explicit USD amounts in the selected period; no hours, currency conversion or travel-time assumptions.
- Setup guide reads `/api/health` for saved source/Gmail guidance without provider calls or keyring access. Expired/revoked refresh errors and HTTP 401 offer local reauthorization instructions without exposing provider bodies. Existing cooldowns and consent boundaries remain.

Objective hosted browser/rendering acceptance is now complete. Next work is optional target-desktop review or specific email formats, permitted source coverage and layout preferences. Optional PDF/model adapters, encrypted backup UX, OS startup and multi-device merging remain extensions. Automatic submissions and employer messages stay disabled.

See [PLAN.md](PLAN.md) for the full phase plan and [the continuation prompt](docs/HANDOFF_PROMPT.md) to transfer this context.

## Keep this document accurate

For each meaningful change, update the capability table, relevant architecture/rules, known limitations, and validation evidence. Record the date, commands run, pass/fail/skip counts, environment limitations, and manual checks actually completed. Distinguish local edits, local commits, attempted pushes, and confirmed remote publication. Keep logs private and summarize their results here. Never turn roadmap items into completed features without implementation and evidence.


## Repository CI

`.github/workflows/checks.yml` adds core Python 3.10 and optional-Gmail Python 3.12 checks, JavaScript/Python syntax, synthetic/local-HTTP tests, and source-only packaging. CI explicitly requires listening-socket tests to run, and the optional job exercises installed SDK configuration/serialization with fake credentials/vault and no live Google calls. Workflow YAML and local guards were checked in development; the first hosted run is separate evidence. GitHub workflow permissions are contents-read and checkout credentials are not persisted. No account connection or repository secrets are needed.


Hosted verification: [GitHub Actions run 51507636022](https://github.com/sparaj333/Job-Application-Agent/actions/runs/51507636022) **passed** for code commit `a07a739bc11e18f78a72863081034ba1c6014e30`. Both Python 3.10 core and Python 3.12 with optional Gmail libraries completed synthetic/local-HTTP tests, Python/JavaScript checks, and source packaging successfully. This validates installed SDK configuration/serialization without real Google authorization or OS-keyring access; owner OAuth/keyring/mail and visual Word acceptance remain separate.


Gmail readiness fix: sync checks now verify optional imports before claiming a provider slot. The dashboard explicitly gives the `.venv/bin/python start.py` restart command when launched under the wrong Python. A guarded, audited retry handles only a prior exact missing-dependency failure with matching completed history and all-zero counts, after readiness succeeds. It does not reset real provider cooldowns or backoff. No schema change or credential migration is required. Focused validation uses synthetic mailbox/vault data; no owner mailbox or keyring is read by development checks.


Employer-alert parsing increment: explicit single-position announcements now produce unverified title/requisition/employer proposals even without a recognized job link. Pending unknown proposals have an audited saved-text re-analysis action, with reviewed items and existing proposed fields preserved. No network request, job creation, tracking change, schema migration, or hidden-link reconstruction occurs during re-analysis. Missing URLs still require the owner to supply the original opening link. Synthetic fixtures use fictional employers and no owner email/profile text. See [EMAIL_INTAKE.md](docs/EMAIL_INTAKE.md).


Single-job match-summary increment: supported visible title/company/city-state/Salary layouts now populate unverified alert fields and can be recognized during saved-text re-analysis. Tracked Indeed View job/feedback/profile/footer URLs are not decoded or followed, no original URL is invented, and recipient/background statements never populate applicant facts. Multiple blocks/conflicting fields remain conservative. This increment does not change schema or automatically create opportunities. Regression fixtures use fictional employers, applicant placeholders, and fake tracking URLs; owner-provided personalized links are excluded from source/tests.


Direct-discovery expansion: Ashby's documented public posting feed is supported with fixed GET host, listed-only visibility, strict hosted-board job URLs, provider description/location/compensation and unknown eligibility. Six-feed/request/row/cooldown bounds remain unchanged; source/term additions are opt-in and form-only until saved. Ten new synthetic adapter/integration checks, all 31 prior discovery checks, and all ten title-matching checks passed. Employer-source pages were browsed, but direct endpoint smoke testing was blocked by development networking; live laptop/provider acceptance remains required. No actual applicant records were read or changed. Source packaging now includes the Ashby adapter and synthetic tests.


## Session close and runtime independence

The current app operates without ChatGPT or an OpenAI API. Its matching and drafting are local rules/templates; direct job feeds and optional Gmail use their own provider connections. Losing access to a development chat does not delete the installed source, local SQLite records, or OS-keyring credentials. Institution-managed ChatGPT account/history/tool access is a separate matter; keep project documentation independently accessible through the source repository.

Basic live browser/feed intake and Gmail authorization/imports have been owner-reported working. Detailed private installation notes are intentionally excluded from public source. The backup, synthetic end-to-end workflow, saved health guidance and daily shortlist reliability increments are implemented. Real-browser and LibreOffice objective checks have now passed; see docs/ACCEPTANCE_RESULTS.md. The target-laptop checklist remains an optional environment-specific check, and physical power-loss guarantees remain absent. Universal job-board parsing is not a prerequisite.
