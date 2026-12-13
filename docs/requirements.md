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
