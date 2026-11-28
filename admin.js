import { $, el } from './dom.js';
import { getHealth, listStandards, addStandard } from './api.js';

let standards = [];

async function loadHealth() {
  try {
    const items = await getHealth();
    $('#health').replaceChildren(...items.map((h) => el('div', { class: 'health-card', dataset: { ok: String(h.ok) } }, el('span', {}, h.label), el('strong', {}, h.value))));
  } catch { $('#health').textContent = 'Health data is unavailable. Check that the API service is running.'; }
}

function renderTable(filter = '') {
  const q = filter.trim().toLowerCase();
  const rows = standards.filter((s) => `${s.number} ${s.title}`.toLowerCase().includes(q));
  $('#std-body').replaceChildren(...(rows.length
    ? rows.map((s) => el('tr', {}, el('td', {}, s.number), el('td', {}, s.title), el('td', {}, s.status), el('td', {}, s.indexed)))
    : [el('tr', {}, el('td', { colspan: 4 }, 'No standards match your search. Try an IS number or a product name.'))]));
}

$('#std-search').addEventListener('input', (e) => renderTable(e.target.value));
$('#add-btn').addEventListener('click', () => $('#add-dialog').showModal());
$('#add-form').addEventListener('submit', async (e) => {
  if (e.submitter?.value !== 'save') return;
  standards = [await addStandard(new FormData(e.target)), ...standards];
  renderTable($('#std-search').value);
  e.target.reset();
});

(async () => {
  loadHealth(); setInterval(loadHealth, 30000);
  standards = await listStandards(); renderTable();
})();
