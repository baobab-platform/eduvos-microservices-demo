# TradeLab v1.2 — Automated demonstration guide

**Lecture:** From Monolithic Applications to Distributed Systems: Designing, Implementing and Testing Resilient Microservices Architectures

**Audience:** Postgraduate programming students | **Environment:** VS Code integrated PowerShell terminal on Windows

Use this guide when presenting with `scripts/demo.ps1`. For individually controlled experiments, use [lecture-integration.md](lecture-integration.md). The script is an experimental runner, not a replacement for explaining the architecture. TradeLab is a standalone educational companion to the Baobab case study and uses synthetic data.

## 1. Choose the demonstration mode

| Mode | What the runner does | Stock required |
|---|---|---:|
| Preflight | Validates Compose configuration and checks both HTTP health endpoints; does not start services | 0 |
| Quick | Normal order, duplicate replay, Inventory outage, Orders health and recovery replay | 5 |
| Full | Quick plus post-commit response delay, ambiguous outcome and safe replay | 7 |
| Evidence | Full plus a JSON evidence report; requires `-EvidencePath` | 7 |

**Recommended for the interview: Full.** It includes the meaningful configuration modification requested in the brief. Explain the actual configuration change while the runner executes; if the panel wants you to change it yourself, use the manual guide instead. Evidence is particularly useful during rehearsal or when retaining results is important. Quick alone does not cover the configuration-change requirement.

`-Prepared` skips the initial build and startup and assumes the existing stack has the default settings. It does not skip the experiments or their container lifecycle operations. Without `-Prepared`, the runner builds and recreates the services with defaults while retaining volumes.

## 2. Before screen sharing — prepare the lab

Open the repository root in VS Code and select **Terminal > New Terminal > PowerShell**. Start Docker Desktop. Use one terminal for preparation and the runner; an optional second terminal can inspect logs.

Use an isolated Compose project and unused host ports for rehearsal if preserving an existing stack. The examples below assume the default project and ports. Do not allow concurrent stock-changing requests during a measured run.

Set the defaults and build before the lecture:

```powershell
$env:ORDERS_HOST_PORT = '8000'
$env:INVENTORY_HOST_PORT = '8001'
$env:DEPENDENCY_TIMEOUT_SECONDS = '0.35'
$env:RESPONSE_DELAY_SECONDS = '0'
docker compose config --quiet
docker compose up -d --build --force-recreate --wait
```

Check the services and run preflight:

```powershell
docker compose ps
.\scripts\demo.ps1 -Mode Preflight
```

Expected: both containers healthy, and `[PASS] Orders HTTP connectivity` and `[PASS] Inventory HTTP connectivity`.

Preflight does not verify the running timeout, delay, breaker state or available stock. Check those separately:

```powershell
$orders = 'http://127.0.0.1:8000'
$inventory = 'http://127.0.0.1:8001'
irm "$orders/api/resilience"
docker compose exec -T inventory printenv RESPONSE_DELAY_SECONDS
$S = (irm "$inventory/stock/COFFEE").available
$S
```

Expected: CLOSED breaker, 0.35-second timeout, one retry, Inventory delay 0, and at least seven units for Full/Evidence (five for Quick). If preflight fails, resolve the problem before presenting.

Open these browser tabs and enable Presentation mode:

