# Interview runbook — approximately four minutes, after preflight

The lecture remains centred on Baobab; TradeLab is a small supporting experiment. Pre-build and start containers before screen sharing. Run automated tests and this sequence at least once; timing is a target, not a measured guarantee. Use new order IDs; the PowerShell script generates unique IDs and preserves durable volumes. Commands below assume a POSIX shell (macOS/Linux/Git Bash); on PowerShell use `curl.exe` and adapt environment assignment.

## 0. Preflight (not during the lecture)

```sh
docker compose up -d --build --wait
python -m unittest discover -s tests -v
docker compose ps
```

Open [http://localhost:8000](http://localhost:8000) to show live health, stock, order lifecycle and breaker state. Run the repeatable Windows experiment with `./scripts/demo.ps1`; it does not erase volumes and restores Inventory even if a check fails. The latency/timeout experiment below remains a separate manual activity because it recreates services with changed environment settings.

## 1. Normal communication (45 seconds)

```sh
curl -i -X POST http://localhost:8000/orders/normal \
  -H 'Content-Type: application/json' -d '{"sku":"COFFEE","quantity":2}'
curl http://localhost:8001/stock/COFFEE
```

Expect 200, CONFIRMED, stock 98. Show the two independent containers and discuss why a local database transaction cannot include a remote API call. Open `docs/openapi.yaml` to show the contract.

## 2. Service outage (45 seconds)

```sh
docker compose stop inventory
curl -i -X POST http://localhost:8000/orders/outage \
  -H 'Content-Type: application/json' -d '{"sku":"COFFEE","quantity":3}'
curl http://localhost:8000/health
```

Expect 202 PENDING and healthy Orders. Ask: should a system promise a reservation when its authoritative service is unavailable?

## 3. Recovery and replay (45 seconds)

```sh
docker compose up -d --wait inventory
curl -i -X POST http://localhost:8000/orders/outage \
  -H 'Content-Type: application/json' -d '{"sku":"COFFEE","quantity":3}'
curl http://localhost:8001/stock/COFFEE
```

Expect confirmed, stock 95. Repeat the same POST: stock remains 95. If multiple exhausted calls opened the breaker, wait at least three seconds before replay.

## 4. Meaningful live configuration change (90 seconds)

```sh
RESPONSE_DELAY_SECONDS=1 docker compose up -d --wait inventory
curl -i -X POST http://localhost:8000/orders/ambiguous \
  -H 'Content-Type: application/json' -d '{"sku":"COFFEE","quantity":2}'
curl http://localhost:8001/stock/COFFEE
```

Expect 202, yet stock 94: reservation committed before the response timeout. Change the actual Orders dependency timeout to allow the slow response:

```sh
DEPENDENCY_TIMEOUT_SECONDS=2 docker compose up -d --wait orders
curl -i -X POST http://localhost:8000/orders/ambiguous \
  -H 'Content-Type: application/json' -d '{"sku":"COFFEE","quantity":2}'
curl http://localhost:8001/stock/COFFEE
```

Expect CONFIRMED, stock still 94. The configuration recreates Orders without erasing its durable volume. Increasing a timeout is not always the correct policy; it can consume resources and propagate latency. Show correlated JSON logs:

```sh
docker compose logs --tail=15 orders inventory
```

## 5. Restore and finish

```sh
docker compose up -d --wait orders inventory  # restore default environment (unless .env or shell overrides exist)
docker compose down
```

## Fallback

Run native services using the README commands without Docker or network. The integration tests also need only Python and loopback networking. For a presentation-only fallback, retain your own successful test output and screenshots after rehearsal; do not describe the predicted results as measured evidence. Do not share confidential data or unrelated Baobab source. The submitted application is independent educational code.
