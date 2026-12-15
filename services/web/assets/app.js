import {byId, formatTime, stored, store, rows, link, pretty, observe} from './runtime.js';
import {transaction, orderRows, apiExplorer} from './requests.js';

const page = document.body.dataset.page;
const media = matchMedia('(max-width: 900px)');
const scheme = matchMedia('(prefers-color-scheme: dark)');
const preferences = stored('tradelab-display', {}, localStorage);
let navClosed = media.matches || preferences.presentation;
let snapshot;

function applyDisplay() {
  const choice = preferences.theme || 'system';
  document.documentElement.dataset.bsTheme = choice === 'system' ? (scheme.matches ? 'dark' : 'light') : choice;
  document.body.classList.toggle('present', Boolean(preferences.presentation));
  document.body.classList.toggle('nav-closed', Boolean(navClosed));
  byId('toggle-nav').setAttribute('aria-expanded', String(!navClosed));
  byId('presentation').setAttribute('aria-pressed', String(Boolean(preferences.presentation)));
  store('tradelab-display', preferences, localStorage);
  if (chart) renderChart();
}

byId('theme').value = preferences.theme || 'system';
byId('theme').addEventListener('change', (event) => { preferences.theme = event.target.value; applyDisplay(); });
byId('presentation').addEventListener('click', () => { preferences.presentation = !preferences.presentation; navClosed = preferences.presentation || media.matches; applyDisplay(); });
byId('toggle-nav').addEventListener('click', () => { navClosed = !navClosed; applyDisplay(); });
media.addEventListener('change', () => { navClosed = media.matches || preferences.presentation; applyDisplay(); });
scheme.addEventListener('change', applyDisplay);
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && media.matches && !navClosed && !document.querySelector('dialog[open]')) {
    navClosed = true; applyDisplay(); byId('toggle-nav').focus();
  }
});

for (const button of document.querySelectorAll('[data-copy]')) {
  const label = button.textContent;
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(byId(button.dataset.copy).textContent);
      button.textContent = 'Copied';
    } catch { button.textContent = 'Select and copy the text'; }
    setTimeout(() => { button.textContent = label; }, 1800);
  });
}

const events = () => Object.entries(snapshot?.observations || {}).flatMap(([service, data]) =>
  (data?.events || []).map((entry) => ({...entry, service: entry.service || service})))
  .filter((event) => page !== 'overview' || event.operation_id || event.event.startsWith('circuit'))
  .sort((a,b) => Date.parse(b.timestamp) - Date.parse(a.timestamp));

const filters = byId('event-filters');
if (filters) {
  const query = new URLSearchParams(location.search);
  for (const field of filters.elements) if (field.name) field.value = query.get(field.name) || '';
  filters.addEventListener('input', renderEvents);
  filters.addEventListener('reset', () => {
    for (const field of filters.elements) if (field.name) field.defaultValue = '';
    queueMicrotask(renderEvents);
  });
}