- [Architecture](http://127.0.0.1:8000/architecture) — compare architectural alternatives.
- [Service topology](http://127.0.0.1:8000/topology) — show service boundaries.
- [Transaction explorer](http://127.0.0.1:8000/transactions) — inspect orders after execution; do not submit additional orders during the run.
- [Resilience laboratory](http://127.0.0.1:8000/resilience) — explain controlled faults.
- [API explorer](http://127.0.0.1:8000/api/docs) — show the service contracts.
- [Observability](http://127.0.0.1:8000/observability) and [Testing and evidence](http://127.0.0.1:8000/evidence) — interpret observed results.

Run the separate regression suite before screen sharing:

```powershell
python -m unittest discover -s tests -v
```

Rehearse using Evidence mode if desired, then recheck stock and defaults before the lecture. Every successful rehearsal consumes stock. Prepare screenshots and a local copy of the evidence for an offline fallback. Do not execute destructive volume resets merely to obtain an initial balance of 100.

## 3. Presentation route — target 13 minutes

| Elapsed | Activity |
|---|---|
| 0:00–1:30 | Title, opening question and learning outcomes |
| 1:30–4:30 | Compare monolith, SOA and microservices |
| 4:30–6:00 | Show architecture, independent deployments and contracts |
| 6:00–10:00 | Run one automated demonstration and narrate the assertions |
| 10:00–11:30 | Review transaction outcomes, traces and test evidence |
| 11:30–12:30 | Critical evaluation |
| 12:30–13:00 | References and conclusion |

Allow two minutes of contingency within the 15-minute limit. This is a proposed speaking schedule, not a measured duration. The runner advances automatically: there are no pauses between experiments. Do not wait for a particular dashboard state before narrating; use terminal assertions and historical evidence when transient states pass too quickly.

## 4. Show the architecture before running the script

**SAY:** “What should happen to a customer's order if the inventory service becomes unavailable?”

**RUN:**

```powershell
docker compose ps
irm "$orders/health"
irm "$inventory/health"
```

**SHOW:** Topology, [compose.yaml](../compose.yaml), and the [OpenAPI specification](openapi.yaml).

```mermaid
flowchart LR
    C[Client / Dashboard] -->|HTTP JSON| O[Orders]
    O -->|REST reservation + traceparent| I[Inventory]
    O --> OD[(Orders SQLite)]
    I --> ID[(Inventory SQLite)]
```

**TEACH:** Orders owns the order lifecycle; Inventory owns stock and reservation decisions. Each has its own process, image and persistent volume. Neither service reads the other service's database. HTTP is the protocol, REST the architectural style, JSON the data format and OpenAPI the contract. Synchronous REST creates temporal coupling. gRPC and asynchronous messaging are alternatives, not implemented in this lab. A modular monolith would be simpler for this small domain; distribution makes the trade-offs observable.

## 5. Start ONE automated experiment

**SAY:** “The script submits real HTTP requests, introduces a real service outage and verifies the stock and order states. Its assertions compare actual results against the expected business invariants.”

Choose one of the following commands, not all three.

### Option A — Full (recommended live demonstration)

```powershell
.\scripts\demo.ps1 -Prepared -Mode Full
```

### Option B — Evidence (full demonstration with report)

```powershell
.\scripts\demo.ps1 -Prepared -Mode Evidence -EvidencePath .\tradelab-evidence.json
```

The JSON report is written after successful completion. Choose a new filename when retaining an earlier run. Evidence can also be used live instead of Full.

### Option C — Quick (short fallback)

```powershell
.\scripts\demo.ps1 -Prepared -Mode Quick
```

Quick omits the post-commit latency experiment. If using it in the interview, conduct the configuration modification separately using the manual guide or acknowledge that the required live modification was not performed.

Do not run manual order submissions while the script runs. It generates fresh IDs and measures the actual starting stock, not a hard-coded 100.

## 6. Narrate the runner's output in order

The following checkpoints correspond to the actual assertions printed by `scripts/demo.ps1`. Read the terminal from top to bottom. Do not run additional commands in the runner terminal while it is executing.

### Experiment A — Successful order

**LOOK FOR:**

```text
[PASS] First order returns HTTP 200
[PASS] First order is confirmed
[PASS] First order deducts two units
```

**OBSERVE:** CONFIRMED; stock S−2, where S is the starting balance.

**SAY:** “Orders first persists PENDING, then requests a reservation from Inventory. Inventory atomically changes stock and records its reservation decision. Orders confirms only when it receives a valid authoritative outcome.”

**TEACH:** Service integration, separation of concerns, independent data ownership, local ACID transactions.

### Experiment B — Idempotency

**LOOK FOR:**

```text
[PASS] Identical request replay remains confirmed
[PASS] Duplicate replay causes no additional stock deduction
```

**OBSERVE:** Stock remains S−2.

**SAY:** “The stable operation ID and identical payload make repeated submissions safe. Repeating a request does not mean repeating its business effect.”

**TEACH:** Idempotency and safe replay. The script does not test conflicting payloads; the integration suite and manual guide cover additional cases.

### Experiment C — Inventory outage

The runner executes `docker compose stop inventory`, submits a fresh three-unit order and checks Orders health.

**LOOK FOR:**

```text
[PASS] Order during Inventory outage returns HTTP 202
[PASS] Order is durably left pending
[PASS] Orders remains healthy during Inventory outage
```

**SAY:** “Inventory is unavailable, but Orders remains responsive and records the request as PENDING. It must not falsely confirm a stock reservation.”

**TEACH:** Partial failure, fault isolation, graceful degradation and durable business state. A healthy Orders endpoint does not mean the whole business transaction is available.

### Experiment D — Recovery and reconciliation

The runner restarts Inventory and resubmits the original pending ID and payload.

**LOOK FOR:**

```text
[PASS] Manual replay confirms the pending order after recovery
[PASS] Exactly five units are deducted across two distinct orders
```

**OBSERVE:** CONFIRMED; stock S−5.

**SAY:** “The client script explicitly replays the pending transaction after Inventory returns. Service recovery alone does not reconcile outstanding transactions.”

**TEACH:** Durable state and reconciliation. TradeLab has no autonomous background recovery worker. Quick mode finishes after this experiment.

### Experiment E — Live configuration modification (Full/Evidence only)

**SHOW:** [services/inventory.py](../services/inventory.py), particularly `db.commit()` followed by `time.sleep(DELAY)`.

The runner sets `RESPONSE_DELAY_SECONDS` to `1.5` and recreates Inventory. It does not rebuild or restart Orders in this phase. The default Orders per-attempt socket timeout remains 350 milliseconds, with one retry and 50 ms backoff.

**LOOK FOR:**

```text
[PASS] Post-commit timeout returns HTTP 202
[PASS] Ambiguous order remains pending
[PASS] Inventory already committed the deduction
```

**OBSERVE:** Orders is PENDING, but stock is S−7.

**SAY:** “We changed Inventory's response delay from zero to 1.5 seconds. The reservation is committed before the response is delayed. Orders times out without knowing whether the remote operation succeeded. A timeout is not evidence of rollback.”

**TEACH:** Distributed transaction ambiguity, bounded retries and the distinction between local commit and remote knowledge. The socket timeout is not a guaranteed end-to-end deadline.

### Experiment F — Restore defaults and safely reconcile (Full/Evidence only)

The runner resets the delay to zero, recreates Inventory and replays the identical order.

**LOOK FOR:**

```text
[PASS] Replay retrieves the durable reservation outcome
[PASS] Timeout replay causes no additional stock deduction
```

**OBSERVE:** CONFIRMED; stock remains S−7.

**SAY:** “Inventory recognises the stable reservation ID and returns the existing outcome. Orders confirms without deducting stock again.”

**TEACH:** Durable idempotency protects the business invariant despite uncertainty. This is not a distributed ACID transaction or a complete saga.

## 7. Explain the final results

The runner prints an elapsed time, duplicate-effect count, starting and final stock, and trace identifiers. For a successful Full/Evidence run, expect output in this form (example values only):

```text
Experiment elapsed time: <measured seconds> seconds
[PASS] Duplicate effects: 0
[PASS] Stock: 100 -> 93
[PASS] First request trace: <trace ID>
[PASS] Recovery replay trace: <trace ID>
Demo complete. Reconciliation was initiated by this script replay, not by a background worker.
```

| Checkpoint | Expected stock | Example starting at 100 |
|---|---:|---:|
| Initial | S | 100 |
| Normal order | S−2 | 98 |
| Duplicate | S−2 | 98 |
| Outage | Unavailable | Unavailable |
| Recovery replay | S−5 | 95 |
| Post-commit delay | S−7 | 93 |
| Final replay | S−7 | 93 |

The final two rows apply only to Full/Evidence. Quick ends at S−5. These are expected results, not a fresh qualification record.

After the runner returns successfully:

```powershell
irm "$inventory/stock/COFFEE"
irm "$orders/api/resilience"
docker compose ps
```

If an assertion fails, do not present the expected result as observed evidence. Inspect the actual response and service state using section 10.

## 8. Observability, testing and critical evaluation

### Inspect the evidence

If you chose Evidence mode:

```powershell
$evidence = Get-Content .\tradelab-evidence.json -Raw | ConvertFrom-Json
$evidence | Format-List
irm "$orders/orders/$($evidence.success_id)"
irm "$orders/orders/$($evidence.recovery_id)"
irm "$orders/orders/$($evidence.timeout_id)"
docker compose logs orders inventory | Select-String -SimpleMatch $evidence.timeout_id
```

For Full/Quick without an evidence file, use the printed trace IDs or inspect recent orders in the dashboard. To filter a trace, substitute the actual identifier:

```powershell
$trace = Read-Host 'Paste trace ID from the runner'
docker compose logs orders inventory | Select-String -SimpleMatch $trace
```

An operation ID links attempts and replays of the same business transaction. A trace ID correlates a specific HTTP request; span and parent span IDs establish causal relationships. Container recreation can remove older logs and process-local observations; missing historical spans must not be invented. TradeLab provides structured logging and W3C-shaped trace context, not a complete OpenTelemetry backend.

### Explain circuit breakers accurately

```powershell
irm "$orders/api/resilience"
```

CLOSED permits normal calls; OPEN temporarily blocks dependency requests after two exhausted logical calls; HALF_OPEN permits a recovery probe after the three-second cooldown. The runner demonstrates dependency failure and bounded retries but does **not** explicitly assert breaker transitions. It typically recovers after one failed logical outage call. Use the manual lecture guide for a controlled breaker experiment if the panel asks, or show separately recorded test evidence.

### Critical evaluation

| Quality attribute | Benefit | Limitation |
|---|---|---|
| Scalability | Independent deployments and scaling potential | SQLite and serialised dependency calls not multi-replica qualified |
| Reliability | Safe replay, pending state and bounded resilience policies | Explicit client reconciliation |
| Security | Separate service boundaries and loopback host bindings | No production authentication, authorisation or TLS |
| Maintainability | Clear business responsibilities and explicit contracts | Contract evolution and integration tests |
| Operations | Independent lifecycle and health observations | Network, recovery and monitoring overhead |
| Consistency | Local ACID and durable idempotency | No global ACID transaction or full saga |

**ASK:** “Would a modular monolith be simpler for this small business domain? Which quality attribute would justify distribution?”

**CLOSE:** “Microservices address deployment coupling and service autonomy but introduce network uncertainty and distributed consistency problems. Architecture is about defensible trade-offs.”

Show the references slide. Further reading: [architecture references](architecture.md), [W3C Trace Context](https://www.w3.org/TR/trace-context/) and [AWS safe retries](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

## 9. Historical evidence and offline fallback

The [qualification report](qualification.md) records a Windows run on 13 December 2026 with stock 100 → 98 → 98 → 95 → 93 → 93. It also records native, Docker and browser qualification. The older cold run took 235.9 seconds including preparation. The v1.2 report records a prepared PowerShell experiment of 70.55 seconds; narration and your machine's timing are separate. Do not promise the same duration.

If the live demonstration is interrupted, show the saved JSON report, screenshots or the recorded qualification table. Explain what was actually observed versus what was not performed live. Recorded evidence is a fallback, not a substitute for claiming that the required live modification occurred.

For offline use, build images while connected, verify they exist, then start using:

```powershell
docker compose up -d --no-build --pull never --wait
```

Use `-Prepared` for the runner. Compose still needs the locally built images available when recreating services.

## 10. Troubleshooting and cleanup

| Symptom | Action |
|---|---|
| Preflight fails | Check Docker Desktop, Compose status, host port availability and HTTP endpoints |
| Insufficient stock | Use a prepared isolated lab with adequate synthetic stock; do not blindly rerun |
| Pending order after recovery | Check Inventory health, delay and breaker cooldown; replay the original ID/payload |
| Assertion fails | Read the expected/received values; inspect actual state and logs; do not claim a pass |
| Evidence file missing | Confirm Evidence mode and path; failed runs may not write the report |
| Trace missing | Check recent observations and logs; recreation may remove old container records |

The script attempts to restore Inventory and its normal delay in a `finally` block, and restores prior shell environment values. This is best-effort cleanup, not a rollback of business transactions. A forcibly terminated shell or failed Docker operation may prevent cleanup.

If interrupted, restore the lab defaults manually in the same Compose project:

```powershell
$env:DEPENDENCY_TIMEOUT_SECONDS = '0.35'
$env:RESPONSE_DELAY_SECONDS = '0'
docker compose up -d --wait
irm "$orders/health"
irm "$inventory/health"
docker compose exec -T inventory printenv RESPONSE_DELAY_SECONDS
```

If needed, explicitly recreate Inventory with the zero delay:

```powershell
docker compose up -d --no-deps --force-recreate --wait inventory
```

Pending orders can still require explicit replay. Use original identifiers and payloads; do not generate new IDs to resolve ambiguous outcomes.

To stop the lab while preserving data:

```powershell
docker compose down
```

Avoid `docker compose down -v` unless intentionally deleting the project's synthetic data and evidence stored in its volumes.

---

**Related documents:** [Manual presenter guide](lecture-integration.md) · [Architecture](architecture.md) · [Qualification](qualification.md) · [API contract](openapi.yaml) · [Requirements](requirements.md) · [Maintenance](maintenance.md)
