# Interview requirements traceability

| Requirement | Implementation / teaching evidence | Qualification boundary |
|---|---|---|
| Compare monolith, SOA and microservices | Architecture ADRs and lecture | Critical evaluation, not a benchmark |
| At least two independently deployable services | Orders, Inventory; separate images/processes | Native tests; container CI to be run |
| Inter-service communication and contracts | REST JSON, OpenAPI, stable reservation ID, traceparent | Real HTTP tests; async/gRPC discussed, not implemented |
| Containerise/run using Compose | Dockerfile, compose.yaml, separate volumes | Docker required for container qualification |
| Independent execution and data ownership | Separate SQLite files and persistence ownership | Native outage/replay tests |
| Failure/resilience | Bounded timeout/retry, circuit breaker, pending state, replay | Actual native failure and ambiguity tests; live runbook |
| Testing, monitoring, logging and tracing | HTTP integration tests, health endpoints, structured trace logs | No full monitoring backend or OpenTelemetry exporter |
| Live code/config modification | Timeout and post-commit delay experiment | Rehearse Compose sequence |
| Browser teaching dashboard | Same-origin HTML at Orders root; live service, stock, order and breaker snapshot | Local-only, unauthenticated; configuration changes still require service recreation |
| Repeatable Windows demonstration | `scripts/demo.ps1` verifies idempotency, outage, Orders health and explicit replay without resetting volumes | Resets containers to demo defaults; preserves durable volumes and restores Inventory |
| Lecture integration | Slide-ready claims and discussion in `docs/lecture-integration.md` | No PowerPoint source file is present in the workspace |
| Reproducible source and synthetic data | Self-contained repository; native fallback | Public base image needed for initial Docker build |

The PowerPoint presentation remains a separate academic deliverable; the repository now includes slide-ready integration notes, not an edited deck. This project is not a fork of Baobab. No proprietary files are required.

## Architecture refinement traceability

| Teaching requirement | Implementation and evidence |
| --- | --- |
| Alternatives, domain responsibilities and quality attributes | Dashboard rationale and decision matrix at `/architecture`, with 14 labelled diagrams |
| Communication and transactional consistency | Architecture guide and OpenAPI, supported by real restart, concurrent reservation and replay tests |
| Scientific procedure and evidence | Seven-step experiment cards, `docs/demo.md` and PowerShell Evidence mode |
| Observable resilience | `/api/resilience`, trace filter and actual probe, open, reopen and close records |
| Offline and interview readiness | Local assets, prepared execution mode and recorded evidence in `docs/qualification.md` |


## TradeLab v1.2 implementation register

| Phase | Implementation | Verification and boundary |
| --- | --- | --- |
| TL-12-00 | Source and existing qualification review | Retained business authorities and APIs. Replaced duplicated standalone frontend pages. |
| TL-12-01 | `scripts/prepare-web.py`, `services/web/assets/`, ADR-007 | Pinned offline CSS, fonts, icons and charts. Maintainer retains licence notices. |
| TL-12-02–03 | `shell.html`, `tradelab.css`, `webui.py` | Eight direct routes, persistent themes, responsive shell and presentation shortcuts. |
| TL-12-04 | `pages/overview.html`, `runtime.js`, `app.js` | Genuine live snapshots and bounded observation chart. Historical results stay separate. |
| TL-12-05–06 | `pages/architecture.html`, `topology.html` | Maintained course material, conceptual alternatives, two service boundaries and live inspection. |
| TL-12-07–08 | `requests.js`, `experiments.js`, transaction and resilience workspaces | Real API actions and 12 educational procedures. Container lifecycle commands stay on the host. |
| TL-12-09–10 | Observability and API workspaces, `docs/openapi.yaml` | Correlated timestamped event list, request preview, status, time, headers and response. Missing spans remain missing. |
| TL-12-11 | Evidence workspace, `experiments.js` | Separated current-tab export and prior recorded results with provenance. |
| TL-12-12–14 | Browser modules, constrained asset serving, `Dockerfile` | Same-origin content policy, responsive controls and authoritative services. |
| TL-12-15–16 | Prepared PowerShell, `tests/browser_ui.py`, regression suite | See the current results and acceptance matrix in [qualification](qualification.md). |
| TL-12-17 | README, ADR-007, maintenance and demo documentation | Updated local commands and known limitations. |

## v1.3 guided learning path

| Phase | Implementation and evidence |
| --- | --- |
| TL-13-00–01 | Audited v1.2 baseline; host-side controller, fixed Compose project and restricted control API; ADR-008. |
| TL-13-02–03 | Guided Demonstration as the ninth route; Guided Lecture, Full Laboratory, Free Exploration and Recorded Evidence. |
| TL-13-04–11 | Browser-guided eight-step topology, order, replay, outage, breaker, recovery, delay and timeout sequence. |
| TL-13-12 | Browser procedures for insufficient stock, Orders restart, concurrent duplicates and bounded competing operations. |
| TL-13-13–17 | Captured API requests, verified stock and retry observations, traces, JSON and Markdown, restore and resume controls. |
| TL-13-18–19 | Existing Tabler themes and presentation mode, keyboard and responsive learning flow, hypotheses and questions. |
| TL-13-20 | Local business regression, lifecycle security tests, native Edge suite, guided Docker and Edge rehearsal, PowerShell smoke modes. |
| TL-13-21 | README, dashboard guide, Lab API, maintenance, ADR-008 and qualification. Original manual and automated runbooks are preserved. |
