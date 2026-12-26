# Setup guide and current automation

Open **Setup guide** in the dashboard for an ordered walkthrough. It shows counts from saved profile/job data and links to the existing tabs. Visiting it refreshes local records only; it does not enable services, initiate a provider search, read an email folder, or grant account access. Counts are not eligibility determinations.

1. **Applicant profile:** enter accurate facts and evidence, location preferences, and private eligibility information. Mark verified facts **Use in drafts** only when their wording may appear in documents; separately confirm name/contact details.
2. **Find jobs:** set interests, select permitted public feeds/employer boards, enable discovery, then save/find. Starter sources are opt-in. Read [DISCOVERY.md](DISCOVERY.md) for limits/cooldowns and coverage.
3. **Opportunities:** review saved listings, separate mandatory/preferred requirements, and resolve private eligibility questions. Reasonable stretches remain available. Automatic suggestions do not independently prove qualification or listing availability.
4. **Email inbox:** choose `.eml` files or explicitly configure a private folder watcher. Review proposed jobs/tracking changes. Optional read-only direct Gmail now has [local setup instructions](GMAIL_SETUP.md); OAuth/keyring/live acceptance still needs the owner.
5. **Application drafts:** generate from allowed verified facts, review exact text and answers, approve the current revision, and download Word or Markdown. This is local preparation approval, not permission to send. See [APPLICATION_DRAFTS.md](APPLICATION_DRAFTS.md).
6. **Reminders / Daily report:** choose local task dates and optionally enable daily snapshots. Existing applied/interview records need actual submission evidence entered by the owner.

## Run and restart on the HP

Use an **Ubuntu terminal**, not the GitHub website. In the terminal running the old dashboard, press **Ctrl+C** once, then run:

```bash
cd ~/Job-Application-Agent
python3 start.py
```

Keep it open. Open <http://127.0.0.1:8765> and refresh with **Ctrl+Shift+R**. If there is no old process, simply run those commands. If the port is busy, check the other terminal for the running copy; do not start multiple copies or terminate unrelated processes. On another laptop, use its actual clone directory. A browser tab can close without stopping Python; stopping Python, sleeping, or shutting down pauses checks. No OS background service is installed.

Private records default to `~/.local/share/job-agent`; run/error transcripts from `start.py` default to `~/.local/state/job-agent/logs`. XDG variables/custom data settings can override paths; use the startup output as the reference. Earlier run logs are retained. Keep them private and redact before sharing. See [LOCAL_CHECK.md](LOCAL_CHECK.md) for target-laptop checks.

## Progress and limits

The implemented local workflow covers profile, storage, supported-feed discovery/ranking, selected-email intake, versioned review and basic document exports, tracking, local tasks, and report snapshots. It uses conservative rules/templates and does not call an AI model. This is a useful local agent foundation; coverage is limited to configured providers, not all job boards.

Still needed: real-laptop/browser/provider acceptance, wider verified employer coverage, live acceptance of the optional Gmail OAuth/keyring connection, richer evidence-backed tailoring and PDF layout, and permitted platform-specific application assistance. External submission and employer communications remain disabled. A broad estimate is around two-thirds of the feature areas prototyped, not a measured completion or production-readiness score.

GitHub synchronizes source/documentation, not the private database or logs. A Dell clone has separate local records by default. See [GITHUB_SETUP.md](GITHUB_SETUP.md) before transferring or publishing anything.


## Reliability tools added 2026-12-25

Use [private backup/recovery](BACKUP_RECOVERY.md) before upgrades or transferring records to another laptop. The snapshot tool verifies SQLite data and restores only to a new directory; archives contain private records and are not encrypted. Restores start with integrations off and approvals requiring renewed review. Under Applicant profile, set daily shortlist pay/arrangement/commute-area preferences; review the explained shortlist in Daily report. Setup guide displays saved connection health without provider polling. [Completed hosted acceptance](ACCEPTANCE_RESULTS.md) now includes real Chromium/Firefox workflows and LibreOffice text/pagination/page-boundary checks. The [target-desktop checklist](RELEASE_ACCEPTANCE.md) remains available for environment-specific appearance preferences; none of these checks is a legal determination.
