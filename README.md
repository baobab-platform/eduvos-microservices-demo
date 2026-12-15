# TradeLab v1.3 | Architecture teaching laboratory

A standalone, dependency-free educational application for the postgraduate seminar **From Monolithic Applications to Distributed Systems: Designing, Implementing and Testing Resilient Microservices Architectures**. It illustrates selected principles from the Baobab enterprise case study without containing or depending on proprietary Baobab source, infrastructure, credentials or customer data.

## Start here

Requirements: Docker Engine/Desktop and Compose v2, or Python 3.13 for the native alternative. Ports 8000 and 8001 must be free. All data is synthetic. No cloud account, API key, package installation or private registry is needed. The first Docker build needs access to the public Python base image.

```sh
docker compose up --build -d --wait
```

Open the browser dashboard at [http://localhost:8000](http://localhost:8000). It is served by Orders on the existing loopback-only port; the dashboard snapshot is read-only, and order actions use the same API as the CLI demo. For the automated Windows demonstration, run `./scripts/demo.ps1` in PowerShell from the repository. It uses unique IDs, retains the existing volumes and restores Inventory after the outage experiment.

```powershell
$id = 'demo-' + [guid]::NewGuid().ToString('N')
$stockUrl = 'http://127.0.0.1:8001/stock/COFFEE'
$ordersUrl = "http://127.0.0.1:8000/orders/$id"
$start = (Invoke-RestMethod $stockUrl).available
$payload = @{ sku = 'COFFEE'; quantity = 2 } | ConvertTo-Json -Compress
Invoke-RestMethod $ordersUrl -Method Post -ContentType 'application/json' -Body $payload
Invoke-RestMethod $ordersUrl -Method Post -ContentType 'application/json' -Body $payload
if ((Invoke-RestMethod $stockUrl).available -ne ($start - 2)) {
    throw 'Expected one two-unit deduction. Check stock and service health.'
}
```

Start with at least two units and avoid concurrent orders for this comparison. Exact replay keeps the original business outcome. A different payload for the same ID returns HTTP 409.


## Architecture

```mermaid
flowchart LR
    U[Client / API test] -->|HTTP POST /orders/id| O
    subgraph OB[Orders deployment]
      O[Orders API] --> OD[(Orders SQLite)]
      O --> R[Timeout / retry / breaker]
    end
    subgraph IB[Inventory deployment]
      I[Inventory API] --> ID[(Inventory SQLite)]
    end
    R -->|REST JSON + traceparent| I
    O -.-> L[Structured JSON logs]
    I -.-> L
```

Orders owns the order lifecycle. Inventory owns stock and reservation outcomes. Each service has its own process, image and persistent volume. No service reads another's database. A request identifier is also the stable idempotency key. A pending order is durably recorded before the remote call; Inventory atomically updates stock and records its outcome. Reposting the original request reconciles an ambiguous outcome.

## Documentation map

| Document | Purpose |
|---|---|
| [Architecture and decisions](docs/architecture.md) | Theory, alternatives, boundaries, trade-offs and future extensions |
| [Interview runbook](docs/demo.md) | Four-minute demonstration, live configuration change, fallback and cleanup |
| [Lecture integration notes](docs/lecture-integration.md) | Slide-ready claims, experiment evidence and discussion prompts |
| [API specification](docs/openapi.yaml) | OpenAPI 3.1 contracts for both services |
| [Maintenance](docs/maintenance.md) | Repository layout, configuration, testing and change guidance |
| [Requirements matrix](docs/requirements.md) | Interview requirement-to-evidence mapping |

## Testing and offline use

```sh
python -m unittest discover -s tests -v
```

The integration suite launches real service processes and disposable databases. A separate contract test injects a malformed dependency response. For a native demo, open two terminals in the repository root:

```sh
python services/inventory.py
python services/orders.py
```

The default native paths are `data/inventory.sqlite` and `data/orders.sqlite`. Stop with Ctrl+C; delete `data/` only when intending to reset this lab. Container images can be prepared in advance with `docker compose build`, then started offline using `docker compose up -d --no-build --pull never --wait`. Verify that images are present before disconnecting.

## Stop and reset

```sh
docker compose down            # keep data
docker compose down -v         # destructive: reset this project's demo volumes
```

**Scope:** Teaching software, not a production commerce system. The lab deliberately uses synchronous REST, explicit client-driven reconciliation, process-local resilience state and correlated trace logs, not a broker, autonomous saga coordinator, full OpenTelemetry backend or distributed ACID transaction. It does not claim production security, scalability or deployment qualification.

## TradeLab v1.2 teaching tools

Prerequisites are Docker Desktop with Docker Compose and PowerShell. Python 3.13 or newer runs the native qualification suite. The application uses the Python standard library, local SQLite, and self-contained HTML and JavaScript.

- [Teaching dashboard](http://127.0.0.1:8000/) shows service health, stock, recent orders, breaker state, observations, and an interactive experiment runbook.
- [Interactive API reference](http://127.0.0.1:8000/api/docs) shows endpoint contracts and lets you inspect response status, headers, body and timing.
- [Implementation audit](docs/qualification.md) maps the directive to changes, checks and limitations.

```powershell
docker compose up -d --build --wait
./scripts/demo.ps1 -Mode Preflight
./scripts/demo.ps1 -Prepared -Mode Quick
./scripts/demo.ps1 -Prepared -Mode Evidence -EvidencePath ./tradelab-evidence.json
```

Quick uses five units and rehearses success, duplication, outage and replay. Full adds the ambiguous timeout experiment and uses seven units. Evidence runs Full and saves the observed results. The automation recreates services with lab defaults, retains the volumes and restores Inventory after controlled faults. Use a separate Compose project and unused host ports to protect an existing demonstration stack.

Start with [Windows troubleshooting](docs/maintenance.md#windows-troubleshooting) if a published port is unreachable. For offline teaching, build the images before disconnecting and use `docker compose up -d --no-build --wait`.

## Architecture teaching material

Open the [offline architecture guide](http://127.0.0.1:8000/architecture) from the dashboard. Its decision matrix compares a modular monolith, SOA and the implemented microservices. The diagrams explain service ownership, transaction boundaries, failure and reconciliation.

Run `./scripts/demo.ps1 -Prepared -Mode Quick` after startup and preflight to keep builds outside the timed lecture. See the [Windows runbook](docs/demo.md) for the complete sequence and stock assertions.

## Workspace guide

![TradeLab v1.2 overview in Edge showing live synthetic lab data](docs/screenshots/overview.png)

| Workspace | Use |
| --- | --- |
| [Overview](http://127.0.0.1:8000/) | Observed health, order state, dependency policy, stock and activity |
| [Architecture](http://127.0.0.1:8000/architecture) | Compare architectural styles, business boundaries, consistency and decisions |
| [Service topology](http://127.0.0.1:8000/topology) | Inspect the two deployments and their data stores |
| [Transaction explorer](http://127.0.0.1:8000/transactions) | Create, retrieve, replay or conflict an order |
| [Resilience laboratory](http://127.0.0.1:8000/resilience) | Twelve experiments and controlled PowerShell procedures |
| [Observability](http://127.0.0.1:8000/observability) | Filter real events and follow a correlated timeline |
| [API explorer](http://127.0.0.1:8000/api/docs) | Run a request and inspect its status, body, timings and headers |
| [Testing and evidence](http://127.0.0.1:8000/evidence) | Export this tab’s observations or review the recorded rehearsal |

Use the header to choose a theme or enable Presentation mode. Presentation adds shortcuts in teaching order and enlarges the working content. Theme and presentation preferences remain local. Each tab collects a bounded stock and experiment history. A service restart can clear process-local observations.

Tabler, fonts, Chart.js, icons and application modules are vendored. Python and Compose can start the prepared app without a frontend package manager. See [asset maintenance](docs/maintenance.md#v12-web-source-and-assets), [browser qualification](docs/qualification.md), and the [presentation runbook](docs/demo.md).

## Three learning paths

| Path | Start here |
| --- | --- |
| Manual source and terminal walkthrough | [Lecture integration](docs/lecture-integration.md) |
| Repeatable PowerShell experiments | [Automated demonstration](docs/demo.md) |
| Step-by-step browser experiments | [Guided Demonstration](docs/dashboard-demo.md) |

To enable browser-controlled outages and configuration changes, start Docker Desktop or a local Docker Engine, then run this from the repository:

```powershell
python scripts/lab.py
```

The launcher starts a separate Compose project with its own persistent volumes and opens a private, loopback-only operator link. The normal site at port 8000, the eight original workspaces and the PowerShell path remain independently usable. Stop the launcher with Ctrl+C after using **Restore defaults**. Browser experiments do not delete orders or reset stock.
