# Maintenance guide

## Layout

- `services/common.py`: HTTP request handling, validation, database connections, trace context and JSON logging.
- `services/orders.py`: order lifecycle, dependency adapter and resilience policy.
- `services/inventory.py`: atomic inventory reservations and deterministic post-commit latency injection.
- `services/dashboard.html`: same-origin local teaching dashboard; live snapshot served by Orders.
- `Dockerfile` and `compose.yaml`: separate builds of two processes and separate durable volumes.
- `tests/test_integration.py`: real HTTP and persistence tests using disposable databases.
- `tests/compose_smoke.py`: container-level smoke test.
- `scripts/demo.ps1`: repeatable PowerShell outage, replay and idempotency demonstration without volume reset.
- `.github/workflows/ci.yml`: native and container tests.
- `docs/`: architecture decisions, API contract, demonstration runbook, lecture integration and requirement traceability.

## Configuration

| Variable | Default | Owner |
|---|---|---|
| PORT | 8000 / 8001 | respective service |
| DB_PATH | data/orders.sqlite or data/inventory.sqlite | respective service; Compose uses /data/state.sqlite in isolated volumes |
| INVENTORY_URL | http://127.0.0.1:8001 | Orders; Compose overrides DNS to inventory |
| DEPENDENCY_TIMEOUT_SECONDS | 0.35 | Orders; range 0.05–5 |
| DEPENDENCY_RETRIES | 1 | Orders; range 0–2 |
| BREAKER_COOLDOWN_SECONDS | 3 | Orders; range 0.1–60 |
| RESPONSE_DELAY_SECONDS | 0 | Inventory; synthetic latency after commit |

Environment changes require process restart or Compose recreation. A copy of `.env.example` may be saved as `.env` for repeatable configuration. Do not commit credentials. The public Python image tag is a maintenance-friendly moving patch tag, not an immutable supply-chain lock. Pin a reviewed digest if repeatable byte-for-byte builds are required.

The dashboard and both service ports remain bound to loopback by Compose. The dashboard snapshot reports live health, stock, the latest 50 orders and Orders resilience configuration; it is not an authenticated or production observability surface. Changing latency or timeout values still requires Compose recreation, as does any environment-based configuration change.

## Change process

1. State the architectural problem and expected guarantee.
2. Modify the owning service rather than querying its database from another service.
3. Update OpenAPI and documentation if contracts change; add backwards-compatibility tests.
4. Run the native suite, then container smoke tests and the manual outage experiment.
5. Review logs for correlated status and effects; distinguish predicted from measured outcomes.
6. Make a small PR, verify CI and record limitations. Never publish production claims from demo tests.

Database schemas are initial creation only; introduce versioned migrations before evolving existing data. Never edit SQLite files to force a green experiment. Test backup and recovery before introducing real workloads. A future implementation could add authentication, TLS, a production HTTP server, PostgreSQL, persistent reconciliation, event outbox/inbox, telemetry SDK and broker. Introduce each only for a justified learning objective.
