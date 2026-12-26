# Personal job search workspace

A local Python + SQLite application for finding and managing realistic job opportunities. **The local foundation, public-feed discovery, local email intake, application drafts/review, and local reminders/scheduled daily snapshots are implemented.** Its core uses no third-party Python dependencies; optional direct Gmail needs OAuth/keyring libraries. Optional, read-only public feeds find listings and fill their details automatically; qualification matching happens locally. Applications and employer messages remain disabled.

Open **Setup guide** in the dashboard for a walkthrough, then **Find jobs → Save and find jobs** to start. Sources include Remotive's public remote-job feed and official employer Greenhouse/Lever/Ashby boards. Use **Add North Bay & Bay Area employers** for LG Electronics, Redwood Credit Union, Atomic Machines and Form Energy; optionally add technical search terms, then **Save and find jobs**. Scheduled checks run while the laptop and app are on. See [automatic discovery](docs/DISCOVERY.md) for setup, coverage, source terms, and limitations. Selected `.eml` files can now be analyzed under **Email inbox**, with an optional private-folder watcher and explicit proposal review. Local resume/cover-letter drafts and reviewed screening answers are available under **Application drafts**. Optional read-only Gmail is available with [local setup](docs/GMAIL_SETUP.md); Guided manual application handoff is available for approved drafts; PDF export and automatic submissions remain planned in [PLAN.md](PLAN.md).

**Reliability update:** Daily report includes an explained shortlist; Applicant profile has pay, arrangement and commute-area preferences. Setup guide shows saved connection health. A private backup/verify/restore command protects SQLite records without overwriting existing workspaces; see [backup instructions](docs/BACKUP_RECOVERY.md). Backups are not encrypted and never belong in GitHub or chat. [Automated release acceptance passed](docs/ACCEPTANCE_RESULTS.md), including real Chromium/Firefox workflows and LibreOffice rendering. The optional target-laptop checklist covers environment-specific review.

## Project documentation

- **[Job-alert troubleshooting and review](docs/ALERT_REVIEW_GUIDE.md):** recover embedded links from originals, separate multi-job digests, distinguish source IDs/requisitions, reprocess pending proposals and verify one alert end to end.
- **[Completed acceptance results](docs/ACCEPTANCE_RESULTS.md):** verified Chromium/Firefox workflows, mobile layout, LibreOffice rendering/pagination and recovery evidence; tested boundaries and optional extensions.
- **[Private backup and recovery](docs/BACKUP_RECOVERY.md):** consistent snapshots, verification, non-overwriting restore and private second-laptop transfer. Archives are not encrypted.
- **[Release acceptance](docs/RELEASE_ACCEPTANCE.md):** complete synthetic workflow coverage and remaining owner browser/Word checks.
- **[Personal-account handoff](docs/PERSONAL_ACCOUNT_HANDOFF.md):** standalone project context, a copyable new-chat prompt, restart instructions, privacy boundaries and next priorities if this chat/account becomes unavailable.
- **[Gmail setup](docs/GMAIL_SETUP.md):** optional read-only connection, OS keyring, filters, bounded checks and disconnect.
- **[Setup and current automation](docs/SETUP_GUIDE.md):** ordered workflow, restart instructions, private files, and remaining work.
- **[Read-only Gmail integration plan](docs/GMAIL_INTEGRATION_PLAN.md):** prerequisites, security design, and remaining acceptance checks.

- **[Reminders and saved reports](docs/REMINDERS_REPORTS.md):** local follow-up tasks, snooze/completion, scheduled private snapshots.
- **[Application drafts and approvals](docs/APPLICATION_DRAFTS.md):** verified-fact templates, screening answers, revision history, local Word/Markdown downloads.
- **[Email intake and review](docs/EMAIL_INTAKE.md):** selected-file import, local folder automation, privacy, and tracking proposals.
- **[Automatic job discovery](docs/DISCOVERY.md):** how searches work, source setup, scheduling, privacy, and limitations.
- **[Current status and developer handoff](PROJECT_STATUS.md):** implemented features, architecture, database/API overview, actual test results, known limitations, and next steps.
- **[Copyable continuation prompt](docs/HANDOFF_PROMPT.md):** context for another developer or AI session; replace its final line with the next task.
- **[Implementation roadmap](PLAN.md):** the four development phases and integration boundaries.
- **[Laptop acceptance checklist](docs/LOCAL_CHECK.md):** manual checks still needed on the target machine.
- **[GitHub and second-laptop setup](docs/GITHUB_SETUP.md):** publishing and working across computers.

