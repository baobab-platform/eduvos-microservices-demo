import { byId as $, request, stored, store, pretty, link } from './runtime.js';

const KEY = 'tradelab-guided-session';
const now = () => new Date().toISOString();
const fresh = () => 'guide-' + crypto.randomUUID();
const makeSession = () => ({
  id: fresh(), started: now(), step: 0, mode: 'lecture', orders: {}, results: [], baseline: null,
  exclusive: false, completion: 'in-progress'
});
const steps = [
  ['Architecture and service verification', 'Explain autonomous deployment and database ownership.',
    'Orders and Inventory can be observed independently.', 'Both services are running; enable the controller for deployment inspection.',
    'Verify services. Inspect the topology, then capture initial COFFEE stock.', 'Process liveness is one signal; the full reservation also needs Inventory.',
    'Which failure can one service tolerate while still satisfying part of its contract?', ['verify', 'baseline']],
  ['Successful distributed transaction', 'Connect synchronous REST to two durable local transactions.',
    'A fresh two-unit request returns HTTP 200 CONFIRMED and deducts two units.', 'Capture stock S ≥ 7 in the isolated lab.',
    'Inspect the generated operation ID and submit two units. Retrieve it independently and follow its trace.', 'Orders stores PENDING before asking Inventory to reserve.',
    'What additional coupling exists compared with an in-process local transaction?', ['new-normal', 'normal', 'get-normal']],
  ['Idempotency and contract enforcement', 'Separate repeated HTTP calls from repeated business effects.',
    'Exact replay returns CONFIRMED with unchanged stock. A changed payload returns HTTP 409.', 'A confirmed operation from step 2.',
    'Inspect the frozen payload and use both replay controls. Retrieve the original afterward.', 'A durable idempotency key binds a specific ID and payload.',
    'How should a client behave if it loses its original payload?', ['exact', 'conflict', 'get-normal']],
  ['Actual Inventory outage', 'Observe partial failure with separate processes.',
    'Inventory is stopped while Orders accepts a three-unit PENDING request.', 'The controller is on and the normal order is confirmed.',
    'Stop Inventory, verify service state, submit the outage order and retrieve it.', 'Unavailable stock is an unknown measurement. HTTP 202 acknowledges durable acceptance.',
    'Which availability promise is still defensible?', ['stop', 'verify', 'outage', 'get-outage']],
  ['Circuit breaker and bounded retry', 'Distinguish attempts, exhausted calls, skips and probes.',
    'A second exhausted call opens the breaker; eligibility after cooldown allows one probe.', 'Keep Inventory stopped and retain the pending ID.',
    'Inspect policy, replay while stopped, then inspect runtime events. Optionally probe after cooldown while Inventory is still stopped.', 'The breaker starts a cooldown after exhausting logical calls; HALF_OPEN is eligibility until a probe event exists.',
    'How does a short cooldown change the observed transition sequence?', ['policy', 'breaker-call', 'policy', 'failed-probe']],
  ['Restore and reconcile', 'Separate restoring a dependency from reconciling a business operation.',
    'Following restoration the order remains PENDING until replay; confirmation deducts three units.', 'A persisted pending outage order and isolated measurements.',
    'Restore Inventory, retrieve the pending order, inspect the breaker, then explicitly replay.', 'Recovery is operator-initiated. An eligible successful probe can separately close the breaker.',
    'What would a background reconciler change about this failure model?', ['restore', 'get-outage', 'policy', 'recover']],
  ['Modify dependency configuration', 'Apply real configuration through Inventory recreation.',
    'Inventory reports the selected delay while the Orders resilience policy stays the same.', 'Recover the outage order first; preserve its evidence.',
    'Choose 1.5 seconds, apply it, and inspect the observed before and after configuration.', 'The delay applies after Inventory commits. Orders keeps its original timeout and retry policy.',
    'What happens to caller resources if timeout is increased instead?', ['verify', 'delay', 'policy']],
  ['Ambiguous timeout and final verification', 'Establish that timeout and rollback are different outcomes.',
    'HTTP 202 can follow a two-unit deduction; restoring defaults and replaying confirms one reservation.', 'Set 1.5 seconds, record exclusive stock baseline and complete the recovery order.',
    'Submit the delayed order and inspect stock and events. Restore defaults separately; replay the original ID and verify final stock.', 'Reservation evidence needs an actual stock delta and observed reservation record. The expected total is S minus seven units.',
    'How could an outbox or client status protocol reduce uncertainty?', ['timeout', 'get-timeout', 'restore', 'resolve-timeout', 'final']],
  ['Extended laboratory experiments', 'Investigate concurrency and persistence with the same APIs.',
    'Stock remains non-negative under competing requests and a restart preserves durable order state.', 'Use isolated stock. Run independent extended experiments after the core total has been verified.',
    'Run an insufficient-stock request, restart Orders with a pending operation, or compare concurrent duplicates and competing IDs.', 'These actions consume stock and can invalidate a later core total. Trace buffers are process-local.',
    'How would a different database isolation level alter the experiment?', ['insufficient', 'restart', 'get-outage', 'parallel', 'compete']]
];

