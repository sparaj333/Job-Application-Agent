# Automatic job discovery — first increment

This increment adds read-only job finding to the local workspace. After a one-time setup, listings are retrieved automatically, the listing form is filled from provider data, and locally ranked suggestions appear under Opportunities. You do not need to enter a URL for each discovered job. Manual intake remains available.

## Start using it

1. Stop any older running app with Ctrl+C. From the updated checkout, run `python3 start.py` and refresh http://127.0.0.1:8765.
2. Open **Find jobs** (or **Find jobs for me** on Opportunities).
3. Review the job-interest keywords. Enter preferred location text, or leave it blank to use locations from your applicant profile. These settings are stored locally. Unknown/different locations stay reviewable unless you explicitly select strict location filtering.
4. Leave Remotive checked for the starter remote-job feed. Select **Add starter employers** to add LG Electronics and ANYbotics without entering tokens, or add employers individually using their cards. For another employer using Greenhouse or Lever, select the provider and enter its official public board token and employer name once. A board token comes from the employer's public careers link, not from a private recruiter dashboard.
5. Set the automatic-check interval and schedule. **Save and find jobs** enables public-feed reading and starts a background check. Check history shows new, existing, filtered, unreadable, and failed results. Existing feed cooldowns also apply to this button.
6. Review discovered jobs under Opportunities. The original source link and “Why this job was suggested” explain the recommendation. Screening remains provisional until you verify the listing's requirements and resolve eligibility questions.
7. Uncheck **Public job discovery enabled** and save to stop future searches. A request already in progress may finish downloading, but the worker checks the enabled setting before importing further candidates. Already imported jobs remain saved.

Search settings and rate-limit timestamps survive restarts. With scheduling on, the app checks for due feeds about once a minute and runs an overdue check after startup. It only runs while the laptop and app are running. There is no operating-system startup service or off-device worker.

## Supported public feeds

| Provider | Scope and attribution | Request behavior |
| --- | --- | --- |
| Remotive | Up to 200 recent remote listings; provider/employer/title/location/pay when supplied; source named and original Remotive URL retained | Fixed GET to `https://remotive.com/api/remote-jobs?limit=200` |
| Lever Postings API | Up to 500 public postings per configured global Lever employer board, using the hosted listing URL; supplied location/workplace type and salary data are retained | Fixed-host GET to `https://api.lever.co/v0/postings/{board}?mode=json&limit=500` |
| Greenhouse Job Board API | Published jobs from each employer board you configure once; no search across every Greenhouse employer | Fixed-host GET to `https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true` |

Provider documentation reviewed 2026-12-23:

