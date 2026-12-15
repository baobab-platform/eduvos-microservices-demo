# TradeLab v1.2 — Presenter’s lecture guide

**Topic:** From Monolithic Applications to Distributed Systems: Designing, Implementing and Testing Resilient Microservices Architectures

**Audience:** Postgraduate programming students · **Target duration:** 13 minutes (15 minutes maximum)

Keep this document open in VS Code. Follow the numbered sections in order. Each experiment separates what to say, run and observe. Commands use the Windows PowerShell integrated terminal. TradeLab is a standalone educational companion to the Baobab enterprise case study, using synthetic data.

## 1. Lecture route

| Elapsed time | Activity |
|---|---|
| 0:00–0:45 | Title and opening question |
| 0:45–1:30 | Agenda and learning outcomes |
| 1:30–4:30 | Compare monolith, SOA and microservices |
| 4:30–6:00 | Explain TradeLab architecture |
| 6:00–11:30 | Live experiments A–D |
| 11:30–12:30 | Critical evaluation |
| 12:30–13:00 | References and conclusion |

Allow two minutes of contingency. These are target timings, not a measured rehearsal. Prioritise the live outage and configuration change over optional commands.

## 2. Preparation — before screen sharing

Open the repository root in VS Code and select a PowerShell terminal. Use one command terminal throughout so variables persist. Build and start beforehand:

```powershell
$env:ORDERS_HOST_PORT = '8000'
$env:INVENTORY_HOST_PORT = '8001'
$env:DEPENDENCY_TIMEOUT_SECONDS = '0.35'
$env:RESPONSE_DELAY_SECONDS = '0'
docker compose config --quiet
docker compose up -d --build --force-recreate --wait
.\scripts\demo.ps1 -Mode Preflight
```

Initialise fresh operation identifiers in the same terminal:

```powershell
$orders = 'http://127.0.0.1:8000'
$inventory = 'http://127.0.0.1:8001'
$run = [guid]::NewGuid().ToString('N').Substring(0,10)
$id1 = "lecture-$run-normal"
$id2 = "lecture-$run-outage"
$id3 = "lecture-$run-delay"
$body2 = @{sku='COFFEE'; quantity=2} | ConvertTo-Json -Compress
$body3 = @{sku='COFFEE'; quantity=3} | ConvertTo-Json -Compress
$S = (irm "$inventory/stock/COFFEE").available
if ($S -lt 7) { throw 'At least seven stock units are required.' }
$S
irm "$orders/api/resilience"
```

Confirm both services healthy, breaker CLOSED and timeout 0.35 seconds. Stop if preflight fails. Avoid concurrent stock-changing experiments. Do not delete persistent volumes unless intentionally resetting synthetic data. Run the test suite separately before the lecture.

