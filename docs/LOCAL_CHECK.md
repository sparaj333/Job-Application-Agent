# Local acceptance check

Use a disposable data directory outside the source tree and synthetic data. Never use a real application or employer message for this check.

1. Run `python3 -m unittest discover -s tests -v`; confirm no failures and no socket skips on your laptop.
2. Start `python3 -m jobagent --data-dir /tmp/job-agent-smoke` and open http://127.0.0.1:8765.
3. Confirm an empty dashboard, functional navigation, readable mobile layout, and no console errors.
4. Enter a synthetic profile: one verified `Python` skill with an attestation, Santa Rosa location preference, synthetic work authorization attestation and a future validity date.
5. Add an `https://example.org/jobs/1` listing with full synthetic text, Python mandatory, SQL preferred, a reviewed requirements checkbox, Santa Rosa location, and evidence-backed listing eligibility review. Expect strong match even without SQL.
6. Edit the job to add C++ as mandatory. Expect reasonable stretch, not incompatible. Set listing eligibility back to unknown; expect eligibility confirmation required.
7. Resolve the private review, queue it, approve for preparation with a note, then change the profile. Expect the job back in the review queue.
8. Try adding the same job with tracking query parameters or another source URL. Expect a duplicate warning.
9. Set a past deadline. Expect expired/closed, blocked preparation approval, and inclusion in the expired report section.
10. Review deadlines, follow-up dates, audit events, and review history. Restart the server and confirm persisted data. Verify private storage is outside the source tree.
11. Confirm there is no submit, email-send, or live email-connect action; document generation stays local and review-gated. Clicking an original listing opens the external site only by user action.
12. Stop the server and remove the disposable directory when done.

Development environment: OS socket creation is blocked. Database, screening, and in-memory HTTP tests can run; real localhost HTTP/browser acceptance remains a laptop check.

## Automatic discovery acceptance (schema 2)

Follow [the discovery guide](DISCOVERY.md) using a disposable data directory. Run one public-feed search, check automatic field filling/source links/local suggestion reasons, confirm immediate repeats respect cooldowns, and verify saved jobs/reviews survive repeats and restart. Test offline failure visibility and disabling the scheduler. An actual API/network/browser check is required: synthetic tests do not establish provider reachability. No real applications or employer messages are involved.

## Expanded employer discovery acceptance

In Find jobs, select **Add starter employers**, verify LG Electronics/ANYbotics appear in the editable selected feeds, and save. Reopen settings and confirm the correct Greenhouse/Lever provider is retained. Adding the starters again must not duplicate them. Check a Lever run, original hosted listing link, supplied salary/location, and unknown eligibility state. A title such as Desktop Support should be suggested for IT support, while its qualification evidence still requires actual verified facts. No new employer should be enabled merely by updating the code.

## Local email intake acceptance (schema 3)

Use synthetic messages and disposable data first. In Email inbox, import a small `.eml` job alert. Confirm that no job appears until a reviewed proposal is accepted; retry the same file and confirm no duplicate proposal. Review an interview or confirmation against an explicitly selected job, checking that a missing original submission date blocks an unsupported status update. Verify dismissing keeps the private source/history, attachments/HTML do not run, and no send action exists. Enable a temporary email folder outside Git, add a synthetic `.eml`, check once, then check again to verify caching; originals must remain unchanged. Disable reading and confirm new files stay unread. Follow [EMAIL_INTAKE.md](EMAIL_INTAKE.md).

## Local application draft acceptance (schema 4)

With synthetic profile data, confirm identity/contact and allow specific verified facts for drafts. Generate a package, verify private evidence/unshared facts are absent from documents, and add an unanswered eligibility question. Approval must remain blocked until a verified answer, private evidence, confirmation, and separate text-disclosure consent are saved. Save edits as a new revision; an old tab/revision must not approve/download the new content. Approve the saved exact revision with a note, download Markdown, then edit a profile fact and confirm approval is stale and downloads are blocked. Confirm no submission occurs and an already recorded application cannot generate duplicate packages. See [APPLICATION_DRAFTS.md](APPLICATION_DRAFTS.md).

## Reminders and saved-report acceptance (schema 5)

Create a synthetic local reminder due today, mark it done, reopen/snooze it, and confirm the live due list follows its state without changing application approvals. Save today's snapshot; add/change a job/task, then confirm the saved snapshot remains unchanged while the live report reflects the changes. Enable a local-time schedule and verify one-per-date behavior across app restart. No employer message may be sent. See [REMINDERS_REPORTS.md](REMINDERS_REPORTS.md).

## Explicit authorization-record choice

With synthetic profile data only, leave the validity date blank and no-expiry unchecked; screening must request confirmation. A no-expiry choice needs an explicit current-authorization answer and private attestation, with no date selected. Conflicting date/flag or missing evidence must be rejected. Changing the record invalidates local package approvals. No setting may infer export-control eligibility.

## Word download acceptance

Approve a synthetic package, then download the resume, letter, and answers in Word and Markdown. Open `.docx` in LibreOffice or Microsoft Word; inspect headings, bullet text, non-ASCII characters, line breaks, and page layout. Private proof/review/authorization notes must be absent. Unsupported Markdown is literal text. Check that unapproved, stale, superseded, expired, or unresolved packages cannot download Word either. Development ZIP/XML and in-memory route tests do not substitute for this visual check.


