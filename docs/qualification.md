# TradeLab v1.1 implementation and qualification

TradeLab is a standalone teaching lab. The implementation preserves two separately deployed Python services, separate SQLite ownership, stable operation IDs and explicit client-driven reconciliation. The dashboard and API console run without external assets. Qualification uses disposable databases and a separately named Compose project.

## Audit and disposition

| Priority | Finding | Disposition |
| --- | --- | --- |
| High | Valid JSON with an unexpected shape could escape reservation retry handling after persisting an order | Validate dependency response shape and classify retryable contract failures. Preserve PENDING on ambiguity. |
| Medium | Malformed dependency observations could make the dashboard unavailable | Validate dependency observations independently and show unavailable stock while preserving Orders state. |
| Medium | Separate Orders reads could disagree, and browser responses could arrive out of order | Use one SQLite read transaction and version browser refreshes. Poll after the previous polling request finishes. |
| Medium | Native services bound all interfaces and browser writes had no origin gate | Default native binds to IPv4 loopback, keep Compose host mappings on loopback, and reject explicitly cross-origin POST requests. |
| Medium | Breaker, retry and transaction observations had limited visibility | Expose a process-local breaker snapshot and bounded, correlated runtime events, including actual attempts and latency. |
| Low | Expected HTTP errors leaked response objects in the integration helper | Close them after reading the result. |
| Low | No tracked GitHub Actions workflow | Add native, contract, Compose, smoke and PowerShell evidence steps with read-only permissions and commit-pinned actions. |

The design review covered the service and SQL boundaries, state transitions, integer and identifier validation, parameterised SQL, timeouts and retries, locks, propagation, HTTP and browser rendering, container ownership, Windows commands, and the existing lecture materials. A reservation decision and stock deduction share one Inventory transaction. Orders' terminal updates require a validated Inventory outcome and apply only to a still-pending row. Concurrent writes do not use a cross-service lock or a shared database.

## Requirements and implementation map

| Directive | Implementation and verification path |
| --- | --- |
| TL-00 · Audit | Findings and disposition above, regression checks in `tests/` |
| TL-01 · Dashboard | `services/dashboard.html`, native HTML/CSS/SVG, live snapshot and correlated event feed |
| TL-02 · API documentation | `services/api.html` at `/api/docs`, `docs/openapi.yaml`, fixed Inventory read bridge |
| TL-03 · Experiments | Dashboard laboratory, `docs/demo.md`, PowerShell evidence and real HTTP integration tests |
| TL-04 · Resilience | `services/orders.py`, `/api/resilience`, successful and failed half-open probes, bounded retry contract test |
| TL-05 · Observability | `services/common.py`, per-service `/observations`, structured log and trace parent checks |
| TL-06 · Windows automation | `scripts/demo.ps1` Quick, Full, Preflight and Evidence modes |
| TL-07 · Maintenance | README, architecture ADRs, OpenAPI, Windows troubleshooting and runbook |
| TL-08 · Lecture | `docs/lecture-integration.md`, dashboard SVG topology and actual evidence for offline fallback |
| Deployment and CI | `compose.yaml`, `Dockerfile`, `tests/compose_smoke.py`, `.github/workflows/qualification.yaml` |

