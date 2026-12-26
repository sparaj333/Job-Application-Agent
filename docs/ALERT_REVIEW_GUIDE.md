# Get usable jobs from a job-alert email

An imported email, an extracted job proposal and a saved opportunity are three different things. One alert may contain six jobs; each needs its own title, employer and opening link. A successful email import alone does not prove those fields were extracted correctly.

## Start with one original email

1. Restart the updated dashboard in your Ubuntu terminal: stop its old process with **Ctrl+C**, then run:

   ```bash
   cd ~/Job-Application-Agent
   .venv/bin/python start.py
   ```

2. Open **http://127.0.0.1:8765** and refresh with **Ctrl+Shift+R**.
3. In Gmail on your computer, open one of the job alerts. Use the message's **More → Download message** option. It saves an `.eml` file containing the original text and embedded hyperlinks. See [Google's download instructions](https://support.google.com/mail/answer/9261412?hl=en).
4. In the local dashboard's **Email inbox**, choose that file under **Import selected email files**. This is a local upload to your own application, not an upload to ChatGPT or GitHub. Do not paste OAuth files or account credentials.
5. If this exact original was imported before and has no reviewed decisions, check **Reprocess the same original .eml and replace pending proposals only**. Then select **Import and analyze selected emails**.
6. Review the proposal count and open **Review proposal** for one job. Confirm its title, employer, location, pay, source job ID and original URL. Select **Save reviewed decision** to create the opportunity. It should now appear under **Opportunities**, with its own details and IDs.

The reprocess option matches the original bytes against the saved digest. It retains older pending proposals as **superseded**, refreshes the private preview, and creates the corrected pending proposals. It does not change existing jobs, applications or reviews. Repeating an unchanged parse does not multiply proposals. If any proposal from that message was accepted or dismissed, replacement is blocked to protect those decisions. A changed/re-encoded file is treated as a distinct message, with a same-Message-ID warning when applicable; do not assume it replaced the old preview. If the status says **1 imported / 0 refreshed**, review the new proposals: it did not replace an older byte-different copy. Do not repeatedly import different copies to force replacement.

## What the parser can now do

| Email content | Result |
| --- | --- |
| Supported LinkedIn-style digest with six visible title/employer·location blocks and embedded direct job links | Separate proposals with each job's own company, title, location, pay, cleaned URL and literal platform job ID; repeated titles are matched using their card context |
| LinkedIn `/comm/jobs/view/...` email link | Extract the job ID already present in the path and save a clean `/jobs/view/ID` link, without visiting it or retaining tracking parameters |
| Direct Indeed, Handshake, Greenhouse, Lever, Ashby or Remotive opening link | Recognize supported link shapes and keep the platform identifier separately from employer requisitions |
| Copied digest text with no hyperlink destinations | Retain the visible job blocks, clearly missing URLs/IDs; never invent the hidden destinations |
| One-role employer announcement with an explicit requisition | Retain the explicit title/requisition and supported employer sign-off for review |
| An unfamiliar `Apply Now` destination | Show the labelled address as an unverified application reference; only an explicit owner review can place it into the job URL field |
| An opaque Indeed tracking reference | Show it as a tracking reference, not a verified opening URL; never decode/follow it or guess its job ID |

**Source job ID** means the identifier explicitly present in a posting link. **Employer requisition ID** means a number/code the employer explicitly supplied. They may be different. Known-link ID conflicts are rejected rather than silently saved. Older saved records also display IDs already present in supported posting links without rewriting stored records or invalidating approvals. A separately labelled feed-record ID identifies the discovery record and is not silently substituted for a different posting ID. Saving from a recognized board URL retains a source label such as `Email alert · LinkedIn`.

For multi-job alerts, the editable excerpt contains that proposal's extracted summary rather than the entire digest. This keeps another employer's salary or role out of the selected opportunity. The full saved email preview remains available for comparison. Required/preferred qualifications and eligibility remain unreviewed until you check the real listing.

## When fields are still missing

- **“Apply Now” is visible but URL is blank:** copied text does not contain the button's destination. Reprocess the original `.eml`; saved-text re-analysis cannot recover bytes that were never retained.
- **Only a tracking reference is shown:** open the original email yourself and inspect the actual opening through the platform's permitted normal workflow. Supply the original opening URL after review. The application does not follow tracking redirects or account-management links.
- **Reviewed decisions blocked reprocessing:** those records are protected. Inspect/edit the existing opportunity or review remaining proposals manually; do not delete records to force replacement.
- **A layout still produces wrong pairs:** that format needs a specific parser case. Record which fields were wrong and compare with the original locally. Do not claim every LinkedIn/Indeed/ATS email format works based on one successful example, and do not publish real email bodies or personalized links in an issue or commit.

Use one alert as the acceptance case before bulk imports. For a digest, count visible openings and compare each extracted card with its link and company. The current regression fixture is shaped like the earlier six-role example, including repeated titles, one salary, generic footer links and both plain/HTML alternatives. It is synthetic; passing it is not a claim that the owner's exact private email was read. The browser test reprocesses an older saved proposal, reviews a recovered ID/URL, saves a job, and verifies that subsequent replacement cannot overwrite the reviewed decision. The original-byte mismatch and unfamiliar formats above remain explicit limitations.


## Verified workflow evidence

[Hosted run 51941358857](https://github.com/sparaj333/Job-Application-Agent/actions/runs/51941358857) passed the expanded original-file → six recovered proposals → selected ID/URL review → saved opportunity → reviewed-decision protection workflow in real Chromium and Firefox. It also verified the fix for completed searches failing to refresh Opportunities. Both Python suites and document rendering passed. These fixtures reproduce known shapes; your particular original still needs comparison in the local dashboard. File reprocessing does not call Gmail and does not require waiting for Gmail's polling cooldown.
