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
| Reproducible source and synthetic data | Self-contained repository; native fallback | Public base image needed for initial Docker build |

The PowerPoint presentation remains a separate academic deliverable. This project is not a fork of Baobab. No proprietary files are required.
