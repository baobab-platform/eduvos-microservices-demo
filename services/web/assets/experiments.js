import {byId, formatTime, stored, link} from './runtime.js';

const experiments = [
  ['Successful distributed transaction','Local ACID and synchronous communication','A valid two-unit order confirms and reduces stock by two.','Both services up, at least two units available.','Submit two units under a fresh operation ID.','HTTP 200 CONFIRMED; stock before minus two.','A reservation commits before the order confirms.','The network adds latency between the two local commits.','How would one local database change the transaction boundary?'],
  ['Idempotent replay','Stable operation identity','Replaying identical input preserves stock.','A confirmed order exists in this tab.','Use Replay exact in Transaction Explorer.','Original outcome; unchanged stock.','Repeated requests can represent one business operation.','Deduplication requires durable identity and payload history.','What should the retention period be?'],
  ['Conflicting operation identifier','Identity and payload binding','Changed quantity with the same ID is rejected.','A previously submitted valid order.','Use Replay with conflict.','HTTP 409; original order and stock unchanged.','Input conflicts are terminal at the owning API.','Clients must retain the original payload.','When should a client generate a new ID?'],
  ['Insufficient inventory','Guarded atomic stock deduction','A requested quantity greater than stock is rejected.','Use an isolated lab with fewer than 100 units.','Request 100 units under a new ID.','HTTP 200 REJECTED; no deduction.','Business rejection is an authoritative outcome.','HTTP success and business success are separate.','Which status convention makes client handling clearest?'],
  ['Dependency unavailability','Failure isolation','Orders stays available with a durable pending order.','Docker lab prepared, both services up.','Stop Inventory from the host; submit a new order.','Inventory unavailable; HTTP 202 PENDING; Orders stays up.','A network failure cannot establish a business rejection.','Availability of acceptance differs from availability of fulfilment.','What can an available Orders service promise?'],
  ['Circuit breaker activation','Failure budgets','Two exhausted calls open the breaker.','Inventory unavailable and breaker closed.','Submit distinct valid IDs close together; inspect circuit events.','Observed circuit_opened event and subsequent skipped attempts.','The breaker limits pressure on a failing dependency.','An open circuit temporarily rejects attempts even after recovery.','How does cooldown affect responsiveness?'],
  ['Successful half-open recovery','Controlled recovery probe','A valid result closes the breaker.','Breaker open and Inventory restored.','Wait for cooldown, then replay a pending order.','One probe, circuit_closed, terminal order response.','A valid authoritative result permits normal traffic.','The breaker is process-local and serializes this lab’s calls.','How would multiple Orders replicas change this observation?'],
  ['Failed half-open recovery probe','Circuit re-opening','A failed eligible probe reopens the circuit.','Breaker open, leave Inventory stopped.','After cooldown, replay one pending operation.','circuit_probe and circuit_reopened; one dependency attempt.','An eligible probe checks rather than repairs the dependency.','Retrying a probe repeatedly would amplify load.','Why keep the recovery probe budget separate?'],
  ['Ambiguous post-commit timeout','Uncertain outcomes after a remote commit','The timed-out call has already deducted stock.','Prepared isolated Docker stack and enough COFFEE stock.','Run the prepared Full PowerShell experiment and retain evidence.','HTTP 202 with a stock drop; replay confirms with stock unchanged.','A lost response does not reverse Inventory’s commit.','The client is responsible for reconciliation.','What would an outbox make easier, and at what cost?'],
  ['Durable recovery following restart','Independent durable state','A pending order survives an Orders restart.','A pending operation exists and volumes are retained.','Restart Orders, restore Inventory, retrieve and replay the original ID.','PENDING survives restart; replay reaches a terminal state.','Persistence and process memory have separate lifetimes.','Observation buffers and breaker counters can disappear on restart.','Which information must survive a process restart?'],
  ['Concurrent duplicate requests','Concurrent idempotency','Two simultaneous submissions reserve at most once.','Use an isolated environment with adequate stock.','Open Transaction Explorer and submit two concurrent copies of one order.','At most one stock deduction; transient pending is possible.','Orders and Inventory independently protect operation identity.','A caller may see uncertainty during lock contention.','Is a pending duplicate equivalent to a double deduction?'],
  ['Competing inventory reservations','Transactional isolation','Competing IDs cannot make stock negative.','Use isolated lab data.','Run the concurrent competing reservations integration test.','Only stock-supported requests reserve; remainder is non-negative.','Inventory serializes its guarded updates.','Local serialization constrains throughput.','Which invariants belong in Inventory’s transaction?']
];

