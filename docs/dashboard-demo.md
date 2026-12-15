# TradeLab v1.3 · Guided Demonstration

TradeLab offers three paths through the same experiments. Read the [manual lecture walkthrough](lecture-integration.md) for terminal and source-code teaching, the [PowerShell runbook](demo.md) for repeatable automation, or use the browser path below. The previous dashboard-assisted procedure is retained after this guide.

## Prepare the interactive lab

Start Docker Desktop or a local Docker Engine with Compose v2. Run `python scripts/lab.py` from the checkout and use the private browser link it opens. Keep the launcher running. The guided lab uses dedicated local ports and separate persistent volumes. If images are already available, use `python scripts/lab.py --no-build` offline. Share the application window, not the private startup link.

The whole core run needs at least seven observable COFFEE units and exclusive activity in its project. Mark exclusivity in step 1 only if no other person or tool is placing orders against that project. Repeated rehearsals consume real synthetic stock. Starting a new guided session clears tab progress and uses fresh IDs, while inventory and orders persist.

## Guided Lecture sequence

| Step | Browser controls and expected observations |
| --- | --- |
| 1. Architecture | Verify both processes and, when authorised, Compose state. Inspect topology and capture a live stock baseline S. |
| 2. Successful transaction | Generate or use the new ID, submit two units, and retrieve the result. Expect HTTP 200 CONFIRMED and S − 2. |
| 3. Idempotency | Replay the original exact request. Then send the conflicting variant using the same ID. Expect original confirmation, HTTP 409 for the conflict, and unchanged stock. |
| 4. Outage | Stop Inventory and submit a new three-unit request. Expect real service unavailability, healthy Orders and durable HTTP 202 PENDING. |
| 5. Breaker | Replay while Inventory is stopped. Inspect the events for an exhausted call and observed opening. Optionally wait for HALF_OPEN and run a failed probe while Inventory is still down. |
| 6. Recovery | Restore Inventory, then retrieve the original order while still pending. Replay it explicitly after any cooldown. Expect CONFIRMED and S − 5. |
| 7. Configuration | Apply 1.5 seconds response delay. Inspect the actual Inventory environment and the unchanged Orders policy. |
| 8. Ambiguity | Submit two fresh units. Expect HTTP 202 PENDING at S − 7 with a matching recorded reservation. Restore defaults, replay explicitly, and verify no further stock deduction. |

The automated browser rehearsal completed the core sequence in 99.59 seconds after startup. Build, preflight and narration were outside that measurement.

Use Previous and Next manually. The interface separates expected, observed, failed, inconclusive and skipped entries. Absence of an observation cannot verify a stock change. Presenter notes and links explain the causal boundaries. Open request details to see actual status, headers, body, and associated traces.

Full Laboratory adds insufficient stock, durable recovery after Orders restart, concurrent duplicates and competing IDs. Restore or complete the core experiment before extended tests that consume stock. Free Exploration links to the existing workspaces. Recorded Evidence opens the clearly labelled rehearsal data for offline teaching.

## Abort, resume and export

Use **Restore defaults** independently of reconciliation. **Abort and restore defaults** ends browser progress and restores Inventory without deleting state. **Resume reconciliation** navigates to the corresponding step and leaves explicit replay to the operator. Before changing to manual or automated teaching, restore defaults and use that learning path’s original project and instructions.

Closing a browser does not reverse a completed container operation. Reopen the same tab or use the private launcher link. For host recovery while Orders is down, open `http://127.0.0.1:18190/lab/recovery` in the authorised tab. Stop and restart the launcher after a controller or host failure. Its startup restores known configuration without wiping volumes. When Docker is unavailable the controller cannot restore it; restart local Docker then relaunch.

Export **JSON** or **Markdown** from Guided Demonstration or Testing and evidence. Exported observations are scoped to this tab. They are separate from PowerShell evidence and the previous qualification records. No terminal actions are needed for the core sequence after startup.

---

## Earlier dashboard-assisted procedure

# TradeLab v1.2 — Dashboard-first demonstration guide

