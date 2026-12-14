export const byId = (id) => document.getElementById(id);
export const formatTime = (time) => time ? new Date(time).toLocaleTimeString() : '—';

export function stored(key, fallback, storage = sessionStorage) {
  try { return JSON.parse(storage.getItem(key)) ?? fallback; } catch { return fallback; }
}

export function store(key, value, storage = sessionStorage) {
  try { storage.setItem(key, JSON.stringify(value)); } catch { /* Private mode or storage quota. */ }
}

export async function request(path, { method = 'GET', body, signal, traceparent, timeout = 8000 } = {}) {
  const started = performance.now();
  const limit = AbortSignal.timeout(timeout);
  const response = await fetch(path, {
    method, body, cache: 'no-store', credentials: 'same-origin',
    signal: signal ? AbortSignal.any([signal, limit]) : limit,
    headers: {...(body === undefined ? {} : {'Content-Type': 'application/json'}),
      ...(traceparent ? {traceparent} : {})}
  });
  const text = await response.text();
  let data;
  try { data = JSON.parse(text); } catch { data = text; }
  return {ok: response.ok, status: response.status, data, headers: Object.fromEntries(response.headers),
    trace: response.headers.get('X-Trace-Id'), duration: Math.round(performance.now() - started)};
}

export function pretty(element, value) {
  if (typeof value === 'string') { element.textContent = value; return; }
  const json = JSON.stringify(value, null, 2) ?? '—';
  const token = /"(?:\\.|[^"\\])*"\s*:?|\b(?:true|false|null)\b|-?\b\d+(?:\.\d+)?\b/g;
  const parts = [];
  let end = 0;
  for (const match of json.matchAll(token)) {
    parts.push(json.slice(end, match.index));
    const node = document.createElement('span');
    node.className = match[0].endsWith(':') ? 'json-key' : 'json-value';
    node.textContent = match[0];
    parts.push(node);
    end = match.index + match[0].length;
  }
  element.replaceChildren(...parts, json.slice(end));
}

export function link(label, url) {
  const node = document.createElement('a');
  node.textContent = label;
  node.href = url;
  return node;
}

export function rows(target, values, columns, empty) {
  if (!target) return;
  const fragment = document.createDocumentFragment();
  const append = (row, value) => {
    const cell = row.insertCell();
    if (value instanceof Node) cell.append(value);
    else cell.textContent = value ?? '—';
    return cell;
  };
  if (!values.length) append(fragment.appendChild(document.createElement('tr')), empty).colSpan = columns;
  for (const valuesForRow of values) {
    const row = fragment.appendChild(document.createElement('tr'));
    for (const value of valuesForRow) append(row, value);
  }
  target.replaceChildren(fragment);
}

export function observe(render) {
  let timer;
  let active;
  let revision = 0;
  let observedAt;
  let stopped = false;
  async function refresh() {
    if (document.hidden || stopped) return;
    clearTimeout(timer);
    active?.abort();
    active = new AbortController();
    const version = ++revision;
    try {
      const response = await request('/api/dashboard', {signal: active.signal, timeout: 6000});
      if (!response.ok || !response.data.services) throw Error('Snapshot unavailable');
      if (version !== revision) return;
      observedAt = new Date().toISOString();
      render(response.data, observedAt);
    } catch {
      if (version === revision) render(null, observedAt);
    } finally {
      if (version === revision && !stopped) timer = setTimeout(refresh, 4500);
    }
  }
  const suspend = () => { clearTimeout(timer); revision++; active?.abort(); };
  document.addEventListener('visibilitychange', () => document.hidden ? suspend() : refresh());
  window.addEventListener('pagehide', () => { stopped = true; suspend(); });
  window.addEventListener('pageshow', (event) => { if (event.persisted) { stopped = false; refresh(); } });
  byId('refresh')?.addEventListener('click', refresh);
  refresh();
  return refresh;
}

export async function stock() {
  try {
    const result = await request('/api/inventory/stock/COFFEE', {timeout: 4500});
    return result.ok && Number.isInteger(result.data.available) ? result.data.available : null;
  } catch { return null; }
}

export function record(sample) {
  const samples = [...stored('tradelab-evidence', []), sample].slice(-40);
  store('tradelab-evidence', samples);
}
