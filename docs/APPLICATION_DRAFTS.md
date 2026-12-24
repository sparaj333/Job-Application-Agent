# Local application drafts and versioned review

This increment prepares deterministic Markdown resume/cover-letter drafts from verified facts the owner explicitly allows. It adds a local review queue and manually verified screening answers. It does not use an AI model or API, submit an application, send employer messages, fetch screening forms, or determine legal eligibility.

## Prepare the profile once

In **Applicant profile**:

1. Confirm your name/contact email with the new identity checkbox if you want them in drafts.
2. Add accurate skill, education, experience, or certification facts with private evidence or an explicit attestation.
3. Mark a fact **Verified**, then **Use in drafts** only if that exact wording may appear in application documents. Existing facts default to not allowed for drafting on upgrade; qualification matching still works as before.
4. Save. Profile edits invalidate current draft approvals.

Only those four fact categories are used. General `other` facts and the separate private authorization/immigration notes are not automatically included. Evidence references are visible only in the local review proof list. No document upload or model connection is needed.

## Generate and review

Open **Application drafts**, select a job, and generate a local resume/cover letter. The job-detail dialog also has **Prepare local application draft**.

The template keeps verified fact wording, organizes it under category headings, and prioritizes facts mentioned in the listing. It uses at most 40 allowed facts within a 30,000-character fact budget. It never invents dates, years, employers, credentials, achievements, motivation, eligibility answers, or a missing name/email. Unconfirmed identity produces visible placeholders and prevents approval. Missing shareable facts block generation.

Drafts can be prepared while listing eligibility is unresolved so the content can be reviewed, but approval/download is blocked until those questions and any expiry/conflict are resolved. Expired/closed jobs or an already recorded application cannot generate a new package.

Edit the resume and cover letter if needed. Every manual addition must be supported by your verified information; software cannot establish the truth of arbitrary edits. **Save as a new revision**, then review that saved content. Unsaved edits disable approval/download links in the dashboard. Server-side revision checks prevent an old tab from editing/approving a newer package accidentally.

## Screening answers

Add the exact screening question yourself; the app does not fetch or guess a platform's questions. Choose qualification, eligibility, or other. Answers start blank, including legal/work-authorization/export-control questions, even when private eligibility information exists in the profile.

For each answer:

- Supply your verified answer.
- Reference the saved verified facts or enter private evidence/an explicit attestation.
- Confirm the exact answer.
- For an eligibility answer, separately consent to including that exact answer in the local answer download.

Missing answers/confirmations and missing eligibility disclosure consent prevent approval. Evidence notes and fact references are not part of the answer export. Removing or changing a question/answer creates a new revision and requires a new review. The user's choice of question type is not independently verified by a legal-language classifier.

## What approval means

Approve only after reviewing the exact saved resume, letter, and answers and adding a private review note. A reasonable stretch also requires explicit acknowledgement of the qualification gaps; preferred gaps do not automatically disqualify a job. Unresolved eligibility/requirement confirmation, a confirmed conflict, or expired/closed listings block approval.

Approval applies only to **local downloads of that revision**. It does not authorize submission or external disclosure to any employer. Future submission/communication features must obtain separate approval of the destination and exact payload.

Approved content can be downloaded as separate Word (`.docx`) or Markdown (`.md`) files: resume, cover letter, screening answers. Word export handles headings, bullet lines, and text using standard-library ZIP/XML; unsupported Markdown remains literal text. Generated Markdown escapes/entities become readable text. Links and HTML remain text, with no embedded images, external relationships, macros, hidden author metadata, or evidence list. Inspect layout in Word or LibreOffice before sharing; PDF export is still planned. The dashboard displays editable source text rather than rendering arbitrary Markdown/HTML. Both formats use the same approval and freshness checks.

Downloads exclude the private proof list, evidence references, review notes, and separate private profile/authorization notes. Manually added document text and explicitly consented eligibility answers are included exactly as reviewed. Inspect every file before independently sending it anywhere.

## Revisions, freshness, and duplicates

Schema **4** adds `application_packages`; no older data/settings are deleted. Each immutable-content row is a revision tied to a job, the profile update stamp, and a SHA-256 fingerprint of the saved listing body. A new revision supersedes previous active revisions. Editing a profile/listing makes current drafts stale. Time-based expiry/authorization checks are recalculated at approval and download, not just generation.

The queue shows the latest revision per job; the review dialog includes prior versions and their original approval timestamp/note. Only the current fresh approved revision can be downloaded. Tracking-status changes do not alter the listing body, so existing reviewed history is retained. Ordinary listing edits, including follow-up fields, conservatively require review again. A recorded external application prevents new package generation/approval and never triggers a submission.

Repeat approval of an already approved current revision preserves its existing timestamp and note. Draft content/source stamps cannot be modified in place through the application's SQLite trigger; new edits append revisions. A computer owner can still alter database files directly, so this is not a tamper-proof signing system.

The Daily report's **Prepared applications** section now counts current approved local packages. A preparation-status label alone does not count as a prepared package, and an approved package is not an application submitted to an employer.

## Privacy and limits

Packages, private evidence, and approval notes stay in the existing permission-restricted, unencrypted SQLite database outside the source tree. No application documents are automatically written inside Git or public packages. The HTTP download routes require the existing local session and recheck approval/freshness. No passwords, OAuth setup, external APIs, or added Python dependencies are used.

This is a first drafting increment: conservative templates, human-entered screening questions, human review of edits, basic Word/Markdown exports, and no automatic submission. Real browser acceptance remains a laptop check; synthetic tests cover provenance, privacy exclusions, stale/old revisions, legal-answer noninference, explicit consent, stretch acknowledgement, duplicate application guards, protected downloads, and migration from schema 3.


## Guided application handoff

After approving the current revision, choose **Guide me through applying on the original site**. The server rechecks the same freshness/eligibility/approval gate as downloads and blocks the handoff if a submission is already recorded. The guide shows the saved original listing and a checklist, with no private proof/profile fields. It opens no destination automatically and sends no application data. Use the platform's permitted browser workflow yourself, verify all documents and answers at the destination, then return to opportunity tracking to record the actual submission date and evidence. New legal/eligibility questions are never guessed. Unsaved edits hide the guide and downloads. This is basic manual assistance, not a platform automation adapter or external-disclosure approval.