**Lecture:** From Monolithic Applications to Distributed Systems: Designing, Implementing and Testing Resilient Microservices Architectures\
**Audience:** Postgraduate programming students\
**Delivery:** Browser-first, with minimal Windows PowerShell assistance\
**Scope:** Existing TradeLab v1.2; no new features or application changes required.

## 1. Choose your teaching path

| Path | Guide | Best for |
|---|---|---|
| Browser-first | This guide | Visual learning and interactive teaching |
| Manual commands | [lecture-integration.md](lecture-integration.md) | Exploring implementation and individual requests |
| Automated | [demo.md](demo.md) | Repeatable assertions and evidence |

The dashboard executes real HTTP requests against the same Orders and Inventory services as the scripts. It is not a simulation. However, the experiment catalogue contains instructions, not a workflow engine: it cannot stop containers, change runtime environment variables or run the Python tests. Use the terminal only for those operations. Docker Desktop's container controls are an alternative for stopping and starting an existing Inventory container, but changing its environment still requires recreation.

## 2. Presenter quick route (13 minutes target)

| Elapsed | Workspace / activity | Teaching objective |
|---|---|---|
| 0:00–1:30 | PowerPoint title and outcomes | Establish the problem |
| 1:30–4:00 | Architecture | Compare monolith, SOA, microservices |
| 4:00–5:00 | Topology and Overview | Independent services and data ownership |
| 5:00–6:15 | Transaction Explorer | Normal order and exact replay |
| 6:15–8:15 | Outage & recovery | Partial failure and explicit reconciliation |
| 8:15–10:45 | Transaction Explorer + terminal | Live configuration modification and timeout |
| 10:45–12:15 | Observability, API Explorer, Evidence | Testing and critical evaluation |
| 12:15–13:00 | PowerPoint references and conclusion | Reflect on trade-offs |

Allow up to two minutes contingency. This is a proposed timing, not a measured browser rehearsal. If Docker is slow, omit optional experiments first. A recorded timeout result is useful fallback but does not prove a live configuration modification was performed.

## 3. Preparation — before sharing your screen

### 3.1 Start the local lab

Open the repository root in VS Code and select Terminal → New Terminal → PowerShell. Docker Desktop must be running. Use the same terminal for all lifecycle commands. Set the known defaults and start both services:

```powershell
$env:ORDERS_HOST_PORT = '8000'
$env:INVENTORY_HOST_PORT = '8001'
$env:DEPENDENCY_TIMEOUT_SECONDS = '0.35'
$env:RESPONSE_DELAY_SECONDS = '0'
docker compose up -d --build --force-recreate --wait
```

This preserves existing volumes. Check `docker compose ps` if needed. An optional preflight is `.\scripts\demo.ps1 -Mode Preflight`; it checks connectivity, not stock or all defaults. Build images before disconnecting from the internet. For an already built offline lab use `docker compose up -d --no-build --pull never --wait` with the default settings.

### 3.2 Open and configure the browser

