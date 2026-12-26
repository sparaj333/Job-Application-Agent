# Local release acceptance

The original four phases have working increments. Real-browser and word-processor checks now run as isolated synthetic acceptance in GitHub Actions. They do not use the owner's installed browser profile, applicant database, mailbox or credentials. The target-laptop checklist below remains useful for environment-specific verification; it is not permission for real submissions or employer messages during development.

## Automated evidence

**Completed:** [run 51882041352 passed all three jobs](https://github.com/sparaj333/Job-Application-Agent/actions/runs/51882041352). See [recorded acceptance results](ACCEPTANCE_RESULTS.md) for the tested scope and boundaries.

The synthetic workflow test exercises configured discovery with a mocked feed, unreviewed eligibility, explicit source/requirements review, preparation queue, verified/shareable-fact draft, protected Word export before approval, exact revision approval, Word XML content/privacy checks, manual original-listing handoff, simulated tracking, daily report and duplicate handoff blocking. No employer or mailbox is contacted. Additional tests cover backup recovery, shortlist ranking and saved connection health. Read the latest GitHub Actions result for the checked commit; do not rely on a test count from an older screenshot.

## Owner checks on the target Ubuntu laptop

1. Make and verify a private backup using [backup and recovery](BACKUP_RECOVERY.md). Keep existing records intact. A new disposable workspace can be opened with `.venv/bin/python start.py --data-dir /tmp/job-agent-acceptance-UNIQUE`; never use `/tmp` for records you intend to keep.
2. In the disposable workspace, enter clearly synthetic identity, one supported fact with evidence, and sharing permission. Verify that unconfirmed/unsupported facts are not included in downloads.
3. Review an imported or synthetic listing. Resolve its mandatory/preferred text and private eligibility questions explicitly. Confirm unknown restrictions block approval and preferred gaps remain reviewable stretches.
4. Generate a draft, review exact content and any screening answers, and approve that revision. Open Word downloads in the laptop's actual word processor and inspect headings, Unicode, page breaks and absence of private evidence notes. Automated XML checks do not prove visual appearance.
5. Edit a source fact or listing and confirm the old approval becomes stale. Regenerate and reapprove before export. Open the manual handoff and confirm no submission or tracking date is recorded merely by viewing it.
6. Record a **simulated** application with a synthetic confirmation note and actual test date. Confirm repeated preparation/handoff is blocked and the pending-decision report is updated. Do not perform a real submission for this test.
7. Set pay/work-arrangement/commute preferences. Review Daily report's shortlist explanations and visible eligibility classification. Missing/low pay and uncertain location must remain reviewable, not silently rejected.
8. Open Setup guide's saved connection health. Missing libraries, disconnected/paused Gmail and provider errors must give usable next steps. This view must not poll Gmail or bypass cooldowns. With an already authorized real installation, provider acceptance is separately opt-in and read-only.
9. Verify a private backup restore into a new disposable private directory. Existing data must remain intact; recovered integrations and schedules must be off and approvals require renewed review. Use synthetic data for the first restore exercise.

## Current completion boundary

The enabled product supports discovery through documented public adapters, verified-profile screening, authorized email review, local materials/approvals, permitted manual application assistance, tracking, reminders, reports, private recovery and local health guidance. It does not promise exhaustive internet coverage, accurate commute travel times, legal determinations, every alert format, semantic AI tailoring, PDF output, encrypted archives, multi-device synchronization or automatic submissions/messages. Those are separate extensions, not reasons to bypass current approval and source restrictions.


## Repeatable browser and word-processor acceptance

The `browser-and-documents` CI job installs development-only Playwright 1.66.1, Chromium, Firefox, LibreOffice Writer and Poppler on a disposable runner. These tools are not runtime dependencies and nothing is installed on the owner's laptop. The pinned browser workflow follows [Playwright's CI guidance](https://playwright.dev/docs/ci).

`tests/acceptance_server.py` accepts no real-data path: it creates a fresh temporary SQLite workspace, substitutes a synthetic feed, starts no schedulers, and rejects external socket connections/DNS resolution. `tests/browser_acceptance.cjs` launches its own fixture and browser profiles, blocks off-origin browser requests, saves verified facts/preferences through the forms, discovers/reviews a synthetic role, checks unresolved approval/download protection, approves a new document revision, downloads Word documents, views a manual guide, records a simulated application, verifies the report/health/mobile layout and checks source-edit download invalidation. JavaScript errors and external browser requests fail the check.

`tests/document_acceptance.py` accepts only the browser fixture's marked output and fixed synthetic filenames. LibreOffice renders the four downloaded documents and a 120-row pagination fixture to PDF using an isolated profile. Poppler verifies expected Unicode/text, private-proof exclusion, page boundaries and multi-page content. PNG previews and JSON summaries are retained with these synthetic Word/PDF files for seven days as `synthetic-browser-document-acceptance`. No database, backup archive, OAuth data or owner documents are included. This is objective rendering/workflow evidence, not a claim about personal layout preferences or the owner's exact desktop installation.

The development sandbox blocks listening sockets, snap Firefox startup and LibreOffice's normal desktop integration. Those failures are retained privately; protections are not disabled to run the checks. A passing hosted job provides the rendered-browser/office evidence. Read the latest run's actual result before claiming acceptance passed.
