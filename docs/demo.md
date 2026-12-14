# Four-minute interview runbook

## Preflight before sharing the screen

Use an isolated Compose project for rehearsal or use an existing lab stack with default settings and at least seven units. Keep other users from changing stock during measurements. Start and check both services in Windows PowerShell.

```powershell
docker compose up -d --build --wait
./scripts/demo.ps1 -Mode Preflight
python -m unittest discover -s tests -v
```

Open the [live dashboard](http://127.0.0.1:8000/), [architecture guide](http://127.0.0.1:8000/architecture), and [API explorer](http://127.0.0.1:8000/api/docs). The runner generates unique operation IDs and asserts changes relative to starting stock. The prepared path assumes the running project uses the lab defaults, with the Orders timeout at 350 ms and Inventory delay at zero.

## Timed procedure

| Time | Activity | Observation |
| --- | --- | --- |
| 00:00–00:30 | Show the topology and two service-owned stores | Compare the implemented design with the modular monolith. |
| 00:30–01:30 | Submit a fresh two-unit order, then replay it with the same ID and payload | Stock moves from baseline S to S−2 and remains there on replay. |
| 01:30–02:30 | Stop Inventory, submit a fresh three-unit order, then restore and replay | Orders stays up. HTTP 202 becomes CONFIRMED after replay and stock becomes S−5. |
| 02:30–03:30 | Show controlled latency and replay, or use recorded evidence if recreation is slow | Stock becomes S−7 even while the request remains pending. Replay confirms with stock unchanged. |
| 03:30–04:00 | Follow the trace and discuss the architectural cost | Local commits preserve invariants. The client initiates distributed recovery. |

Run the entire experiment off a prepared stack and capture actual observations for rehearsal or offline delivery.

```powershell
./scripts/demo.ps1 -Prepared -Mode Evidence -EvidencePath ./tradelab-evidence.json
```

Use `-Prepared -Mode Quick` for the success, replay, outage and recovery subset. Use `-Prepared -Mode Full` to include the latency experiment without exporting JSON. Each mode creates fresh IDs and retains volumes.

## Controlled latency on Windows

The Full and Evidence modes set `$env:RESPONSE_DELAY_SECONDS = '1.5'` and run `docker compose up -d --force-recreate --wait inventory`. The runner submits a fresh two-unit order and verifies HTTP 202, PENDING, and stock S−7. Inventory really commits before delaying its response. The runner sets the delay to zero, recreates Inventory again and replays with the original identifier and payload. Confirmation occurs without another stock deduction. The runner restores Inventory in its cleanup path and restores the shell environment.

With a fresh stock of 100, the baseline, first order, replay, recovered order, delayed order and final replay read **100 → 98 → 98 → 95 → 93 → 93**. These numbers are an example for a fresh store. The runner measures the actual starting balance. Inspect related operations with the dashboard trace filter or `docker compose logs --tail=40 orders inventory`.

## Fallback and cleanup

Use the [recorded Windows observations](qualification.md#recorded-qualification--13-december-2026) if Teams timing or local Docker responsiveness interrupts the demonstration. The older observed cold run took 235.9 seconds, leaving little narration time. Present the fault and recovery from a prepared stack and reserve the evidence for the latency section when needed. Stop a lab with `docker compose down` to preserve its volumes.

## v1.2 presentation navigation

Select Presentation in the header. Open Architecture to compare the alternatives, then Service topology to show the two service authorities. Use Transaction Explorer to submit two units, replay the exact request and show the unchanged stock. In Resilience Laboratory, open EXP-05 and use the host-side stop command while the live topology and Orders workspace remain visible. Restore Inventory and replay the pending ID. Use the recorded timeout table in Testing and evidence if another recreation would interrupt the presentation. Browser-side session evidence can be exported from that workspace.