Open [TradeLab Overview](http://127.0.0.1:8000/). Select **Presentation** in the top bar and choose Light or Dark theme as appropriate. Presentation mode enlarges the content and shows teaching shortcuts; use the navigation toggle to access the remaining workspaces.

**Use one browser tab for the entire experiment.** Follow links in that tab or type a new local URL in its address bar. The original submitted operation and experimental observations are held in tab-scoped session storage. Switching tabs can lose the replay context or produce separate evidence histories. Keep this guide open separately in VS Code. Use one consistent origin (`http://127.0.0.1:8000`) throughout; do not alternate with `localhost`.

On Overview confirm a fresh Live observation, Services online 2 / 2, breaker CLOSED, and at least seven COFFEE units. Note the actual initial stock as **S**. The examples below use S=100; do not assume your database is empty. Avoid concurrent stock-changing activity. Use isolated lab data for rehearsals, especially optional experiments. A previous run's orders and stock persist.

On Topology verify timeout 0.35 s and one retry. If unsure about Inventory delay, run `docker compose exec -T inventory printenv RESPONSE_DELAY_SECONDS` in the preparation terminal; expect 0. Prepare screenshots and [recorded qualification](qualification.md) for offline fallback. Run the Python suite before the lecture if needed.

## 4. Navigation map

| Workspace | Route | What to show |
|---|---|---|
| Overview | `/` | Health, stock, order totals, circuit, activity, stock history |
| Architecture | `/architecture` | Alternatives, diagrams and decisions |
| Service topology | `/topology` | Deployment and ownership, service inspector |
| Transaction Explorer | `/transactions` | Submit order, Replay exact, Replay with conflict, Retrieve |
| Resilience Laboratory | `/resilience` | Circuit state and 12 experiment cards |
| Observability | `/observability` | Actual runtime events, filters and correlated timeline |
| API Explorer | `/api/docs` | Request editor, status, timing, headers and response body |
| Testing and evidence | `/evidence` | Tab observations, Export JSON and historical tests |

**Browser conventions:** Refresh requests a new observation; it does not replay a transaction. An unavailable or stale stock reading is not zero. The expanded topology diagram is a visual copy; close it to inspect changing live state. The browser may stop polling while hidden, so return and refresh after host operations.

## 5. Introduce the architecture (no terminal)

**SAY:** “If a customer orders coffee but the inventory system cannot respond, what should the application do?”

1. Open [Architecture](http://127.0.0.1:8000/architecture#alternatives). Compare the modular monolith, SOA and microservices alternatives.
2. Explain that a modular monolith has simpler local transactions and deployment; SOA emphasises interoperability and enterprise services; microservices emphasise independent deployment and capability ownership. These styles can coexist.
3. Open [Topology](http://127.0.0.1:8000/topology). Click **Enlarge diagram** if useful, then **Close diagram**.
4. Under **Inspect a service**, select Orders, then Inventory. Show each responsibility, database, interfaces and default port.
5. Show dependency Reachable, timeout 0.35 s, retries 1 and breaker CLOSED. On Overview show both service health observations.

**TEACH:** Orders owns order identity, lifecycle and reconciliation; Inventory owns stock and reservation decisions. Each runs in its own process/container with its own SQLite volume. Neither accesses the other's database. Docker Compose supplies the separate deployments and networking. HTTP is the protocol, REST the API style, JSON the data format, OpenAPI the machine-readable contract. Synchronous calls require a response; asynchronous messaging can reduce temporal coupling but adds delivery, ordering and consistency concerns. gRPC and brokers are alternatives, not implemented here. The browser is served by Orders, which calls Inventory through its own API.

```mermaid
flowchart LR
    B[Browser] -->|HTTP JSON| O[Orders :8000]
    O -->|REST reservation| I[Inventory :8001]
    O --> OD[(Orders SQLite)]
    I --> ID[(Inventory SQLite)]
```

## 6. Experiment A — Successful transaction (EXP-01)

**Hypothesis:** A valid two-unit order confirms and deducts stock exactly once.

**DO:** Open Resilience Laboratory → EXP-01 → **Open Transaction Explorer** (or `/transactions?experiment=01`). In Order request click **New ID**, keep SKU `COFFEE`, set Quantity `2`, then click **Submit order**. Record the Operation ID as A. Do not click New ID again until the replay experiments are finished.

**OBSERVE:** Observed outcome should display `HTTP 200 · CONFIRMED` and COFFEE stock `S → S−2` (100 → 98). The response body includes ID, SKU, quantity and status. Click **Retrieve** to read the persisted order without changing stock. Recent orders includes the durable row. If the observed result differs, investigate instead of reporting a pass.

**SAY:** “Orders first persists PENDING. Inventory atomically commits the reservation decision and guarded stock deduction. Orders confirms only after the authoritative reservation response. Two local commits are not one global ACID transaction.”

**TEACH:** Independent data ownership, synchronous communication, service integration and transaction boundaries. A successful response can arrive too quickly to show the intermediate PENDING state visually; the design and failure experiment establish its role.

### Inspect the first trace now (recommended)

Click **Inspect trace** immediately after the original successful submission (before Retrieve or replay if you want the initial reservation trace). Observability opens with the trace filter. Show the Orders and Inventory records, select an event to see Event details, and compare trace/span/parent IDs. Return using navigation or browser Back. Capture the ID and screenshot if needed: buffers are bounded and Inventory recreation may remove old events. A later Retrieve or terminal replay may not call Inventory.

## 7. Experiment B — Idempotency (EXP-02) and optional conflict (EXP-03)

**Hypothesis:** Repeating the same business operation does not deduct stock twice.

**DO:** Open EXP-02 → **Open Transaction Explorer** in the same tab, or stay on the transaction page. Confirm ID A and quantity 2; click **Replay exact**. This button reuses the last submitted original ID and payload held in this tab, not arbitrary values currently visible in the form.

**OBSERVE:** HTTP 200 CONFIRMED; stock `S−2 → S−2` (98 → 98).

**SAY:** “A repeated HTTP request can represent the same business operation. The stable ID binds the original payload and prevents repeated deductions.”

Optional: open EXP-03 or click **Replay with conflict**. It changes the original quantity while retaining the ID. Expect HTTP 409, original order unchanged, stock unchanged. This is distinct from a new order. Do not generate another ID merely to retry an uncertain order.

**TEACH:** Idempotency is a business-effect guarantee for this operation, not a general exactly-once network delivery guarantee.

## 8. Experiment C — Dependency outage (EXP-05)

**Hypothesis:** Orders remains responsive and records a pending order even when Inventory is unavailable.

**SAY:** “We will stop Inventory itself, not merely display a simulated failure.”

**HOST COMMAND 1 — stop Inventory:**

```powershell
docker compose stop inventory
```

Return to Overview and click Refresh. Expect Orders UP, Inventory DOWN/unavailable, stock unavailable, and normally one of two services online. If the observation is stale or unknown, wait for a fresh snapshot rather than claiming a failure state from stale data.

Open [EXP-05](http://127.0.0.1:8000/resilience#exp-05) and click **Open Transaction Explorer**. Click **New ID**, set COFFEE and quantity `3`, submit. Record ID B. Expect HTTP 202 PENDING. Stock samples can be unavailable. Click Retrieve to confirm the durable pending row. Do not create another ID for recovery.

**TEACH:** Partial failure, fault isolation and graceful degradation. Availability of accepting an order differs from availability of fulfilling it. HTTP 202 is not a successful reservation or a business rejection.

### Optional circuit breaker (EXP-06/07/08)

Only if time permits, with Inventory still stopped and the first failure recorded, click Replay exact on B once more. Immediately open Resilience Laboratory or API Explorer `GET /api/resilience`. The circuit normally opens after two exhausted logical calls, each with up to two attempts. Cooldown is three seconds; the UI can miss OPEN. Inspect circuit events in Observability (Event type `circuit`, clear other filters). `circuit_opened` is evidence of activation; `circuit_open` is a skipped call; `circuit_probe`, `circuit_reopened`, `circuit_closed` identify recovery attempts. HALF_OPEN is eligibility, not proof of a probe. After cooldown a replay while Inventory remains down can show a failed single-attempt probe (EXP-08). Avoid creating extra pending orders in the main measured sequence. Do not claim activation if it was not observed.

### Restore and reconcile (required)

**HOST COMMAND 2 — restore Inventory:**

```powershell
docker compose up -d --wait inventory
```

Return to the dashboard, refresh, verify Inventory reachable and stock still S−2. Allow any OPEN cooldown to expire (three seconds) before replay. Return to Transaction Explorer with ID B. Click **Replay exact** only if B is the last submitted original in this tab. Otherwise enter B, COFFEE, quantity 3 and click Submit order (not New ID). Expect HTTP 200 CONFIRMED and stock `S−5` (95). If still PENDING, inspect health and breaker, then replay the identical request after recovery.

**SAY:** “The service recovered, but the business transaction required explicit reconciliation. The client replays the same logical operation; no background worker does this automatically.”

## 9. Experiment D — Live configuration modification (EXP-09)

**Required interview element:** The dashboard has no runtime delay slider. Use two terminal blocks to change and restore real Inventory configuration. Do not run the Full script during this measured browser sequence: it creates additional orders and changes stock.

**Hypothesis:** Inventory can commit a reservation before Orders times out, leaving Orders PENDING even though stock has changed.

Open `services/inventory.py` in VS Code if desired. Point out `db.commit()` before `time.sleep(DELAY)`. Show the configured Orders socket timeout (350 ms per attempt) and one retry in Topology. Ensure both services healthy and breaker CLOSED before starting.

**HOST COMMAND 3 — change configuration:**

```powershell
$env:RESPONSE_DELAY_SECONDS = '1.5'
docker compose up -d --no-deps --force-recreate --wait inventory
```

This recreates only Inventory, retaining its volume; Orders keeps running. Optional verification: `docker compose exec -T inventory printenv RESPONSE_DELAY_SECONDS` should show 1.5.

Open Transaction Explorer. If using EXP-09's **Open Transaction Explorer** link, it may prefill the previous original operation. **Click New ID explicitly**, set COFFEE, quantity 2, and Submit order. Record ID C. Expect HTTP 202 PENDING but stock `S−5 → S−7` (95 → 93). The stock read is not delayed by the artificial reservation response delay. If a stock sample is unavailable, use Overview Refresh after the service is healthy; do not interpret missing stock as zero or assert a deduction without evidence.

**SAY:** “Inventory commits first and delays the response by 1.5 seconds. Orders times out before receiving the outcome. A timeout cannot establish whether the remote operation failed or committed. The order remains pending even though stock may already be reserved.”

Capture the response, stock values and any trace before recreating Inventory again. This is a real configuration modification, not a simulated browser state.

**HOST COMMAND 4 — restore defaults:**

```powershell
$env:RESPONSE_DELAY_SECONDS = '0'
docker compose up -d --no-deps --force-recreate --wait inventory
```

Confirm health, allow any active circuit cooldown to expire, then click **Replay exact** for C (or submit the recorded ID C with identical payload if tab context was lost). Expect HTTP 200 CONFIRMED and stock `S−7 → S−7` (93 → 93).

**TEACH:** Distributed transaction ambiguity, local durability, retries and safe reconciliation. A timeout is a socket timeout, not a guaranteed overall request deadline. This is not a full saga, autonomous reconciliation or a distributed ACID transaction.

## 10. API testing (browser only)

Open [API Explorer](http://127.0.0.1:8000/api/docs). Use the **Endpoint** dropdown, inspect Request preview, then click **Send request**. Response inspector shows real HTTP status, duration, headers and body. Use OpenAPI YAML to download the machine-readable specification. Leave Optional request header blank unless teaching trace propagation.

| Test | Endpoint / input | Expected |
|---|---|---|
| Orders health | GET /health | 200, status up |
| Inventory health through Orders | GET /api/inventory/health | 200 when reachable; 503 when unavailable |
| Stock through Orders | GET /api/inventory/stock/COFFEE | 200 with available stock; 503 when unavailable |
| Durable order | GET /orders/{id}, ID A/B/C | 200, stored order |
| Unknown order | GET /orders/{id}, fresh unused ID | 404 |
| Invalid input | POST /orders/{id}, fresh ID, valid JSON object `{"sku":"COFFEE","quantity":-1}` | 400, no deduction |
| Resilience policy | GET /api/resilience | 200 with timeout, retries and breaker state |

Use valid JSON syntax for server-side validation; malformed JSON can be rejected locally by the UI before any request. The API explorer does not append its requests to the Transaction Explorer's session evidence list. For stock-changing experiments use Transaction Explorer. Inventory's direct reservation write endpoint is intentionally not exposed through the browser bridge. Orders performs reservation writes.

## 11. Observability and evidence (browser only)

### Observability

Open [Observability](http://127.0.0.1:8000/observability). Clear filters, enter operation ID A, B or C to find related attempts. Filter Service, Event type or HTTP status as needed. Click an event to see its original JSON and, if present, its trace filter and correlated timeline. Clear the Trace ID filter to see multiple attempts for the same operation.

| Field | Meaning |
|---|---|
| Operation ID | Stable business transaction across attempts |
| Trace ID | One request's correlation across services |
| Span ID / parent span ID | Observed processing unit and its causal parent |
| HTTP status | Transport/API result, not necessarily business success |
| Duration | Observed request timing, not a global deadline |

Buffers retain a limited number of events per process; restart/recreation may clear them. Missing spans remain missing. The Overview counts are process-local and HTTP success counts include 202 and business rejection returned with 200. Health is liveness, not global business readiness. Trace correlation is not a complete OpenTelemetry backend.

### Testing and evidence

Open [Testing and evidence](http://127.0.0.1:8000/evidence) in the same tab. Under Current-session evidence inspect the action, operation, status and before/after stock values. Click **Export JSON** to download `tradelab-session-evidence.json`. This is a partial tab-scoped record of transaction submissions/replays, not a full system audit or automated test-suite report. Missing samples are null. API Explorer requests and Retrieve actions are not recorded as transaction evidence. Save the file before closing the tab.

The Recorded qualification table is historical v1.1 evidence from 13 December (baseline 98, final 91; 214.37 seconds with a rehearsal-only health-check override), not today's measurements. The separate [qualification report](qualification.md) contains other rehearsals and v1.2 tests. The Verification catalogue describes tests; it does not execute them. A presenter may show the recorded Python and browser checks without running them live.

## 12. Summarise the measured experiment

| Step | Expected order result | Expected stock |
|---|---|---|
| Initial | — | S (100) |
| A: normal order | 200 CONFIRMED | S−2 (98) |
| A: exact replay | 200 CONFIRMED | S−2 (98) |
| Optional A: conflict | 409 | S−2 (98) |
| B: Inventory stopped | 202 PENDING | Unavailable |
| B: recovery replay | 200 CONFIRMED | S−5 (95) |
| C: delayed response | 202 PENDING | S−7 (93) |
| C: final replay | 200 CONFIRMED | S−7 (93) |

On Overview refresh and compare actual current stock with the noted S. Check A, B and C in Recent orders (or Retrieve by ID). All three should be confirmed. The three distinct orders deduct seven units, while their exact replays deduct none. Existing order totals are cumulative; do not claim the global confirmed count is three. The inventory chart is a bounded observation window, not a complete transaction ledger. Report actual observations; a difference from the expected result is a finding, not something to hide.

## 13. Critical evaluation and classroom discussion

| Quality attribute | Benefit shown | Limitation |
|---|---|---|
| Scalability | Separate deployment boundaries | No multi-replica qualification; SQLite and serialised dependency calls limit throughput |
| Reliability | Partial failure and durable replay | Explicit reconciliation; pending orders can remain indefinitely |
| Security | Local bindings and separation | No production authentication, authorisation, TLS or tenancy |
| Maintainability | Clear service responsibilities | Contract evolution and integration testing overhead |
| Operational complexity | Independent recovery | Networking, deployment, monitoring and coordination cost |
| Consistency | Local ACID and idempotent reservation | No global ACID, compensation or complete saga |

Ask students: Which service owns stock? Why is a timeout not proof of rollback? What would an outbox and durable reconciler add? Would a modular monolith be a better choice for this small domain? What quality requirement would justify distribution?

**Closing statement:** Microservices trade deployment coupling for distributed-system complexity. Architecture is the disciplined selection of trade-offs based on business needs and quality attributes.

## 14. Extended laboratory catalogue (optional; separate measured runs)

Use [Resilience Laboratory](http://127.0.0.1:8000/resilience) and expand the appropriate EXP card. Each card gives hypothesis, preconditions, procedure, expected observation, interpretation, trade-off and discussion. Its Open Transaction Explorer link navigates to a form; it does not execute the experiment. Use isolated data for additional stock-changing tests.

| EXP | Experiment | Method / caution |
|---|---|---|
| 01 | Successful distributed transaction | New ID, two units, Submit order |
| 02 | Idempotent replay | Replay exact of original |
| 03 | Conflicting operation identifier | Replay with conflict; 409 |
| 04 | Insufficient inventory | Isolated stock below 100; fresh ID, quantity 100; 200 REJECTED, no deduction. Do not run if stock is 100 or more. |
| 05 | Dependency unavailability | Stop Inventory; browser submit; restore and replay |
| 06 | Circuit breaker activation | Two exhausted calls while Inventory stopped; inspect actual events |
| 07 | Successful half-open recovery | Restore Inventory, wait cooldown, replay original |
| 08 | Failed half-open probe | Leave Inventory stopped through cooldown; replay, inspect reopened event; restore |
| 09 | Ambiguous post-commit timeout | Section 9 manual host change + browser transactions; catalogue also offers script alternative |
| 10 | Durable recovery following restart | Pending operation; `docker compose restart orders`; restore Inventory; reopen dashboard; Retrieve and replay same ID. Orders UI is temporarily unavailable. |
| 11 | Concurrent duplicate requests | EXP-11 → Open Transaction Explorer; New ID; Submit order launches two concurrent requests from the browser. Verify at most one deduction; a transient pending response is possible. |
| 12 | Competing inventory reservations | Run targeted integration test outside the timed lecture (see below). No browser execution. |

For EXP-12, the catalogue provides `python -m unittest discover -s tests -p test_integration.py -k concurrent -v`. This selects matching concurrent tests, not exclusively one competing-reservations test. The complete suite is `python -m unittest discover -s tests -v`. Keep automated testing separate from the main stock measurement. The guided UI does not implement host control or automatic pass/fail assertions.

## 15. Troubleshooting and cleanup

| Problem | Action |
|---|---|
| Browser cannot load | Confirm Docker Desktop running, `docker compose ps`, and Orders port 8000 reachable; open the same origin |
| Inventory unavailable after restore | Check `docker compose ps`, wait for health, Refresh; inspect `docker compose logs --tail=40 inventory` if needed |
| Replay controls disabled or wrong ID | Use the recorded ID and original SKU/quantity; Submit order. New ID is for a new operation only |
| Stock unexpected | Check other users/runs, baseline and actual API results; stop making new orders until understood |
| Breaker OPEN | Restore dependency and let cooldown expire, then replay the original pending operation |
| Evidence missing | Use the original tab and origin; check recorded qualification separately; do not fabricate observations |
| Delay remains enabled | Execute restoration below; verify Inventory environment |
| Browser cannot observe Orders outage | The dashboard is served by Orders; if Orders stops, the UI itself is unavailable. Restart Orders from host. |

If interrupted, restore normal configuration in the same terminal:

```powershell
$env:DEPENDENCY_TIMEOUT_SECONDS = '0.35'
$env:RESPONSE_DELAY_SECONDS = '0'
docker compose up -d --wait
```

Verify health and delay (0) before finishing. If a pending operation remains, reconcile using its original ID and payload; restoring services alone does not resolve business state. Export evidence before closing the browser. To stop the lab while preserving databases: `docker compose down`. Do not use `down -v` unless deliberately deleting this lab's synthetic persistent data.

## 16. Offline fallback and presenter checklist

- [ ] Docker images built and both services healthy; baseline stock recorded; delay zero.
- [ ] Presentation mode selected; one consistent browser tab and origin.
- [ ] PowerPoint and this guide open; screenshots and recorded evidence available offline.
- [ ] Normal order and exact replay observed; initial trace captured.
- [ ] Actual Inventory outage and recovery observed; pending ID replayed.
- [ ] Live response-delay change and restoration performed; ambiguous ID replayed.
- [ ] Actual final stock and three operation outcomes checked; evidence exported.
- [ ] Architecture trade-offs and security/consistency limitations discussed.

If browser or Docker execution fails, explain the actual failure and show prior recorded evidence in [qualification.md](qualification.md). For an automated alternative use [demo.md](demo.md) and `.\scripts\demo.ps1 -Prepared -Mode Full` (run separately with sufficient stock). Do not claim that a historical result was produced live. No additional network service or cloud account is needed for a prepared offline lab.

## 17. Further reading and implementation references

- [Architecture decisions and academic references](architecture.md)
- [API contract](openapi.yaml)
- [Requirements traceability](requirements.md)
- [Recorded qualification](qualification.md)
- [Maintenance and troubleshooting](maintenance.md)
- [Docker Compose configuration](../compose.yaml)
- [Orders implementation](../services/orders.py) and [Inventory implementation](../services/inventory.py)
- [Transaction and API UI](../services/web/assets/requests.js), [experiment catalogue](../services/web/assets/experiments.js)
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) and [AWS safe retries](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)

This guide is based on the existing v1.2 source and UI controls. Expected outcomes require local rehearsal; they are not a new execution or qualification record.
