# Implementation plan

## Environment
Inspected 2026-12-21: empty workspace, Python 3.12.3, SQLite available through Python, no pip. No existing application or repository history. Use only Python standard library, SQLite, HTML/CSS/JavaScript. Target one local user on an older Ubuntu laptop; bind only to 127.0.0.1. No Docker, AI model, or credentials in Phase 1. Optional read-only public network ingestion is added in Phase 2A; outbound applicant submissions/messages remain absent.

## Phase 1 — local foundation (implemented)
- Verified applicant facts with provenance, user-attested work authorization and expiry, private notes, location preferences, and target fields. No invented applicant data.
- SQLite schema with migrations, stable job IDs, source references, requirements, salary, deadlines, recruiter/follow-up fields, audit events, and review decisions.
- Manual intake for any permitted source, including Indeed, LinkedIn, Handshake, Gmail, Keysight, Sonoma County Job Link, and CalJOBS. Store pasted details and links; do not fetch pages.
- Explainable screening: separate mandatory/preferred qualification evidence, retain reasonable stretches, flag unknown qualifications and legal eligibility, distinguish work authorization from export-control status. Manual evidence-backed incompatibility only.
- Dashboard: profile editor, intake, search/filter, detailed review, tracking, approval for preparation only, expired listings, daily report, private audit view.
- Tests: database persistence/deduplication, eligibility edge cases, evidence matching, expiry, approval invalidation, local HTTP security and end-to-end workflow.

Acceptance: offline profile → job → screening → review → tracking/report workflow passes tests; no route can submit an application or contact an employer.

## Phase 2A — public-feed discovery (implemented; basic laptop intake reported working, source-specific checks remain)
- Remotive public remote feed and configured official Greenhouse/global Lever/Ashby employer boards; GET-only, no arbitrary scraping or applicant data in outbound requests.
- Opt-in starter employer cards, boundary-aware title vocabulary, one-time interest/location settings, dashboard search action, scheduled checks while the app is running, persisted source cooldowns, and readable run/failure history.
- Automatic listing-field intake, local suggestion explanations and ranking, original-source links, duplicate preservation, and conservative review flags.
- Additive schema-2 migration preserving existing records. Synthetic adapter, transport, scheduler, persistence, migration, and route-protection tests. Real feed/browser checks still require the target laptop.
- Added Ashby public postings, North Bay/Bay Area source selection (LG, Redwood Credit Union, Atomic Machines, Form Energy), opt-in expanded technical terms, and boundary-aware location matching against both title and location. Six-feed and request/cooldown limits remain. Next: laptop source acceptance and additional reviewed regional coverage, without implying a search of every job board.

## Phase 2B — local email intake (implemented; browser acceptance pending)
- User-selected .eml import and opt-in private folder scanning while the app is running. MIME text/HTML extraction, ignored attachments, direct job-link candidates, unverified message-type suggestions.
- Private queue for job alerts, confirmations, interviews, rejections, and recruiter notes. Explicit review before job creation/linking or tracking changes. No automatic date guessing, eligibility clearance, preparation approval, or employer messages.
- Raw-content deduplication, same-Message-ID conflict warnings, file-cache failure retention, additive schema-3 migration, local audit/report counts, synthetic tests.

## Phase 2C — authorized Gmail connector (implemented; basic owner connection/imports working, renewal and broader acceptance pending)
- Explicit mailbox authorization and read-only scope; OAuth via established provider libraries and OS keyring, never passwords in files. Offer user-exported .eml intake first.
- User-selected labels/search and date bounds; idempotency by provider message ID. Extract alerts, confirmations, recruiter mail, interviews, rejections into proposed events with source evidence.
- Treat email text/attachments as untrusted data. Never execute instructions, open attachments automatically, send replies, or silently overwrite application state. Human confirmation for ambiguous links/status changes.
- Optional Google OAuth/requests/keyring libraries; native credential backends only, no plaintext token fallback. Schema 6 preserves prior records and defaults new Gmail configuration off.
- Provider mocks and synthetic fixtures cover bounded fixed-host reads, date/size checks, persistent cooldowns/backoff, account/provider IDs, safe partial retry, cancellation and disconnect. Basic owner OAuth/keyring/mail imports have been reported working; renewal, revocation and broader format acceptance remain.

