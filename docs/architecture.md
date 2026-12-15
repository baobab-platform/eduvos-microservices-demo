# Architecture and design decisions

## 1. Architectural drivers

The business invariant is that a confirmed order must have a reserved quantity, and duplicate requests must never decrement stock twice. An unavailable inventory service must not produce a false confirmation. Independent deployment allows different release and ownership boundaries, at the cost of network failures, coordination and operations.

| Style | Advantages | Limitations | Appropriate use |
|---|---|---|---|
| Modular monolith | Local ACID, fewer moving parts, simpler debugging | Coupled deployment and scaling | Small team, evolving domain, strong cross-module consistency |
| SOA | Interoperability across heterogeneous enterprise systems | Contract and integration governance | Existing ERP, commerce, logistics and financial systems |
| Microservices | Independent deployment, ownership and scaling | Partial failure, distributed data, operational cost | Stable domains and teams capable of supporting independent runtimes |

These are not mutually exclusive: SOA describes broader service orientation and microservices emphasise autonomous deployment. Baobab uses hybrid architecture; this lab is intentionally much smaller.

## 2. ADR-001: domain and persistence boundaries

**Decision:** Orders and Inventory are separate bounded-context candidates, deployed as two services with separate SQLite databases. Orders cannot authoritatively determine inventory. Inventory cannot confirm orders. Both have explicit contracts. A single database and modular monolith would be simpler for this application; distribution is chosen for educational reasons, not because its scale demands it. SQLite provides local ACID and a modest dependency footprint, not shared multi-replica storage.

## 3. ADR-002: synchronous REST and explicit reconciliation

**Decision:** POST with a caller-selected stable order ID and an idempotent reservation endpoint. A local Orders transaction records PENDING. Inventory's transaction records the reservation decision and changes stock atomically. Orders confirms only after a valid remote response. A timeout means the outcome is unknown, not necessarily failed.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Orders
    participant OD as Orders DB
    participant I as Inventory
    participant ID as Inventory DB
    C->>O: POST order / stable ID
    O->>OD: Commit PENDING
    O->>I: Reserve using same ID
    I->>ID: Atomic stock + reservation commit
    alt response arrives
        I-->>O: RESERVED
        O->>OD: CONFIRMED
        O-->>C: HTTP 200
    else response unavailable or lost
        O-->>C: HTTP 202 PENDING
        C->>O: Replay same ID and payload
        O->>I: Same reservation ID
        I-->>O: Existing outcome (no duplicate decrement)
        O->>OD: CONFIRMED
        O-->>C: HTTP 200
    end
```

The stock decision is terminal: REJECTED means the original reservation was rejected, not a promise to retry if stock changes. A new business attempt needs a new order ID. No cancellation, expiration or compensation is implemented. Pending orders require explicit replay; they can remain pending indefinitely if nobody reconciles them.

REST was chosen because the caller needs a current reservation outcome and the interview needs a small, inspectable application. gRPC adds typed RPC and binary encoding but does not remove temporal coupling. A durable asynchronous architecture could use a transactional outbox, broker, inbox, orchestration/choreography and compensation. Those are lesson extensions, not implemented here. A production design would need a durable reconciler and lifecycle governance.

## 4. ADR-003: bounded resilience

Per-attempt socket timeout defaults to 350 ms, with one retry and 50 ms backoff. Two exhausted dependency calls open a process-local circuit for three seconds; subsequent calls return pending without contacting Inventory. A single lock serialises dependency calls and half-open probes; lock acquisition itself is bounded. A successful probe resets the breaker. Permanent downstream HTTP 4xx is not retried; ambiguous outcomes remain pending. This is intentionally not a hard end-to-end deadline: DNS and incremental response reads can exceed socket timeout; the simple server has no production request concurrency or resource quotas.

```mermaid
flowchart TD
    A[Persist pending order] --> B{Circuit open?}
    B -->|Yes| P[202 PENDING]
    B -->|No| C[Reserve stock]
    C --> D{Valid definitive response?}
    D -->|Yes| E[Confirm or reject]
    D -->|No| F{Retry budget remains?}
    F -->|Yes| C
    F -->|No| P
    P --> G[Replay after recovery]
    G --> B