const labels = ['Learning objective and hypothesis','Architectural principle','Preconditions','Procedure','Expected observations','Interpretation','Trade-off','Discussion'];
const commands = {
  '05':'docker compose stop inventory\n# Submit an order, then restore Inventory\ndocker compose up -d --wait inventory',
  '06':'docker compose stop inventory\n# Submit distinct orders, then restore Inventory\ndocker compose up -d --wait inventory',
  '07':'docker compose up -d --wait inventory',
  '08':'docker compose stop inventory\n# After the failed probe, restore Inventory\ndocker compose up -d --wait inventory',
  '09':'./scripts/demo.ps1 -Prepared -Mode Evidence -EvidencePath ./tradelab-evidence.json',
  '10':'docker compose restart orders\ndocker compose up -d --wait inventory',
  '12':'python -m unittest discover -s tests -p test_integration.py -k concurrent -v'
};

function sessionList(target) {
  const samples = stored('tradelab-evidence', []);
  target.replaceChildren(...(samples.length ? samples.slice().reverse().map((sample) => {
    const item = document.createElement('li');
    item.textContent = formatTime(sample.timestamp) + ' · ' + sample.action + ' · ' + sample.operation +
      ' · ' + (sample.responses.map((result) => 'HTTP ' + result.status).join(', ') || 'response unavailable') +
      ' · stock ' + (sample.before ?? 'unavailable') + ' → ' + (sample.after ?? 'unavailable');
    return item;
  }) : [Object.assign(document.createElement('li'),{textContent:'No experiment requests recorded in this tab.'})]));
}

function experimentList() {
  const container = byId('experiments');
  for (const [index, experiment] of experiments.entries()) {
    const [title, principle, hypothesis, preconditions, procedure, expected, interpretation, tradeoff, question] = experiment;
    const number = String(index + 1).padStart(2,'0');
    const block = document.createElement('details');
    block.id = 'exp-' + number;
    block.open = location.hash === '#' + block.id || (!location.hash && index === 0);
    block.append(Object.assign(document.createElement('summary'),{textContent:'EXP-' + number + ' · ' + title}));
    const notes = document.createElement('dl');
    [hypothesis, principle, preconditions, procedure, expected, interpretation, tradeoff, question].forEach((value,i) => {
      notes.append(Object.assign(document.createElement('dt'),{textContent:labels[i]}),
        Object.assign(document.createElement('dd'),{textContent:value}));
    });
    block.append(notes);
    const observation = stored('tradelab-evidence', []).filter((sample) => sample.experiment === number).at(-1);
    const sample = document.createElement('p');
    sample.textContent = observation
      ? 'Latest tab observation: ' + observation.action + ' · ' +
        (observation.responses.map((result) => 'HTTP ' + result.status).join(', ') || 'response unavailable') +
        ' · stock ' + (observation.before ?? 'unavailable') + ' → ' + (observation.after ?? 'unavailable')
      : 'This tab has no recorded run for this experiment.';
    block.append(sample);
    if (commands[number]) block.append(Object.assign(document.createElement('pre'),{textContent:commands[number]}));
    const actions = document.createElement('div');
    actions.className = 'experiment-actions';
    if (number !== '12') actions.append(link('Open Transaction Explorer','/transactions?experiment=' + number));
    actions.append(link('Actual session observations','/evidence'));
    if (number === '09') actions.append(link('Recorded timeout evidence','/evidence#recorded'));
    block.append(actions);
    container.append(block);
  }
  function openTarget() {
    const target = byId(location.hash.slice(1));
    if (target?.tagName === 'DETAILS') { target.open = true; target.scrollIntoView(); }
  }
  window.addEventListener('hashchange', openTarget);
  openTarget();
}

export function mount(page) {
  if (page === 'resilience') { experimentList(); return; }
  sessionList(byId('current-evidence'));
  byId('export-evidence').addEventListener('click', () => {
    const data = {scope:'Current browser tab only; missing values are null',
      exported_at:new Date().toISOString(), observations:stored('tradelab-evidence',[])};
    const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
    const download = Object.assign(document.createElement('a'),{href:url,download:'tradelab-session-evidence.json'});
    download.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
}