The source is public; applicant records and diagnostic logs stay outside the repository. The app provides optional automatic public-feed discovery, manual intake, and local tracking. Word exports and optional read-only Gmail are implemented; basic owner Gmail connection/imports have worked; renewal and broader acceptance remain. PDF exports and submissions remain future work.

## Start

Requires Python 3.10+ with SQLite (development tested on Python 3.12.3 / SQLite 3.45.1).

```bash
cd ~/Job-Application-Agent
python3 start.py
```

Open **http://127.0.0.1:8765** in a browser on the same laptop. Use the numeric address; other Host headers are refused. Stop with Ctrl+C. No pip, Docker, API key, or account login is needed.

Optional port and private storage location:

```bash
python3 -m jobagent --port 8766 --data-dir /tmp/job-agent-demo
```

Use `/tmp` only for disposable tests. The default is `$XDG_DATA_HOME/job-agent`, or `~/.local/share/job-agent` when XDG_DATA_HOME is unset. Private storage **must be outside this project directory**. Startup creates a directory with mode 0700 and a database with mode 0600. Data persists across restarts. The application never seeds a real applicant profile.

## GitHub and a second laptop

See [GitHub and Dell setup](docs/GITHUB_SETUP.md) to publish the source, run it on another laptop, and keep future code changes in sync. Each laptop keeps its own private database. GitHub does not synchronize applicant records, job tracking, or diagnostic logs.

## First workflow

1. Open **Applicant profile**. Enter education, technical skills, experience, and certifications as separate facts. Mark a fact verified only after checking it; provide a source reference or explicit personal attestation. Enter location preferences and current authorization information privately. Use a verified validity date or an explicit evidence-backed no-fixed-expiry confirmation; do not guess, and do not select both. Do not include document numbers or unnecessary immigration details.
2. **Find jobs**. Review interests and location preferences, then select **Save and find jobs**. Public feeds fill listing details automatically. Review the imported suggestions under Opportunities. To save a listing yourself, use **Add a job manually** and paste a permitted listing URL and listing text, employer, title, pay, location, requisition ID, deadline, and recruiter information. Separate mandatory and preferred requirements. A saved link is never fetched.
3. Review the four-way classification and its reasons. Exact verified claims support a requirement; broad wording, missing evidence, and compound requirements require human review. Preferred qualification gaps do not disqualify anyone. Target technical and entry-level fields receive a priority indicator.
4. Resolve listing-specific eligibility questions using the original listing or an authorized reviewer, then record the private evidence. Work authorization never implies export-control eligibility. Leave unknown legal answers unresolved. **Clear** means you have reviewed the restrictions for this listing, not that the program determined legal status.
5. Move a job to **awaiting review**, then approve it **for preparation** with a review note. Expired/closed jobs and unresolved eligibility/conflicts cannot be approved. Generate a local resume/cover letter through **Application drafts**, then review its exact revision separately before downloading. Profile/listing edits invalidate approvals.
6. If you apply yourself through a permitted platform workflow, record **applied**, the actual submission date, and a private confirmation/evidence note. This does not submit anything. Previously recorded applications cannot return to preparation stages.
7. Set follow-up dates, review the daily report, and monitor the audit log. The live report refreshes on demand; an optional local schedule saves daily snapshots. The Reminders tab supports local task completion/snoozing. Upcoming deadlines cover seven days, and overdue follow-ups remain visible until you edit their date or reach a terminal stage.

## Sources

Automatic discovery supports Remotive's public remote feed and configured employer Greenhouse, Lever and Ashby public boards. Starter employer feeds are opt-in; no new employers are silently enabled on existing installations. See [provider details and request limits](docs/DISCOVERY.md). The app sends only fixed public GET requests; no applicant details are sent. Discovery is disabled until you enable it in the dashboard.

