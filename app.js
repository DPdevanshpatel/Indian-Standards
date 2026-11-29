import { $, el } from './dom.js';
import { uploadDocument, matchStandards, STEPS } from './api.js';

const MAX_BYTES = 50 * 1024 * 1024;
const ALLOWED = ['.pdf', '.docx'];
const state = { file: null, requirements: [] };
const sections = Object.fromEntries(['upload', 'progress', 'review', 'report'].map((k) => [k, $(`#${k}-section`)]));
const level = (s) => (s >= 0.8 ? 'high' : s >= 0.5 ? 'medium' : 'low');

function show(name) {
  for (const [k, s] of Object.entries(sections)) s.hidden = k !== name;
  const heading = sections[name].querySelector('h1, h2');
  heading.tabIndex = -1; heading.focus(); // move focus so screen-reader users hear the new step
}

/* ---------- Upload ---------- */
function validate(file) {
  if (!ALLOWED.some((ext) => file.name.toLowerCase().endsWith(ext))) return 'Choose a PDF or DOCX file.';
  if (file.size > MAX_BYTES) return 'This file is over 50 MB. Choose a smaller file or split it.';
  return '';
}

function showError(message) { const e = $('#upload-error'); e.hidden = !message; e.textContent = message; }

function setFile(file) {
  const err = validate(file);
  showError(err);
  state.file = err ? null : file;
  $('#file-name').textContent = err ? '' : `Selected: ${file.name}`;
  $('#analyse-btn').disabled = !!err;
}

const zone = $('#dropzone');
$('#file-input').addEventListener('change', (e) => e.target.files[0] && setFile(e.target.files[0]));
['dragover', 'dragenter'].forEach((t) => zone.addEventListener(t, (e) => { e.preventDefault(); zone.classList.add('is-over'); }));
['dragleave', 'drop'].forEach((t) => zone.addEventListener(t, () => zone.classList.remove('is-over')));
zone.addEventListener('drop', (e) => { e.preventDefault(); e.dataTransfer.files[0] && setFile(e.dataTransfer.files[0]); });

/* ---------- Progress ---------- */
function renderSteps(active) {
  $('#steps').replaceChildren(...STEPS.map((label, i) =>
    el('li', { dataset: { state: i < active ? 'done' : i === active ? 'active' : 'todo' } }, label,
      i < active ? el('span', { class: 'visually-hidden' }, ' (done)') : null)));
}

function fail(message) { show('upload'); showError(message); }

$('#upload-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  if (!state.file) return;
  show('progress'); renderSteps(0);
  try {
    state.requirements = (await uploadDocument(state.file, renderSteps)).requirements;
    renderReview(); show('review');
  } catch (err) { fail(err.message); }
});

/* ---------- Review ---------- */
function renderReview() {
  $('#req-list').replaceChildren(...state.requirements.map((r) => {
    const id = `req-${r.id}`;
    return el('li', {},
      el('div', { class: 'field' },
        el('label', { for: id, class: 'page-ref' }, `Requirement from page ${r.page}`),
        el('textarea', { id, rows: 2, oninput: (e) => { r.text = e.target.value; } }, r.text)),
      el('button', { class: 'btn', type: 'button', 'aria-label': `Remove requirement from page ${r.page}`,
        onclick: () => { state.requirements = state.requirements.filter((x) => x !== r); renderReview(); } }, 'Remove'));
  }));
  $('#match-btn').disabled = state.requirements.length === 0;
}

$('#match-btn').addEventListener('click', async () => {
  show('progress'); renderSteps(2);
  try { renderReport(await matchStandards(state.requirements, renderSteps)); show('report'); }
  catch (err) { fail(err.message); }
});

/* ---------- Report ---------- */
function renderReport({ requirements, generatedAt, corpusVersion }) {
  const matched = requirements.filter((r) => r.recommendations.length).length;
  $('#report-summary').textContent = `${requirements.length} requirements found. ${matched} matched, ${requirements.length - matched} need manual review. Generated ${new Date(generatedAt).toLocaleString()} using standards database ${corpusVersion}.`;
  $('#report-body').replaceChildren(...requirements.map((r) => el('article', { class: 'req-card' },
    el('h3', {}, `Requirement (page ${r.page})`),
    el('blockquote', {}, r.text),
    r.recommendations.length
      ? r.recommendations.map((c) => el('div', { class: 'rec' },
          el('div', { class: 'rec-head' },
            el('span', { class: 'is-code' }, c.code), el('span', {}, c.title),
            el('span', { class: 'badge', dataset: { level: level(c.score) } }, `${Math.round(c.score * 100)}% relevant`)),
          el('p', {}, c.reason),
          el('ul', { class: 'clauses' }, c.clauses.map((t) => el('li', {}, t)))))
      : el('p', { class: 'no-match' }, 'No confident match. Ask a technical officer to review this requirement.'))));
}

$('#print-btn').addEventListener('click', () => window.print());
$('#reset-btn').addEventListener('click', () => {
  state.file = null; $('#upload-form').reset();
  $('#file-name').textContent = ''; showError(''); $('#analyse-btn').disabled = true; show('upload');
});
