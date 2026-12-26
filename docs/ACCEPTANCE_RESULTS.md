# Completed release acceptance

Reviewed **2026-12-25**. The previously outstanding objective browser, Word-rendering and recovery checks have been completed with synthetic records. No real application was submitted, employer contacted, personal mailbox queried, or owner profile/database/credentials read for these checks.

## Verified evidence

Source baseline: [`a12e0995b0a10c0a95a9d7331b9f561ad80c375c`](https://github.com/sparaj333/Job-Application-Agent/commit/a12e0995b0a10c0a95a9d7331b9f561ad80c375c).

Hosted run: **[51882041352 — all three jobs succeeded](https://github.com/sparaj333/Job-Application-Agent/actions/runs/51882041352)**. The subsequent documentation commit may have its own run; consult [Actions](https://github.com/sparaj333/Job-Application-Agent/actions) for the latest checked head.

| Check | Completed result | Boundary |
| --- | --- | --- |
| Core compatibility | Python 3.10 synthetic suite, required real loopback HTTP, JavaScript syntax and source packaging passed | Optional SDK checks can skip when libraries are intentionally absent |
| Gmail-library compatibility | Python 3.12 with optional Gmail libraries passed the synthetic suite and required HTTP checks | Fake credentials/provider responses; not a real mailbox-revocation exercise |
| Real Chromium workflow | Verified facts and preferences saved through forms; fixture feed discovered/reviewed; unresolved approval blocked; exact revision approved; Word files downloaded; manual guide viewed; simulated tracking/report checked | Fresh browser and temporary database; no owner session |
| Real Firefox workflow | Same browser workflow passed, with no page JavaScript errors or off-origin page requests | Downloaded development browser on an isolated runner, not the HP's snap launcher |
| Mobile layout | Both engines passed the 390-pixel viewport overflow check and captured synthetic screenshots | Objective layout smoke test, not every possible screen size or accessibility audit |
| Source changes | A profile edit blocked the previously approved download after the workflow | Individual qualification/eligibility decisions still require truthful owner review |
| Actual Word rendering | LibreOffice rendered four browser-downloaded resume/letter files to PDF, using an isolated profile | Rendering PDFs is a test operation; the application still exports Word/Markdown |
| Text and document privacy | Expected applicant marker, Python and accented/Greek text survived rendering; private proof markers absent | Synthetic expected phrases; no claim of reviewing an owner's real resume |
| Printable geometry | Rendered words stayed within page boundaries; no unexpected blank pages; bounded page count | Does not establish personal layout preferences or every word processor's identical output |
| Multi-page document | A 120-row Word fixture rendered across multiple pages with every numbered row present | Synthetic pagination exercise, not physical printer testing |
| Private recovery | Ten focused recovery tests passed locally; recovery tests also passed in the hosted suites | No real owner-data restore, hardware power-cut test or two-way sync |

The recovery tests cover consistent SQLite/WAL snapshots, preserved applicant/job/reminder/history records and recorded submissions, schema/checksum/reference checks, rejected corrupt/unexpected archives, private permissions, symbolic-link rejection, no overwrite of existing targets, injected write failures, disabled restored integrations, cleared Gmail connection references and renewed approval requirements. This verifies the recovery feature without putting real records at risk.

## Evidence files

The hosted run retains **synthetic-browser-document-acceptance** for seven days. Its screenshots, Word/PDF fixtures and browser/document JSON summaries can be reviewed from the run's Artifacts section. Artifacts exclude databases, backup archives, credentials, raw mail and owner files. They expire; this document and the source tests preserve the method and recorded result.

The initial hosted workflow failed validation because runner-specific paths were placed in job-level configuration. That configuration was fixed, then the successful run above exercised all three jobs. Development-sandbox socket/browser/office failures and the full diagnostic history are retained privately rather than published as raw logs. Browser protections were not weakened to work around local restrictions.

## What completion means

The local application's enabled scope is implemented and has automated acceptance evidence: permitted public discovery, reviewed authorized email intake, verified-profile screening, private eligibility review, truthful local materials and exact-version approvals, manual application assistance, tracking, reminders, daily reports/shortlist, audit/history, private recovery and saved operational health.

No additional user prompt is needed to finish these objective checks. An individual's facts, current legal eligibility, original listing accuracy and each actual application still require their review as part of normal use. The owner's exact HP/Dell desktop environment, physical power-loss behavior and personal document appearance preferences are not represented as tested here. Optional future extensions include broader permitted sources/alert formats, PDF as an application feature, encrypted backup UX, semantic model assistance, OS startup and database merging. Automatic submission and employer messaging remain disabled.

For repeatable commands and the optional target-laptop checklist, see [release acceptance](RELEASE_ACCEPTANCE.md), [backup/recovery](BACKUP_RECOVERY.md) and [the personal-account handoff](PERSONAL_ACCOUNT_HANDOFF.md).


## Job-alert usability regression — 2026-12-26

After the initial controlled checks, the owner reported missing IDs and links in real alerts. This was a real coverage gap, not disproved by the earlier acceptance result. The parser now recognizes supported direct LinkedIn/Indeed/Handshake/Greenhouse/Lever/Ashby URL forms, keeps literal source posting IDs separate from employer requisitions, pairs supported digest fields by job, avoids borrowing another job's salary, and retains unresolved application/tracking references without following them. An explicit original-file reprocess action supersedes only pending proposals, preserves history and blocks replacement once any proposal from that message was reviewed. Multi-job excerpts exclude the rest of the digest.

The expanded browser run exposed a production refresh defect: a search could finish before polling began, leaving saved jobs absent from the browser's Opportunities list until another refresh. Tab navigation and completed discovery now refresh local state even for immediate completion.

**[Run 51941358857 succeeded in all three jobs](https://github.com/sparaj333/Job-Application-Agent/actions/runs/51941358857)** for code `a206174b4aad7080856f495b7c1468954fef044a`. Chromium and Firefox each reprocessed the same original fixture from an older single unknown proposal, recovered six job links/IDs, checked the selected URL and separate requisition field, saved one reviewed opportunity with the correct source/ID and unresolved eligibility, and verified that another reprocess could not overwrite the decision. Existing browser/document checks and both Python environments also passed. Twelve focused parser/store cases passed locally, including duplicate logo/title links, repeated job titles, ambiguous IDs, copied text with absent hyperlinks, generic Apply references, opaque tracking and reviewed-history protection.

These are synthetic reproductions shaped like the supplied examples; no private original email was inspected, no mailbox queried and no real application sent. They establish the supported workflow, not universal format coverage. Follow [the practical alert guide](ALERT_REVIEW_GUIDE.md) to verify one selected original locally before bulk processing. Missing hyperlink bytes and opaque tracking destinations are not invented or resolved.

Older saved records now display known link IDs without database rewrites; a focused regression checks that existing document approval stays valid. Discovery details separately expose their feed-record ID with provider context. This does not relabel a feed identifier as an employer requisition or silently replace another platform's posting ID.