## Setup guide acceptance

Open Setup guide after saving synthetic facts/jobs. Confirm displayed counts match saved data, each Open button reaches its tab, no eligibility values appear in the summary, the nav scrolls on a narrow screen, and visits do not enable discovery/email/report settings. Confirm the restart and private-path guidance matches the active laptop configuration.


## Read-only Gmail acceptance (schema 6; owner-controlled)

First run all synthetic tests. Use a dedicated label containing a few non-sensitive test emails and a recent start date. Follow [GMAIL_SETUP.md](GMAIL_SETUP.md) with the optional virtual environment. Verify native keyring selection/unlock, Google browser consent/callback cancellation, and that connection alone imports nothing. Enable a bounded filtered manual check, review proposals, retry after cooldown, and confirm no duplicate jobs/status changes occur without review. Test restart/pagination and disconnect while a check is active; no new imports or credential writes may occur after disconnect. Inspect history for redacted errors, and verify original read/unread/labels remain untouched. Revoke the Google grant and verify failure/backoff without secret output. No employer messages/applications are part of this test. Do not test on an unrestricted personal mailbox as the first run.

Owner-reported acceptance for the preceding Word/Setup version: 144 tests passed on the HP with 0 skips/failures/errors (2026-12-24T03:49:23Z). The owner screenshot also showed four Remotive opportunities. This establishes that earlier version's laptop test run and basic discovery/browser operation; it does not validate the new Gmail connector or every source.


## Career priority and manual handoff acceptance

Within the same classification/field group, compare Tier I and Tier III service desk titles: Tier I should sort earlier, with explicit badges, while both remain reviewable. Existing imported rows should gain current badges/order after reload without a new network search. For an approved synthetic package, open the application guide; inspect the saved source link/checklist, then return to tracking. Nothing may be submitted or recorded as applied merely by viewing the guide. A stale package or previously recorded submission must block a new handoff. Changing draft text without saving hides the current guide/downloads.


## Gmail interpreter readiness

With synthetic configuration, run the dashboard under a Python environment without the optional Gmail libraries: Check Gmail must reject locally before claiming a provider slot. Restart under the configured virtual environment and verify the dependency warning clears. For a previous version's exact missing-library failed run, a readiness-checked manual retry is allowed only when the matching finished run has all-zero counts; the old failure remains in history and the retry is audited. Provider-denial, rate-limit, successful-empty and nonzero-count histories must keep their cooldown. No credentials need to be re-entered merely to change the dashboard's Python interpreter.


## Employer alert and saved-proposal re-analysis

Use a synthetic one-role employer announcement with a numeric requisition in both body and subject. Confirm it is classified as job_alert, exact title/requisition/employer sign-off appear for review, and no application status is inferred. For a legacy pending unknown proposal, Re-analyze saved text should update that same proposal without creating a job or fetching email. No URL should be invented from Apply Now text. A blank original URL must block job creation; a reviewed/dismissed event must reject re-analysis. Conflicting subject/body IDs and multiple announcements must not silently choose a role or employer. Re-run has no duplicate proposal effect. The supported template does not guarantee extraction from arbitrary digests.


## Single-job match summary acceptance

Use a synthetic match email with one title/company/city-state block followed by Salary, plus fake tracked View job/feedback/profile/unsubscribe links. Confirm the four visible fields are proposed, tracking URLs are not assigned as a job link, and greeting/background statements do not alter the applicant profile. Re-analyze a saved pending unknown equivalent and verify it gains the same fields without creating a job. Multiple salary blocks and contradictory explicitly labeled positions must not be merged. Copy any real opening URL only through the owner's browser workflow; the parser must make no network request.


## Expanded direct discovery

Open Find jobs after restart. Add North Bay & Bay Area employers and technical search terms, confirm the form changes without requests or saved-setting changes, and verify existing sources/custom terms remain. Review locations/strict filtering before saving. Save and find jobs; verify added board runs and errors under search history, cooldown preservation for previously configured sources, and source-linked jobs under Opportunities. Test an Ashby employer board through its normal fixed endpoint: public listed jobs only, full available descriptions, exact supplied compensation, hybrid versus remote retained, and no guessed eligibility. Repeated discovery must preserve manual decisions/listing text. New source endpoints need a real laptop smoke test; fixture/CI success alone does not certify provider availability.


## Completed hosted browser and rendering coverage

The formerly pending objective UI/document checks now pass in real isolated Chromium and Firefox, including profile/preferences, fixture discovery and source review, exact-revision approval, downloaded Word files, manual guide without sending, simulated tracking, reports/health, mobile overflow and stale-download protection. LibreOffice rendered the synthetic browser downloads and a 120-row fixture; expected text/Unicode, private-proof exclusions, printable bounds and complete pagination passed. Synthetic recovery checks passed too. See [completed results](ACCEPTANCE_RESULTS.md). This checklist remains available for the owner's exact desktop environment; no owner database/mailbox/credentials or physical power-cut exercise were used.