Open these browser tabs and enable Presentation mode: [Architecture](http://127.0.0.1:8000/architecture), [Topology](http://127.0.0.1:8000/topology), [Transactions](http://127.0.0.1:8000/transactions), [Observability](http://127.0.0.1:8000/observability), [Evidence](http://127.0.0.1:8000/evidence). Have [qualification evidence](qualification.md) and screenshots available offline.

## 3. PowerPoint — introduce the theory

**Say:** “Imagine a customer orders coffee. What should happen if the inventory system cannot respond?”

Learning outcomes: compare architectures, justify service boundaries, explain communication, test resilience and evaluate trade-offs.

| Style | Advantage | Limitation | Suitable use |
|---|---|---|---|
| Modular monolith | Simple deployment and local transactions | Coupled release and scaling | Small teams, evolving domains |
| SOA | Enterprise interoperability and reuse | Integration and contract governance | Heterogeneous enterprise systems |
| Microservices | Independent deployment and ownership | Network failure and distributed consistency | Stable capabilities requiring autonomy |

**Say:** “These styles are not mutually exclusive. Microservices emphasise autonomous deployment; SOA is broader service orientation. A modular monolith would be simpler for this small domain. We distribute it to study the trade-offs.”

## 4. Show the architecture

Open Topology. **Run:**

```powershell
docker compose ps
irm "$orders/health"
irm "$inventory/health"
```

**Observe:** Two independent containers, each reporting status up.

```mermaid
flowchart LR
    C[Client / Dashboard] -->|HTTP JSON| O[Orders]
    O -->|REST reservation + traceparent| I[Inventory]
    O --> OD[(Orders SQLite)]
    I --> ID[(Inventory SQLite)]
```

**Say:** “Orders owns the order lifecycle; Inventory owns stock and reservation decisions. Neither reads the other’s database. Docker Compose provides separate processes, networking and persistent volumes. REST is an architectural style, HTTP the protocol, JSON the data format, OpenAPI the contract.”

Point to [compose.yaml](../compose.yaml) and [OpenAPI](openapi.yaml). Synchronous REST requires a timely dependency response; gRPC is another synchronous option. Asynchronous messaging can reduce temporal coupling but introduces delivery, ordering and consistency challenges. Neither gRPC nor a broker is implemented here.

## 5. Experiment A — Successful transaction and idempotency

**Say:** “Let us order two units, then repeat exactly the same request.”

**Run** each block separately. `irm` means Invoke-RestMethod; `iwr` means Invoke-WebRequest.

```powershell
irm "$inventory/stock/COFFEE"
$r = iwr "$orders/orders/$id1" -Method Post -ContentType 'application/json' -Body $body2 -UseBasicParsing
$r.StatusCode
$r.Content
$trace = @($r.Headers['X-Trace-Id'])[0]
irm "$inventory/stock/COFFEE"
```

**Observe:** Expected HTTP 200, CONFIRMED, stock S−2. Orders first commits PENDING, Inventory atomically deducts stock and stores the reservation outcome, then Orders confirms after a valid reservation decision.

```powershell
irm "$orders/orders/$id1" -Method Post -ContentType 'application/json' -Body $body2
(irm "$inventory/stock/COFFEE").available -eq ($S - 2)
```

**Observe:** CONFIRMED and True; no second deduction.

**Say:** “The stable operation ID makes the business effect idempotent. Repeating the same identifier and payload does not deduct stock again.”

Capture a cross-service trace before Inventory is recreated:

```powershell
docker compose logs orders inventory | Select-String -SimpleMatch "$trace"
```

## 6. Experiment B — Partial failure and recovery

**Say:** “Can Orders accept a request when Inventory is unavailable, without falsely confirming it?”

```powershell
docker compose stop inventory
docker compose ps -a
irm "$orders/health"
```

**Observe:** Inventory stopped; Orders still responds.

```powershell
$r = iwr "$orders/orders/$id2" -Method Post -ContentType 'application/json' -Body $body3 -UseBasicParsing
$r.StatusCode
$r.Content
irm "$orders/orders/$id2"
```

**Observe:** HTTP 202, PENDING. The order is durable. Stock cannot be inspected while Inventory is stopped.

**Say:** “This is partial failure and graceful degradation, not complete business availability. Orders preserves the request without claiming that stock has been reserved.”

### Optional — circuit breaker (if time permits)

While Inventory is stopped, replay the same pending order and immediately inspect the policy:

```powershell
irm "$orders/orders/$id2" -Method Post -ContentType 'application/json' -Body $body3
irm "$orders/api/resilience"
```

Two exhausted logical calls normally open the circuit. Each closed-state call allows one retry. OPEN lasts three seconds, then HALF_OPEN permits a probe. A successful probe closes the breaker. Use logged events if the state changes too quickly:

```powershell
(irm "$orders/observations").events | Where-Object { $_.event -in @('dependency_failure','circuit_opened','circuit_probe','circuit_reopened','circuit_closed') } | Format-Table event, attempt, category, operation_id
```

### Required — restore and reconcile

```powershell
docker compose up -d --wait inventory
irm "$orders/api/resilience"
```

If still OPEN, wait for the cooldown to expire before replaying.

```powershell
irm "$orders/orders/$id2" -Method Post -ContentType 'application/json' -Body $body3
(irm "$inventory/stock/COFFEE").available -eq ($S - 5)
```

**Observe:** CONFIRMED, True; successful dependency call closes the circuit.

**Say:** “Service recovery alone does not reconcile the pending order. We replay the original operation explicitly. TradeLab has no autonomous recovery worker.”

## 7. Experiment C — Required live configuration modification

**Say:** “A timeout does not prove a remote transaction rolled back. Let us test that.”

Open [services/inventory.py](../services/inventory.py). Show `db.commit()` followed by `time.sleep(DELAY)`. The response delay occurs after the reservation commit.

```powershell
$env:RESPONSE_DELAY_SECONDS = '1.5'
docker compose up -d --no-deps --force-recreate --wait inventory
```

**Say:** “Inventory’s response delay is now 1.5 seconds, without restarting Orders. Orders uses a 350 ms socket timeout per attempt.”

```powershell
$r = iwr "$orders/orders/$id3" -Method Post -ContentType 'application/json' -Body $body2 -UseBasicParsing
$r.StatusCode
$r.Content
$afterDelay = (irm "$inventory/stock/COFFEE").available
$afterDelay
$afterDelay -eq ($S - 7)
```

**Observe:** Expected HTTP 202 PENDING and True: Inventory already committed the deduction.

**Say:** “A timeout does not tell Orders whether Inventory never received the request, failed before committing, or committed but responded too late.”

Restore the normal configuration and replay:

```powershell
$env:RESPONSE_DELAY_SECONDS = '0'
docker compose up -d --no-deps --force-recreate --wait inventory
irm "$orders/api/resilience"
```

If OPEN, wait for cooldown before replaying.

```powershell
irm "$orders/orders/$id3" -Method Post -ContentType 'application/json' -Body $body2
(irm "$inventory/stock/COFFEE").available -eq $afterDelay
```

**Observe:** CONFIRMED and True; no additional stock deduction. If actual results differ, report the actual result and investigate rather than claiming the prediction was observed.

## 8. Experiment D — Testing and observability

```powershell
docker compose logs orders inventory | Select-String -SimpleMatch "$id3"
(irm "$orders/observations").counts
```

Show Observability and Evidence. Refer to the cross-service trace captured in experiment A.

**Say:** “An operation ID identifies a business transaction across replays. A trace ID follows one HTTP request across services. Span and parent span IDs provide causal correlation. These are structured logs and bounded observations, not a full OpenTelemetry backend. Recreation can remove earlier container logs and process-local observations.”

The stock assertions are live API integration checks. The separate Python suite tests concurrency, persistence, contract failures and resilience. Show recorded test results rather than running the whole suite in the timed lecture.

## 9. Critical evaluation and conclusion

| Quality attribute | Benefit | Cost or limitation |
|---|---|---|
| Scalability | Independent deployment and scaling potential | SQLite and serialised dependency calls are not multi-replica qualified |
| Reliability | Pending state, bounded retries, breaker, safe replay | Explicit reconciliation; no autonomous worker |
| Security | Service boundaries and loopback host ports | No production authentication, authorisation or TLS |
| Maintainability | Clear responsibilities and contracts | Contract evolution and integration testing |
| Operations | Independent lifecycle and health observations | More networking, monitoring and recovery complexity |
| Consistency | Local ACID and durable idempotency | No cross-service ACID or full saga |

**Ask:** “Would you distribute this small application in production? What quality requirement would justify the complexity?”

**Close:** “Microservices are a trade-off, not an automatic improvement. Architecture is about satisfying business requirements and quality attributes with defensible decisions.”

Show the final PowerPoint references slide. Further reading: [architecture references](architecture.md#6-references-and-further-study), [W3C Trace Context](https://www.w3.org/TR/trace-context/), [AWS safe retries](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

---

## Appendix A — Historical evidence (not current live values)

The [13 December Windows qualification](qualification.md#recorded-qualification--13-december-2026) recorded:

| Step | Result | Stock |
|---|---|---:|
| Initial | Healthy | 100 |
| First order | 200 CONFIRMED | 98 |
| Duplicate | 200 CONFIRMED | 98 |
| Outage order | 202 PENDING | Unavailable |
| Recovery replay | 200 CONFIRMED | 95 |
| Delayed reservation | 202 PENDING | 93 |
| Final replay | 200 CONFIRMED | 93 |

Seven units across three distinct orders; no duplicate deductions observed. The 100-to-95 subset does not prove a breaker transition. See qualification for separately recorded breaker and browser tests. Keep historical results, predicted outcomes and live observations distinct.

## Appendix B — Fallback and cleanup

If Docker or Teams timing interrupts the lecture, show recorded results and explain the remaining procedure. Historical evidence does not establish that a required live modification was performed in the interview.

Automated rehearsal (run separately from manual measurements, since it changes stock):

```powershell
.\scripts\demo.ps1 -Prepared -Mode Quick
```

Or, for the full experiment and exported evidence:

```powershell
.\scripts\demo.ps1 -Prepared -Mode Evidence -EvidencePath .\tradelab-evidence.json
```

Quick requires five units; Evidence requires seven. Run only the needed mode. The runner restores Inventory and shell configuration in its cleanup path.

If interrupted during manual execution, restore normal configuration:

```powershell
$env:RESPONSE_DELAY_SECONDS = '0'
$env:DEPENDENCY_TIMEOUT_SECONDS = '0.35'
docker compose up -d --wait
```

Verify both health endpoints and Inventory delay. Pending operations may require explicit replay. Stop with `docker compose down` if desired; this preserves volumes.

## Appendix C — Optional panel questions and commands

**Data ownership:** inspect database schemas read-only (separate persistent volumes).

```powershell
docker compose exec -T orders python -c "import sqlite3; print(sqlite3.connect('/data/state.sqlite').execute('SELECT name FROM sqlite_master WHERE type=?', ('table',)).fetchall())"
docker compose exec -T inventory python -c "import sqlite3; print(sqlite3.connect('/data/state.sqlite').execute('SELECT name FROM sqlite_master WHERE type=?', ('table',)).fetchall())"
```

**Contract enforcement:** reuse the first ID with a different quantity. Expected HTTP 409 without stock change.

```powershell
try {
    iwr "$orders/orders/$id1" -Method Post -ContentType 'application/json' -Body $body3 -UseBasicParsing -ErrorAction Stop
} catch {
    if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { throw }
}
```

**Test suite:** run before the lecture.

```powershell
python -m unittest discover -s tests -v
```

Discussion: Who owns stock? Why is a timeout ambiguous? What does idempotency guarantee? What would a durable reconciler, transactional outbox, broker or saga add? What operational costs would these introduce?

For deeper preparation see [demo.md](demo.md), [architecture.md](architecture.md), [qualification.md](qualification.md) and [requirements.md](requirements.md). This guide does not replace the PowerPoint deck.