See the README for exact startup and demonstration commands. The default dashboard is [http://127.0.0.1:8000/](http://127.0.0.1:8000/) and the API console is [http://127.0.0.1:8000/api/docs](http://127.0.0.1:8000/api/docs).

## Limitations

Reconciliation requires replay of the original request. Breaker state, counters and the in-memory event buffer reset with their service. Request correlation implements a subset of version 00 context handling and lacks an OpenTelemetry exporter. Network and database operations lack a shared end-to-end deadline. For example, Docker Desktop service-name resolution during an outage can take longer than the configured socket timeout. A single reservation call holds the process-local breaker lock across attempts. The dashboard provides timestamped observations across the service boundary without a distributed snapshot guarantee. The lab trusts local operators and has no production authentication or TLS.

The image uses the official Python 3.13 slim tag. This is intentionally a moving maintenance tag. The runtime has no third-party Python packages. OpenAPI validation is a test-only dependency. GitHub Actions execution requires a push or an authorized workflow dispatch.
## Recorded qualification · 13 December 2026

| Check | Observed result |
| --- | --- |
| Native Python 3.14.6 regression suite | 10 tests passed in 82.9 seconds. The suite covers validation, real HTTP, concurrent duplicate orders and competing reservations, persisted PENDING across restart, timeout replay, breaker recovery and reopening, and trace parent correlation. |
| OpenAPI 3.1 and Compose | OpenAPI Spec Validator 0.7.2 and `docker compose config --quiet` passed. |
| Windows PowerShell and Docker | Both images built, both services became healthy on isolated loopback ports, and Evidence completed in 235.9 seconds including build and container waits. |
| Compose smoke and preflight | Both host health checks passed. A separate smoke order and replay changed stock from 93 to 91. |
| Browser | Headless Microsoft Edge verified a 1440-pixel desktop and 390-pixel mobile viewport, keyboard submission, actual stock changes, duplicate replay, HTTP 409 and response headers in the API console, real events, and Inventory outage handling. The tested browser flow made only loopback requests. |
| GitHub Actions | Workflow added with local counterparts exercised. No hosted workflow run was triggered. |

### Windows experimental evidence

| Operation | HTTP or order result | Inventory |
| --- | --- | ---: |
| Initial stock | Both services healthy | 100 |
| Submit a two-unit order | 200 CONFIRMED | 98 |
| Replay the same order | 200 CONFIRMED | 98 |
| Stop Inventory and submit a three-unit order | 202 PENDING | Unavailable during outage |
| Restore Inventory and replay the pending order | 200 CONFIRMED | 95 |
| Recreate Inventory with 1.5-second post-commit response delay and submit two units | 202 PENDING | 93 |
| Restore zero delay and replay | 200 CONFIRMED | 93 |

The verified Python base image resolved to `sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7`. The example timeout trace was `6000cd07edfb459893cd09c887295460` and its replay trace was `0d1a80849fe8466f98257b7718a95718`. Run `./scripts/demo.ps1 -Mode Evidence -EvidencePath ./tradelab-evidence.json` to reproduce a comparable report with new IDs.

The clean-build rehearsal consumed nearly all four minutes. Build and preflight before presenting. Use the captured timeout evidence for the one-minute slide segment if a live container recreation would consume the discussion time. The full spoken lecture and Teams timing were outside this qualification.

## Academic architecture refinement

The focused review confirmed that Order and Inventory implement separate authorities and that each write transaction has local scope. Concurrent duplicate and competing requests exercise the guarded stock update and durable reservation decision. An ambiguous request retains PENDING and can be reconciled by the original client operation. No distributed commit or background reconciler is involved.

The review found that half-open probes previously shared the full closed-state retry budget. They now make one attempt and emit actual state-change records. It also found that a failed browser snapshot could retain apparently current stock and breaker values. The dashboard now clears those values on failure. Its trace filter distinguishes an HTTP trace from the operation ID used to connect replays.

The offline teaching guide compares architectural alternatives, assesses quality attributes, and includes 14 labelled diagrams. Use those diagrams to explain design, and the dashboard's timestamped records to discuss measured behaviour. The API explorer displays the outgoing request alongside real HTTP results and correlation headers.

OpenAPI validation passed. Browser checks in Edge exercised the 390-pixel teaching guide, stale snapshot handling with a controlled response, and a real health response and trace ID in the API explorer. In the first prepared Docker rehearsal, success and idempotency assertions passed and Orders returned 202 while Inventory was stopped. Docker's three-second container health probes timed out during the restart under host load, although direct HTTP health checks succeeded before the run. The preceding full Windows qualification above remains the recorded baseline for the complete timeout sequence.

The final local suite passed all 11 tests in 299.0 seconds on this host. It covers real service requests, durable recovery, concurrent duplicates and competing reservations, successful and unsuccessful half-open recovery, and offline delivery of the architecture guide. The first suite attempt under concurrent Docker load timed out on a business rejection. The final suite used a 1.5-second test dependency timeout and a four-second injected delay, with the same assertions and unchanged application defaults.

The prepared Docker rerun passed all experiment assertions in 214.37 seconds (3 min 34 s), excluding image builds and preflight. A rehearsal-only Compose override changed the container health-check window to 20 seconds and its interval to five seconds. The Orders dependency timeout remained 350 ms. Observed stock was **98 → 96 → 96 → 93 → 91 → 91** for baseline, first order, duplicate, outage replay, delayed reservation and final replay. Orders returned HTTP 202 during the outage and after the delayed reservation committed. Explicit replay confirmed both pending orders. This measures the automated procedure. Use the timed slide plan or the recorded fallback when a live explanation needs more room.

## TradeLab v1.2 UI qualification · 14 December 2026

**Tested code:** Working tree based on `ae0507b`. Windows, Python 3.14.6, Microsoft Edge and Docker Desktop with Engine 29.10.1 and Compose 5.8.1. The two business processes, SQLite ownership, API URLs and resilience defaults were preserved.

**Audit and implementation.** The v1.1 interface used separate standalone pages, with most hands-on activities in a single long dashboard. The redesign shares a server-rendered shell and uses dedicated learning workspaces. Static asset requests are restricted to files inside the Orders asset directory, with explicit MIME types and an HTML content policy. Inventory has no frontend files in its image. Browser session history, live snapshot observations and historically recorded results have independent labels and lifetimes. The implementation register is in [requirements.md](requirements.md).

**Technology.** Exact versions, notices and the preparation command are in [maintenance.md](maintenance.md#v12-web-source-and-assets). Tabler 1.8.2 supplies the Bootstrap component foundation. The UI bundles only its stylesheet and the required Tabler icons. Inter and JetBrains Mono are local. Chart.js 4.6.3 charts real samples, and the diagrams use local SVG and semantic HTML. [Tabler release](https://github.com/tabler/tabler/releases/tag/%40tabler%2Fcore%401.8.2) · [Chart.js npm distribution](https://www.npmjs.com/package/chart.js/v/4.6.3)

| Check | Observed result |
| --- | --- |
| `python -m unittest discover -s tests -v` | 12 passed in 46.36 seconds. Includes real dependency, transaction and restart checks plus new route, MIME and restricted-path checks. |
| `python tests/browser_ui.py` | Edge exercised all eight direct routes, 1920/1440/1280/768/390 widths, keyboard and mobile navigation, light/dark/presentation, live stock and circuit display, Orders success/conflict/replay, outage/recovery, stale snapshot, API responses and evidence export. External browser network requests were blocked and none were observed. |
| Visual review | Eight desktop workspaces plus mobile, dark and presentation captures. A desktop overview is included in the README. |
| OpenAPI and native startup | OpenAPI specification validated. Native test fixtures launched Orders and Inventory as separate processes with isolated SQLite files. |
| Docker Compose and smoke | Both images built and services became healthy. Eight UI routes and the local chart asset returned HTTP 200. A confirmed order and its duplicate consumed exactly two units, 100 → 98. Inventory container verified without the Orders web directory. |

### Acceptance matrix

| ID | Disposition and evidence |
| --- | --- |
| AC-01 | PASSED – Tabler-based visual system across the eight desktop workspaces. |
| AC-02 | PASSED – shared shell, direct links and responsive sidebar. |
| AC-03 | PASSED – all eight routes exercised in Edge and Compose. |
| AC-04 | PASSED – system, light and dark controls with saved theme. |
| AC-05 | PASSED – presentation simplifies navigation and enlarges content. |
| AC-06 | PASSED – live snapshot, real inventory movements and cleared stale values. |
| AC-07 | PASSED – comparison matrix, academic explanations, diagrams and ADRs. |
| AC-08 | PASSED – topology shows independently observed service health and inspection. |
| AC-09 | PASSED – real order, retrieval and replay endpoints. |
| AC-10 | PASSED – the native suite exercised transaction invariants. |
| AC-11 | PASSED – twelve experiments with expected observations and host or browser procedures. |
| AC-12 | PASSED – event filters, actual timestamps, IDs and observed trace hierarchy. |
| AC-13 | PASSED – actual requests, response bodies, headers and elapsed time. |
| AC-14 | PASSED – live, current-tab and prior qualification evidence separated. |
| AC-15 | PASSED – no external requests in egress-blocked browser verification. |
| AC-16 | PASSED – separate native processes exercised by both test suites. |
| AC-17 | PASSED – Compose builds, serves the pages and passes smoke. |
| AC-18 | PASSED – all 12 Python tests passed. |
| AC-19 | PASSED – new asset and browser checks passed. |
| AC-20 | PASSED – five representative widths in Microsoft Edge. |
| AC-21 | PASSED – keyboard entry and exit, labelled controls, mobile layout, reduced-motion styles and text status reviewed. No formal accessibility certification. |
| AC-22 | PASSED – two existing business services. |
| AC-23 | PASSED – local qualification retained and previous hosted workflow removed. |
| AC-24 | PASSED – ADR-007, runbook, maintenance, README and API documentation updated. |
| AC-25 | PASSED – the prepared PowerShell experiment completed in 70.55 seconds. Narration was outside the measurement. |
| AC-26 | PASSED – missing samples remain unavailable and historical runs are scoped. |
| AC-27 | PASSED – pinned distribution versions and licence notices in the maintenance register. |
| AC-28 | PASSED – old native results labelled historical and v1.1 evidence retained separately. |

**Limitations.** Browser qualification covers Edge. Capability, endpoint and architecture descriptions are maintained alongside OpenAPI, with OpenAPI remaining the contract of record. The browser event timeline uses available process-local records rather than reconstructing a complete trace. Inventory POST operations stay on the authoritative Inventory origin or are exercised indirectly by Orders. Container fault drills remain host-side procedures. The UI does not measure the lecturer’s narration or screen-sharing time.


### Current prepared rehearsal

`./scripts/demo.ps1 -Prepared -Mode Evidence -EvidencePath ./tradelab-v12-rehearsal.json` completed in **70.55 seconds** after Compose build and preflight, using the normal Compose health-check settings. The isolated project's starting stock was 98 after smoke. Recorded stock was **98 → 96 → 96 → 93 → 91 → 91**, corresponding to baseline, first order, duplicate replay, recovered outage order, post-commit delayed order, and final replay. The outage and delay requests each returned HTTP 202. Their replays confirmed the original operations, and timeout replay left Inventory at 91. The run covered the automated experiments. The presentation toolbar and the recorded fallback support a separate timed narration rehearsal.

## TradeLab v1.3 · guided laboratory qualification

**Baseline.** Working tree based on `490eb71`. The pre-change Python suite passed 12 tests. v1.2 already had separate stores, durable pending orders, idempotency, a real breaker and eight offline workspaces. Its browser catalogue could submit ordinary business requests but depended on the host terminal for outage and delay changes. The supplied pre-existing dashboard walkthrough is preserved under the new browser-first instructions.

**Implementation.** The new Orders-owned guided page and browser module add a sequential learning path. The explicitly started host launcher controls only a separate guided Compose project. It exposes named lifecycle actions, uses a private ephemeral operator capability and exact local Host and Origin checks, and never executes dashboard-supplied shell commands. The original Orders and Inventory implementations, OpenAPI business contract, manual walkthrough and PowerShell script were unchanged.

| Check | Observed result |
| --- | --- |
| Baseline native regression | 12 passed in 34.79 seconds, before implementation. |
| Integrated native regression and controller security | 16 passed. Local HTTP tests checked Host, Origin, capability, CSRF protection, input allowlisting and conflicting lifecycle requests. |
| Native Edge navigation | Existing workspaces plus Guided Demonstration at five widths, keyboard and theme checks, unavailable-controller behavior, and refresh without resubmission. External requests were blocked. |
| Windows PowerShell paths | The unchanged Preflight, prepared Quick, Full and Evidence commands passed against an isolated project. Quick 31.70 s, Full 81.15 s, Evidence 50.09 s on this host. |
| Manual local commands | A direct HTTP order, exact replay, stopped Inventory, persisted pending order and explicit replay passed on the separate regression project. Stock 81 → 77 across two distinct two-unit operations. |


### Guided browser result

The isolated Windows Docker and Edge run verified the eight-step sequence in **99.59 seconds after startup**. The first browser attempt could not initialise the controller under concurrent Docker work. The status read was reduced to one Compose listing and a fixed-container configuration read before repeating the rehearsal.

Observed stock was **100 → 98 → 98 → 95 → 93 → 93**. The changed replay received 409. During the real outage, Orders accepted HTTP 202, Inventory stock was unavailable, and retrieval still returned PENDING after restoration. The collected Orders events included circuit_opened, circuit_probe and circuit_closed. Inventory's applied 1.5-second change was observed after recreation. A subsequent HTTP 202 coexisted with a two-unit deduction and an Inventory reservation_committed event. Restoring zero delay and replaying confirmed the order at unchanged stock. Edge exercised refresh during the session, JSON and Markdown downloads, evidence presentation, abort and restoration, with browser egress blocked.

This result covers the core guided workflow. The optional extended concurrency and failed-probe buttons were not rehearsed end to end through Edge. Local process tests verify concurrent duplicates, competing reservations, persistent pending state across restart and the unsuccessful half-open probe. The browser automation timing excludes build, preflight, teaching narration and audience interaction. A forced host shutdown and unavailable Docker daemon were not exercised as crash drills. The controller is a local teaching tool for a trusted workstation.

### v1.3 acceptance dispositions

| ID | Disposition | Evidence |
| --- | --- | --- |
| AC-01 | PASSED | Same two business services and SQLite boundaries. |
| AC-02 | PASSED | No change to business API handlers or OpenAPI contract. |
| AC-03 | PASSED | Direct terminal requests, real outage and replay exercised. |
| AC-04 | PASSED | Preflight, Quick, Full and Evidence all passed. |
| AC-05 | PASSED | The eight existing routes and workflows exercised in Edge. |
| AC-06 | PASSED | Dedicated ninth Guided Demonstration workspace. |
| AC-07 | PASSED | Real browser order confirmed, stock 100 → 98. |
| AC-08 | PASSED | Exact replay preserved 98; altered payload returned 409. |
| AC-09 | PASSED | Compose observed Inventory stopped through authorised browser action. |
| AC-10 | PASSED | Browser restored the running Inventory process. |
| AC-11 | PASSED | Browser retrieved the persisted outage order as PENDING. |
| AC-12 | PASSED | Separate replay confirmed the original ID after restoration. |
| AC-13 | PASSED | Breaker opening, probe and closure recorded; failed probe checked in local tests. |
| AC-14 | PASSED | Container configuration verified at 1.5 seconds and restored to zero. |
| AC-15 | PASSED | Actual HTTP 202, stock change and reservation event jointly observed. |
| AC-16 | PASSED | Timeout replay confirmed while stock stayed at 93. |
| AC-17 | PASSED | Final baseline-relative deduction was seven units. |
| AC-18 | PASSED | Stable IDs, tab state and explicit progression; no automatic resend on reload. |
| AC-19 | PASSED | Captured real method, path, body, response status, headers and body. |
| AC-20 | PASSED | Existing Observability links and request traces retained. |
| AC-21 | PASSED | Browser downloaded structured JSON. |
| AC-22 | PASSED | Browser downloaded a Markdown experimental report. |
| AC-23 | PASSED | Browser abort and defaults restoration passed; forced-crash recovery remains unqualified. |
| AC-24 | PASSED | Host CLI controller; no Docker socket in either service image. |
| AC-25 | PASSED | Fixed project/actions, exact Host/Origin and capability tested. |
| AC-26 | PASSED | No remove-volume, data reset or database mutation command exposed. |
| AC-27 | PASSED | Edge rehearsal allowed only same-origin network traffic. |
| AC-28 | PASSED | Edge tested existing themes and presentation controls. |
| AC-29 | PASSED | Responsive layout and keyboard checks; no formal accessibility certification. |
| AC-30 | PASSED | 16 local regression and security tests plus browser qualification. |
| AC-31 | PASSED | README and dashboard guide document all three paths. |
| AC-32 | PASSED | Eight core steps completed through Edge after launcher preparation. |
| AC-33 | PASSED | Recorded mode links to separately labelled historical results. |
| AC-34 | PASSED | Evidence preserves real HTTP results and missing observations. |
| AC-35 | PASSED | Business mutations through established Orders and Inventory APIs. |
| AC-36 | PASSED | Default native and PowerShell lanes operate without a controller. |
