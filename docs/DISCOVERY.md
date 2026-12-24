# Direct automatic job discovery

**Find jobs works independently of Gmail.** It reads supported public job feeds, fills listing details, and produces locally ranked opportunities. No per-job URL entry is needed for a successfully imported feed listing. Sources are opt-in; discovery does not search the entire internet or log into job-board accounts.

## Start or expand your searches

1. Restart the app and refresh the browser after an update. Use `.venv/bin/python start.py` if optional Gmail libraries were installed in that virtual environment; core-only installations can use `python3 start.py`.
2. Open **Find jobs**. Review the saved interests. **Add technical search terms** adds missing starter terms, including engineering, QA/testing, validation, DevOps, cybersecurity, internships and new-graduate wording, without replacing existing interests. The 30-interest limit still applies. These are search terms, never verified applicant qualifications.
3. Choose **Add North Bay & Bay Area employers** to add the nearby subset listed below, or add individual employer cards. ANYbotics remains an individual choice for other locations. Existing source selections are preserved. Up to five employer boards plus Remotive fit the six-feed limit.
4. Review preferred locations and the strict-location checkbox. Preferences can match words in either the listing location or title, so a Santa Rosa field-service title can match even if the provider's location field only says California. Remote/hybrid/on-site preferences use the location/workplace text rather than title wording, so an on-site Remote Sensing Engineer is not misread as remote work. Matching is text-based, not a commute-distance or eligibility determination. Unknown locations remain reviewable.
5. Review sources/schedule and choose **Save and find jobs**. This saves and explicitly enables public reading. New sources can run immediately; existing source cooldowns survive setup changes and restarts. Unchecking discovery and saving stops future searches.
6. Check **Recent search history** for added, existing, filtered, invalid, failed or skipped results. After the search finishes, open **Opportunities**. Each suggestion retains its source and original listing link; review requirements, actual location, current availability and private eligibility before preparing an application.

Source and term buttons modify the form only. They do not save preferences, enable new feeds, or make provider requests until you save/search. Closing the app or sleeping/shutting down the laptop pauses schedules. The in-process scheduler checks for due feeds about once a minute; no OS background service is installed.

## Employer source catalog

Catalog reviewed 2026-12-24 (older entry dates remain recorded). These are employer sources, not promises of a matching opening or qualification. Employer pages can change and feeds can be unavailable.

| Employer | Public board | Coverage to review | Nearby button |
| --- | --- | --- | --- |
| [LG Electronics](https://job-boards.greenhouse.io/lgelectronics) | Greenhouse `lgelectronics` | Electronics and field service; California service areas and other locations | Yes |
| [Redwood Credit Union](https://jobs.lever.co/redwoodcu/) | Lever `redwoodcu` | North Bay IT/operations and other teams; Santa Rosa, Napa and branch locations | Yes |
| [Atomic Machines](https://www.atomicmachines.com/join) | Greenhouse `atomicmachines` | Manufacturing, equipment, software and robotics-related work; Emeryville/Santa Clara | Yes |
| [Form Energy](https://formenergy.com/careers/open-jobs/) | Ashby `formenergy` | Battery engineering, testing and manufacturing; Berkeley and other US sites | Yes |
| [ANYbotics](https://www.anybotics.com/about-us/careers/) | Lever `anybotics` | Robotics/field engineering, including international locations | Individual choice |

Source verification references include the hosted employer boards above, Atomic Machines' official link to its Greenhouse board, Form Energy's official careers pages, and [Ashby's Form Energy customer page](https://www.ashbyhq.com/customers/form-energy). This is public-page/board identification, not a successful live connection test for every endpoint. Direct public HTTP smoke testing was blocked by DNS/network restrictions in development; each source still needs a laptop check through normal search history. No current job counts or applicant eligibility conclusions are embedded in the catalog.

## Supported public feed adapters

| Provider | Endpoint and behavior |
| --- | --- |
| Remotive | `GET https://remotive.com/api/remote-jobs?limit=200`; up to 200 recent remote listings, attributed and linked to Remotive |
| Greenhouse | `GET https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true`; published employer listing text |
| Lever | `GET https://api.lever.co/v0/postings/{board}?mode=json&limit=500`; global instance only, up to 500 postings without further pagination |
| Ashby | `GET https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true`; only explicitly listed postings, full available descriptions, multiple locations, workplace type, supplied compensation text |

Documentation: [Remotive public API](https://github.com/remotive-com/remote-jobs-api/blob/main/README.md), [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html), [Lever Postings API](https://github.com/lever/postings-api), [Ashby public Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api). Remotive listings are delayed by 24 hours, require attribution/backlinks, and must not be republished as a third-party job feed.

Ashby uses only a validated public board name and fixed provider host, with no API key, login, candidate, or submission endpoint. Unlisted/link-only postings are excluded. Hosted job URLs must match the configured board; apply URLs are not used as listing links. Missing data stays unknown. Ashby's `isRemote` can cover hybrid work, so the adapter uses `workplaceType` when supplied and otherwise retains that ambiguity. Compensation text is copied, not estimated or converted. Published dates are not treated as application deadlines.

## Matching and preserved records

Title interests use a small related-term vocabulary; verified profile facts may contribute to local suggestion reasons when mentioned in a description. These suggestions never add qualifications to the profile or establish that full mandatory requirements are met. The separate screening classification still requires explicit evidence and review. Preferred qualification gaps do not reject an opportunity.

Career-title priority is recomputed for saved opportunities: junior/trainee/apprentice/early-career/Tier I titles sort ahead of unspecified and senior/Tier III titles within the existing classification/field group. Stretches remain reviewable. Saved intake scores are snapshots; career badges/order are current after reload. Remote does not imply worldwide work eligibility.

Provider IDs and canonical URL/role identities prevent obvious duplicate intake. Repeat sightings update discovery metadata/relevance but preserve saved listing text, manual edits, reviews, submission records and approval history. A provider description change is not silently merged into reviewed content. Missing jobs are not automatically marked closed: limited or filtered feeds are not proof of expiration. Source keys and cooldowns are unchanged by this expansion; no schema migration is needed.

## Resource, privacy and access boundaries

- At most six configured feeds, processed sequentially; 12-second request timeout, 8 MB response limit and 1,000-row safety cap per response. No arbitrary URL fetcher, redirects, pagination beyond stated caps, CAPTCHA solving or account scraping.
- Persisted per-source minimum intervals are 6, 12, 24 or 48 hours (default 24), including manual searches and failures. Restarting or editing a source does not reset its due time. Interrupted runs remain visible and can be marked interrupted at their next due claim.
- Outbound requests contain fixed public endpoints, board names and generic headers only. Applicant identity, email, skills, location preferences, authorization and private notes stay local; no cookies/passwords are sent to providers.
- Retrieved job data stays in the private local database and is excluded from public source packages. Core discovery adds no Python dependencies or account keys.
- LinkedIn, Indeed, Handshake, Keysight, CalJOBS and Sonoma County Job Link are not general-purpose crawler integrations. Use their permitted workflows and selected authorized alerts/manual intake. Optional Gmail is a separate implemented intake path; see [GMAIL_SETUP.md](GMAIL_SETUP.md).

## Acceptance

Synthetic tests cover adapter fields, public visibility, URL/board identity, invalid payloads/versions, location-title matching, unchanged saved interests, duplicate preservation, request bounds, cooldowns, source opt-in, scheduler behavior, migrations and protected routes. Hosted CI can validate code/local-HTTP behavior without contacting job providers. Live feed reachability, practical location coverage and browser interaction still need owner acceptance on the laptop. No real applicant database is used in these development tests.