## Phase 3A — local application drafts (implemented; browser acceptance pending)
- Deterministic Markdown resume/cover-letter templates using only verified, explicitly shareable facts and confirmed identity. Private profile/evidence notes stay out of generated downloads.
- Private screening-question/answer editor; no legal answer inference. Confirmed answers need source facts or private attestation; eligibility answers require separate local-download disclosure consent.
- Schema-4 immutable-content revisions, source binding, stale approval checks, explicit stretch acknowledgement, protected current-approved downloads, and duplicate-application guards. No external sends.

## Phase 3B — document export (basic Word implemented; further tailoring planned)
- Basic Word exports now use standard-library ZIP/XML, the same exact-revision approval gate, and document content only. Headings, bullets, Unicode, literal text; no external resources/macros or hidden proof. PDF and richer layout remain planned.
- Further tailoring must use verified, provenance-linked facts only; annotate unsupported screening questions for user answers. No eligibility guessing.
- Resume/letter exports, per-claim traceability, revision history, content preview, explicit approval tied to exact document versions and destination. Sensitive disclosure requires separate explicit consent.
- Invalidate approvals when profile, listing, answers, or documents change.

## Phase 4A — local reminders and report snapshots (implemented; laptop acceptance pending)
- Applicant-controlled task dates, completion/dismiss/reopen/snooze, duplicate/stale-update checks. No automatic employer contact or application-status changes.
- Opt-in local-time daily snapshot schedule while the app is running, restart-safe one-per-date storage, current live report alongside historical snapshots, private Markdown downloads.
- Schema-5 additive migration preserving previous records and draft approvals; synthetic task/schedule/privacy/history/route/migration checks.

## Phase 4B — guided manual application handoff (implemented; automation adapters remain future work)
- Current approved packages have a local guide linking the original listing, a review checklist, and a return to evidence-backed tracking. Viewing it never transmits applicant data or records a submission. Expired/stale/unapproved or already submitted jobs are blocked.
- Future adapters require per-source policy and API review at implementation time. Prefer official application links and user-completed forms; integration only when documented as permitted.
- Submission remains disabled until integration tests pass and user enables that specific connector. Enforce one-use approval bound to destination and exact payload; duplicate submission lock and idempotency.
- OAuth/OS keyring, no CAPTCHA or access-control bypass. Employer communications require separate reviewed approval. EAD does not establish export eligibility.
- Confirmation evidence, scheduled local follow-up reminders and daily reports. No automatic employer follow-up messages.

## Risk boundaries
Local database is private, permission-restricted, and excluded from Git; it is not encrypted. Use an encrypted home directory/disk and protect backups. Never expose the local HTTP service to a network or run it on an untrusted multi-user machine. Rules provide review triage, not legal determinations. A passed deadline marks a listing expired; absence of a deadline does not prove availability. Sources must be checked manually in Phase 1.


## Reliability increments (implemented and objectively accepted 2026-12-25)

1. Private SQLite snapshot/verify/restore CLI with integrity/schema/checksum checks, exclusive output and new-workspace-only restore. Restored automation is off, credentials are not transferred, approvals require renewed review. Synthetic recovery tests and [private Dell transfer instructions](docs/BACKUP_RECOVERY.md) are included; archives are not encrypted.
2. A complete synthetic discovered-job → explicit source review → exact draft approval → Word → manual handoff → simulated tracking/duplicate guard test. Real Chromium/Firefox workflows, mobile overflow checks and LibreOffice rendering/text/page geometry have now [passed hosted acceptance](docs/ACCEPTANCE_RESULTS.md). Real owner-data recovery and physical power-cut exercises were not performed; no real submission occurs in tests.
3. Local saved source/Gmail health in Setup guide, distinct expired/revoked authorization guidance and privacy-safe SDK refresh-error handling. No new scopes, probing or cooldown reset.
4. Daily shortlist in live/saved reports with career, explicit USD pay, work arrangement and acceptable commute-area preferences. Relevance never clears eligibility or excludes low-pay/uncertain-location stretches. No inferred hours, currency, travel time or remote-country permission.

The outstanding objective acceptance checks are complete; see [results](docs/ACCEPTANCE_RESULTS.md). Next work is optional targeted email/provider/layout improvement or environment-specific review. Optional encrypted backup UX, semantic tailoring, PDF, OS startup and permitted platform adapters are separate extensions. There is no two-way database sync or enabled automatic submission/messaging.

The present application has no ChatGPT/OpenAI runtime dependency. Development-assistance access and installed application access are separate.
