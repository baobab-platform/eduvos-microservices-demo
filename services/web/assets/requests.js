import {byId, pretty, request, stock, record, stored, link, rows} from './runtime.js';

const idPattern = /^[A-Za-z0-9_-]{1,80}$/;
const orderPath = (key) => '/orders/' + encodeURIComponent(key);
const fresh = () => 'demo-' + crypto.randomUUID();
const displayStock = (value) => value ?? 'unavailable';

export function transaction(refresh, getSnapshot) {
  const form = byId('order-form');
  const id = byId('order-id'), sku = byId('sku'), quantity = byId('quantity');
  const replay = byId('replay'), conflict = byId('conflict');
  const query = new URLSearchParams(location.search);
  const original = stored('tradelab-original-order', null);
  let prior = original;
  let busy = false;
  id.value = query.get('operation') || fresh();
  if (query.get('experiment') === '04') quantity.value = '100';
  if (['02', '03', '07', '09', '10'].includes(query.get('experiment')) && original) {
    id.value = original.key; sku.value = original.payload.sku; quantity.value = original.payload.quantity;
  }
  replay.disabled = conflict.disabled = !prior;
  byId('new-id').addEventListener('click', () => { id.value = fresh(); id.focus(); });
  byId('order-filter').value = query.get('status') || '';
  byId('order-filter').addEventListener('change', () => orderRows(getSnapshot()));

  async function send(action, key, payload) {
    if (busy) return;
    const status = byId('order-result');
    if (!idPattern.test(key)) { status.textContent = 'Enter a valid operation ID.'; id.focus(); return; }
    busy = true;
    const controls = [...form.querySelectorAll('button')];
    for (const control of controls) control.disabled = true;
    status.textContent = 'Waiting for authoritative response…';
    byId('order-stock').textContent = '';
    byId('order-trace').hidden = true;
    pretty(byId('order-response'), '—');
    const before = payload?.sku === 'COFFEE' ? await stock() : null;
    try {
      const body = payload ? JSON.stringify(payload) : undefined;
      const method = payload ? 'POST' : 'GET';
      const attempts = action === 'Concurrent duplicate'
        ? await Promise.allSettled([request(orderPath(key), {method, body}), request(orderPath(key), {method, body})])
        : [{status: 'fulfilled', value: await request(orderPath(key), {method, body})}];
      const responses = attempts.filter((entry) => entry.status === 'fulfilled').map((entry) => entry.value);
      const healthy = responses.find((entry) => entry.ok);
      status.textContent = attempts.map((entry) => entry.status === 'fulfilled'
        ? 'HTTP ' + entry.value.status + ' · ' + (entry.value.data.status || entry.value.data.error || 'Response') + ' · ' + entry.value.duration + ' ms'
        : entry.reason.message).join(' / ');
      const response = healthy || responses[0];
      pretty(byId('order-response'), action === 'Concurrent duplicate' ? attempts.map((entry) =>
        entry.status === 'fulfilled' ? {status: entry.value.status, body: entry.value.data, trace: entry.value.trace} : {error: entry.reason.message}) : response?.data);
      if (response?.trace) {
        const trace = byId('order-trace');
        trace.href = '/observability?trace=' + encodeURIComponent(response.trace);
        trace.textContent = 'Inspect trace ' + response.trace;
        trace.hidden = false;
      }
      for (const node of document.querySelectorAll('[data-stage]')) {
        node.setAttribute('aria-current', String(node.dataset.stage === (healthy?.data.status || 'REQUEST')));
      }
      if (payload) {
        const after = payload.sku === 'COFFEE' ? await stock() : null;
        byId('order-stock').textContent = payload.sku === 'COFFEE' ? 'Observed COFFEE stock: ' + displayStock(before) + ' → ' + displayStock(after) : 'No stock sample for this SKU.';
        record({action, experiment: query.get('experiment'), operation: key, before, after, timestamp: new Date().toISOString(),
          responses: responses.map(({status, trace, data, duration}) => ({status, trace, data, duration})),
          unavailableResponses: attempts.length - responses.length});
      }
    } catch (error) {
      status.textContent = 'Response unavailable. Retrieve or replay the original operation ID. ' + error.message;
      if (payload) record({action, experiment: query.get('experiment'), operation: key, before, after: null, timestamp: new Date().toISOString(), responses: [], unavailableResponses: 1});
    } finally {
      busy = false;
      for (const control of controls) control.disabled = false;
      replay.disabled = conflict.disabled = !prior;
      refresh();
    }
  }

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const key = id.value;
    const payload = {sku: sku.value, quantity: Number(quantity.value)};
    if (prior?.key !== key) {
      prior = {key, payload};
      try { sessionStorage.setItem('tradelab-original-order', JSON.stringify(prior)); } catch {}
    }
    send(query.get('experiment') === '11' ? 'Concurrent duplicate' : 'Submit', key, payload);
  });
  replay.addEventListener('click', () => send('Exact replay', prior.key, prior.payload));
  conflict.addEventListener('click', () => send('Conflicting replay', prior.key, {
    ...prior.payload, quantity: prior.payload.quantity === 100 ? 99 : prior.payload.quantity + 1
  }));
  byId('retrieve').addEventListener('click', () => send('Retrieve', id.value));
}

