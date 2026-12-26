/* Development/CI only. Run with pinned Playwright; never target a live server. */
const assert = require('node:assert/strict');
const {spawn, execFileSync} = require('node:child_process');
const fs = require('node:fs/promises');
const path = require('node:path');
const readline = require('node:readline');
const {once} = require('node:events');
const {chromium, firefox} = require('playwright');

const output = process.env.JOBAGENT_ACCEPTANCE_OUTPUT;
assert(output && path.isAbsolute(output), 'Use a new absolute synthetic output directory.');
const python = process.env.JOBAGENT_TEST_PYTHON || 'python3';
const root = path.resolve(__dirname, '..');
const summary = {synthetic_only: true, browsers: []};

async function waitFor(check, message) {
  const deadline = Date.now() + 30000;
  while (Date.now() < deadline) {
    if (await check()) return;
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  throw new Error(message);
}

async function run(name, engine) {
  const child = spawn(python, ['tests/acceptance_server.py'], {cwd: root, stdio: ['ignore', 'pipe', 'pipe']});
  let browser;
  const errors = [], outbound = [];
  const exited = once(child, 'exit');
  const lines = readline.createInterface({input: child.stdout});
  try {
    const ready = await Promise.race([
      once(lines, 'line').then(([line]) => JSON.parse(line)),
      exited.then(() => {throw new Error('Synthetic fixture did not start.');}),
      new Promise((_, reject) => {const timer = setTimeout(() => reject(new Error('Fixture startup timed out.')), 30000); timer.unref();})
    ]);
    assert.equal(ready.synthetic_only, true);
    assert.match(ready.origin, /^http:\/\/127\.0\.0\.1:\d+$/);
    browser = await engine.launch({headless: true});
    const context = await browser.newContext({viewport: {width: 1280, height: 900}, acceptDownloads: true});
    await context.route('**/*', route => {
      if (new URL(route.request().url()).origin === ready.origin) return route.continue();
      outbound.push('An external browser request was blocked.');
      return route.abort();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(15000);
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(ready.origin);
    await page.locator('#add-job').waitFor();
    const nav = tab => page.locator(`nav [data-tab="${tab}"]`).click();
    const state = () => page.evaluate(async () => (await fetch('/api/state')).json());
    const post = (url, body) => page.evaluate(async ({url, body}) => {
      const current = await (await fetch('/api/state')).json();
      const result = await fetch(url, {method:'POST', headers:{'Content-Type':'application/json', 'X-CSRF-Token':current.csrf}, body:JSON.stringify(body)});
      return {status:result.status, body:await result.json()};
    }, {url, body});
    await nav('profile');
    const profile = page.locator('#profile-form');
    for (const [field, value] of Object.entries({name:'Synthetic Acceptance Applicant', email:'synthetic@example.invalid', locations:'Santa Rosa', authorization_expires:'2099-12-31', authorization_evidence:'PRIVATE_ACCEPTANCE_ONLY evidence', private_notes:'PRIVATE_ACCEPTANCE_ONLY notes', preference_minimum_pay:'65000', preference_commute_locations:'Santa Rosa'})) await profile.locator(`[name="${field}"]`).fill(value);
    await profile.locator('[name="identity_confirmed"]').check();
    await profile.locator('[name="work_authorization"]').selectOption('yes');
    await profile.locator('[name="preference_arrangement"]').selectOption('hybrid');
    for (const fact of [{category:'skill', value:'Python'}, {category:'education', value:'Synthetic coursework — café résumé Ω'}]) {
      await page.locator('#add-fact').click();
      const row = page.locator('.fact-row').last();
      await row.locator('select').selectOption(fact.category);
      await row.locator('input:not([type="checkbox"])').nth(0).fill(fact.value);
      await row.locator('input:not([type="checkbox"])').nth(1).fill('PRIVATE_ACCEPTANCE_ONLY source');
      await row.locator('input[type="checkbox"]').nth(0).check();
      await row.locator('input[type="checkbox"]').nth(1).check();
    }
    await profile.getByRole('button', {name:'Save profile', exact:true}).click();
    await waitFor(async () => (await state()).profile.facts.length === 2, 'Verified GUI profile did not save.');
    assert.equal((await state()).profile.job_preferences.minimum_pay, 65000);
    await nav('discovery');
    await page.locator('#discovery-form [name="terms"]').fill('technician');
    await page.locator('#discovery-form [name="locations"]').fill('Santa Rosa');
    await page.getByRole('button', {name:'Save and find jobs', exact:true}).click();
    await waitFor(async () => (await state()).jobs.length === 1, 'Synthetic discovery did not populate a job.');
    await nav('opportunities');
    await page.locator('#jobs').getByRole('button', {name:/Review opportunity/}).click();
    assert.match(await page.locator('#detail-content').innerText(), /eligibility confirmation required/);
    await page.getByRole('button', {name:'Prepare local application draft', exact:true}).click();
    // Unresolved jobs may have drafts, but never approved downloads.
    await page.locator('#package-dialog[open]').waitFor();
    assert.equal(await page.getByRole('link', {name:'Download resume (Word)', exact:true}).count(), 0);
    const unresolved = await page.evaluate(async () => (await fetch('/api/packages')).json());
    assert.equal((await post(`/api/packages/${unresolved[0].id}/approve`, {revision:unresolved[0].revision, content_confirmed:true, note:'Synthetic unresolved approval must fail.'})).status,400);
    await page.locator('#close-package').click();
    await nav('opportunities');
    await page.locator('#jobs').getByRole('button', {name:/Review opportunity/}).click();
    await page.getByRole('button', {name:'Edit listing / follow-up', exact:true}).click();
    const jobForm = page.locator('#job-form');
    await jobForm.locator('[name="mandatory"]').fill('Python');
    await jobForm.locator('[name="preferred"]').fill('SQL');
    await jobForm.locator('[name="requirements_reviewed"]').check();
    await jobForm.locator('[name="export_review"]').selectOption('clear');
    await jobForm.locator('[name="eligibility_evidence"]').fill('PRIVATE_ACCEPTANCE_ONLY synthetic original listing reviewed.');
    await jobForm.getByRole('button', {name:'Save and evaluate', exact:true}).click();
    await waitFor(async () => (await state()).jobs[0].requirements_reviewed, 'Reviewed listing did not save.');
    await page.locator('#jobs').getByRole('button', {name:/Review opportunity/}).click();
    await page.getByRole('button', {name:'Prepare local application draft', exact:true}).click();
    await page.locator('#package-dialog[open]').waitFor();
    const dialog = page.locator('#package-dialog');
    await dialog.getByLabel('I reviewed the exact documents and all claims are supported by verified information.', {exact:true}).check();
    const stretch = dialog.getByLabel('I understand and accept the displayed qualification gaps for this stretch opportunity.', {exact:true});
    if (await stretch.isVisible()) await stretch.check();
    await dialog.getByLabel('Private approval note', {exact:true}).fill('PRIVATE_ACCEPTANCE_ONLY reviewed synthetic revision.');
    await dialog.getByRole('button', {name:'Approve this revision for local downloads', exact:true}).click();
    await dialog.getByRole('link', {name:'Download resume (Word)', exact:true}).waitFor();
    for (const [kind, label] of [['resume','Download resume (Word)'], ['cover-letter','Download cover letter (Word)']]) {
      const pending = page.waitForEvent('download');
      await dialog.getByRole('link', {name:label, exact:true}).click();
      await (await pending).saveAs(path.join(output, `${name}-${kind}.docx`));
    }
    await dialog.getByRole('button', {name:'Guide me through applying on the original site', exact:true}).click();
    await dialog.getByRole('heading', {name:'Apply through the original site', exact:true}).waitFor();
    assert.equal((await state()).jobs[0].submitted_at, '');
    await dialog.getByRole('button', {name:'Return to this opportunity to record an actual submission', exact:true}).click();
    await page.getByLabel('New application status', {exact:true}).selectOption('applied');
    await page.getByLabel('Review note', {exact:true}).fill('SIMULATED acceptance confirmation only.');
    const today = new Date().toISOString().slice(0,10);
    await page.getByLabel('External submission date (for manual records only)', {exact:true}).fill(today);
    await page.getByRole('button', {name:'Record decision', exact:true}).click();
    await waitFor(async () => (await state()).jobs[0].status === 'applied', 'Simulated tracking did not save.');
    await page.locator('#close-detail').click();
    await nav('report');
    await page.getByRole('heading', {name:'Your daily shortlist', exact:true}).waitFor();
    assert.match(await page.locator('#report-content').innerText(), /Pending employer decisions · 1/);
    await page.screenshot({path:path.join(output, `${name}-dashboard.png`), fullPage:true});
    await nav('setup');
    await page.getByRole('heading', {name:'Saved connection health', exact:true}).waitFor();
    assert.match(await page.locator('#setup-health').innerText(), /Gmail: disconnected|Gmail: setup required/);
    await page.setViewportSize({width:390,height:844});
    await page.screenshot({path:path.join(output, `${name}-mobile.png`), fullPage:true});
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    assert.equal(overflow, false, 'Mobile layout overflows the page.');
    // A profile edit must invalidate exact-version downloads, even after UI use.
    const before = await page.evaluate(async () => (await fetch('/api/packages')).json());
    assert.equal(before[0].effective_status,'approved');
    const current = await state();
    const saved = await post('/api/profile', {...current.profile, private_notes:'PRIVATE_ACCEPTANCE_ONLY changed source'});
    assert.equal(saved.status,200);
    const blocked = await page.evaluate(async id => (await fetch(`/api/packages/${id}/download?kind=resume&format=docx`)).status, before.at(-1).id);
    assert.equal(blocked,400);
    await page.setViewportSize({width:1280,height:900});
    await nav('email');
    const original = execFileSync(python, ['-c', "import sys; sys.path.insert(0,'tests'); from test_alert_extraction import digest; sys.stdout.buffer.write(digest())"], {cwd:root});
    await page.locator('#email-files').setInputFiles({name:'synthetic-digest.eml',mimeType:'message/rfc822',buffer:original});
    await page.locator('#email-refresh-original').check();
    await page.locator('#import-email-files').click();
    await waitFor(async () => (await page.locator('#email-import-status').innerText()).includes('6 refreshed proposal(s)') && await page.locator('#email-events .card').count() === 6, 'Original email did not recover six job proposals.');
    assert.equal(await page.locator('#email-events .card').count(),6);
    await page.locator('#email-events .card').first().getByRole('button',{name:'Review proposal →',exact:true}).click();
    const review = page.locator('#email-review-dialog');
    assert.equal(await review.getByLabel('Source job ID — extracted from link; verify',{exact:true}).inputValue(),'101001');
    assert.equal(await review.getByLabel('Employer requisition ID — only if explicitly shown',{exact:true}).inputValue(),'');
    assert.equal(await review.getByLabel('Original job URL — verify',{exact:true}).inputValue(),'https://www.linkedin.com/jobs/view/101001');
    assert.doesNotMatch(await review.getByLabel('Listing text / reviewed alert excerpt',{exact:true}).inputValue(),/Example Payments/);
    await review.getByLabel('Private review / evidence note',{exact:true}).fill('Synthetic original alert and selected posting reviewed.');
    await review.getByRole('button',{name:'Save reviewed decision',exact:true}).click();
    await waitFor(async () => (await state()).jobs.length === 2, 'Reviewed email proposal did not become an opportunity.');
    const emailJob = (await state()).jobs.find(job => job.source.includes('LinkedIn'));
    assert.equal(emailJob.source_job_id,'101001');
    assert.equal(emailJob.requisition_id,'');
    assert.equal(emailJob.screening.classification,'eligibility confirmation required');
    await page.locator('#import-email-files').click();
    await waitFor(async () => (await page.locator('#email-error').innerText()).includes('reviewed decisions'), 'Reprocessing did not preserve reviewed decisions.');
    assert.equal((await state()).jobs.length,2);
    await page.screenshot({path:path.join(output,`${name}-email-workflow.png`),fullPage:true});
    assert.deepEqual(errors, [], 'Browser JavaScript errors occurred.');
    assert.deepEqual(outbound, [], 'Application attempted an external browser request.');
    summary.browsers.push({name, profile:true, discovery:true, review:true, downloads:true, manual_handoff:true, simulated_tracking:true, health:true, mobile:true, stale_download_blocked:true, original_email_reprocessed:true, six_job_links_and_ids:true, email_saved_as_job:true, reviewed_email_preserved:true, external_requests:0, page_errors:0});
  } finally {
    if (browser) await browser.close();
    lines.close();
    child.kill('SIGTERM');
    await Promise.race([exited, new Promise(resolve => {const timer=setTimeout(() => {child.kill('SIGKILL');resolve();},10000);timer.unref();})]);
  }
}

(async () => {
  await fs.mkdir(output, {recursive:false, mode:0o700});
  for (const [name, engine] of [['chromium',chromium], ['firefox',firefox]]) await run(name,engine);
  await fs.writeFile(path.join(output,'browser-summary.json'), JSON.stringify(summary,null,2));
  console.log('Synthetic Chromium and Firefox GUI acceptance passed; no external browser requests.');
})().catch(async error => {
  const message = String(error.stack || error).replaceAll('%','%25').replaceAll('\r','%0D').replaceAll('\n','%0A');
  console.error('::error title=Synthetic browser acceptance::' + message);
  if (process.env.GITHUB_OUTPUT) await fs.appendFile(process.env.GITHUB_OUTPUT, 'result=' + String(error).replace(/[\r\n]/g,' ').slice(0,350) + '\n');
  process.exitCode=1;
});
