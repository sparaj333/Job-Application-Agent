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
  jobs.sort((a, b) => rank(a) - rank(b));
  const cards = jobs.map(j => {
    const card = node('article', undefined, 'card');
    card.append(node('span', j.source + ' · ' + j.screening.priority, 'eyebrow'), node('h3', j.title), node('p', j.employer + (j.location ? ' · ' + j.location : '')));
    const badges = node('div', undefined, 'badges'); badges.append(node('span', j.screening.classification, 'badge ' + (j.screening.classification === 'strong match' ? 'green' : '')));
    if (j.screening.expired) badges.append(node('span', 'Expired / closed', 'badge danger'));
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
  row.append(category, value, evidence, label, button('Remove', () => row.remove())); $('#facts').append(row);
}
function renderProfile() {
  const form = $('#profile-form');
  for (const [key, value] of Object.entries(state.profile)) { if (key !== 'facts' && form.elements[key]) form.elements[key].value = Array.isArray(value) ? value.join('\n') : value; }
  $('#facts').replaceChildren(); state.profile.facts.forEach(addFact);
}
async function saveProfile(event) {
  event.preventDefault(); const raw = Object.fromEntries(new FormData(event.target)); raw.locations = split(raw.locations);
  raw.facts = [...document.querySelectorAll('.fact-row')].map(row => { const [category, value, evidence] = row.querySelectorAll('select,input:not([type=checkbox])'); return {category: category.value, value: value.value, evidence: evidence.value, verified: row.querySelector('[type=checkbox]').checked}; });
  await api('/api/profile', raw); await refresh(); notify('Profile saved. Any preparation approvals now require a new review.');
}
function editJob(job) {
  const form = $('#job-form'); form.reset(); $('#job-error').textContent = '';
  $('#job-heading').textContent = job ? 'Edit opportunity' : 'Add opportunity';
  form.elements.id.value = job?.id || '';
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
  const link = node('a', 'Open original listing ↗'); link.href = job.url; link.target = '_blank'; link.rel = 'noopener noreferrer'; body.append(link);
  body.append(node('h3', 'Screening evidence'), list(s.reasons));
  if (s.questions.length) body.append(node('h3', 'Needs your confirmation'), list(s.questions));
  for (const [label, values] of [['Mandatory qualifications', s.mandatory], ['Preferred qualifications', s.preferred]]) {
    body.append(node('h3', label), values.length ? list(values.map(r => `${r.supported ? 'Verified evidence' : 'Not yet supported'}: ${r.requirement}${r.evidence ? ' — ' + r.evidence : ''}`)) : node('p', 'No structured qualifications recorded.', 'hint'));
  }
  if (job.eligibility_evidence) body.append(node('h3', 'Private eligibility review'), node('p', job.eligibility_evidence));
  body.append(node('p', `Deadline: ${job.deadline || 'not recorded'} · Follow-up: ${job.follow_up || 'not set'}`, 'hint'));
  if (job.recruiter) body.append(node('p', 'Recruiter / contact: ' + job.recruiter));
  if (job.submitted_at) body.append(node('p', 'Externally submitted on: ' + job.submitted_at));
  const details = node('details'); details.append(node('summary', 'Full listing text'), node('pre', job.description || 'Not recorded.')); body.append(details);
  body.append(button('Edit listing / follow-up', () => { $('#detail-dialog').close(); editJob(job); }));
  const form = node('form', undefined, 'panel');
  form.append(node('h3', 'Review and tracking'), node('p', 'Approval authorizes preparation only. Submission, employer messages, and document generation are unavailable in Phase 1.', 'hint'));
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
  const data = await api('/api/report'); $('#report-date').textContent = data.date + ' · local date';
  const groups = [['New opportunities', 'new_opportunities'], ['Awaiting review', 'awaiting_review'], ['Approved for preparation', 'approved_for_preparation'], ['Prepared applications', 'prepared_applications'], ['Pending employer decisions', 'pending_decisions'], ['Deadlines in seven days', 'upcoming_deadlines'], ['Follow-ups due', 'follow_ups_due'], ['Expired / closed', 'expired']];
  $('#report-content').replaceChildren(...groups.map(([label, key]) => { const section = node('article', undefined, 'panel'); section.append(node('h3', label + ' · ' + data[key].length)); if (key === 'prepared_applications') section.append(node('p', data.preparation_note, 'hint')); if (!data[key].length) section.append(node('p', 'None recorded.', 'hint')); data[key].forEach(j => section.append(button(`${j.employer} · ${j.title}${key === 'upcoming_deadlines' ? ' · ' + j.deadline : ''}${key === 'follow_ups_due' ? ' · ' + j.follow_up : ''}`, () => showDetail(j.id)))); return section; }));
}
async function audit() { const events = await api('/api/audit'); $('#audit-content').replaceChildren(...events.map(e => { const tr = node('tr'); [e.timestamp, e.action, `${e.entity} ${e.entity_id}`, e.detail].forEach(x => tr.append(node('td', x))); return tr; })); }
async function tab(name) {
  for (const el of document.querySelectorAll('.tab')) el.hidden = el.id !== name;
  for (const el of document.querySelectorAll('nav button')) el.classList.toggle('active', el.dataset.tab === name);
  if (name === 'profile') renderProfile(); if (name === 'report') await report(); if (name === 'audit') await audit();
}
async function init() {
  await refresh(); state.sources.forEach(v => $('#source-options').append(option(v))); state.statuses.forEach(v => $('#status-filter').append(option(v, v.replaceAll('_', ' '))));
  for (const el of document.querySelectorAll('nav button')) el.addEventListener('click', safe(() => tab(el.dataset.tab)));
  for (const selector of ['#search', '#match-filter', '#status-filter', '#hide-expired']) $(selector).addEventListener('input', renderJobs);
  $('#profile-form').addEventListener('submit', safe(saveProfile)); $('#add-fact').addEventListener('click', () => addFact());
  $('#add-job').addEventListener('click', () => editJob()); $('#job-form').addEventListener('submit', saveJob);
  $('#close-job').addEventListener('click', () => $('#job-dialog').close()); $('#close-detail').addEventListener('click', () => $('#detail-dialog').close());
  $('#refresh-report').addEventListener('click', safe(report));
}
safe(init)();
