// MiGaraje · Hito 5. Solo lecturas autenticadas sobre una instalación propia.
import http from 'k6/http';
import exec from 'k6/execution';
import { check, sleep } from 'k6';
import { Counter, Rate, Trend } from 'k6/metrics';

function integer(name, fallback, min, max) {
  const raw = __ENV[name] || String(fallback);
  if (!/^\d+$/.test(raw) || +raw < min || +raw > max) {
    throw new Error(name + ' debe ser un entero entre ' + min + ' y ' + max);
  }
  return +raw;
}

const base = (__ENV.BASE_URL || 'http://127.0.0.1:8081').replace(/\/$/, '');
const local = /^https?:\/\/(127\.0\.0\.1|localhost)(:\d{1,5})?$/i.test(base);
if (!local && (!/^https:\/\/[a-z0-9.-]+(:\d{1,5})?$/i.test(base) ||
               __ENV.MG_CONFIRM_PUBLIC !== base)) {
  throw new Error('Destino externo bloqueado. Verifica tu origen HTTPS y MG_CONFIRM_PUBLIC.');
}
const profile = __ENV.MG_PROFILE || 'smoke';
if (!['smoke', 'suite'].includes(profile)) throw new Error('MG_PROFILE debe ser smoke o suite');

// Prefijo aleatorio de cada ensayo H5 para identificar sus lecturas en AWS.
const trial = __ENV.MG_TRIAL || '';
if (trial && !/^[a-f0-9]{8}$/.test(trial)) throw new Error('MG_TRIAL incorrecto');
const phaseNames = ['smoke', 'baseline', 'load', 'stress', 'recovery'];

function requestId(phase) {
  // Identificador de correlación, sin valor de autenticación.
  const part = () => Math.floor(Math.random() * 0x10000).toString(16).padStart(4, '0');
  return trial + '-000' + phaseNames.indexOf(phase) + '-4' + part().slice(1) +
    '-8' + part().slice(1) + '-' + part() + part() + part();
}

const timeout = integer('MG_TIMEOUT_S', 4, 1, 15);
const pacing = integer('MG_PAUSE_MS', 500, 100, 5000);
const initial = integer('MG_BASE_VUS', 1, 1, 10);
const sustained = integer('MG_LOAD_VUS', 3, 2, 25);
const peak = integer('MG_STRESS_VUS', 6, 3, 50);
const seconds = integer('MG_BASE_S', 15, 3, 300);
if (profile === 'suite' && !(initial < sustained && sustained < peak)) {
  throw new Error('Se requiere MG_BASE_VUS < MG_LOAD_VUS < MG_STRESS_VUS');
}
const plan = profile === 'smoke'
  ? [['smoke', 1, integer('MG_SMOKE_S', 5, 3, 30)]]
  : [
      ['baseline', initial, seconds],
      ['load', sustained, integer('MG_LOAD_S', 30, 3, 300)],
      ['stress', peak, integer('MG_STRESS_S', 20, 3, 180)],
      ['recovery', initial, seconds],
    ];

const scenarios = {};
const phases = {};
const thresholds = {};
const counters = ['requests', 'failures', 'http_5xx', 'http_4xx', 'timeouts', 'invalid_body'];
const failureRate = new Rate('mg_failure_rate');
const aborts = new Counter('mg_aborts');
thresholds.mg_failure_rate = [
  { threshold: 'rate<0.10', abortOnFail: true, delayAbortEval: '5s' },
];
if (profile === 'smoke') thresholds.mg_failure_rate.push('rate==0');

let offset = 0;
for (const [name, vus, duration] of plan) {
  const prefix = 'mg_' + name + '_';
  scenarios[name] = {
    executor: 'constant-vus', vus, duration: duration + 's', startTime: offset + 's',
    gracefulStop: (timeout + 1) + 's',
  };
  // Deja terminar la última petición antes de arrancar la siguiente fase.
  offset += duration + timeout + 1;
  const m = { latency: new Trend(prefix + 'latency', true), duration,
    clock: new Trend(prefix + 'clock') };
  for (const key of counters) m[key] = new Counter(prefix + key);
  phases[name] = m;
  thresholds[prefix + 'requests'] = ['count>0'];
  thresholds[prefix + 'invalid_body'] = ['count==0'];
}
export const options = {
  scenarios, thresholds,
  summaryTrendStats: ['p(95)', 'p(99)', 'min', 'max'],
  maxRedirects: 0,
  setupTimeout: '30s',
};

function jsonOrNull(res) {
  try { return res.json(); } catch (_) { return null; }
}

export function setup() {
  const email = __ENV.MG_EMAIL;
  const password = __ENV.MG_PASSWORD;
  if (!email || !password) throw new Error('Faltan MG_EMAIL y/o MG_PASSWORD.');
  const login = http.post(base + '/api/auth/login', JSON.stringify({ email, password }), {
    headers: { 'Content-Type': 'application/json' },
    timeout: timeout + 's', redirects: 0, tags: { name: 'login' },
  });
  const result = jsonOrNull(login);
  if (login.status !== 200 || !result || typeof result.token !== 'string' || !result.token) {
    throw new Error('Inicio de sesión fallido. HTTP ' + login.status + '. Revisa la cuenta de prueba.');
  }
  if (!result.user || result.user.role !== 'user') {
    throw new Error('Se requiere una cuenta de prueba sin privilegios de administración.');
  }
  return { token: result.token };
}

