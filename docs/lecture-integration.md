# TradeLab lecture integration

Baobab remains the comprehensive enterprise case study. TradeLab is the controlled experiment used to make selected distributed-systems concepts observable. The dashboard's live values are separate from the recorded qualification run below.

## Slide 1: A request across two autonomous services

**Claim:** Orders and Inventory own separate state and communicate through HTTP; a confirmed order follows a successful reservation decision.

**Show:** The dashboard at `http://localhost:8000`, the Orders and Inventory status indicators, a submitted order, the order lifecycle and the correlated `X-Trace-Id`.

**Speaker note:** Orders persists `PENDING` before calling Inventory. Inventory atomically records its reservation outcome with its stock change. The request ID is reused as the idempotency key. A repeated request with the same ID and payload does not deduct stock again.

## Slide 2: Failure is a business outcome

**Observed run:**

| Step | Order result | Available stock |
|---|---|---:|
| Initial state | — | 100 |
| Order two units | CONFIRMED | 98 |
| Repeat identical order | CONFIRMED | 98 |
| Stop Inventory; order three units | PENDING | Unavailable |
| Check Orders health | UP | Unavailable |
| Restore Inventory; replay pending ID | CONFIRMED | 95 |

**Claim:** Orders remained available during the dependency outage, did not falsely confirm the unavailable reservation, and resumed business processing after recovery. Exactly five units were deducted across two distinct orders; duplicate effects observed: zero.

**Important boundary:** The pending order was reconciled by an explicit client replay. TradeLab does not run an automatic background reconciler. Do not describe this result as autonomous recovery.

## Slide 3: Resilience mechanisms and their limits

**Show:** The dashboard's configured timeout, retry budget and circuit-breaker state. Use the PowerShell script for the normal, duplicate, outage and manual-replay sequence:

```powershell
./scripts/demo.ps1
```

**Discuss:** A timeout does not prove that the remote transaction rolled back. The separate post-commit latency experiment demonstrates that ambiguity. The script does not perform that experiment or claim a circuit-breaker transition was part of the recorded 100-to-95 run. Demonstrate those separately using the runbook and report their results only after observing them in the Docker environment.

## Discussion prompts

- Which service is authoritative for stock, and why?
- Why is a timeout an unknown outcome rather than a definite failure?
- What does idempotency guarantee here, and what does it not guarantee?
- What additional components would be needed for autonomous reconciliation in a production design?
- What operational and consistency costs would a broker, outbox and durable reconciler introduce?

## Presenter checks

- Start the containers and open the dashboard before screen sharing.
- Use synthetic data only; the app is bound to loopback and has no authentication.
- Explain that the fixed table is the reported experiment record; dashboard metrics are live state.
- Keep measured results distinct from anticipated outcomes and from the native test suite.
- The workspace contains no PowerPoint source file. These notes are slide-ready content, not edits to an existing deck.
