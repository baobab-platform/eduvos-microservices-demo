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

## Windows troubleshooting

```powershell
docker compose ps
docker compose logs --tail 60 orders inventory
Test-NetConnection 127.0.0.1 -Port 8000
Test-NetConnection 127.0.0.1 -Port 8001
curl.exe --noproxy "*" http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8001/stock/COFFEE
```

Use the IPv4 address when localhost resolves to IPv6. Check Docker Desktop is running and the intended Compose project owns the published ports. Check port conflicts with `Get-NetTCPConnection -LocalPort 8000,8001`. Set `ORDERS_HOST_PORT` and `INVENTORY_HOST_PORT` to free ports before running Compose and the PowerShell script when using a second project. The native bind defaults to IPv4 loopback. Compose allows container network traffic internally and publishes only to loopback on the host. If a proxy intercepts a request, use its loopback bypass setting and verify with the direct curl command above.

A pending order can be retrieved even when Inventory is down. Restore Inventory, allow any breaker cooldown to finish, then submit the original ID and unchanged payload. If SQLite reports an access error, inspect the bound storage path and its ownership. The two services have separate volumes. For migration practice, back up each volume and add an explicit per-service schema migration before changing existing columns. To reproduce a defect, capture the startup settings, exact request, trace ID, and relevant log events. Run a disposable Compose project if the experiment mutates stock.

Inventory delay accepts 0–10 seconds. A delay greater than the Orders socket timeout affects the reservation response after commit. Configuration is read at process start and needs service recreation in Compose. Add an experiment by documenting its hypothesis and expected invariants, then asserting each observation against a fresh database or the measured starting stock. When adding API endpoints, update OpenAPI, the local request console if applicable, and a real HTTP test. Container image changes should be followed by a rebuild and the Evidence run. The build uses the official Python 3.13 slim image and runs as UID 10001. The moving Python slim tag receives refreshes, so capture its resolved digest for repeatable evidence.

## Maintaining the teaching guide

The Orders route `/architecture` serves `services/architecture.html`. The page uses semantic HTML and local CSS for readable diagrams and requires no frontend build. When changing a service invariant, update the relevant diagram, lab hypothesis, OpenAPI descriptions and the local regression test together. The dashboard gives current observations. The guide describes designs and causal relationships.

## v1.2 web source and assets

`services/web/shell.html` defines shared navigation and display controls. `services/web/pages/` holds workspace fragments. `services/web/assets/tradelab.css` defines theme and layout tokens. `runtime.js` contains fetching and observation state. `requests.js` uses the authoritative APIs, `experiments.js` contains the experiment catalogue, and `app.js` binds the workspaces.

Use `python scripts/prepare-web.py` to refresh the vendored distributions when online. The script uses exact npm versions and checks archive integrity. Keep included upstream notices and verify redistribution terms on updates.

| Asset | Version | Licence |
| --- | --- | --- |
| Tabler Core, Bootstrap foundation | 1.8.2, 5.3.8 | MIT |
| Tabler Icons | 3.58.0 | MIT |
| Chart.js and bundled @kurkle/color | 4.6.3, 0.6.6 | MIT |
| Fontsource Inter Variable | 5.3.2 | OFL-1.1 |
| Fontsource JetBrains Mono | 5.3.1 | OFL-1.1 |

For a workspace, add a trusted fragment and a route in `webui.py`. Add an OpenAPI operation and route check. For an experiment, add its hypothesis, action, expected observation and interpretation in `experiments.js`. For a contract change, update both OpenAPI and the relevant API Explorer entry.

Run `python -m unittest discover -s tests -v` before review. Optional browser qualification uses `python -m pip install playwright==1.66.0` and `python tests/browser_ui.py` with Microsoft Edge installed. Set `TRADELAB_SCREENSHOTS` to a directory for screenshots. Browser tooling is a development dependency.

## v1.3 guided controller

`python scripts/lab.py` requires a running local Docker Engine or Docker Desktop with Compose v2 and Python 3.13 or newer. Port 18190 is the private browser origin. Ports 18192 and 18193 are the lab services, bound to loopback. The project name is fixed by the repository path and distinct from the manual stack. Reuse prepared images offline with `python scripts/lab.py --no-build`.

The launcher prints a private operator URL. Keep it local and reopen it after a launcher restart. `/lab/recovery` on port 18190 can inspect project state and restore defaults while Orders is unavailable. If Docker times out, wait for the operation to settle; inspect the project, then restore defaults. The launcher records potentially interrupted lifecycle work under the ignored `data/` directory. Restarting the launcher reapplies startup defaults. No normal browser control removes volumes or resolves a pending order automatically.

Validate changes with `python -m unittest discover -s tests -v`, `python tests/browser_ui.py` and the separate Docker and Edge end-to-end test `python tests/guided_browser.py`. The last command consumes isolated synthetic stock. Its optional `TRADELAB_GUIDED_EVIDENCE` setting writes the measured session JSON. Neither test changes the manual PowerShell contract. The host surface is documented in [Lab control API](lab-control.md).