function renderEvents() {
  const target = byId('events');
  if (!target) return;
  const values = new FormData(filters || document.createElement('form'));
  const matches = events().filter((event) => {
    const includes = (field, value) => !values.get(field) || String(value ?? '').toLowerCase().includes(values.get(field).trim().toLowerCase());
    return includes('search', JSON.stringify(event)) && includes('service', event.service)
      && includes('operation', event.operation_id) && includes('trace', event.trace_id)
      && includes('event', event.event) && includes('status', event.status);
  });
  const rowsToShow = matches.slice(0, filters ? 120 : 5);
  rows(target, rowsToShow.map((event) => {
    const label = [event.method && event.path ? event.method + ' ' + event.path : event.event.replaceAll('_', ' '), event.outcome || event.state || event.category].filter(Boolean).join(' · ');
    const action = filters ? document.createElement('button') : link(label, '/observability?' + new URLSearchParams(event.trace_id ? {trace: event.trace_id} : {event: event.event}));
    if (filters) {
      action.className = 'btn btn-sm btn-link';
      action.textContent = label;
      action.addEventListener('click', () => {
        pretty(byId('event-detail'), event);
        byId('event-detail').focus();
        if (event.trace_id) {
          filters.elements.trace.value = event.trace_id;
          renderEvents();
          byId('event-detail').focus();
        }
      });
    }
    return [formatTime(event.timestamp), event.service, action,
      event.operation_id ? link(event.operation_id, '/transactions?operation=' + encodeURIComponent(event.operation_id)) : '—',
      event.status, event.duration_ms == null ? null : event.duration_ms + ' ms'];
  }), 6, snapshot ? 'No matching runtime events.' : 'Runtime observations unavailable.');
  if (!filters) return;
  const timeline = byId('timeline');
  const trace = filters.elements.trace.value.trim();
  const correlated = trace ? matches.slice().reverse() : [];
  timeline.replaceChildren(...(correlated.length ? correlated.map((event) => {
    const node = document.createElement('li');
    const relationship = event.parent_span_id ? ' · parent ' + event.parent_span_id : '';
    node.textContent = formatTime(event.timestamp) + ' · ' + event.service + ' · ' + event.event +
      (event.span_id ? ' · span ' + event.span_id : '') + relationship +
      (event.duration_ms == null ? '' : ' · ' + event.duration_ms + ' ms') +
      (event.backoff_seconds ? ' · retry in ' + event.backoff_seconds + ' s' : '');
    return node;
  }) : [Object.assign(document.createElement('li'), {textContent: 'Choose an event with a trace ID or enter one in the filter.'})]));
}

let chart;
let chartPending = false;
async function renderChart() {
  const canvas = byId('inventory-chart');
  if (!canvas || chartPending) return;
  if (!globalThis.Chart) {
    chartPending = true;
    try { await import('./chart.js'); } finally { chartPending = false; }
  }
  const regular = stored('tradelab-stock-samples', []);
  const experimental = stored('tradelab-evidence', []).filter((item) => item.after != null)
    .map((item) => ({time: item.timestamp, stock: item.after, label: item.action}));
  const samples = [...regular, ...experimental].sort((a,b) => Date.parse(a.time) - Date.parse(b.time)).slice(-32);
  const known = samples.filter((item) => item.stock != null);
  byId('chart-summary').textContent = known.length
    ? 'Window baseline: ' + known[0].stock + ' · latest recorded: ' + known.at(-1).stock +
      ' · ' + samples.length + ' observations. Gaps indicate unavailable stock.'
    : 'Waiting for available stock. Unavailable values are not counted as zero.';
  const styles = getComputedStyle(document.documentElement);
  const blue = styles.getPropertyValue('--blue').trim(), muted = styles.getPropertyValue('--muted').trim();
  const labels = samples.map((item) => formatTime(item.time));
  const dataset = {label:'COFFEE',data:samples.map((item) => item.stock),borderColor:blue,
    pointRadius:samples.map((item) => item.label ? 5 : 2.2),tension:0,stepped:true,spanGaps:false};
  if (!chart) chart = new globalThis.Chart(canvas, {type:'line', data:{labels,datasets:[dataset]},
    options:{responsive:true,maintainAspectRatio:false,animation:false,plugins:{legend:{display:false},
      tooltip:{callbacks:{afterLabel:(context) => samples[context.dataIndex]?.label || 'Runtime sample'}}},
      scales:{x:{grid:{display:false},ticks:{color:muted,maxTicksLimit:5}},y:{ticks:{color:muted,precision:0},suggestedMin:0}}}});
  else {
    chart.data.labels = labels;
    Object.assign(chart.data.datasets[0],dataset);
    chart.options.plugins.tooltip.callbacks.afterLabel = (context) => samples[context.dataIndex]?.label || 'Runtime sample';
    chart.options.scales.x.ticks.color = chart.options.scales.y.ticks.color = muted;
    chart.update('none');
  }
}