- [Remotive public API](https://github.com/remotive-com/remote-jobs-api/blob/main/README.md): source attribution and Remotive backlinks are required; listings are delayed by 24 hours; the provider recommends no more than four requests per day. Do not republish the feed to third-party job sites. This app displays it only in the user's local workspace and does not include fetched listings in public source packages.
- [Lever public Postings API](https://github.com/lever/postings-api): public listing reads use the documented JSON endpoint. No application or candidate endpoint is called. This adapter supports the global `api.lever.co` instance, not the EU instance; it does not paginate beyond its 500-post request cap.
- [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html): published job-list GET requests are available without application-submission credentials. The implementation uses only reads; it does not call an application endpoint.

The app defaults to a 24-hour per-feed interval and permits 6, 12, 24, or 48 hours. Source claims are persisted before the request, including failed attempts, and cannot be bypassed by repeatedly pressing Search or restarting the app. There are no rapid retries or redirect-following. A bad board token, blocked connection, oversized response, malformed JSON, or provider error is recorded as a failure rather than a successful empty search. The configured interval also applies after HTTP 429 responses; it is not a provider-issued retry guarantee. Review current provider rules before adding new adapters or increasing coverage.

## What gets filled automatically

Employer, title, original URL, provider, location, salary when explicitly supplied, listing description, and provider requisition ID when available. Recognized requirement headings produce preliminary mandatory/preferred lists. No salary, deadline, recruiter, or legal answer is guessed when absent. HTML is converted to plain text; embedded scripts and styles are discarded.

Suggestions require a configured title phrase or one of its documented related-title expansions. For example, IT support also considers desktop support/helpdesk/service desk, robotics considers mechatronics, and manufacturing considers assembler/production technician. Case, word boundaries, and common hyphen variants are normalized. Custom phrases remain literal. Substring matches such as “IT” inside “writer” or “Java” inside “JavaScript” are excluded. Score explanations can include location-text matches and mentions of verified profile facts in the description. Senior-looking titles receive a lower score but remain reviewable as stretches. This is deterministic text matching, not an AI assessment or proof of qualification. The vocabulary in `jobagent/matching.py` is deliberately small and can still miss alternate titles. Expanded terms affect suggestions only: exact-evidence qualification screening is unchanged.

Fetched jobs always start with requirements unreviewed and export/eligibility review unresolved. The suggestion score is separate from the four-way screening classification. A newly discovered job may be relevant and still show **eligibility confirmation required**. “Remote” does not mean it accepts applicants from every country or state.

## Privacy and boundaries

The outbound requests contain only a fixed public-feed URL and generic headers. No applicant name, email, skills, locations, work authorization, or private notes are sent as query parameters, headers, request bodies, or cookies. Profile matching happens locally after the feed arrives. Configuring a Greenhouse employer reveals a request for that public board, not applicant information.

No arbitrary URLs can be configured as feed endpoints. Only the documented provider hosts and validated board tokens are used. The client uses normal TLS validation, GET requests, a timeout, an 8 MB response cap, a 1,000-row cap, and no redirect-following. It never attempts CAPTCHA solving, account login, job-board scraping, application submission, or employer messaging.

A source being in this list is not a promise of permanent provider availability or universal integration permission. This is a local personal-use feature, not a service for republishing collected job listings.

## Persistence, duplicates, and old listings

SQLite schema 2 adds `discovery_config`, `discovery_sources`, `discovery_runs`, and `discovery_items`. The additive migration preserves schema-1 profile, jobs, reviews, and audit records and initializes discovery as disabled. Back up real data before future upgrades.

Each imported item has its provider ID, linked job ID, first/last seen timestamps, and locally computed relevance explanation. Repeat sightings update discovery metadata without overwriting manually edited job fields, review notes, statuses, or submission history. Existing canonical URL/role identities are reused where possible. Provider-ID matching and source claiming are transactional.

Consequences: edited provider descriptions are not automatically merged into a previously saved job, and a later sighting does not certify that the saved description is current. Open the original listing before applying. Missing jobs are not automatically marked closed because a feed may be limited, truncated, filtered, or temporarily incomplete. Deadline/manual closure behavior remains unchanged. Cross-source duplicates with inconsistent IDs/names/locations may still need review.

A run left unfinished after process/power interruption remains visible. At the next due claim for that source, the earlier run is marked interrupted; imports already committed remain. There is no tested guarantee of recovery from disk corruption or abrupt power loss.

## Limits of this increment

- This searches supported public feeds, not the entire internet or every employer. It does not integrate Indeed, LinkedIn, Handshake, Keysight, CalJOBS, Sonoma County Job Link, or Gmail yet; those labels still support manual intake.
- Remotive is remote-focused and limited to 200 recent posts. Greenhouse/Lever employer feeds expand coverage but do not search all employers. The starter set is small; manufacturing/electronics coverage still needs additional reviewed employer feeds or authorized alerts.
- Automatic suggestions depend on the interests/locations/profile you enter. No verified facts or legal conclusions are created by discovery.
- The app has no process-independent scheduler, email notifications, generated application documents, submission automation, or automatic employer follow-ups.
- Live feed access and interactive browser acceptance could not be tested in the development sandbox, which blocks network sockets. Synthetic tests cover the adapters, request construction, imports, failure history, cooldowns, scheduling decisions, migration, and HTTP route protections. Actual provider access requires a laptop smoke check.

## Synthetic local acceptance

Run `python3 start.py --check` first. Then, using a disposable data directory and synthetic applicant facts, start the app, search the Remotive feed once, and inspect source attribution and counts. Repeat immediately: no second provider request should occur before the next-check time. Disable discovery and confirm subsequent clicks do not fetch. Verify failures remain visible when offline. Only add a Greenhouse board after checking that employer's official public careers link. Keep any test payloads/results out of public commits.

## Starter employers and title matching (second discovery increment)

The dashboard exposes an opt-in starter catalog, reviewed against public careers/hosted-board pages on 2026-12-23:

| Employer | Configured board | Reviewed public evidence |
| --- | --- | --- |
| LG Electronics | Greenhouse `lgelectronics` | [Employer-hosted public job board](https://job-boards.greenhouse.io/lgelectronics) includes electronics/manufacturing/service categories; locations vary |
| ANYbotics | Lever `anybotics` | [Official careers page](https://www.anybotics.com/about-us/careers/) links to its Lever postings, including field-engineering/technician roles |

These are suggestions for sources, not endorsements, qualification decisions, or guarantees of current openings. They include roles outside California and outside the U.S. Review geography, travel, qualifications, and eligibility for each job. Adding a starter changes the form only; the feed is used after saving settings. Existing selections, source cooldowns, and six-source limit remain in place. Re-adding an already selected starter does not duplicate it.

The new Lever adapter reads list payloads, preserves structured requirement sections for review, and uses supplied salary text/ranges without estimating missing compensation. A missing geographic location stays unknown even when workplace type says remote. Malformed records and mismatched provider-board listing links are excluded and counted. Existing profiles, jobs, saved sources, approvals, and schema version 2 are preserved; no new migration or real applicant-data read is needed for this increment.


## Career-level prioritization

The dashboard computes a current title-based career priority for all saved opportunities, including older imports, without a new provider request. Within the existing classification/target-field grouping, junior, trainee, apprentice, early-career, and Tier/Level I titles sort ahead of unspecified titles and titles suggesting seniority, including Tier/Level III. A Tier II title is left unclassified rather than assumed incompatible; a Python 3 version number or lead-free material wording is not treated as seniority. This is a small English title heuristic, not proof of duties, pay, qualification, or eligibility. Senior/stretch roles remain available. The intake suggestion score remains a saved snapshot; the career badge/order is current on reload.
