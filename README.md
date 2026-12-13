# TradeLab | Eduvos microservices architecture laboratory

A standalone, dependency-free educational application for the postgraduate seminar **From Monolithic Applications to Distributed Systems: Designing, Implementing and Testing Resilient Microservices Architectures**. It illustrates selected principles from the Baobab enterprise case study without containing or depending on proprietary Baobab source, infrastructure, credentials or customer data.

## Start here

Requirements: Docker Engine/Desktop and Compose v2, or Python 3.13 for the native alternative. Ports 8000 and 8001 must be free. All data is synthetic. No cloud account, API key, package installation or private registry is needed. The first Docker build needs access to the public Python base image.

```sh
docker compose up --build -d --wait
```

Open the browser dashboard at [http://localhost:8000](http://localhost:8000). It is served by Orders on the existing loopback-only port; the dashboard snapshot is read-only, and order actions use the same API as the CLI demo. For the automated Windows demonstration, run `./scripts/demo.ps1` in PowerShell from the repository. It uses unique IDs, retains the existing volumes and restores Inventory after the outage experiment.

```sh
curl http://localhost:8001/stock/COFFEE
curl -i -X POST http://localhost:8000/orders/demo-1 \
  -H 'Content-Type: application/json' -d '{"sku":"COFFEE","quantity":2}'
curl http://localhost:8000/orders/demo-1
docker compose logs --tail=20 orders inventory
```

On a fresh database, stock starts at 100 units; the order confirms and stock becomes 98. Repeating the same POST does not reserve another two units. Use a new ID for a new order. A different payload with the same ID is refused (409).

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

## TradeLab v1.1 teaching tools

Prerequisites are Docker Desktop with Docker Compose and PowerShell. Python 3.13 or newer runs the native qualification suite. The application uses the Python standard library, local SQLite, and self-contained HTML and JavaScript.

- [Teaching dashboard](http://127.0.0.1:8000/) shows service health, stock, recent orders, breaker state, observations, and an interactive experiment runbook.
- [Interactive API reference](http://127.0.0.1:8000/api/docs) shows endpoint contracts and lets you inspect response status, headers, body and timing.
- [Implementation audit](docs/qualification.md) maps the directive to changes, checks and limitations.

```powershell
docker compose up -d --build --wait
./scripts/demo.ps1 -Mode Preflight
./scripts/demo.ps1 -Mode Quick
./scripts/demo.ps1 -Mode Evidence -EvidencePath ./tradelab-evidence.json
```

Quick uses five units and rehearses success, duplication, outage and replay. Full adds the ambiguous timeout experiment and uses seven units. Evidence runs Full and saves the observed results. The automation recreates services with lab defaults, retains the volumes and restores Inventory after controlled faults. Use a separate Compose project and unused host ports to protect an existing demonstration stack.

Start with [Windows troubleshooting](docs/maintenance.md#windows-troubleshooting) if a published port is unreachable. For offline teaching, build the images before disconnecting and use `docker compose up -d --no-build --wait`.