function render(data, observedAt) {
  snapshot = data;
  const banner = byId('live-state');
  banner.parentElement.dataset.state = data?.services.inventory === 'UP' ? 'live' : 'stale';
  banner.textContent = data
    ? (data.services.inventory === 'UP' ? 'Live observation' : 'Inventory unavailable') + ' · ' + formatTime(observedAt)
    : observedAt ? 'Snapshot stale · last success ' + formatTime(observedAt) : 'Snapshot unavailable';
  const r = data?.resilience;
  const counters = data?.observations?.orders?.counts;
  const values = {
    services: data ? Object.values(data.services).filter((value) => value === 'UP').length + ' / 2' : '—',
    stock: data?.stock ?? 'Unavailable', confirmed:data?.order_counts?.confirmed, pending:data?.order_counts?.pending, rejected:data?.order_counts?.rejected,
    breaker:r?.breaker, failures:counters?.dependency_failure, retry:counters?.retry,
    timeout:r ? r.timeout_seconds + ' s' : null, 'retry-config':r?.retries,
    dependency:data ? (data.services.inventory === 'UP' ? 'Reachable' : 'Unavailable') : 'Unknown',
    'breaker-detail':r ? r.failure_count + ' / ' + r.failure_threshold + ' failures · ' +
      (r.breaker_remaining_seconds ? r.breaker_remaining_seconds + ' s remaining · ' : '') +
      r.cooldown_seconds + ' s cooldown · last category ' + (r.last_failure || 'none observed') : 'Unavailable'
  };
  for (const output of document.querySelectorAll('[data-metric]')) output.textContent = values[output.dataset.metric] ?? '—';
  for (const output of document.querySelectorAll('[data-service]')) {
    const condition = data?.services[output.dataset.service] || 'UNKNOWN';
    output.dataset.state = condition.toLowerCase();
    output.textContent = condition;
  }
  for (const output of document.querySelectorAll('[data-breaker]')) output.setAttribute('aria-current', String(r?.breaker === output.dataset.breaker));
  if (page === 'overview') {
    const previous = stored('tradelab-stock-samples', []);
    const sample = {time:new Date().toISOString(),stock:data?.stock ?? null};
    if (data || previous.at(-1)?.stock != null) store('tradelab-stock-samples', [...previous, sample].slice(-32));
    renderChart().catch(() => { byId('chart-summary').textContent = 'Chart unavailable. Current stock remains in the summary above.'; });
  }
  renderEvents();
  orderRows(data);
  if (page === 'topology') inspect();
}

function inspect() {
  const name = byId('inspect-service').value;
  const inventory = name === 'inventory';
  const items = [
    ['Responsibility', inventory ? 'Stock availability and durable reservation decisions' : 'Order identity, status and reconciliation'],
    ['Observed health', snapshot?.services[name] || 'UNKNOWN'],
    ['Owns', inventory ? 'Inventory SQLite: stock and reservations' : 'Orders SQLite: order lifecycle'],
    ['Default port', inventory ? '8001' : '8000'],
    ['Interfaces', inventory ? 'GET /stock/{sku} · POST /reservations/{id}' : 'POST /orders/{id} · GET /orders/{id}'],
    ['Dependency', inventory ? 'Local SQLite' : 'Inventory REST and local SQLite'],
    ['Source', 'services/' + name + '.py']
  ];
  const list = document.createElement('dl');
  list.className = 'mt-3';
  for (const [term,value] of items) {
    list.append(Object.assign(document.createElement('dt'),{textContent:term}),
      Object.assign(document.createElement('dd'),{textContent:value}));
  }
  byId('service-detail').replaceChildren(list, link('Related architecture decisions','/architecture#decisions'));
}

if (page === 'topology') {
  byId('inspect-service').addEventListener('change', inspect);
  byId('expand-diagram').addEventListener('click', () => {
    const clone = document.querySelector('.diagram-frame').cloneNode(true);
    for (const elem of clone.querySelectorAll('[id]')) elem.id += '-large';
    clone.querySelector('svg').setAttribute('aria-labelledby','topology-title-large');
    for (const group of clone.querySelectorAll('[marker-end]')) group.setAttribute('marker-end','url(#arrow-large)');
    byId('large-diagram').replaceChildren(clone);
    byId('diagram-dialog').showModal();
  });
  inspect();
}

if (page === 'guided') import('./guided.js').then(({mount}) => mount());
if (page === 'evidence') import('./guided.js').then(({evidence}) => evidence());
if (page === 'api') apiExplorer();
if (page === 'resilience' || page === 'evidence') import('./experiments.js').then(({mount}) => mount(page));
if (byId('refresh')) {
  const refresh = observe(render);
  if (page === 'transactions') transaction(refresh, () => snapshot);
}
applyDisplay();