const routes = ['/api/vehicles', '/api/statistics/summary'];
function validBody(path, body) {
  if (path === routes[0]) {
    return Array.isArray(body) && body.length > 0 && body.every(v =>
      v && Number.isInteger(v.id) && v.id > 0 && typeof v.brand === 'string' &&
      typeof v.model === 'string' && Number.isInteger(v.current_mileage));
  }
  return body && Number.isInteger(body.vehicle_count) && body.vehicle_count > 0 &&
    Number.isInteger(body.maintenance_count) && body.maintenance_count >= 0 &&
    Number.isFinite(body.total_cost) && Number.isFinite(body.average_cost);
}

let consecutive = 0;
export default function ({ token }) {
  const phase = exec.scenario.name;
  const m = phases[phase];
  const end = exec.scenario.startTime + m.duration * 1000;
  for (const path of routes) {
    if (Date.now() >= end) return;
    const headers = { Authorization: 'Bearer ' + token, Accept: 'application/json' };
    if (trial) headers['X-Request-ID'] = requestId(phase);
    m.clock.add(Date.now());
    const r = http.get(base + path, {
      headers,
      timeout: timeout + 's', redirects: 0, tags: { name: path, phase },
    });
    m.clock.add(Date.now());
    const ok = r.status === 200 && !!validBody(path, jsonOrNull(r));
    check(r, { [path + ' · HTTP 200 y contenido válido']: () => ok }, { phase });
    m.requests.add(1);
    m.latency.add(r.timings.duration);
    m.failures.add(ok ? 0 : 1);
    m.http_5xx.add(r.status >= 500 && r.status < 600 ? 1 : 0);
    m.http_4xx.add(r.status >= 400 && r.status < 500 ? 1 : 0);
    m.timeouts.add([1050, 1211].includes(r.error_code) ? 1 : 0);
    m.invalid_body.add(r.status === 200 && !ok ? 1 : 0);
    failureRate.add(!ok);
    consecutive = ok ? 0 : consecutive + 1;
    if (r.status === 401 || r.status === 403 || consecutive >= 3) {
      aborts.add(1);
      exec.test.abort('Sesión no válida o tres fallos consecutivos. Revisa el entorno.');
    }
  }
  sleep(Math.min(pacing / 1000, Math.max(0, end - Date.now()) / 1000));
}

function round(value) {
  return Number.isFinite(value) ? Number(value.toFixed(3)) : null;
}

export function handleSummary(data) {
  // Se exporta solo la lista permitida. Nunca se vuelca data, que contiene setup_data.
  const metrics = data.metrics;
  const report = {
    profile, target: local ? 'local' : 'https', finished_utc: new Date().toISOString(),
    timeout_s: timeout, pause_ms: pacing, routes, phases: [],
  };
  let phaseEnd = 0;
  for (const [name, vus, duration] of plan) {
    phaseEnd += duration * 1000;
    const prefix = 'mg_' + name + '_';
    const row = { phase: name, vus, seconds: duration };
    for (const key of counters) {
      const metric = metrics[prefix + key];
      row[key] = metric ? metric.values.count : 0;
    }
    const latency = metrics[prefix + 'latency'];
    if (trial && row.requests) {
      const dt = metrics[prefix + 'clock'].values;
      row.first_ms = Math.round(dt.min);
      row.last_ms = Math.round(dt.max);
    }
    row.window_complete = row.requests > 0 && data.state.testRunDurationMs >= phaseEnd - 1;
    row.rps = row.window_complete ? round(row.requests / duration) : null;
    phaseEnd += (timeout + 1) * 1000;
    row.p95_ms = latency ? round(latency.values['p(95)']) : null;
    row.p99_ms = latency ? round(latency.values['p(99)']) : null;
    row.failure_pct = row.requests ? round(100 * row.failures / row.requests) : null;
    row.http_5xx_pct = row.requests ? round(100 * row.http_5xx / row.requests) : null;
    report.phases.push(row);
  }
  report.aborted = !!(metrics.mg_aborts && metrics.mg_aborts.values.count) ||
    !report.phases.every(p => p.window_complete);
  report.thresholds_ok = !report.aborted && !!metrics.mg_failure_rate &&
    Object.keys(thresholds).every(key => {
      const results = metrics[key] && metrics[key].thresholds;
      return results && Object.values(results).every(t => t.ok);
    });
  const text = JSON.stringify(report, null, 2) + '\n';
  const outputs = { stdout: text };
  if (__ENV.MG_EXPORT === '1') {
    outputs['h5-' + profile + '-' + Date.now() + '.json'] = text;
  }
  return outputs;
}