export function orderRows(snapshot) {
  const target = byId('orders');
  if (!target) return;
  const status = byId('order-filter').value;
  const orders = (snapshot?.orders_list || []).filter((order) => !status || order.status === status);
  rows(target, orders.map((order) => [link(order.id, '/transactions?operation=' + encodeURIComponent(order.id)),
    order.sku, order.quantity, order.status]), 4, snapshot ? 'No matching orders.' : 'Order observations unavailable.');
}

const endpoints = [
  ['Orders', 'GET', '/orders/{id}', 'Retrieve the durable order. HTTP 404 indicates an unknown ID.'],
  ['Orders', 'POST', '/orders/{id}', '200 terminal outcome, 202 pending, 400 invalid input, 409 conflicting reuse.'],
  ['Health & observations', 'GET', '/health', 'Process liveness for Orders.'],
  ['Health & observations', 'GET', '/observations', 'Orders process-local events and counters.'],
  ['Inventory reads', 'GET', '/api/inventory/health', 'Fixed same-origin bridge to Inventory health.'],
  ['Inventory reads', 'GET', '/api/inventory/stock/COFFEE', 'Fixed same-origin stock bridge. 503 indicates unavailability.'],
  ['Teaching APIs', 'GET', '/api/dashboard', 'Current service observations, stock, recent orders and counters.'],
  ['Teaching APIs', 'GET', '/api/resilience', 'Process-local breaker snapshot without an Inventory call.']
];

export function apiExplorer() {
  const select = byId('endpoint'), input = byId('parameter'), body = byId('api-body'), traceparent = byId('traceparent');
  const groups = new Map();
  endpoints.forEach(([name, method, path], index) => {
    if (!groups.has(name)) {
      const group = document.createElement('optgroup');
      group.label = name;
      select.append(group);
      groups.set(name, group);
    }
    groups.get(name).append(new Option(method + ' ' + path, index));
  });
  select.value = '2';
  input.value = fresh();
  const specification = () => endpoints[Number(select.value)];
  const requestPath = () => specification()[2].replace('{id}', encodeURIComponent(input.value));
  function update() {
    const [, method, path, description] = specification();
    input.required = path.includes('{id}');
    input.hidden = input.disabled = byId('parameter-label').hidden = !input.required;
    body.hidden = body.disabled = byId('body-label').hidden = method !== 'POST';
    byId('endpoint-description').textContent = description;
    byId('request-preview').textContent = method + ' ' + requestPath() +
      (traceparent.value.trim() ? '\ntraceparent: ' + traceparent.value.trim() : '') +
      (method === 'POST' ? '\nContent-Type: application/json\n\n' + body.value : '');
  }
  for (const element of [select,input,body,traceparent]) element.addEventListener('input', update);
  update();
  byId('api-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const [, method] = specification();
    const output = byId('api-result'), button = event.currentTarget.querySelector('[type=submit], button:not([type])');
    if (method === 'POST') {
      try {
        const value = JSON.parse(body.value);
        if (!value || Array.isArray(value) || typeof value !== 'object') throw Error();
      } catch { output.textContent = 'Enter a valid JSON object.'; body.focus(); return; }
    }
    const context = traceparent.value.trim();
    const match = /^00-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f]{2}$/.exec(context);
    if (context && (!match || !/[1-9a-f]/.test(match[1]) || !/[1-9a-f]/.test(match[2]))) {
      output.textContent = 'Enter a valid version 00 traceparent header.';
      traceparent.focus();
      return;
    }
    button.disabled = true;
    output.textContent = 'Sending request…';
    pretty(byId('api-headers'), '—'); pretty(byId('api-response'), '—');
    try {
      const response = await request(requestPath(), {method, traceparent: context, body: method === 'POST' ? body.value : undefined});
      output.textContent = 'HTTP ' + response.status + ' · ' + response.duration + ' ms' + (response.trace ? ' · Trace ' + response.trace : '');
      pretty(byId('api-headers'), response.headers);
      pretty(byId('api-response'), response.data);
    } catch (error) { output.textContent = 'Response unavailable · ' + error.message; }
    finally { button.disabled = false; }
  });
}
