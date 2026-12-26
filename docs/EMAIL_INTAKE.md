# Local email-alert intake and review

For missing IDs, opening URLs, or multi-job digests, start with the [practical alert-review guide](ALERT_REVIEW_GUIDE.md). Original-file reprocessing is separate from saved-text re-analysis and normal duplicate import.

This increment processes email files you explicitly provide. It extracts direct job links and suggests reviewable application-tracking events. It does **not** log in to Gmail, synchronize an online mailbox, send/reply/forward messages, open attachments, fetch links, or automatically change application statuses.

## Use selected email files

1. Restart the updated app with `python3 start.py`, refresh http://127.0.0.1:8765, and open **Email inbox**.
2. Download a job alert or recruiting message as an `.eml` file from your mail app. Gmail on a computer provides **More → Download message**; see [Google's instructions](https://support.google.com/mail/answer/9261412?hl=en).
3. Select the downloaded files in the local dashboard and click **Import and analyze selected emails**. Import at most 20 files at a time, up to **1 MB per message** including any ignored attachments.
4. Review each proposal. The original sender/subject, extracted message text, warnings, and suggested type are available locally. Compare with the original message before acting.
5. For a job alert, verify/fill employer, position, original URL, location, pay, and listing text. Accepting creates a job requiring normal qualification/eligibility review, or links an existing duplicate without overwriting it.
6. For a confirmation, interview invitation, rejection, or recruiter message, select the exact existing job yourself. You can record a private note, confirm a tracking update, or dismiss the proposal. A status update requires a private evidence note and, if no submission is already recorded, the actual original submission date. The email's Date header is never guessed to be the submission date.

A reviewed decision is one-use: double-clicking or resending it does not repeat a job creation or status transition. Dismissal retains the private source message and decision history. No employer is contacted by any review action.

## Automatically process a local folder

For repeated alerts, choose a private folder outside this project and any Git repository. On the Ubuntu HP laptop, for example:

```bash
mkdir -p ~/Job-Alert-Inbox
chmod 700 ~/Job-Alert-Inbox
```

In Email inbox, expand **Automatically process a private local folder**, enter `~/Job-Alert-Inbox`, enable reading, and save. You can check it immediately with **Check folder now**. While the app runs, it checks approximately once a minute and processes up to 50 new/changed `.eml` files per check. Saving/exporting messages into that folder is still your responsibility or your mail client's configured export workflow; this version does not arrange exports or connect your online mailbox.

Only direct files are considered: no recursive directory scanning, symbolic links, attachment execution, archive extraction, or remote requests. The reader never deletes, edits, or moves the originals. It starts disabled. Turning it off stops future checks/imports; already imported proposals remain.

File modification time and size identify previously checked files. SHA-256 of complete raw bytes prevents reimporting an identical message under another filename or through the browser. A reused Message-ID with different contents is retained as a separate message with a warning, because email headers are untrusted. Changing contents while preserving both filesystem size and modification time can evade folder-change detection; use manual file import to re-evaluate such a file.

Unreadable/malformed/oversized files are counted and remembered so the same unchanged failure is not retried every minute. Cached failure counts remain visible even after later empty checks. Correct/change the original file or manually import a corrected copy to retry. Scan counts/errors and audit events stay local. A deleted failed file can leave a cached failure entry; there is no cache-cleanup UI yet.

Checks stop when the laptop/app stops. They resume when restarted if the saved folder reader is enabled. There is no OS startup service, cloud mailbox worker, or background processing when the app is closed.

## What the parser can and cannot understand

- Reads standard MIME text/plain and text/html, including encoded subject headers. HTML becomes text; external media is not loaded. Attachments, attached messages, and non-text MIME parts are ignored. Large message previews are truncated to 12,000 characters with a warning.
- Recognizes explicit subject/body patterns for job alerts, application confirmations, interviews, rejections, and recruiter messages. Ambiguous or unrecognized messages stay reviewable. Quoted/forwarded history can confuse these rules; they are not verified facts or an AI judgment.
- Extracts direct HTTPS job links from HTML anchors and plaintext. Common LinkedIn, Indeed, Handshake, employer, and ATS job paths can be recognized. Tracking redirects, sign-in/unsubscribe links, credential-bearing query parameters, and local/private-address links are skipped rather than resolved. This does not guarantee that a linked employer is legitimate; inspect the original message and destination.
- Uses explicit labels such as `Employer:`, `Position:`, `Location:`, and `Salary:` when unambiguous. A single HTML job anchor like `Technician at Example Company` can supply draft fields. Missing fields remain blank; repeated fields in digests are treated as ambiguous. It does not infer the employer from a sender address, verify hiring eligibility, or invent qualifications/deadlines.
- Multiple direct links can produce multiple proposals. No job is inserted or updated just by parsing an email. Candidate links are never automatically fed into an arbitrary web fetcher or application workflow.

The inbox displays up to 200 proposals, with the oldest pending items first, and reports the total pending count. As you review them, older queued items become accessible. Local private email previews persist until the database is removed; per-message deletion/export and mailbox-wide searching are not implemented.

## Database and privacy

Schema version **3** adds `email_settings`, `email_messages`, `email_events`, and `email_file_reads`. Its additive migration preserves existing profile, job, review, audit, and discovery records/settings. Back up private storage before upgrades, with the app stopped. No mailbox credentials are requested or stored.

The private SQLite database stores decoded headers, a text preview, warnings, extracted proposals, review notes, linked job IDs, and folder-check metadata. It does not save uploaded raw `.eml` bytes or attachment bodies; originals stay wherever you chose to keep them. The existing database file permissions and unencrypted-storage limitations still apply.

The public source package excludes real emails, message previews, private storage, credentials, diagnostic transcripts, and the folder-reader cache. Only synthetic messages generated inside tests are used in development. Imported email contents are data, never instructions for the application or an AI model. The parser does not update applicant facts, clear eligibility restrictions, approve preparation, submit applications, or authorize communications.

## Validation and next increment

Synthetic tests cover MIME parsing, headers, multiple links, HTML/attachment handling, size limits, untrusted message IDs, repeat imports, proposal approval/dismissal, existing-job preservation, atomic status updates, folder scanning, failure retention, request protections, and schema migration. Real browser and localhost checks still need the target laptop because the development sandbox blocks socket creation. No actual mailbox was read during development.

The next email increment is an explicitly authorized, read-only mailbox connector with secure OAuth storage, user-selected search/labels/date bounds, and provider-message idempotency. It must reuse this proposal/review boundary. Connecting GitHub or Gmail to ChatGPT does not automatically grant the local Python application a mailbox connection.


## Employer announcements and pending re-analysis

The parser recognizes explicit employer-alert wording such as “new employment opportunities” and “following new position is available for your consideration.” For a single announcement in the supported template, it proposes the exact position text, numeric requisition suffix, and an explicit employer recruitment sign-off. A contradictory subject/body identifier or multiple announcements is left unresolved; sender names, addresses, footer links, and Apply Now labels are not proof of job details or a job URL. Alert proposals never establish that an application was submitted.

For a previously imported **pending unknown** proposal, open **Review proposal → Re-analyze saved text**. This uses the already saved subject/preview only: it makes no network request, does not consume a Gmail polling interval, does not duplicate messages/proposals, and does not change an opportunity or application status. Existing nonempty proposed fields are preserved, recognized fields remain unverified, and the type/details update is audited. Reviewed proposals cannot be re-analyzed. Known proposal types are preserved.

The old importer did not retain hidden HTML destinations when they were unrecognized. Local re-analysis cannot recover them from the words “Apply Now.” If a job URL is missing, copy the actual opening link from the original email, review its destination, and paste it into the local job-review form; avoid unsubscribe/notification links. The app does not fetch that link. Title, employer, and original URL must be supplied/reviewed before an opportunity can be saved. Requisition ID is now visible in this review form and helps prevent duplicates. Broader multi-job digest parsing and source-specific link formats remain separate work.


## Visible single-job match summaries with tracking buttons

A supported match-email layout can be recognized from a visible three-line title/company/city-state block immediately preceding one `Salary:` line, when the email explicitly describes a job match or invites viewing the job description. The exact visible title, employer, location, and pay wording become unverified proposal fields. Multiple salary/job blocks, unsupported locations/layouts, and conflicting explicit fields are left for manual review rather than combined. This is a conservative single-summary recognizer, not a universal digest parser.

The same recognizer is available through **Re-analyze saved text** on an existing pending unknown proposal. Greeting names, claims about the recipient's skills/experience, benefits, feedback choices, profile edits, and footer links do not become applicant facts or job URLs. Indeed `cts.indeed.com/v3/...` tracking destinations are not decoded, followed, or promoted into an original job link. For a missing destination, open the job button yourself in the original email using the ordinary browser workflow, verify the listing, and copy the actual job-page address into the local review form. No extraction result establishes qualification or eligibility, and no opportunity/status change occurs merely by re-analyzing a proposal.