const labels = {
  verify:'Verify services', baseline:'Capture baseline stock', 'new-normal':'Generate new ID',
  normal:'Submit two units', 'get-normal':'Retrieve original', exact:'Replay exact request',
  conflict:'Replay conflicting request', stop:'Stop Inventory', outage:'Submit during outage',
  'get-outage':'Retrieve outage order', policy:'Inspect policy and events', 'breaker-call':'Replay while stopped',
  'failed-probe':'Execute eligible failed probe', restore:'Restore Inventory defaults', recover:'Replay pending order',
  delay:'Apply response delay', timeout:'Submit delayed order', 'get-timeout':'Retrieve delayed order',
  'resolve-timeout':'Replay timed-out order', final:'Verify final stock', insufficient:'Test insufficient stock',
  restart:'Restart Orders', parallel:'Send concurrent duplicates', compete:'Send competing orders'
};

const load = () => stored(KEY, null);
const save = (session) => store(KEY, session);
const operator = () => {
  try { return sessionStorage.getItem('tradelab-operator'); } catch { return null; }
};
function adoptOperator() {
  const token = new URLSearchParams(location.hash.slice(1)).get('operator');
  if (token && /^[A-Za-z0-9_-]{43}$/.test(token)) {
    sessionStorage.setItem('tradelab-operator', token);
    history.replaceState(null, '', location.pathname + location.search);
  }
}