Manual intake also supports Indeed, LinkedIn, Handshake, Gmail, Keysight, Sonoma County Job Link, CalJOBS, and other sources. These source labels do not imply automated integrations. Always use each source's permitted workflow. Job-board account automation, arbitrary scraping, access-control bypass, and automatic closure inference are absent. Only the separately enabled Gmail connector can read an authorized online mailbox.

Duplicate protection uses the original URL after removing known tracking parameters, and normalized employer + requisition ID, or employer + title + location when no requisition ID exists. URL job IDs are retained. This blocks obvious duplicate intake across sources but is not fuzzy entity resolution: renamed employers, different URLs, and inconsistent/missing requisition IDs may need manual review. Same-role postings without distinct requisition IDs are conservatively flagged as possible duplicates. A deadline is inclusive through the local calendar date; passed deadlines or manually marked closures are expired. No deadline means **availability not independently checked**.

## Privacy and security

- Applicant records, private eligibility review notes, review history, and audit records live in SQLite outside the project. Git ignore rules also exclude databases, tokens, documents, email files, logs, and common private directories. Review files before committing or sharing them.
- SQLite is **not encrypted**. Use full-disk/home-directory encryption and protect backups. A local OS user with access to your account can read the data. Do not run this service on an untrusted shared machine.
- The dashboard binds to IPv4 loopback only, checks Host and Origin, uses a random per-process HttpOnly SameSite session cookie and CSRF token, blocks cross-site fetches, and sends a restrictive Content Security Policy. No private data is stored in browser localStorage. Restarting the server resets the browser session; reload the dashboard.
- This is a single-user local service with no OS-user authentication. Do not expose it with a proxy, tunnel, router forwarding, or a public bind. The underlying [Python HTTP server is not recommended for production](https://docs.python.org/3.12/library/http.server.html).
- SQL is parameterized; untrusted listing strings are rendered as text. There is no general file-serving endpoint or arbitrary outbound URL fetcher. The optional feed client uses fixed provider hosts, GET-only requests, response limits, and no redirects. Employer links open only when you click them, without a referrer or opener access.
- No account passwords are accepted. Optional Gmail uses local browser consent and an OS keyring, imports only after explicit enablement, and has no send/modify permission. No submission route or employer messaging exists. Public-feed requests contain no applicant information. Matching and private eligibility review remain local.
- Evidence and eligibility entries are user assertions. Rules assist triage; they do not verify legal eligibility, evaluate the full meaning of arbitrary prose, or replace qualified advice. [BIS deemed-export guidance](https://www.bis.gov/media/documents/deemed-exports-faqs.pdf) distinguishes exempt categories; the program makes no inference from an employment authorization document to those categories.
- Audit events are append-only through SQLite triggers and committed with mutations. Profile values are omitted from audit events. Human review notes are private and retained in review history. A computer owner can still alter files: this is not a tamper-proof audit system.

For a backup, stop the application and copy the entire private data directory to protected storage. To remove all local records, stop it and remove that directory yourself. No telemetry or external copies are created by the application.

## Tests

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q jobagent tests
```

Tests use synthetic applicant/listing data in temporary directories. Coverage includes exact-evidence screening, stretch roles, EAD/export separation, expiration, validation, duplicate races, approval invalidation, private file permissions, audit integrity, malformed input, CSRF/Host/Origin controls, and the offline intake-to-report workflow.

HTTP workflow tests run both through in-memory HTTP requests and a real ephemeral loopback server. If the environment denies socket creation, only real socket tests are explicitly skipped. They must pass on the laptop before enabling future live integrations. Browser rendering and interaction also require a local smoke check; no browser automation dependency is bundled.

## Layout

- `jobagent/reminders.py`: local task/report helpers and an opt-in daily snapshot scheduler.
- `jobagent/materials.py`: verified/shareable-fact templates, document escaping, screening-answer validation, and content-only export.
- `jobagent/mail_intake.py`: local MIME parsing, email proposal extraction, and opt-in folder watcher; no mailbox login or sending.
- `jobagent/matching.py`: boundary-aware technical title vocabulary for suggestions; does not verify qualifications.
- `jobagent/discovery.py`: read-only feed adapters, local relevance suggestions, and background scheduling.
- `jobagent/screening.py`: deterministic, explainable qualification/eligibility triage.
- `jobagent/ashby.py`: published Ashby board parsing, listed-only visibility, provider URL checks, supplied description/location/pay.
- `jobagent/store.py`: validation, versioned schema, atomic persistence/audit, duplicates, tracking, reports.
- `jobagent/server.py`: loopback HTTP service, request protections, fixed asset/API routes.
- `jobagent/static/`: responsive dashboard with profile, jobs, review queue, reports, and audit views.
- `tests/test_agent.py`: synthetic unit and HTTP workflow tests.
- [PLAN.md](PLAN.md): incremental implementation and future integration gates.

The SQLite `user_version` is 6. Additive migrations preserve existing applicant, job, audit, review, and discovery records and add local email settings/proposals plus immutable-content application draft revisions, local reminder tasks, saved daily reports, and private Gmail sync state without tokens. Gmail defaults off on upgrade. Public discovery and email-folder reading both start disabled on new installations; existing discovery settings are preserved on upgrade. On-disk schema initialization is idempotent; newer schemas are refused. There are no external schema migration dependencies. Deadlines/reports use the laptop's local date; Gmail message date bounds and audit timestamps are UTC.

## Restart after a power outage and keep diagnostic logs

Open one Terminal and run:

```bash
cd ~/Job-Application-Agent
python3 start.py
```

Wait for `Local dashboard: http://127.0.0.1:8765`, then open that exact address in your browser. Keep the Terminal open. The browser cannot connect while the application is stopped. Saved database records are reused; this launcher does not reset them.

The launcher displays and saves startup output, errors, and tracebacks in a new timestamped file for each run under **`~/.local/state/job-agent/logs/`**. It also records failed dashboard response codes without request contents. It flushes each write; an abrupt power loss can still lose the last filesystem writes. A missing final exit line can indicate an interrupted run. Logs are private, outside the project, and are never uploaded automatically. Inspect error tracebacks before sharing: they can contain local file paths. Existing database audit records remain separate from these diagnostics.

To run checks with a saved transcript (the app does not start in this mode):

```bash
python3 start.py --check
```

Skipped tests are explicitly recorded and remain unverified. See [the local acceptance checklist](docs/LOCAL_CHECK.md) for the remaining laptop checks. Local troubleshooting records and raw validation transcripts are excluded from public source packages. Historical runtime logs cannot be recovered from runs that were never logged; the launcher records future runs.

If startup reports `Address already in use`, a process is already listening on that port. Try the dashboard address; do not start multiple copies or kill an unidentified process. If it reports another error, keep the log and share the final error lines for diagnosis.


## Automated repository checks

The [GitHub Actions workflow](.github/workflows/checks.yml) runs synthetic tests, Python compilation, dashboard JavaScript syntax, and source packaging on pushes/PRs to main. It covers Python 3.10 core-only and Python 3.12 with the optional Gmail SDKs installed. Tests never connect to a real mailbox or employer. Real loopback HTTP tests must run in CI; a blocked socket fails rather than silently skips. The optional SDK test checks real library configuration and credential serialization against a fake vault without opening consent or contacting Google. Desktop browser/keyring acceptance remains a separate owner check. No repository secrets are required. Results appear in the repository's Actions tab after the workflow is published and runs.


## Access without this development chat

This installed application does not require ChatGPT, a ChatGPT subscription, or an OpenAI API key. Matching and document templates run locally. Public feeds require internet/provider availability; optional Gmail requires its own Google authorization and OS keyring. Losing a school-managed development-chat account does not remove your local program or records. Chat/account history and connected coding-tool access are separately controlled by the relevant account/workspace.

Keep [the continuation prompt](docs/HANDOFF_PROMPT.md), [current status](PROJECT_STATUS.md), and your source repository accessible through accounts you control. GitHub contains source/documentation only: your jobs/profile/approvals remain in the private local SQLite directory, and Gmail credentials remain in the OS keyring. A tested backup/restore and second-laptop private-data workflow are the next reliability priorities.
