/**
 * API layer. All network access lives here, so the UI never knows whether
 * data is mocked or real. Set USE_MOCK = false and adjust BASE_URL to go live.
 *
 * Expected backend contract:
 *   POST /documents (multipart "file")   -> { jobId }
 *   GET  /jobs/:id                       -> { requirements }
 *   POST /jobs/:id/match { requirements } -> report JSON (shape matches the mock)
 *   GET  /admin/health    GET|POST /admin/standards
 */
const USE_MOCK = true;
const BASE_URL = '/api/v1';
export const STEPS = ['Reading the document', 'Finding technical requirements', 'Searching standards', 'Checking clauses', 'Building the report'];
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

async function request(path, options = {}) {
  const res = await fetch(BASE_URL + path, options);
  if (!res.ok) throw new Error(`Request failed (${res.status}). Please try again.`);
  return res.json();
}

export async function uploadDocument(file, onStep) {
  if (!USE_MOCK) {
    const body = new FormData(); body.append('file', file);
    const { jobId } = await request('/documents', { method: 'POST', body });
    // Production: poll GET /jobs/:id (or use SSE) and call onStep(index) as it advances.
    return request(`/jobs/${jobId}`);
  }
  for (let i = 0; i < 2; i++) { onStep(i); await wait(900); }
  return { requirements: [
    { id: 1, page: 12, text: 'Ordinary Portland Cement, 43 grade, supplied in 50 kg bags.' },
    { id: 2, page: 14, text: 'TMT reinforcement bars, Fe 500D, 12 mm diameter.' },
    { id: 3, page: 21, text: 'LED street light fixtures, 90 W, IP66.' } ] };
}

export async function matchStandards(requirements, onStep) {
  if (!USE_MOCK) return request('/jobs/match', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ requirements }) });
  for (let i = 2; i < STEPS.length; i++) { onStep(i); await wait(900); }
  const rec = (code, title, score, reason, clauses) => ({ code, title, status: 'Active', score, reason, clauses });
  const bank = {
    1: [rec('IS 269:2015', 'Ordinary Portland Cement – Specification', 0.94, 'Covers 43 grade OPC; the requirement matches the product scope.', ['Clause 1.1: scope covers three grades of OPC.', 'Clause 6: physical requirements for 43 grade.'])],
    2: [rec('IS 1786:2008', 'High Strength Deformed Steel Bars and Wires for Concrete Reinforcement', 0.91, 'Fe 500D is a grade defined in this standard.', ['Clause 5: grades Fe 415D, Fe 500D, Fe 550D.'])] };
  return { requirements: requirements.map((r) => ({ ...r, recommendations: bank[r.id] ?? [] })), generatedAt: new Date().toISOString(), corpusVersion: '2026.11' };
}

export async function getHealth() {
  if (!USE_MOCK) return request('/admin/health');
  return [ { label: 'API service', value: 'Running', ok: true }, { label: 'Vector database', value: 'Running', ok: true },
           { label: 'LLM latency', value: '1.8 s', ok: true }, { label: 'Queue depth', value: '3 jobs', ok: true },
           { label: 'Index freshness', value: '2 days old', ok: true }, { label: 'Failed jobs (24 h)', value: '1', ok: false } ];
}

export async function listStandards() {
  if (!USE_MOCK) return request('/admin/standards');
  return [ { number: 'IS 269:2015', title: 'Ordinary Portland Cement – Specification', status: 'Active', indexed: '2026-11-20' },
           { number: 'IS 1786:2008', title: 'High Strength Deformed Steel Bars and Wires', status: 'Active', indexed: '2026-11-20' },
           { number: 'IS 456:2000', title: 'Plain and Reinforced Concrete – Code of Practice', status: 'Active', indexed: '2026-11-18' },
           { number: 'IS 8112:1989', title: 'Specification for 43 Grade OPC', status: 'Superseded', indexed: '2026-10-02' } ];
}

export async function addStandard(data) {
  if (!USE_MOCK) return request('/admin/standards', { method: 'POST', body: data });
  await wait(400);
  return { number: data.get('number'), title: data.get('title'), status: data.get('status'), indexed: new Date().toISOString().slice(0, 10) };
}
