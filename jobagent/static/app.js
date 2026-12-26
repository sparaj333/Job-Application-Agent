'use strict';
let state = {jobs: [], profile: {facts: []}};
const $ = s => document.querySelector(s);
const split = s => s.split('\n').map(x => x.trim()).filter(Boolean);
function node(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
function button(label, action, cls) { const b = node('button', label, cls); b.type = 'button'; b.addEventListener('click', action); return b; }
function notify(message, error = false) { const n = $('#notice'); n.textContent = message; n.className = error ? 'error' : 'success'; }
async function api(path, data) {
  const response = await fetch(path, data === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': state.csrf}, body: JSON.stringify(data)});
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'Request failed.');
  return body;
}
function safe(action) { return async (...args) => { try { await action(...args); } catch (e) { notify(e.message, true); } }; }
async function refresh() { state = await api('/api/state'); renderJobs(); }
function option(value, label = value) { const o = node('option', label); o.value = value; return o; }
function metrics() {
  const groups = [['Opportunities', state.jobs.length], ['Strong matches', state.jobs.filter(j => j.screening.classification === 'strong match' && !j.screening.expired).length], ['Awaiting review', state.jobs.filter(j => j.status === 'awaiting_review').length], ['Applications recorded', state.jobs.filter(j => j.submitted_at).length]];
  $('#metrics').replaceChildren(...groups.map(([label, count]) => { const el = node('div', undefined, 'metric'); el.append(node('strong', String(count)), node('span', label)); return el; }));
}
function renderJobs() {
  metrics();
  const search = $('#search').value.toLowerCase();
  const jobs = state.jobs.filter(j => [j.title, j.employer, j.location, j.source].join(' ').toLowerCase().includes(search) && (!$('#match-filter').value || j.screening.classification === $('#match-filter').value) && (!$('#status-filter').value || j.status === $('#status-filter').value) && (!$('#hide-expired').checked || !j.screening.expired));
  const rank = j => (j.screening.expired ? 20 : 0) + ({'strong match': 0, 'reasonable stretch': 2, 'eligibility confirmation required': 4, 'incompatible': 8}[j.screening.classification]) + (j.screening.priority === 'target field' ? 0 : 1);
  jobs.sort((a, b) => rank(a) - rank(b) || (a.career_priority?.rank ?? 1) - (b.career_priority?.rank ?? 1) || (b.discovery?.relevance.score || 0) - (a.discovery?.relevance.score || 0));
  const cards = jobs.map(j => {
    const card = node('article', undefined, 'card');
    card.append(node('span', j.source + ' · ' + j.screening.priority, 'eyebrow'), node('h3', j.title), node('p', j.employer + (j.location ? ' · ' + j.location : '')));
    const badges = node('div', undefined, 'badges'); badges.append(node('span', j.screening.classification, 'badge ' + (j.screening.classification === 'strong match' ? 'green' : '')));
    if (j.career_priority) badges.append(node('span', j.career_priority.label, 'badge'));
    if (j.screening.expired) badges.append(node('span', 'Expired / closed', 'badge danger'));
    if (j.discovery) card.append(node('p', 'Found automatically · intake suggestion score ' + j.discovery.relevance.score, 'hint'));
    if (j.discovery?.source_key === 'remotive:') {
      const source = node('a', 'Source: Remotive ↗', 'source-link'); source.href = j.url; source.target = '_blank'; source.rel = 'noopener noreferrer'; card.append(source);
    }
    card.append(badges, node('p', (j.salary || 'Pay not recorded') + ' · ' + j.status.replaceAll('_', ' '), 'hint'));
    if (j.deadline) card.append(node('p', 'Deadline: ' + j.deadline, 'hint'));
    card.append(button('Review opportunity →', () => showDetail(j.id))); return card;
  });
  $('#jobs').replaceChildren(...(cards.length ? cards : [node('div', 'No opportunities here yet. Add a listing, or adjust your filters.', 'empty')]));
}
function addFact(fact = {}) {
  const row = node('div', undefined, 'fact-row');
  const category = node('select'); category.setAttribute('aria-label', 'Fact category');
  ['skill', 'education', 'experience', 'certification', 'other'].forEach(v => category.append(option(v))); category.value = fact.category || 'skill';
  const value = node('input'); value.placeholder = 'Precise fact'; value.setAttribute('aria-label', 'Applicant fact'); value.value = fact.value || ''; value.maxLength = 2000;
  const evidence = node('input'); evidence.placeholder = 'Evidence or explicit attestation'; evidence.setAttribute('aria-label', 'Fact evidence'); evidence.value = fact.evidence || ''; evidence.maxLength = 2000;
  const label = node('label', undefined, 'check'); const verified = node('input'); verified.type = 'checkbox'; verified.checked = fact.verified === true; label.append(verified, document.createTextNode('Verified'));
  const shareLabel = node('label', undefined, 'check'); const share = node('input'); share.type = 'checkbox'; share.checked = fact.shareable === true; share.disabled = !verified.checked; shareLabel.append(share, document.createTextNode('Use in drafts')); verified.addEventListener('change', () => { share.disabled = !verified.checked; if (!verified.checked) share.checked = false; });
  row.append(category, value, evidence, label, shareLabel, button('Remove', () => row.remove())); $('#facts').append(row);
}
function renderProfile() {
  const form = $('#profile-form');
  const prefs = state.profile.job_preferences || {arrangement: 'any', minimum_pay: 0, pay_period: 'year', commute_locations: []};
  for (const [key, value] of Object.entries(prefs)) form.elements['preference_' + key].value = Array.isArray(value) ? value.join('\n') : value;
  for (const [key, value] of Object.entries(state.profile)) { if (key !== 'facts' && form.elements[key]) { if (form.elements[key].type === 'checkbox') form.elements[key].checked = value === true; else form.elements[key].value = Array.isArray(value) ? value.join('\n') : value; } }
  $('#facts').replaceChildren(); state.profile.facts.forEach(addFact);
}
async function saveProfile(event) {
  event.preventDefault(); const raw = Object.fromEntries(new FormData(event.target)); raw.locations = split(raw.locations); raw.identity_confirmed = event.target.elements.identity_confirmed.checked; raw.authorization_no_expiry = event.target.elements.authorization_no_expiry.checked;
  raw.job_preferences = {arrangement: raw.preference_arrangement, minimum_pay: Number(raw.preference_minimum_pay), pay_period: raw.preference_pay_period, commute_locations: split(raw.preference_commute_locations)};
  raw.facts = [...document.querySelectorAll('.fact-row')].map(row => { const [category, value, evidence] = row.querySelectorAll('select,input:not([type=checkbox])'); return {category: category.value, value: value.value, evidence: evidence.value, verified: row.querySelectorAll('[type=checkbox]')[0].checked, shareable: row.querySelectorAll('[type=checkbox]')[1].checked}; });
  await api('/api/profile', raw); await refresh(); notify('Profile saved. Any preparation approvals now require a new review.');
}
function editJob(job) {
  const form = $('#job-form'); form.reset(); $('#job-error').textContent = '';
  $('#job-heading').textContent = job ? 'Edit opportunity' : 'Add opportunity';
  form.elements.id.value = job?.id || '';
  if (job && ![...form.elements.source.options].some(o => o.value === job.source)) form.elements.source.append(option(job.source));
  if (job) for (const [key, value] of Object.entries(job)) { const field = form.elements[key]; if (field) { if (field.type === 'checkbox') field.checked = value === true; else field.value = Array.isArray(value) ? value.join('\n') : value; } }
  $('#job-dialog').showModal();
}
async function saveJob(event) {
  event.preventDefault();
  try {
    const form = event.target; const raw = Object.fromEntries(new FormData(form));
    for (const field of ['requirements_reviewed', 'closed']) raw[field] = form.elements[field].checked;
    for (const field of ['mandatory', 'preferred']) raw[field] = split(raw[field]);
    await api(raw.id ? `/api/jobs/${raw.id}/edit` : '/api/jobs', raw); $('#job-dialog').close(); await refresh(); notify('Opportunity saved and evaluated. No external action taken.');
  } catch (e) { $('#job-error').textContent = e.message; }
}
function list(items) { const ul = node('ul'); items.forEach(item => ul.append(node('li', item))); return ul; }
function showDetail(id) {
  const job = state.jobs.find(j => j.id === id); const s = job.screening;
  $('#detail-title').textContent = job.title;
  const body = $('#detail-content'); body.replaceChildren(node('p', `${job.employer} · ${job.location || 'Location unknown'} · ${job.source}`), node('span', s.classification, 'badge'), node('p', `Availability: ${s.availability}. Status: ${job.status.replaceAll('_', ' ')}.`));
  if (job.discovery) {
    body.append(node('h3', 'Why this job was suggested'), list(job.discovery.relevance.reasons), node('p', 'Discovered ' + new Date(job.discovery.first_seen).toLocaleString() + '. Suggestions are provisional; qualification and eligibility checks still require review.', 'hint'));
  }
  const link = node('a', job.discovery?.source_key === 'remotive:' ? 'View this job on Remotive ↗' : 'Open original listing ↗'); link.href = job.url; link.target = '_blank'; link.rel = 'noopener noreferrer'; body.append(link);
  body.append(node('h3', 'Screening evidence'), list(s.reasons));
  if (s.questions.length) body.append(node('h3', 'Needs your confirmation'), list(s.questions));
  for (const [label, values] of [['Mandatory qualifications', s.mandatory], ['Preferred qualifications', s.preferred]]) {
    body.append(node('h3', label), values.length ? list(values.map(r => `${r.supported ? 'Verified evidence' : 'Not yet supported'}: ${r.requirement}${r.evidence ? ' — ' + r.evidence : ''}`)) : node('p', 'No structured qualifications recorded.', 'hint'));
  }
  if (job.eligibility_evidence) body.append(node('h3', 'Private eligibility review'), node('p', job.eligibility_evidence));
  body.append(node('p', `Deadline: ${job.deadline || 'not recorded'} · Follow-up: ${job.follow_up || 'not set'}`, 'hint'));
  if (job.source_job_id || job.requisition_id) body.append(node('p', `Source job ID: ${job.source_job_id || 'not extracted'} · Employer requisition ID: ${job.requisition_id || 'not supplied'}`, 'hint'));
  if (job.discovery?.external_id) body.append(node('p', `Feed record ID (${job.discovery.source_key}): ${job.discovery.external_id}`, 'hint'));
  if (job.recruiter) body.append(node('p', 'Recruiter / contact: ' + job.recruiter));
  if (job.submitted_at) body.append(node('p', 'Externally submitted on: ' + job.submitted_at));
  const details = node('details'); details.append(node('summary', 'Full listing text'), node('pre', job.description || 'Not recorded.')); body.append(details);
  const draftError = node('p', '', 'error'); draftError.setAttribute('role', 'alert');
  body.append(button('Prepare local application draft', async () => { try { const pkg = await api(`/api/jobs/${id}/prepare`, {}); $('#detail-dialog').close(); await tab('packages'); await showPackage(pkg.id); } catch (error) { draftError.textContent = error.message; } }), draftError);
  body.append(button('Edit listing / follow-up', () => { $('#detail-dialog').close(); editJob(job); }));
  const form = node('form', undefined, 'panel');
  form.append(node('h3', 'Review and tracking'), node('p', 'Approval authorizes preparation only. Submission and employer messages are disabled. Draft documents have their own revision review queue.', 'hint'));
  const status = node('select'); status.setAttribute('aria-label', 'New application status'); state.statuses.forEach(v => status.append(option(v, v.replaceAll('_', ' ')))); status.value = job.status;
  const note = node('textarea'); note.placeholder = 'Review note / manual submission evidence (private)'; note.setAttribute('aria-label', 'Review note');
  const submitted = node('input'); submitted.type = 'date'; submitted.value = job.submitted_at; const dateLabel = node('label', 'External submission date (for manual records only)'); dateLabel.append(submitted);
  const error = node('p', '', 'error'); error.setAttribute('role', 'alert');
  const save = node('button', 'Record decision', 'primary'); save.type = 'submit'; form.append(status, note, dateLabel, error, save);
  form.addEventListener('submit', async e => { e.preventDefault(); try { await api(`/api/jobs/${id}/status`, {status: status.value, note: note.value, submitted_at: submitted.value}); await refresh(); showDetail(id); notify('Decision recorded locally. Nothing was submitted or sent.'); } catch (ex) { error.textContent = ex.message; } });
  body.append(form);
  if (job.reviews?.length) {
    body.append(node('h3', 'Review and tracking history'), list(job.reviews.map(r => `${r.timestamp} · ${r.decision.replaceAll('_', ' ')}${r.note ? ' — ' + r.note : ''}`)));
  }
  if (!$('#detail-dialog').open) $('#detail-dialog').showModal();
}
async function report() {
  const data = await api('/api/report'); await loadReportSchedule(true); $('#report-date').textContent = data.date + ' · local date';
  const searches = node('article', undefined, 'panel'); searches.append(node('h3', 'Automatic intake'), node('p', (data.pending_email_reviews || 0) + ' email proposal(s) awaiting review.'), button('Review imported emails', safe(() => tab('email'))), node('p', (data.reminder_tasks_due || []).length + ' local reminder task(s) due.'), button('Review local reminders', safe(() => tab('reminders'))), node('h3', 'Recent automatic searches'));
  (data.discovery_runs || []).slice(0, 5).forEach(run => searches.append(node('p', `${run.source_key}: ${run.status} · ${run.counts.added || 0} new${run.error ? ' · ' + run.error : ''}`, run.error ? 'error' : 'hint')));
  if (!(data.discovery_runs || []).length) searches.append(node('p', 'No searches recorded yet.', 'hint'));
  const groups = [['New opportunities', 'new_opportunities'], ['Awaiting review', 'awaiting_review'], ['Approved for preparation', 'approved_for_preparation'], ['Prepared applications', 'prepared_applications'], ['Pending employer decisions', 'pending_decisions'], ['Deadlines in seven days', 'upcoming_deadlines'], ['Follow-ups due', 'follow_ups_due'], ['Expired / closed', 'expired']];
  const shortlist = node('article', undefined, 'panel'); shortlist.append(node('h3', 'Your daily shortlist'), node('p', 'Up to ten active opportunities, ordered for review. Set pay, work arrangement and commute preferences in Applicant profile. This is not qualification or eligibility clearance.', 'hint'));
  if (!(data.daily_shortlist || []).length) shortlist.append(node('p', 'No active review candidates recorded.', 'hint'));
  (data.daily_shortlist || []).forEach(j => { const item = node('div', undefined, 'panel'); item.append(button(`${j.employer} · ${j.title} · priority ${j.shortlist_score}`, safe(() => showDetail(j.id))), node('p', j.shortlist_note), list(j.shortlist_reasons)); shortlist.append(item); });
  $('#report-content').replaceChildren(shortlist, searches, ...groups.map(([label, key]) => { const section = node('article', undefined, 'panel'); section.append(node('h3', label + ' · ' + data[key].length)); if (key === 'prepared_applications') section.append(node('p', data.preparation_note, 'hint')); if (!data[key].length) section.append(node('p', 'None recorded.', 'hint')); data[key].forEach(j => section.append(button(`${j.employer} · ${j.title}${key === 'upcoming_deadlines' ? ' · ' + j.deadline : ''}${key === 'follow_ups_due' ? ' · ' + j.follow_up : ''}`, () => showDetail(j.id)))); return section; }));
}
async function audit() { const events = await api('/api/audit'); $('#audit-content').replaceChildren(...events.map(e => { const tr = node('tr'); [e.timestamp, e.action, `${e.entity} ${e.entity_id}`, e.detail].forEach(x => tr.append(node('td', x))); return tr; })); }
async function tab(name) {
  for (const el of document.querySelectorAll('.tab')) el.hidden = el.id !== name;
  for (const el of document.querySelectorAll('nav button')) el.classList.toggle('active', el.dataset.tab === name);
  if (name === 'opportunities') await refresh();
  if (name === 'setup') await loadSetup();
  if (name === 'reminders') await loadReminders(true);
  if (name === 'packages') await loadPackages(true);
  if (name === 'email') await loadEmail(true);
  if (name === 'discovery') await loadDiscovery(true);
  if (name === 'profile') renderProfile(); if (name === 'report') await report(); if (name === 'audit') await audit();
}
async function init() {
  await refresh(); state.sources.forEach(v => $('#source-options').append(option(v))); state.statuses.forEach(v => $('#status-filter').append(option(v, v.replaceAll('_', ' '))));
  for (const el of document.querySelectorAll('nav button')) el.addEventListener('click', safe(() => tab(el.dataset.tab)));
  for (const selector of ['#search', '#match-filter', '#status-filter', '#hide-expired']) $(selector).addEventListener('input', renderJobs);
  $('#profile-form').addEventListener('submit', safe(saveProfile)); $('#add-fact').addEventListener('click', () => addFact());
  $('#open-discovery').addEventListener('click', safe(() => tab('discovery')));
  $('#discovery-form').addEventListener('submit', saveDiscovery);
  $('#refresh-discovery').addEventListener('click', safe(() => loadDiscovery()));
  $('#add-employer-feed').addEventListener('click', () => addEmployerFeed());
  $('#add-technical-terms').addEventListener('click', () => {
    const input = $('#discovery-form').elements.terms; const terms = split(input.value); const existing = new Set(terms.map(value => value.toLowerCase()));
    if (terms.length > 30) { notify('Keep at most 30 existing interests before adding starter terms.', true); return; }
    const additions = technicalStarterTerms.filter(value => !existing.has(value.toLowerCase())).slice(0, 30 - terms.length);
    input.value = [...terms, ...additions].join('\n'); notify(additions.length + ' search term(s) added to this form. Save and find jobs to use them. Your profile facts were not changed.');
  });

  $('#add-starter-feeds').addEventListener('click', () => { const count = sourceCatalog.filter(source => source.nearby).filter(addStarterSource).length; notify(count + ' nearby employer feed(s) added to this form. Save and find jobs to start.'); });
  $('#add-job').addEventListener('click', () => editJob()); $('#job-form').addEventListener('submit', saveJob);
  $('#close-job').addEventListener('click', () => $('#job-dialog').close()); $('#close-detail').addEventListener('click', () => $('#detail-dialog').close());
  $('#refresh-reminders').addEventListener('click', safe(() => loadReminders()));
  $('#show-completed-reminders').addEventListener('change', safe(() => loadReminders()));
  $('#reminder-form').addEventListener('submit', saveReminder);
  $('#report-schedule-form').addEventListener('submit', saveReportSchedule);
  $('#save-report-now').addEventListener('click', safe(async () => { const result = await api('/api/reports/save', {}); await loadReportSchedule(); await showSavedReport(result.id); }));
  $('#close-saved-report').addEventListener('click', () => $('#saved-report-dialog').close());
  $('#refresh-packages').addEventListener('click', safe(() => loadPackages()));
  $('#close-package').addEventListener('click', () => $('#package-dialog').close());
  $('#prepare-form').addEventListener('submit', async event => { event.preventDefault(); $('#prepare-error').textContent = ''; try { const id = Number($('#prepare-job').value); if (!id) throw new Error('Choose an opportunity first.'); const pkg = await api(`/api/jobs/${id}/prepare`, {}); await loadPackages(); await showPackage(pkg.id); } catch (error) { $('#prepare-error').textContent = error.message; } });
  $('#refresh-email').addEventListener('click', safe(() => loadEmail()));
  $('#email-show-reviewed').addEventListener('change', safe(() => loadEmail()));
  $('#import-email-files').addEventListener('click', safe(importEmailFiles));
  $('#email-settings-form').addEventListener('submit', saveEmailSettings);
  $('#gmail-form').addEventListener('submit', saveGmailSettings);
  $('#gmail-refresh').addEventListener('click', safe(() => loadGmail()));
  $('#gmail-check').addEventListener('click', safe(async () => { try { $('#gmail-error').textContent = ''; const result = await api('/api/gmail/check', {}); notify(result.message); await loadGmail(); } catch (error) { $('#gmail-error').textContent = error.message; } }));
  $('#gmail-disconnect').addEventListener('click', safe(async () => { try { const result = await api('/api/gmail/disconnect', {}); notify(result.message); await loadGmail(true); } catch (error) { $('#gmail-error').textContent = error.message; await loadGmail(); } }));
  $('#check-email-folder').addEventListener('click', safe(async () => { const result = await api('/api/email/check', {}); notify(result.message); await loadEmail(); }));
  $('#close-email-review').addEventListener('click', () => $('#email-review-dialog').close());
  $('#refresh-report').addEventListener('click', safe(report));
  setInterval(safe(async () => {
    if (document.hidden || document.querySelector('dialog[open]')) return;
    await refresh();
    if (!$('#discovery').hidden) await loadDiscovery();
    if (!$('#email').hidden) await loadEmail();
    if (!$('#packages').hidden) await loadPackages();
    if (!$('#reminders').hidden) await loadReminders();
  }), 30000);
}

let discoveryPoll = null;
let sourceCatalog = [];
let technicalStarterTerms = [];
function addEmployerFeed(source = {}) {
  if (document.querySelectorAll('.feed-row').length >= 5) { notify('At most five employer feeds can be added alongside Remotive.', true); return false; }
  const row = node('div', undefined, 'feed-row');
  const provider = node('select'); provider.setAttribute('aria-label', 'Employer feed provider'); provider.append(option('greenhouse', 'Greenhouse'), option('lever', 'Lever'), option('ashby', 'Ashby')); provider.value = source.provider || 'greenhouse';
  const employer = node('input'); employer.value = source.employer || ''; employer.placeholder = 'Employer name'; employer.maxLength = 200; employer.setAttribute('aria-label', 'Feed employer name');
  const board = node('input'); board.value = source.board || ''; board.placeholder = 'Public board token'; board.maxLength = 80; board.setAttribute('aria-label', 'Public board token');
  const label = node('label', undefined, 'check'); const enabled = node('input'); enabled.type = 'checkbox'; enabled.checked = source.enabled !== false; label.append(enabled, document.createTextNode('Enabled'));
  row.append(provider, employer, board, label, button('Remove', () => row.remove())); $('#employer-feeds').append(row); return true;
}
function addStarterSource(source) {
  const exists = [...document.querySelectorAll('.feed-row')].some(row => row.querySelector('select').value === source.provider && row.querySelectorAll('input')[1].value.trim() === source.board);
  if (exists) return false;
  if (!addEmployerFeed({...source, enabled: true})) return false;
  $('#custom-employer-feeds').open = true;
  return true;
}
function renderSourceCatalog() {
  $('#source-catalog').replaceChildren(...sourceCatalog.map(source => {
    const card = node('article', undefined, 'panel'); card.append(node('h3', source.employer), node('p', source.region || 'Review locations', 'eyebrow'), node('p', source.note, 'hint'));
    const link = node('a', 'Official careers / public board ↗', 'source-link'); link.href = source.careers_url; link.target = '_blank'; link.rel = 'noopener noreferrer'; card.append(link);
    card.append(button('Add this employer', () => { const added = addStarterSource(source); notify(added ? source.employer + ' added to this form. Save and find jobs to use it.' : 'This employer is already selected, or the feed limit has been reached.'); })); return card;
  }));
}

function renderDiscoveryConfig(config) {
  const form = $('#discovery-form');
  for (const field of ['enabled', 'scheduled', 'strict_locations']) form.elements[field].checked = config[field];
  for (const field of ['terms', 'locations']) form.elements[field].value = config[field].join('\n');
  form.elements.interval_hours.value = config.interval_hours;
  form.elements.remotive.checked = config.sources.some(s => s.provider === 'remotive' && s.enabled);
  $('#employer-feeds').replaceChildren(); config.sources.filter(s => s.provider !== 'remotive').forEach(addEmployerFeed);
}
async function loadDiscovery(renderConfig = false) {
  const data = await api('/api/discovery');
  sourceCatalog = data.catalog || []; technicalStarterTerms = data.starter_terms || []; renderSourceCatalog();
  if (renderConfig) renderDiscoveryConfig(data.config);
  $('#discovery-status').textContent = data.running ? 'Searching public job feeds… Results will appear automatically.' : data.config.enabled ? 'Discovery enabled. New searches respect the next-check times below.' : 'Discovery is off. Save and find jobs to start.';
  $('#feed-status').replaceChildren(...data.config.sources.map(source => {
    const key = source.provider + ':' + source.board; const status = data.sources[key] || {};
    const el = node('article', undefined, 'panel'); el.append(node('h3', source.provider === 'remotive' ? 'Remotive · remote jobs' : source.employer + ' · ' + (source.provider === 'lever' ? 'Lever' : 'Greenhouse')));
    el.append(node('p', source.enabled ? 'Feed enabled' : 'Feed disabled', 'hint'));
    el.append(node('p', 'Last successful check: ' + (status.last_success ? new Date(status.last_success).toLocaleString() : 'Not yet checked'), 'hint'));
    if (status.next_due) el.append(node('p', 'Next allowed check: ' + new Date(status.next_due).toLocaleString(), 'hint'));
    if (status.last_error) el.append(node('p', status.last_error, 'error'));
    return el;
  }));
  const table = node('table'); const head = node('thead'); const header = node('tr'); ['Started', 'Feed', 'Result', 'New / existing / filtered / unreadable', 'Details'].forEach(label => header.append(node('th', label))); head.append(header); const body = node('tbody');
  data.runs.forEach(run => { const tr = node('tr'); const c = run.counts; [new Date(run.started).toLocaleString(), run.source_key, run.status, `${c.added || 0} / ${c.duplicates || 0} / ${c.filtered || 0} / ${c.invalid || 0}`, run.error || ''].forEach(value => tr.append(node('td', value))); body.append(tr); });
  table.append(head, body); $('#discovery-history').replaceChildren(data.runs.length ? table : node('p', 'No searches have run yet.', 'hint'));
  if (data.running && !discoveryPoll) {
    discoveryPoll = setInterval(safe(async () => { await loadDiscovery(); await refresh(); }), 3000);
  } else if (!data.running) { if (discoveryPoll) clearInterval(discoveryPoll); discoveryPoll = null; await refresh(); }
}
async function saveDiscovery(event) {
  event.preventDefault(); $('#discovery-error').textContent = '';
  try {
    const form = event.target; const run = event.submitter?.dataset.search === 'yes';
    const sources = [{provider: 'remotive', board: '', employer: 'Remotive', enabled: form.elements.remotive.checked}];
    for (const row of document.querySelectorAll('.feed-row')) {
      const inputs = row.querySelectorAll('input'); sources.push({provider: row.querySelector('select').value, employer: inputs[0].value, board: inputs[1].value, enabled: inputs[2].checked});
    }
    const config = {enabled: run || form.elements.enabled.checked, scheduled: form.elements.scheduled.checked, strict_locations: form.elements.strict_locations.checked, interval_hours: Number(form.elements.interval_hours.value), terms: split(form.elements.terms.value), locations: split(form.elements.locations.value), sources};
    await api('/api/discovery/settings', config);
    if (run) { const result = await api('/api/discovery/run', {}); notify(result.message); }
    else notify('Search settings saved. Applicant information stays on this laptop.');
    await loadDiscovery(true);
  } catch (error) { $('#discovery-error').textContent = error.message; }
}


let emailState = {messages: [], events: [], config: {enabled: false, folder: ''}};
async function loadEmail(renderConfig = false) {
  emailState = await api('/api/email');
  await loadGmail(renderConfig);
  const form = $('#email-settings-form');
  if (renderConfig) { form.elements.folder.value = emailState.config.folder; form.elements.enabled.checked = emailState.config.enabled; }
  const c = emailState.counts;
  $('#email-folder-status').textContent = `${emailState.running ? 'Checking folder… ' : ''}${emailState.config.enabled ? 'Folder reader enabled.' : 'Folder reader off.'}${emailState.last_scan ? ' Last check: ' + new Date(emailState.last_scan).toLocaleString() + ` · ${c.imported || 0} imported / ${c.duplicates || 0} existing / ${c.failed || 0} failed.` : ''}${emailState.last_error ? ' ' + emailState.last_error : ''}${emailState.cached_file_failures ? ' Cached file failures: ' + emailState.cached_file_failures + '. Correct those files or import them manually to retry.' : ''}`;
  $('#email-queue-heading').textContent = 'Email proposals · ' + emailState.pending_count + ' awaiting review';
  const events = emailState.events.filter(event => $('#email-show-reviewed').checked || event.status === 'pending');
  $('#email-events').replaceChildren(...(events.length ? events.map(event => {
    const message = emailState.messages.find(m => m.id === event.message_id);
    const card = node('article', undefined, 'card');
    card.append(node('span', 'Suggested type: ' + event.kind.replaceAll('_', ' ') + ' · ' + event.status, 'eyebrow'), node('h3', event.payload.title || message.subject || 'Untitled email'), node('p', event.payload.employer || message.sender || 'Sender unknown'), node('p', event.payload.reason, 'hint'));
    card.append(button(event.status === 'pending' ? 'Review proposal →' : event.status === 'superseded' ? 'View previous parser proposal →' : 'View reviewed proposal →', () => showEmailReview(event.id))); return card;
  }) : [node('div', 'No email proposals here yet. Import selected messages or enable your private email folder.', 'empty')]));
}
async function importEmailFiles() {
  $('#email-error').textContent = '';
  const files = [...$('#email-files').files];
  if (!files.length) throw new Error('Choose at least one .eml file first.');
  if (files.length > 20) throw new Error('Import at most 20 files at a time.');
  $('#import-email-files').disabled = true;
  let imported = 0, existing = 0, failed = 0, refreshed = 0;
  try {
    for (const file of files) {
      try {
        if (!file.name.toLowerCase().endsWith('.eml') || file.size > 1000000) throw new Error('Use .eml files up to 1 MB.');
        const bytes = new Uint8Array(await file.arrayBuffer()); let binary = '';
        for (let offset = 0; offset < bytes.length; offset += 8192) binary += String.fromCharCode(...bytes.subarray(offset, offset + 8192));
        const result = await api('/api/email/import', {filename: file.name, content_base64: btoa(binary), refresh_pending: $('#email-refresh-original').checked});
        refreshed += result.refreshed || 0;
        if (result.duplicate) existing++; else imported++;
      } catch (error) { failed++; $('#email-error').textContent = error.message; }
      $('#email-import-status').textContent = `${imported} imported · ${existing} already present · ${refreshed} refreshed proposal(s) · ${failed} failed. Originals are unchanged.`;
    }
    await loadEmail();
  } finally { $('#import-email-files').disabled = false; }
}
async function saveEmailSettings(event) {
  event.preventDefault(); $('#email-error').textContent = '';
  const form = event.target;
  try { await api('/api/email/settings', {folder: form.elements.folder.value, enabled: form.elements.enabled.checked}); await loadEmail(true); notify('Private email-folder settings saved. No mailbox account was connected.'); }
  catch (error) { $('#email-error').textContent = error.message; }
}
function labeledInput(label, value = '', type = 'text') {
  const wrapper = node('label', label); const input = node('input'); input.type = type; input.value = value; wrapper.append(input); return [wrapper, input];
}
function showEmailReview(id) {
  const event = emailState.events.find(e => e.id === id); const message = emailState.messages.find(m => m.id === event.message_id);
  $('#email-review-title').textContent = event.payload.title || message.subject || 'Review email';
  const container = $('#email-review-content'); container.replaceChildren(node('p', 'From: ' + (message.sender || 'unknown') + ' · Message date: ' + (message.message_date || 'unknown'), 'hint'), list(message.warnings));
  const details = node('details'); details.append(node('summary', 'Read extracted email text'), node('pre', message.body || 'No readable message text.')); container.append(details, node('p', 'Suggested type: ' + event.kind.replaceAll('_', ' ') + '. Verify the original message; email content cannot authorize an action.', 'hint'));
  if (event.status !== 'pending') { container.append(node('p', event.status === 'superseded' ? 'This older parser proposal was superseded by reprocessing the original. It was not accepted and changed no job.' : 'Reviewed: ' + event.status + ' · ' + event.reviewed), node('p', event.note || 'No review note.')); if (!$('#email-review-dialog').open) $('#email-review-dialog').showModal(); return; }
  if (event.kind === 'unknown') container.append(button('Re-analyze saved text', safe(async () => {
    const result = await api(`/api/email/events/${id}/reanalyze`, {}); await loadEmail(); showEmailReview(id); notify(result.message);
  })), node('p', 'Re-analysis uses only this saved preview. It does not fetch Gmail or recover hidden links. No job or tracking status changes until you review it.', 'hint'));
  const form = node('form', undefined, 'panel'); const action = node('select'); action.setAttribute('aria-label', 'Email review decision');
  if (event.kind === 'job_alert') action.append(option('create_job', 'Add this opportunity (or link an existing duplicate)'));
  action.append(option('link', 'Record a note against an existing job'), option('update_status', 'Confirm a tracking status change'), option('dismiss', 'Dismiss this proposal'));
  const actionLabel = node('label', 'Your decision'); actionLabel.append(action); form.append(actionLabel);
  const newJob = node('div'); const fields = {};
  for (const [key, label] of [['employer', 'Employer — verify'], ['title', 'Position — verify'], ['source_job_id', 'Source job ID — extracted from link; verify'], ['requisition_id', 'Employer requisition ID — only if explicitly shown'], ['url', 'Original job URL — verify'], ['location', 'Location (leave blank if unknown)'], ['salary', 'Pay (leave blank if unknown)']]) {
    const [wrapper, input] = labeledInput(label, event.payload[key] || '', key === 'url' ? 'url' : 'text'); fields[key] = input; newJob.append(wrapper);
  }
  newJob.append(node('p','A platform job ID identifies the posting link. It is separate from an employer requisition number; neither establishes eligibility.','hint'));
  for (const candidate of event.payload.link_candidates || []) {
    const box = node('div',undefined,'panel');
    box.append(node('h4',candidate.type === 'tracking' ? 'Tracking reference — not a verified job URL' : 'Application link found — destination needs review'),node('pre',candidate.url),node('p','This address came from the original email. It has not been visited or resolved. Never use an account, feedback or unsubscribe link.','hint'));
    if (candidate.type !== 'tracking') box.append(button('I reviewed this destination; use this link',() => { fields.url.value = candidate.url; }));
    newJob.append(box);
  }
  if (event.kind === 'job_alert' && !event.payload.url) newJob.append(node('p', 'The saved preview has no recognized job URL. In the original email, copy the actual opening’s Apply Now link and review its destination before pasting it here. Never use Stop Notifications or Remove Me. Saving does not visit the link.', 'hint'));
  const descriptionLabel = node('label', 'Listing text / reviewed alert excerpt'); const description = node('textarea'); description.rows = 5; description.value = event.payload.excerpt || message.body; descriptionLabel.append(description); newJob.append(descriptionLabel, node('p', 'Required/preferred qualifications and eligibility stay unreviewed. No job link is visited by this action.', 'hint'));
  const existingJob = node('div'); const jobsLabel = node('label', 'Select the existing job explicitly'); const jobSelect = node('select'); jobSelect.append(option('', 'Choose a job…')); state.jobs.forEach(job => jobSelect.append(option(String(job.id), `${job.employer} · ${job.title} · ${job.status.replaceAll('_', ' ')}`))); jobsLabel.append(jobSelect); existingJob.append(jobsLabel);
  const statusGroup = node('div'); const statusLabel = node('label', 'Confirmed status'); const status = node('select'); ['applied', 'interview', 'rejected'].forEach(value => status.append(option(value))); status.value = event.payload.suggested_status || 'applied'; statusLabel.append(status);
  const [dateLabel, submitted] = labeledInput('Actual original submission date (needed if no application is already recorded)', '', 'date'); statusGroup.append(statusLabel, dateLabel, node('p', 'Do not guess dates or match an email by subject alone. Confirm the selected job and supply a private evidence note.', 'hint'));
  const noteLabel = node('label', 'Private review / evidence note'); const note = node('textarea'); note.rows = 3; note.maxLength = 4000; noteLabel.append(note);
  const error = node('p', '', 'error'); error.setAttribute('role', 'alert'); const save = node('button', 'Save reviewed decision', 'primary'); save.type = 'submit';
  form.append(newJob, existingJob, statusGroup, noteLabel, error, save);
  function visibility() { newJob.hidden = action.value !== 'create_job'; existingJob.hidden = !['link', 'update_status'].includes(action.value); statusGroup.hidden = action.value !== 'update_status'; for (const group of [newJob, existingJob, statusGroup]) group.querySelectorAll('input,select,textarea').forEach(input => { input.disabled = group.hidden; }); }
  action.addEventListener('change', visibility); visibility();
  form.addEventListener('submit', async e => {
    e.preventDefault(); save.disabled = true;
    try {
      const raw = {action: action.value, note: note.value};
      if (action.value === 'create_job') { raw.job = Object.fromEntries(Object.entries(fields).map(([key, input]) => [key, input.value])); raw.job.description = description.value; }
      if (['link', 'update_status'].includes(action.value)) { if (!jobSelect.value) throw new Error('Select the exact existing job first.'); raw.job_id = Number(jobSelect.value); }
      if (action.value === 'update_status') { raw.status = status.value; raw.submitted_at = submitted.value; }
      await api(`/api/email/events/${id}/review`, raw); $('#email-review-dialog').close(); await refresh(); await loadEmail(); notify('Reviewed decision saved locally. Nothing sent to an employer.');
    } catch (ex) { error.textContent = ex.message; } finally { save.disabled = false; }
  });
  container.append(form); if (!$('#email-review-dialog').open) $('#email-review-dialog').showModal();
}


async function loadPackages(renderChoices = false) {
  const queue = await api('/api/packages');
  if (renderChoices) { const selected = $('#prepare-job').value; $('#prepare-job').replaceChildren(option('', 'Choose a saved job…'), ...state.jobs.map(job => option(String(job.id), `${job.employer} · ${job.title}`))); $('#prepare-job').value = selected; }
  $('#package-queue').replaceChildren(...(queue.length ? queue.map(pkg => {
    const card = node('article', undefined, 'card'); card.append(node('span', `Revision ${pkg.revision} · ${pkg.effective_status}`, 'eyebrow'), node('h3', pkg.title), node('p', pkg.employer));
    if (pkg.problems.length) card.append(node('p', pkg.problems.length + ' review item(s) need attention.', 'hint'));
    card.append(button('Review exact draft →', safe(() => showPackage(pkg.id)))); return card;
  }) : [node('div', 'No application drafts yet. Select an opportunity to generate one.', 'empty')]));
}
function checkControl(label, checked = false) { const wrapper = node('label', undefined, 'check'); const input = node('input'); input.type = 'checkbox'; input.checked = checked; wrapper.append(input, document.createTextNode(label)); return [wrapper, input]; }
async function showPackage(id) {
  const pkg = await api(`/api/packages/${id}`); const body = pkg.body;
  $('#package-title').textContent = pkg.title + ' · revision ' + pkg.revision;
  const container = $('#package-content'); container.replaceChildren(node('p', pkg.employer + ' · ' + pkg.effective_status), list(body.notices));
  if (pkg.problems.length) container.append(list(pkg.problems));
  const proof = node('details'); proof.append(node('summary', 'Verified source claims and private evidence'), list(body.claims.map(fact => `${fact.id} · ${fact.value} — private evidence: ${fact.evidence}`))); container.append(proof);
  const editing = node('form', undefined, 'panel');
  const resumeLabel = node('label', 'Resume draft (Markdown)'); const resume = node('textarea'); resume.rows = 12; resume.maxLength = 50000; resume.value = body.resume; resumeLabel.append(resume);
  const letterLabel = node('label', 'Cover letter draft (Markdown)'); const letter = node('textarea'); letter.rows = 10; letter.maxLength = 20000; letter.value = body.cover_letter; letterLabel.append(letter);
  editing.append(node('p', 'Keep every added claim supported by your verified information. Saving creates a new revision and clears approval. Private evidence notes are not included in downloads.', 'hint'), resumeLabel, letterLabel, node('h3', 'Screening questions and answers'));
  const answerRows = node('div'); editing.append(answerRows);
  let dirty = false; const unsaved = node('p', '', 'error'); const editError = node('p', '', 'error'); editError.setAttribute('role', 'alert');
  const approval = node('form', undefined, 'panel'); const approveButton = node('button', 'Approve this revision for local downloads', 'primary'); approveButton.type = 'submit';
  const downloads = node('div', undefined, 'actions');
  const handoff = node('div', undefined, 'panel'); handoff.hidden = true;
  function changed() { dirty = true; approveButton.disabled = true; downloads.hidden = true; handoff.hidden = true; unsaved.textContent = 'Unsaved edits. Save a new revision before approval or download.'; }
  function addAnswer(value = {}) {
    const row = node('fieldset'); row.append(node('legend', 'Screening answer'));
    const [questionLabel, question] = labeledInput('Exact application question', value.question || ''); question.maxLength = 1000;
    const kindLabel = node('label', 'Question type'); const kind = node('select'); ['qualification', 'eligibility', 'other'].forEach(item => kind.append(option(item))); kind.value = value.kind || 'qualification'; kindLabel.append(kind);
    const answerLabel = node('label', 'Your verified answer (legal/eligibility answers are never filled automatically)'); const answer = node('textarea'); answer.rows = 3; answer.maxLength = 4000; answer.value = value.answer || ''; answerLabel.append(answer);
    const refs = node('div'); refs.append(node('p', 'Select verified facts supporting the answer, or add a private attestation below.', 'hint'));
    const refInputs = body.claims.map(fact => { const [label, checkbox] = checkControl(fact.value.slice(0, 100), (value.fact_refs || []).includes(fact.id)); refs.append(label); return [fact.id, checkbox]; });
    const evidenceLabel = node('label', 'Private evidence / explicit attestation (excluded from downloads)'); const evidence = node('textarea'); evidence.maxLength = 2000; evidence.value = value.evidence_note || ''; evidenceLabel.append(evidence);
    const [confirmedLabel, confirmed] = checkControl('I verified this exact answer using the selected facts or evidence.', value.confirmed === true);
    const [disclosureLabel, disclosure] = checkControl('I explicitly allow this exact eligibility answer in my local answer download.', value.disclosure_approved === true);
    row.append(questionLabel, kindLabel, answerLabel, refs, evidenceLabel, confirmedLabel, disclosureLabel, button('Remove question', () => { row.remove(); changed(); }));
    disclosureLabel.hidden = kind.value !== 'eligibility'; kind.addEventListener('change', () => { disclosureLabel.hidden = kind.value !== 'eligibility'; });
    row.answerValue = () => ({question: question.value, kind: kind.value, answer: answer.value, fact_refs: refInputs.filter(([,input]) => input.checked).map(([key]) => key), evidence_note: evidence.value, confirmed: confirmed.checked, disclosure_approved: disclosure.checked});
    answerRows.append(row);
  }
  body.answers.forEach(addAnswer);
  editing.append(button('+ Add screening question', () => { addAnswer(); changed(); }), unsaved, editError);
  const save = node('button', 'Save as a new revision'); save.type = 'submit'; editing.append(save);
  editing.addEventListener('input', changed); editing.addEventListener('change', changed);
  editing.addEventListener('submit', async event => { event.preventDefault(); save.disabled = true; try { const result = await api(`/api/packages/${id}/edit`, {revision: pkg.revision, resume: resume.value, cover_letter: letter.value, answers: [...answerRows.children].map(row => row.answerValue())}); await loadPackages(); await showPackage(result.id); } catch (error) { editError.textContent = error.message; } finally { save.disabled = false; } });
  const [contentLabel, content] = checkControl('I reviewed the exact documents and all claims are supported by verified information.');
  const [stretchLabel, stretch] = checkControl('I understand and accept the displayed qualification gaps for this stretch opportunity.');
  const noteLabel = node('label', 'Private approval note'); const note = node('textarea'); note.maxLength = 4000; noteLabel.append(note);
  const approvalError = node('p', '', 'error'); approvalError.setAttribute('role', 'alert');
  approval.append(node('h3', 'Review this saved revision'), node('p', 'Approval permits local downloads only. It does not authorize an application submission or employer message.', 'hint'), contentLabel, stretchLabel, noteLabel, approvalError, approveButton);
  approval.addEventListener('submit', async event => { event.preventDefault(); if (dirty) { approvalError.textContent = 'Save the edits and review the new revision first.'; return; } approveButton.disabled = true; try { await api(`/api/packages/${id}/approve`, {revision: pkg.revision, content_confirmed: content.checked, stretch_confirmed: stretch.checked, note: note.value}); await loadPackages(); await showPackage(id); } catch (error) { approvalError.textContent = error.message; } finally { if (!dirty) approveButton.disabled = false; } });
  if (pkg.effective_status === 'approved') { for (const [kind, label] of [['resume', 'Download resume'], ['cover_letter', 'Download cover letter'], ['answers', 'Download screening answers']]) { for (const [format, suffix] of [['docx', 'Word'], ['markdown', 'Markdown']]) { const link = node('a', label + ' (' + suffix + ')'); link.href = `/api/packages/${id}/download?kind=${kind}&format=${format}`; downloads.append(link); } } }
  if (pkg.effective_status === 'approved') downloads.append(button('Guide me through applying on the original site', safe(async () => {
    const data = await api(`/api/packages/${id}/handoff`); handoff.hidden = false;
    const link = node('a', 'Open original listing ↗'); link.href = data.url; link.target = '_blank'; link.rel = 'noopener noreferrer';
    const steps = node('ol'); data.steps.forEach(text => steps.append(node('li', text)));
    handoff.replaceChildren(node('h3', 'Apply through the original site'), node('p', `${data.employer} · ${data.title} · reviewed revision ${data.revision}`), node('p', 'Nothing is sent by this guide. You control any submission on the destination website.', 'hint'), link, steps,
      button('Return to this opportunity to record an actual submission', safe(async () => { await refresh(); $('#package-dialog').close(); showDetail(data.job_id); })));
  })));
  const history = node('details'); history.append(node('summary', 'Revision history')); pkg.history.forEach(rev => history.append(button(`Revision ${rev.revision} · ${rev.status}`, safe(() => showPackage(rev.id)))));
  container.append(editing, approval, downloads, handoff, history); if (!$('#package-dialog').open) $('#package-dialog').showModal();
}


async function loadReminders(renderChoices = false) {
  const tasks = await api('/api/reminders');
  if (renderChoices) $('#reminder-job').replaceChildren(option('', 'Choose a job…'), ...state.jobs.map(job => option(String(job.id), `${job.employer} · ${job.title}`)));
  const shown = tasks.filter(task => $('#show-completed-reminders').checked || task.status === 'open');
  $('#reminder-tasks').replaceChildren(...(shown.length ? shown.map(task => {
    const card = node('article', undefined, 'card'); card.append(node('span', task.status + ' · ' + task.due_date + (task.overdue ? ' · overdue' : ''), 'eyebrow'), node('h3', task.title), node('p', task.employer + ' · ' + task.position), node('p', task.notes, 'hint'));
    const error = node('p', '', 'error'); error.setAttribute('role', 'alert');
    async function act(action, due = '') { try { await api(`/api/reminders/${task.id}/action`, {action, revision: task.revision, due_date: due}); await loadReminders(); } catch (e) { error.textContent = e.message; } }
    const actions = node('div', undefined, 'actions');
    if (task.status === 'open') actions.append(button('Mark done', () => act('done')), button('Dismiss', () => act('dismissed')));
    else actions.append(button('Reopen task', () => act('open')));
    const [dateLabel, date] = labeledInput('Snooze until', '', 'date');
    card.append(actions, dateLabel, button('Snooze', () => act('snooze', date.value)), error); return card;
  }) : [node('div', 'No local reminder tasks here. Create a task with a date above.', 'empty')]));
}
async function saveReminder(event) {
  event.preventDefault(); $('#reminder-error').textContent = '';
  try { const form = event.target; if (!$('#reminder-job').value) throw new Error('Choose a job first.'); const result = await api('/api/reminders', {job_id: Number($('#reminder-job').value), title: form.elements.title.value, due_date: form.elements.due_date.value, notes: form.elements.notes.value}); await loadReminders(); notify(result.duplicate ? 'That local reminder already exists; no duplicate was created.' : 'Local reminder saved. No employer message was scheduled.'); }
  catch (error) { $('#reminder-error').textContent = error.message; }
}
async function loadReportSchedule(renderConfig = false) {
  const data = await api('/api/reports');
  if (renderConfig) { $('#report-schedule-form').elements.enabled.checked = data.config.enabled; $('#report-schedule-form').elements.time.value = data.config.time; }
  $('#saved-reports').replaceChildren(node('h3', 'Saved private snapshots'));
  if (!data.reports.length) $('#saved-reports').append(node('p', 'No snapshots saved yet.', 'hint'));
  data.reports.forEach(item => $('#saved-reports').append(button(item.report_date + ' · ' + new Date(item.generated).toLocaleString(), safe(() => showSavedReport(item.id)))));
}
async function saveReportSchedule(event) {
  event.preventDefault(); $('#report-schedule-error').textContent = '';
  try { const form = event.target; await api('/api/reports/settings', {enabled: form.elements.enabled.checked, time: form.elements.time.value}); await loadReportSchedule(); notify('Local daily-report schedule saved. Keep the app running for scheduled checks.'); }
  catch (error) { $('#report-schedule-error').textContent = error.message; }
}
async function showSavedReport(id) {
  const report = await api(`/api/reports/${id}`); $('#saved-report-title').textContent = 'Daily snapshot · ' + report.report_date;
  const link = node('a', 'Download this private Markdown snapshot'); link.href = `/api/reports/${id}/download`;
  $('#saved-report-content').replaceChildren(node('p', 'Saved ' + new Date(report.generated).toLocaleString() + '. Later changes are shown in the live report.', 'hint'), node('pre', report.body), link);
  if (!$('#saved-report-dialog').open) $('#saved-report-dialog').showModal();
}

safe(init)();

async function loadSetup() {
  await refresh();
  const health = await api('/api/health');
  const healthPanel = $('#setup-health'); healthPanel.replaceChildren(node('h3', 'Saved connection health'), node('p', health.note), node('h4', 'Gmail: ' + health.gmail.status.replaceAll('_', ' ')), node('p', health.gmail.action), button('Open Email inbox', safe(() => tab('email'))), node('h4', 'Public discovery: ' + (health.discovery_enabled ? 'enabled' : 'off')));
  health.sources.forEach(source => healthPanel.append(node('p', `${source.source_key} · ${source.enabled ? 'selected' : 'off'} · last success: ${source.last_success ? new Date(source.last_success).toLocaleString() : 'none recorded'}${source.next_due ? ' · next check: ' + new Date(source.next_due).toLocaleString() : ''}${source.last_error ? ' · ' + source.last_error : ''}`, source.last_error ? 'error' : 'hint')));
  const facts = state.profile.facts || [];
  const verified = facts.filter(fact => fact.verified);
  const shareable = verified.filter(fact => fact.shareable && ['skill', 'education', 'experience', 'certification'].includes(fact.category));
  $('#setup-summary').replaceChildren(node('h3', 'Your saved workspace'), node('p', `${state.jobs.length} opportunity record(s) · ${verified.length} verified fact(s) · ${shareable.length} fact(s) allowed in drafts.`), node('p', 'Identity/contact confirmation: ' + (state.profile.identity_confirmed ? 'saved' : 'still needed for document approval') + '. These counts do not establish job eligibility or readiness to submit.', 'hint'));
  const steps = [
    ['1. Save verified facts', 'profile', 'Add precise facts and evidence, set location preferences, and explicitly allow the facts you want used in drafts. Privately review authorization details without guessing eligibility answers.'],
    ['2. Enable supported job feeds', 'discovery', 'Set job interests, choose supported public sources or add starter employers, then Save and find jobs. The app fills listing details and ranks suggestions locally. Other job boards remain manual or email sources.'],
    ['3. Bring in job-alert emails', 'email', 'Import selected .eml files or enable a private folder watcher. Review every proposal before saving a job or changing tracking. Direct Gmail is optional and needs its own local OAuth/keyring setup under Email inbox; a ChatGPT connection does not connect this app.'],
    ['4. Review application drafts', 'packages', 'Confirm identity and shareable verified facts, review listing requirements and eligibility, then generate and review the exact resume, letter, and screening answers. Approved revisions download as Word or Markdown.'],
    ['5. Plan your follow-ups', 'reminders', 'Choose dates for local tasks. Completing or snoozing a task does not contact an employer or change an application approval.'],
    ['6. Schedule private reports', 'report', 'View deadlines and pending work, optionally enable one daily saved snapshot, and check recorded feed errors. Reports are stored locally, not emailed.']
  ];
  $('#setup-steps').replaceChildren(...steps.map(([title, destination, description]) => { const card = node('article', undefined, 'card'); card.append(node('h3', title), node('p', description), button('Open →', safe(() => tab(destination)))); return card; }));
}

async function loadGmail(renderConfig = false) {
  const data = await api('/api/gmail');
  if (renderConfig) { const form = $('#gmail-form'); for (const [key, value] of Object.entries(data.config)) { if (form.elements[key].type === 'checkbox') form.elements[key].checked = value; else form.elements[key].value = value; } }
  const c = data.counts;
  $('#gmail-status').textContent = `${data.connected ? 'Connection saved for ' + data.account + '.' : 'Gmail is not connected.'} ${data.dependencies_available ? 'Optional libraries available; OS keyring and account access are checked when used.' : 'Gmail support is missing from the Python running this dashboard. Stop its terminal with Ctrl+C, restart from the project folder using .venv/bin/python start.py, then refresh. Your saved connection is retained; see docs/GMAIL_SETUP.md.'} ${data.config.enabled ? 'Imports enabled.' : 'Imports off.'} ${data.running ? 'A check is running.' : ''}${data.last_attempt ? ' Last attempt: ' + new Date(data.last_attempt).toLocaleString() + '.' : ''}${data.last_success ? ' Last completed check: ' + new Date(data.last_success).toLocaleString() + '.' : ''}${data.next_due ? ' Next available check: ' + new Date(data.next_due).toLocaleString() + '.' : ''} ${c.imported || 0} imported / ${c.existing || 0} existing / ${c.skipped || 0} skipped / ${c.filtered || 0} outside date bounds in last check.${data.more_pending ? ' More pages await later checks.' : ''} ${data.skipped_large} oversized message(s) recorded for this account.${data.last_error ? ' ' + data.last_error : ''}`;
  const history = node('details'); history.append(node('summary', 'Recent Gmail check history'));
  data.runs.forEach(run => history.append(node('p', `${new Date(run.started).toLocaleString()} · ${run.status} · ${run.counts.imported || 0} imported${run.error ? ' · ' + run.error : ''}`, run.error ? 'error' : 'hint')));
  $('#gmail-history').replaceChildren(history);
}
async function saveGmailSettings(event) {
  event.preventDefault(); $('#gmail-error').textContent = '';
  try { const form = event.target; const raw = Object.fromEntries(new FormData(form)); raw.interval_minutes = Number(raw.interval_minutes); for (const key of ['enabled','scheduled','read_consent']) raw[key] = form.elements[key].checked; await api('/api/gmail/settings', raw); await loadGmail(); notify('Gmail settings saved. No employer messages or application submissions are enabled.'); }
  catch (error) { $('#gmail-error').textContent = error.message; }
}