function download(content, name, type) {
  const url = URL.createObjectURL(new Blob([content], {type}));
  const anchor = Object.assign(document.createElement('a'), {href:url, download:name});
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function evidence() {
  const target = $('guided-evidence');
  if (!target) return;
  const session = load();
  const summary = document.createElement('p');
  summary.textContent = session
    ? session.id + ' · ' + session.completion + ' · ' + session.results.length + ' measured actions'
    : 'No guided session in this tab.';
  target.replaceChildren(summary);
  if (!session) return;
  const list = document.createElement('ul');
  const qualified = new Set(session.results.map((result) => result.step));
  for (let index = 0; index < (session.mode === 'full' ? 9 : 8); index++) {
    const results = session.results.filter((result) => result.step === index);
    const item = document.createElement('li');
    item.textContent = steps[index][0] + ' · ' + (qualified.has(index)
      ? results.map((result) => result.action + ': ' + result.verdict).join('; ') : 'Not executed');
    list.append(item);
  }
  target.append(list);
  for (const type of ['JSON', 'Markdown']) {
    const button = Object.assign(document.createElement('button'), {className:'btn me-2', textContent:'Export ' + type});
    button.addEventListener('click', () => {
      const exportData = {
        source: 'Observed in this guided browser tab; historical and PowerShell evidence are separate.',
        limitations: 'Exact stock assertions require exclusive activity. Process-local event buffers can omit records.',
        ...session
      };
      const json = JSON.stringify(exportData, null, 2);
      const report = '# TradeLab guided session\n\n' + session.id + ' · ' + session.completion + '\n\n' +
        exportData.limitations + '\n\n' + session.results.map((result) =>
          '## ' + result.action + '\n\n' + result.time + ' · **' + result.verdict + '** · ' + result.note +
          '\n\nStock: ' + (result.before ?? 'unavailable') + ' → ' + (result.after ?? 'unavailable') +
          '\n\n    ' + JSON.stringify({requests:result.requests, observations:result.observations}, null, 2).replaceAll('\n','\n    ')).join('\n\n');
      download(type === 'JSON' ? json : report, session.id + (type === 'JSON' ? '.json' : '.md'),
        type === 'JSON' ? 'application/json' : 'text/markdown');
    });
    target.append(button);
  }
}

export function mount() {
  adoptOperator();
  let session = load() ?? makeSession();
  if (session.interrupted) {
    session.results.push({...session.interrupted, verdict:'Inconclusive',
      note:'The page closed during this action. Inspect the saved operation ID or use host recovery before replaying.'});
    delete session.interrupted;
  }
  let busy = false;
  let controller = false;
  let checkedDeployment;
  let assay;
  const last = (action) => session.results.findLast((result) => result.key === action);
  const passed = (action) => last(action)?.verdict === 'Passed';
  const limit = () => session.mode === 'full' ? steps.length : 8;
  const stable = (name, quantity) => {
    const order = session.orders[name] ??= {id:fresh(), payload:{sku:'COFFEE', quantity}};
    save(session);
    return order;
  };
  const message = (text) => { $('guide-feedback').textContent = text; };
  const observe = (key, data) => { assay.observations[key] = data; return data; };
  const verdict = (value, note) => {
    assay.verdict = value === null ? 'Inconclusive' : value ? 'Passed' : 'Failed';
    assay.note = note;
  };

  async function business(path, method = 'GET', data) {
    const entry = {method,path,body:data ?? null};
    assay.requests.push(entry);
    save(session);
    try {
      const response = await request(path, {method, body:data === undefined ? undefined : JSON.stringify(data), timeout:32000});
      entry.response = response;
      return response;
    } catch (error) {
      entry.error = error.message;
      return null;
    }
  }

  async function configure(action, seconds) {
    const token = operator();
    if (!token) throw Error('Use the private link from the interactive launcher.');
    const body = action ? {action, ...(seconds === undefined ? {} : {seconds})} : undefined;
    const entry = {method:action ? 'POST' : 'GET', path:action ? '/lab/action' : '/lab/status', body:body ?? null};
    assay.requests.push(entry);
    save(session);
    const response = await fetch(entry.path, {method:entry.method, cache:'no-store', signal:AbortSignal.timeout(105000),
      headers:{'X-TradeLab-Token':token, ...(action ? {'Content-Type':'application/json'} : {})},
      body:body ? JSON.stringify(body) : undefined});
    entry.response = {status:response.status, headers:Object.fromEntries(response.headers), data:await response.json()};
    if (!response.ok) throw Error(entry.response.data.error || 'Controller operation failed.');
    checkedDeployment = entry.response.data;
    return observe('deployment', checkedDeployment);
  }

  async function stock(side) {
    const result = await business('/api/inventory/stock/COFFEE');
    const value = result?.ok && Number.isInteger(result.data?.available) ? result.data.available : null;
    if (side) assay[side] = value;
    return value;
  }

  async function policy() {
    const result = await business('/api/resilience');
    const observations = await business('/observations');
    const own = new Set(Object.values(session.orders).map(({id}) => id));
    const traces = new Set([...session.results, assay].flatMap((result) =>
      result.requests.map((entry) => entry.response?.trace).filter(Boolean)));
    const events = observations?.data?.events?.filter((event) =>
      own.has(event.operation_id) || traces.has(event.trace_id)) ?? null;
    observe('events', events);
    if (result?.ok) observe('policy', result.data);
    return result?.ok ? result.data : null;
  }

  const submit = (order, quantity = order.payload.quantity) =>
    business('/orders/' + order.id, 'POST', {...order.payload, quantity});
  const retrieve = (order) => business('/orders/' + order.id);
  const matches = (reply, code, status) => reply == null ? null : reply.status === code && reply.data?.status === status;
  const measure = (before, after, delta, check) =>
    before == null || after == null || check == null || !session.exclusive ? null : check && after - before === delta;
  const chain = (after, delta) => !session.exclusive || after == null || session.baseline == null
    ? null : after === session.baseline + delta;
  const both = (...checks) => checks.some((item) => item == null) ? null : checks.every(Boolean);
  const require = (condition, reason) => { if (!condition) throw Error(reason); };

  async function orderMeasurement(order, delta, code, state, total) {
    const before = await stock('before');
    const response = await submit(order);
    const after = await stock('after');
    const checks = [measure(before, after, delta, matches(response,code,state))];
    if (total !== undefined) checks.push(chain(after, total));
    return {response, check:both(...checks)};
  }

  const action = {
    async verify() {
      const orders = await business('/health');
      const inventory = await business('/api/inventory/health');
      observe('health', {orders:orders?.data ?? null, inventory:inventory?.data ?? null});
      await policy();
      if (controller) await configure();
      verdict(orders == null || inventory == null ? null : orders.ok && inventory.ok, 'Independent process health. See details for deployment and dependency policy.');
    },
    async baseline() {
      require(session.exclusive, 'Confirm this lab has exclusive stock measurements first.');
      require(!passed('normal'), 'The core run already started. Use a new guided session to capture a new baseline.');
      const amount = await stock('before');
      if (amount != null) session.baseline = amount;
      verdict(amount == null ? null : amount >= 7, 'The whole core run requires seven available units.');
    },
    async 'new-normal'() {
      require(!session.orders.normal, 'The current run has a frozen original ID. Start a new guided session for another one.');
      stable('normal',2);
      assay.verdict = 'Not executed';
      assay.note = 'A fresh ID and two-unit payload are now frozen. No order has been sent.';
    },
    async normal() {
      require(session.baseline >= 7 && session.exclusive, 'Capture an exclusive baseline of at least seven units first.');
      require(!last('normal'), 'Submission was attempted. Inspect the original or replay it explicitly.');
      const {check} = await orderMeasurement(stable('normal',2),-2,200,'CONFIRMED',-2);
      verdict(check, 'Expected CONFIRMED, a two-unit deduction and S − 2.');
    },
    async exact() {
      require(session.orders.normal && last('normal'), 'Attempt the original order first.');
      const {check} = await orderMeasurement(session.orders.normal,0,200,'CONFIRMED',-2);
      verdict(check, 'Expected the original CONFIRMED state and no additional deduction.');
    },
    async conflict() {
      require(session.orders.normal && last('normal'), 'Attempt the original order first.');
      const before = await stock('before'), response = await submit(session.orders.normal, 3);
      const original = await retrieve(session.orders.normal), after = await stock('after');
      verdict(both(measure(before,after,0,response == null ? null : response.status === 409),
        matches(original,200,'CONFIRMED'), original == null ? null : original.data?.quantity === 2),
        'Expected HTTP 409, original quantity two, and unchanged stock.');
    },
    async stop() {
      const value = await configure('stop-inventory');
      verdict(['stopped','exited'].includes(value.services.inventory.state), 'Inventory container state verified by Compose.');
    },
    async outage() {
      require(!last('outage') && passed('stop'), 'Stop Inventory before submitting a fresh outage order.');
      const order = stable('outage',3);
      const result = await submit(order);
      const durable = await retrieve(order), health = await business('/health');
      const inventory = await business('/api/inventory/health');
      const after = await stock('after');
      verdict(both(matches(result,202,'PENDING'), matches(durable,200,'PENDING'),
        health == null || inventory == null ? null : health.ok && inventory.status === 503 && after === null),
        'Expected Orders up, Inventory unobservable, HTTP 202 and persisted PENDING.');
    },
    async policy() {
      const actual = await policy();
      verdict(actual?.breaker ? true : null, 'Inspect observed attempt events and policy. Eligibility alone does not prove that a probe ran.');
    },
    async 'breaker-call'() {
      require(session.orders.outage, 'Submit the outage order first.');
      await configure();
      require(['stopped','exited'].includes(checkedDeployment.services.inventory.state), 'Stop Inventory before running this drill.');
      const result = await submit(session.orders.outage);
      await policy();
      const open = assay.observations.events?.some((item) => item.event === 'circuit_opened');
      verdict(both(matches(result,202,'PENDING'), open || null), 'Look for circuit_opened in the actual Orders events.');
    },
    async 'failed-probe'() {
      require(session.orders.outage, 'Submit the outage order first.');
      await configure();
      require(['stopped','exited'].includes(checkedDeployment.services.inventory.state), 'Leave Inventory stopped for a failing probe.');
      const before = await policy();
      require(before?.breaker === 'HALF_OPEN', 'Probe is not eligible. Wait for cooldown and inspect policy.');
      const result = await submit(session.orders.outage);
      await policy();
      const events = assay.observations.events?.filter((event) => event.trace_id === result?.trace);
      verdict(both(matches(result,202,'PENDING'), events?.length
        ? events.some((item) => item.event === 'circuit_probe') && events.some((item) => item.event === 'circuit_reopened') : null),
        'Expected a failed eligible probe and a matching circuit_reopened event.');
    },
    async restore() {
      const value = await configure('restore-defaults');
      verdict(value.response_delay === 0 && value.services.inventory.state === 'running',
        'Inventory is running at zero delay. No orders were replayed.');
    },
    async recover() {
      require(session.orders.outage && passed('restore'), 'Restore Inventory first and retain the outage ID.');
      const beforeOrder = await retrieve(session.orders.outage);
      const previous = await policy();
      require(previous?.breaker !== 'OPEN', 'Wait for the breaker cooldown before replay.');
      const {response,check} = await orderMeasurement(session.orders.outage, -3, 200, 'CONFIRMED',-5);
      const afterPolicy = await policy();
      const events = assay.observations.events?.filter((item) => item.trace_id === response?.trace);
      const probe = previous?.breaker === 'HALF_OPEN' ? (events?.length
        ? events.some((item) => item.event === 'circuit_closed') && afterPolicy?.breaker === 'CLOSED' : null) : true;
      verdict(both(check, matches(beforeOrder,200,'PENDING'), probe),
        'Restoration retained the pending order; explicit replay should confirm it at S − 5.');
    },
    async delay() {
      require(passed('recover'), 'Recover the outage order before changing the delay in the core sequence.');
      require($('guide-delay').checkValidity(), 'Select 0–2 seconds in half-second steps.');
      const previous = await configure();
      const observed = await configure('set-delay', Number($('guide-delay').value));
      observe('configuration', {before:previous.response_delay, after:observed.response_delay});
      await policy();
      verdict(observed.response_delay === Number($('guide-delay').value), 'Actual Inventory environment inspected after recreation.');
    },
    async timeout() {
      require(!last('timeout'), 'Retrieve or replay the existing delayed operation instead.');
      await configure();
      require(checkedDeployment.response_delay === 1.5, 'Apply 1.5 seconds before running the timeout drill.');
      const {response,check} = await orderMeasurement(stable('timeout',2),-2,202,'PENDING',-7);
      const observed = await business('/api/dashboard');
      const reservation = observed?.data?.observations?.inventory?.events?.find((event) =>
        event.operation_id === session.orders.timeout.id && event.event === 'reservation_committed' && event.outcome === 'RESERVED');
      observe('reservation', reservation ?? null);
      verdict(both(check, reservation ? true : null), response?.data?.status === 'PENDING' && check && reservation
        ? 'Orders is PENDING. Inventory reservation effect committed, supported by the stock delta and reservation event.'
        : 'Expected HTTP 202, two units deducted, and an actual reserved event. Inspect missing or inconsistent evidence.');
    },
    async 'resolve-timeout'() {
      require(session.orders.timeout && passed('restore') && checkedDeployment?.response_delay === 0,
        'Restore zero delay in a separate action before replaying the delayed ID.');
      const {check} = await orderMeasurement(session.orders.timeout,0,200,'CONFIRMED',-7);
      verdict(check, 'Expected confirmation of the original ID and zero additional deduction.');
    },
    async final() {
      const after = await stock('after');
      const results = await Promise.all(Object.values(session.orders).map(retrieve));
      const outcome = both(chain(after,-7), results.length === 3 && both(...results.map((r) => matches(r,200,'CONFIRMED'))),
        passed('exact'), passed('conflict'), passed('outage'), passed('recover'), passed('timeout'), passed('resolve-timeout'));
      verdict(outcome, 'Three confirmed operations, exact and conflicting replay checks, and total deduction of seven.');
      if (outcome) session.completion = 'core verified';
    },
    async insufficient() {
      require(session.exclusive, 'Confirm exclusive measurements first.');
      const before = await stock('before');
      require(before != null && before < 100, 'The stock observation must be below 100.');
      const result = await submit({id:fresh(),payload:{sku:'COFFEE',quantity:100}});
      const after = await stock('after');
      verdict(measure(before,after,0,matches(result,200,'REJECTED')), 'Expected business rejection with no deduction.');
    },
    async restart() {
      const order = session.orders.outage;
      require(order, 'First create a PENDING outage order while Inventory is stopped.');
      const previous = await retrieve(order);
      require(matches(previous,200,'PENDING'), 'This experiment requires an order still in PENDING state.');
      await configure('restart-orders');
      verdict(matches(await retrieve(order),200,'PENDING'), 'The same pending order is readable after the Orders restart.');
    },
    async parallel() {
      require(session.exclusive, 'Confirm exclusive measurements first.');
      const before = await stock('before');
      require(before >= 2, 'At least two units must be observable.');
      const order = {id:fresh(),payload:{sku:'COFFEE',quantity:2}};
      const responses = await Promise.all([submit(order),submit(order)]);
      const after = await stock('after');
      verdict(measure(before,after,-2,responses.every(Boolean) && responses.some((r) => matches(r,200,'CONFIRMED'))),
        'Two actual concurrent copies, one durable operation and one stock deduction.');
    },
    async compete() {
      require(session.exclusive, 'Confirm exclusive measurements first.');
      const before = await stock('before');
      require(before >= 1 && before <= 100, 'Need observable stock between 1 and 100.');
      const orders = [1,2].map(() => ({id:fresh(),payload:{sku:'COFFEE',quantity:before}}));
      const responses = await Promise.all(orders.map((order) => submit(order)));
      const after = await stock('after');
      verdict(responses.some((r) => !r || r.status === 202) ? null : measure(before,after,-before,
        responses.filter((r) => matches(r,200,'CONFIRMED')).length === 1 &&
        responses.filter((r) => matches(r,200,'REJECTED')).length === 1),
        'One confirmed, one rejected, zero remaining stock. Pending contention makes this run inconclusive.');
    }
  };

  for (const name of ['normal','outage','timeout']) action['get-' + name] = async () => {
    require(session.orders[name], 'Submit the corresponding order first.');
    const result = await retrieve(session.orders[name]);
    verdict(result == null ? null : result.ok, 'Observed durable state: ' + (result?.data?.status ?? 'unavailable'));
  };

  const needsLab = new Set(['stop','restore','delay','timeout','resolve-timeout','restart','breaker-call','failed-probe','abort']);
  async function run(key) {
    if (busy) return;
    assay = {key,action:labels[key] ?? 'Abort and restore defaults', step:session.step, time:now(), requests:[],
      observations:{}, before:null, after:null, verdict:'In progress', note:''};
    busy = true;
    session.interrupted = assay;
    save(session);
    render();
    message('Waiting for service observations. You can leave this step open.');
    try {
      if (key === 'abort') {
        await action.restore();
        session.completion = 'aborted; defaults restored';
      } else {
        await action[key]();
      }
    } catch (error) {
      verdict(error.name === 'TimeoutError' ? null : false, error.message + ' Inspect captured evidence before retrying.');
    } finally {
      delete session.interrupted;
      session.results.push(assay);
      save(session);
      busy = false;
      render();
    }
  }

  function render() {
    const live = ['lecture','full'].includes(session.mode);
    $('guide-live').hidden = !live;
    $('guide-alternative').hidden = live;
    $('new-guide').disabled = busy;
    $('abort-guide').disabled = $('restore-guide').disabled = busy || !controller;
    $('resume-guide').disabled = busy || !session.orders.outage && !session.orders.timeout;
    $('guide-skip').disabled = busy;
    $('guide-mode').disabled = busy;
    $('guide-mode').value = session.mode;
    $('guide-exclusive').checked = session.exclusive;
    $('guide-exclusive').disabled = busy;
    $('guide-delay').disabled = busy;
    $('guide-prev').disabled = busy || session.step === 0;
    $('guide-next').disabled = busy || session.step + 1 >= limit();
    if (!live) {
      $('alternative-links').replaceChildren(session.mode === 'recorded'
        ? link('Open historical qualification evidence', '/evidence#recorded')
        : link('Open Transaction Explorer', '/transactions'), ' · ', link('Experiment catalogue', '/resilience'));
      evidence();
      return;
    }
    const [title, objective, hypothesis, preconditions, procedure, notes, discussion, actions] = steps[session.step];
    for (const [id,value] of Object.entries({heading:title,objective,hypothesis,preconditions,procedure,notes,discussion})) {
      $('guide-' + id).textContent = value;
    }
    $('guide-meter').max = limit();
    $('guide-meter').value = session.step + 1;
    $('guide-progress').textContent = 'Experiment ' + (session.step + 1) + ' of ' + limit() + ' · ' + session.completion;
    $('guide-settings').hidden = session.step !== 6;
    $('guide-isolation').hidden = session.step !== 0;
    const buttons = [...new Set(actions)].map((key) => {
      const button = Object.assign(document.createElement('button'), {type:'button', textContent:labels[key], className:'btn'});
      button.disabled = busy || (needsLab.has(key) && !controller);
      button.addEventListener('click', () => run(key));
      return button;
    });
    $('guide-actions').replaceChildren(...buttons);
    const lastResult = busy ? assay : session.results.findLast((item) => item.step === session.step);
    $('guide-verdict').textContent = lastResult?.verdict ?? 'Not executed';
    message(lastResult?.note ?? '');
    const frozen = Object.entries(session.orders).map(([name, order]) =>
      name + ': ' + order.id + ' / ' + JSON.stringify(order.payload)).join('\n');
    $('guide-stock').textContent = 'Baseline: ' + (session.baseline ?? 'unavailable') +
      (lastResult ? ' · Latest measured stock: ' + (lastResult.before ?? 'unavailable') + ' → ' + (lastResult.after ?? 'unavailable') : '');
    $('guide-services').textContent = checkedDeployment
      ? 'Orders ' + checkedDeployment.services.orders.state + ' · Inventory ' + checkedDeployment.services.inventory.state +
        ' · observed delay ' + (checkedDeployment.response_delay == null ? 'unavailable' : checkedDeployment.response_delay + ' s') : '';
    const configuration = session.results.findLast((item) => item.observations.configuration)?.observations.configuration;
    if (session.step === 6 && configuration) $('guide-services').textContent +=
      ' · previous delay ' + (configuration.before ?? 'unavailable') + ' s → applied ' + configuration.after + ' s';
    const policyRecord = session.results.findLast((item) => item.observations.policy)?.observations.policy;
    $('guide-policy').textContent = policyRecord
      ? 'Last breaker observation: ' + policyRecord.breaker + ' · timeout ' + policyRecord.timeout_seconds + ' s · retries ' + policyRecord.retries : '';
    pretty($('guide-http'), lastResult ? {frozen_operations:session.orders, requests:lastResult.requests} : frozen || 'No action executed yet.');
    pretty($('guide-observations'), lastResult?.observations ?? 'No measurements yet.');
    $('guide-traces').replaceChildren(...(lastResult?.requests ?? []).filter((entry) => entry.response?.trace)
      .map((entry) => link('View ' + entry.method + ' trace', '/observability?trace=' + encodeURIComponent(entry.response.trace))));
    evidence();
  }

  $('guide-mode').addEventListener('change', (event) => {
    session.mode = event.target.value;
    session.step = Math.min(session.step, limit() - 1);
    save(session); render();
  });
  $('guide-exclusive').addEventListener('change', (event) => { session.exclusive = event.target.checked; save(session); });
  for (const [id, delta] of [['guide-prev',-1], ['guide-next',1]]) {
    $(id).addEventListener('click', () => { session.step += delta; save(session); render(); $('guide-heading').focus(); });
  }
  $('new-guide').addEventListener('click', () => {
    if (checkedDeployment?.restoration_required) { message('Restore Inventory defaults before starting a new session.'); return; }
    if (session.results.length && !window.confirm('Start new browser progress and clear this tab’s current session? Existing business data will remain.')) return;
    session = makeSession(); save(session); render();
  });
  $('abort-guide').addEventListener('click', () => run('abort'));
  $('restore-guide').addEventListener('click', () => run('restore'));
  $('resume-guide').addEventListener('click', () => {
    session.mode = 'lecture';
    session.step = session.orders.timeout && !passed('resolve-timeout') ? 7 : 5;
    save(session); render(); $('guide-heading').focus();
  });
  $('guide-skip').addEventListener('click', () => {
    session.results.push({key:'skip', action:'Marked skipped', step:session.step, time:now(), requests:[],
      observations:{}, before:null, after:null, verdict:'Skipped', note:'No action was requested for this entry.'});
    save(session); render();
  });
  save(session);
  render();
  const token = operator();
  if (token) {
    fetch('/lab/status', {headers:{'X-TradeLab-Token':token}, signal:AbortSignal.timeout(62000), cache:'no-store'})
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) throw Error(data.error || 'HTTP ' + response.status);
        checkedDeployment = data;
        controller = checkedDeployment.available === true;
        $('controller-state').textContent = 'Interactive controller authorised · isolated local project';
        $('recovery-link').hidden = false;
        render();
      }).catch((error) => {
        $('controller-state').textContent = 'Controller unavailable. ' + error.message + ' Business requests and recorded evidence remain available.';
      });
  } else {
    $('controller-state').textContent = 'Control mode is unavailable. Launch python scripts/lab.py and use its private link for lifecycle experiments.';
  }
}
