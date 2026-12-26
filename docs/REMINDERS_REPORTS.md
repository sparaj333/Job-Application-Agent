# Local reminders and saved daily reports

These features organize actions for the applicant. They do not send emails, contact employers, change application status, or submit anything.

## Reminder tasks

Open **Reminders**, select a saved job, enter a task title and due date, and optionally add private notes. Dates are your choices; the app does not infer when an employer should be contacted. A task can be due today, overdue, or in the future.

Mark a task done, dismiss it, reopen it, or snooze it to today/a future date. Repeat creation of the same job/title/date reuses the existing task. Revision checks reject stale updates from an old browser view. Completing or snoozing does not contact anyone or alter the job's listing, application status, profile, or draft approval.

Reminder tasks are separate from the existing follow-up date field on a job. The Daily report shows both: due reminder tasks and follow-up dates recorded on jobs. Completing a task does not erase a job's original follow-up date. This separation preserves the recorded listing/application information; there is no automatic synchronization between the two fields in this increment.

The dashboard shows open tasks by default; enable the checkbox to see completed/dismissed tasks. Overdue tasks are labeled. There are no browser push, sound, OS notification, calendar-account, or email-notification integrations yet.

## Daily snapshots

The **Daily report** remains a live report when refreshed. It now also has:

- **Save today's snapshot now**: stores one private Markdown report for the local calendar date.
- An opt-in daily schedule with a time in the laptop's local timezone (default 18:00; schedule initially disabled).
- A list of the latest 30 saved snapshots, with local viewing/download.

Snapshots summarize new opportunities, review/prepared-package queues, pending employer decisions, upcoming deadlines, follow-up dates, local due tasks, pending email proposal counts, and recent feed-run counts. Dedicated private profile/eligibility/evidence notes, email bodies, recruiter notes, and task notes are not copied into the snapshot. User-entered job/task titles still appear, so snapshots remain private records.

Only one snapshot is saved per local date. Repeated manual or scheduler requests return the existing report rather than overwriting history. Changes later that day appear in the live report; they do not rewrite the earlier snapshot. The snapshot displays its saved timestamp so the difference is visible.

The scheduler checks approximately once a minute while the app is running. If you start the app after the configured time, it can save today's overdue snapshot. It does not reconstruct reports for earlier missed days, run while the laptop is off, or install an automatic startup service. On restart, the database prevents another snapshot for the same date. Turning off the schedule does not delete prior snapshots.

## Storage, upgrades, and privacy

Schema **5** adds `reminder_tasks`, `digest_settings`, and `daily_reports`. The additive upgrade preserves previous profile, jobs, review/audit history, discovery/email configuration, and draft revisions. Back up private storage with the app stopped before upgrades.

All tasks, notes, snapshots, and schedule settings stay in the existing private SQLite database outside Git. Snapshots are written to that database, not automatically to the source folder or a cloud service. Downloads require the local browser session. Generated `daily-report-*.md` downloads are excluded by `.gitignore` if saved in the project accidentally; review all staged files before publishing.

Synthetic tests cover duplicate tasks, overdue/snooze/completion handling, stale requests, unchanged application approvals, report-time validation, scheduling decisions, restart idempotency, snapshot history, private-note exclusions, protected routes/downloads, and migration from schema 4. Actual browser/scheduler acceptance still needs the laptop; the development sandbox cannot run a listening localhost server.

## Local acceptance

Use synthetic data and a disposable database. Add a reminder due today, check it appears in the live report, mark it done, then reopen/snooze it and verify the due list changes. Confirm no listing/status/draft approval is modified. Save a snapshot; change a task or add another job and verify the live report changes while the saved snapshot stays unchanged. Enable a schedule earlier than the current local time, wait for a scheduler check with the app running, restart, and confirm only one snapshot exists for that day. Inspect downloaded Markdown for private-note exclusions. No real employer contact is involved.


## Daily shortlist and preferences (2026-12-25)

The live report and newly saved snapshots include up to ten active, unsubmitted opportunities in a daily shortlist. Applicant profile now lets you set work arrangement, acceptable commute-area text, and minimum advertised USD pay per year or hour. Career/title cues, explicit matching pay, location text and near deadlines contribute explained review-order points. No hours, exchange rates or travel times are assumed. Unknown or lower pay, uncertain arrangements and reasonable stretches remain reviewable. The job's qualification/eligibility classification is displayed separately and is never cleared by ranking. Saving profile preferences invalidates preparation approvals like other profile edits. Previously saved snapshots remain unchanged.