```

CAP concerns consistency versus availability under network partition; this experiment illustrates a related business-level decision to withhold confirmation under uncertainty, not a formal CAP proof. PACELC additionally considers consistency/latency in normal operation. Separate ACID transactions cannot guarantee global atomicity. In contrast to 2PC, a saga coordinates local decisions and domain-specific compensation; this lab demonstrates replay rather than a full saga.

## 5. ADR-004: observability and security scope

Requests generate a trace ID and span ID and pass a W3C-shaped `traceparent` header downstream. JSON logs include trace and parent span IDs, status and elapsed time; retry/circuit decisions are logged. This permits causal correlation across processes but does not export OTLP or implement a complete tracing SDK/backend. Health checks measure process responsiveness, not global readiness. No credentials or real identities are used. Loopback host bindings and non-root containers reduce exposure; there is no authentication, TLS or tenancy. Never expose the lab publicly or use it for real transactions.

The teaching dashboard is static HTML served by Orders on the existing loopback-bound port. Its same-origin, read-only snapshot reads Orders-owned order state and probes Inventory health/stock; the browser does not connect directly to Inventory. It does not participate in order decisions, add a service boundary, or reconcile pending orders.

## 6. References and further study

- Evans, E. (2003). *Domain-Driven Design*. Addison-Wesley.
- Conway, M. (1968). How Do Committees Invent? *Datamation*.
- Newman, S. (2021). *Building Microservices*, 2nd ed. O'Reilly.
- Gilbert, S. and Lynch, N. (2002). Brewer's conjecture and the feasibility of consistent, available, partition-tolerant web services. *SIGACT News*, 33(2), 51–59.
- Abadi, D. (2012). Consistency Tradeoffs in Modern Distributed Database System Design. *Computer*, 45(2), 37–42.
- Garcia-Molina, H. and Salem, K. (1987). Sagas. *SIGMOD*, 249–259.
- Richardson, C. (2018). *Microservices Patterns*. Manning.
- Nygard, M. (2018). *Release It!*, 2nd ed. Pragmatic Bookshelf.

## ADR-005 · Same-origin teaching tools

**Status:** Accepted. Orders serves the static dashboard and API console alongside its existing API. The stock and health links use two fixed read-only paths to Inventory, and the dashboard combines local order reads with Inventory-owned observations. An independent gateway would add a process and another possible point of failure to the four-minute demonstration. A vendored interactive OpenAPI renderer would add a bundle and versioning burden. The small request console performs fixed requests and displays the real response. The OpenAPI file remains the complete machine-readable contract. Adding an endpoint requires a coordinated contract and console review.

## ADR-006 · Bounded observations

**Status:** Accepted. Timestamped JSON events go to stdout and the last 60 eligible events per service are also available in memory. Correlate real operations on the trace and parent span IDs. Each reservation retry carries the same Orders parent span and obtains its own Inventory server span. Version 00 context with valid nonzero IDs is propagated with its flags. A new trace starts with flags 00. The lab does not process tracestate or export OTLP.

Counters are local to each process and reset on restart. HTTP success counts include 202 and business rejections returned with 200. HTTP failures count responses at or above 400. Liveness, raw observation and dashboard snapshot routes are excluded from the history and HTTP counters. Stock reads made during a snapshot count as Inventory HTTP requests. The retry counter counts scheduled retries and dependency failures count failed retryable attempts. A breaker failure counts a logical call whose retries were exhausted. HALF_OPEN indicates a probe is permissible or underway after cooldown. All updates to circuit state occur within the probe lock, and dashboard readers get a single published state snapshot.

An OpenTelemetry SDK and collector would help teach client and server spans, sampling and durable search. This lab uses a bounded process-local history to keep offline startup and the core exercise small. Correlation is partial after restarts, timeouts or event eviction. SQLite is used independently by each service. The dashboard's local order list and totals share one read transaction, while remote stock and health are separate observations.

```mermaid
sequenceDiagram
    participant O as Orders
    participant OD as Orders SQLite
    participant I as Inventory
    participant ID as Inventory SQLite
    O->>OD: Record PENDING
    O->>I: Reserve by operation ID
    I->>ID: Commit stock and decision together
    Note over I,O: Response delayed beyond socket timeout
    O-->>O: Retry budget exhausted, keep PENDING
    O->>I: Replay original operation
    I->>ID: Read existing reservation decision
    I-->>O: Return durable outcome
    O->>OD: PENDING → CONFIRMED
```

```mermaid
stateDiagram-v2
    [*] --> PENDING: Validate and persist
    PENDING --> PENDING: Dependency outcome uncertain
    PENDING --> CONFIRMED: Authoritative RESERVED
    PENDING --> REJECTED: Authoritative REJECTED
