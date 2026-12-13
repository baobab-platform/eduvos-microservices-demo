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