```

See the [version 00 header format](https://www.w3.org/TR/trace-context/#traceparent-header) and [AWS guidance on retries and timeouts](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

## Academic rationale and audit update

The [offline teaching guide](http://127.0.0.1:8000/architecture) maps the same domain to modular monolith, SOA and microservices. Bass, Clements and Kazman motivate evaluation by quality attributes. Evans motivates context boundaries, while Conway and Newman explain the organisational trade-offs of autonomous ownership. [Architecture in Practice](https://www.pearson.com/en-us/subject-catalog/p/software-architecture-in-practice/P200000000111/9780136886020) · [Domain-Driven Design](https://www.informit.com/store/domain-driven-design-tackling-complexity-in-the-heart-9780321125217) · [How Do Committees Invent?](https://www.melconway.com/Home/Committees_Paper.html) · [Building Microservices](https://www.oreilly.com/library/view/building-microservices/9781492034018/)

Local ACID, delivery patterns and distributed data trade-offs motivate stable identifiers and durable reconciliation. CAP refers to a specific replicated-data consistency and availability model. TradeLab’s two stores model separate authorities. PACELC additionally considers latency and consistency during normal operation. Saga compensation and a transactional outbox are alternatives that require new business or delivery semantics. [Designing Data-Intensive Applications](https://www.oreilly.com/library/view/designing-data-intensive-applications/9781491903063/) · [Gilbert and Lynch](https://doi.org/10.1145/564585.564601) · [Abadi](https://doi.org/10.1109/MC.2012.33) · [Microservices Patterns](https://www.manning.com/books/microservices-patterns)

**Resilience decision refinement.** A half-open probe performs one dependency attempt. Spending the full closed-state retry budget would amplify requests during a recovery check. An invalid or unavailable probe reopens the circuit. A valid authoritative reservation decision closes it, including a valid business rejection. The process records actual opening, probe, reopening and closure events. A HALF_OPEN snapshot describes eligibility, and the corresponding probe event proves an attempt occurred. The breaker reduces repeated calls and cannot restore the dependency. The lock and counters are process-local and reset at restart. [Release It!, second edition](https://www.pragprog.com/titles/mnee2/release-it-second-edition/)

**Dashboard observation decision.** Snapshot polling uses a five-second browser budget. An unsuccessful observation clears the stock and breaker values and marks service indicators unknown. The previous observation time identifies retained historical data. The trace filter follows the most recent order response; the event stream remains bounded and can lose history when a service restarts.

## ADR-007 · Orders-owned offline workspaces

**Decision.** Render the workspace shell in Orders and serve a fixed map of page fragments, an OpenAPI document and basename-restricted browser assets. Keep the browser modules small. Tabler supplies Bootstrap-based visual components, while diagrams and Chart.js use the observations already available from the backend. Native controls and a dialog cover the interactions that would otherwise require Tabler’s JavaScript bundle.

**Alternatives.** A separate frontend service would add a deployment dependency, and a frontend framework would require a build before teaching. Standalone pages had duplicated styles, different navigation and a long overview mixing reference material with live observations. One shell supports direct links and repeated use during a timed class.

**Consequences.** An Orders outage can also make the web shell unavailable. Browser theme and presentation controls only affect local display. Live snapshots, session observations and historical rehearsal results have distinct scopes. Snapshot requests are versioned, cancelled when superseded or a tab is hidden, and sampled sequentially. The current snapshot is cleared on failure. The bounded chart uses real samples and gaps for unavailable readings. A session export is partial by design.

**Implementation.** `services/webui.py`, `services/web/` and `Dockerfile`. Only the Orders image has the browser assets. JSON and business API handling continue through the existing service entry points. The HTML content policy restricts scripts, assets and network requests to the application origin. The browser uses fixed read-only Inventory bridges.

## ADR-008 · Optional host control plane

**Context.** A real container outage and environment change require operating-system actions. The normal service processes should have no Docker control capability.

**Decision.** The explicitly started `scripts/lab.py` serves a loopback-only same-origin front door for an isolated Compose project. The existing dashboard and business API responses are forwarded to one fixed Orders address. The controller independently exposes a small allowlist of Inventory stop, default restoration, fixed-range delay application and Orders restart actions. Controls cannot select a project, service, directory, command or environment variable. Inventory and Orders retain separate volumes and service-owned SQLite transactions.

The controller uses a random startup capability, transferred in the browser fragment and held in session storage. Control requests need a custom header. State-changing requests require the exact local Origin, requests with a substituted Host are rejected, and responses grant no cross-origin permission. Commands use structured arguments and a locally selected Docker socket. The Orders CSP remains intact. The frontend calls the actual order API without controller-specific transaction logic.

**Alternatives.** A public Docker API, unrestricted command execution or the mounted Docker socket would expose more host authority. Direct cross-origin control from the teaching page would complicate the browser trust boundary. A simulated outage would teach a different behavior from a real process failing.

**Consequences.** One launcher owns one designated project and its persistent lab data. A single lock serializes lifecycle mutations. A recovery marker is stored before making changes, and the launcher applies defaults on startup or on orderly shutdown if restoration is still needed. If Orders is down, the host recovery screen remains reachable. Closing a browser does not replay pending orders or remove data. This local educational boundary assumes a trusted workstation and local Docker operator. It does not isolate a student with operating-system or Docker access.

Guided action records are scoped to the active browser tab. Stable IDs and in-progress state are persisted before requests. Refresh shows incomplete actions as inconclusive. JSON and Markdown export current observations, missing observations and measured limitations.
