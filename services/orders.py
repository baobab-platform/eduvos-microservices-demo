"""Orders owns order lifecycle; Inventory owns stock. Replay reconciles ambiguity."""

import json
import os
import threading
import time
import urllib.request
import urllib.error
from contextlib import closing
from pathlib import Path
from common import database, serve, validate_order, HTTPError, KEY, event

DB = os.getenv("DB_PATH", "data/orders.sqlite")
INVENTORY = os.getenv("INVENTORY_URL", "http://127.0.0.1:8001")
TIMEOUT = float(os.getenv("DEPENDENCY_TIMEOUT_SECONDS", "0.35"))
RETRIES = int(os.getenv("DEPENDENCY_RETRIES", "1"))
COOLDOWN = float(os.getenv("BREAKER_COOLDOWN_SECONDS", "3"))
if not (0.05 <= TIMEOUT <= 5 and 0 <= RETRIES <= 2 and 0.1 <= COOLDOWN <= 60):
    raise ValueError("Invalid resilience settings")
# One process-local breaker; a lock permits one half-open probe and serialises calls.
# Deliberate teaching trade-off: this limits throughput; not a production bulkhead.
lock = threading.Lock()
failures = 0
opened_until = 0.0


def init():
    with closing(database(DB)) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, sku TEXT NOT NULL, quantity INTEGER NOT NULL, status TEXT NOT NULL)"
        )


def reserve(key, sku, qty, req):
    global failures, opened_until
    if not lock.acquire(timeout=TIMEOUT):
        return None
    try:
        if time.monotonic() < opened_until:
            event(service="orders", event="circuit_open", trace_id=req.trace_id)
            return None
        for attempt in range(RETRIES + 1):
            try:
                request = urllib.request.Request(
                    f"{INVENTORY}/reservations/{key}",
                    data=json.dumps({"sku": sku, "quantity": qty}).encode(),
                    headers={
                        "Content-Type": "application/json",
                        "traceparent": f"00-{req.trace_id}-{req.span_id}-01",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                    value = json.load(response)
                if value.get("reservation_id") != key or value.get("outcome") not in (
                    "RESERVED",
                    "REJECTED",
                ):
                    raise ValueError("Invalid response contract")
                failures, opened_until = 0, 0.0
                return value["outcome"]
            except urllib.error.HTTPError as exc:
                if exc.code < 500:
                    event(
                        service="orders",
                        event="dependency_contract_refusal",
                        status=exc.code,
                        trace_id=req.trace_id,
                    )
                    return None
            except (OSError, ValueError):
                pass
            event(
                service="orders",
                event="dependency_failure",
                attempt=attempt + 1,
                trace_id=req.trace_id,
            )
            if attempt < RETRIES:
                time.sleep(0.05 * 2**attempt)
        failures += 1
        if failures >= 2 or opened_until:
            opened_until = time.monotonic() + COOLDOWN
        return None
    finally:
        lock.release()


def dashboard_snapshot():
    timeout = max(0.1, min(TIMEOUT, 0.5))

    def inventory_get(path):
        try:
            with urllib.request.urlopen(
                f"{INVENTORY}{path}", timeout=timeout
            ) as response:
                return json.load(response)
        except (OSError, ValueError):
            return None

    inventory_health = inventory_get("/health")
    stock = inventory_get("/stock/COFFEE")
    with closing(database(DB)) as db:
        orders = [
            dict(row)
            for row in db.execute(
                "SELECT id, sku, quantity, status FROM orders ORDER BY rowid DESC LIMIT 50"
            )
        ]
        order_counts = {
            row["status"]: row["count"]
            for row in db.execute(
                "SELECT status, COUNT(*) AS count FROM orders GROUP BY status"
            )
        }
    now = time.monotonic()
    breaker = (
        "CLOSED"
        if not opened_until
        else ("OPEN" if now < opened_until else "HALF_OPEN")
    )
    return {
        "services": {
            "orders": "UP",
            "inventory": (
                "UP"
                if inventory_health and inventory_health.get("status") == "up"
                else "DOWN"
            ),
        },
        "stock": stock.get("available") if stock else None,
        "orders_list": orders,
        "order_counts": {
            "confirmed": order_counts.get("CONFIRMED", 0),
            "pending": order_counts.get("PENDING", 0),
            "rejected": order_counts.get("REJECTED", 0),
        },
        "resilience": {
            "timeout_seconds": TIMEOUT,
            "retries": RETRIES,
            "breaker": breaker,
            "breaker_remaining_seconds": round(max(0, opened_until - now), 2),
        },
    }


def app(req):
    if req.command == "GET" and req.path == "/":
        return 200, Path(__file__).with_name("dashboard.html").read_bytes()
    if req.command == "GET" and req.path == "/api/dashboard":
        return 200, dashboard_snapshot()
    if req.command == "GET" and req.path == "/health":
        return 200, {"status": "up"}
    if not req.path.startswith("/orders/"):
        raise HTTPError(404, "Unknown endpoint")
    key = req.path[len("/orders/") :]
    if not KEY.fullmatch(key):
        raise HTTPError(400, "Invalid order ID")
    with closing(database(DB)) as db:
        if req.command == "GET":
            row = db.execute("SELECT * FROM orders WHERE id=?", (key,)).fetchone()
            if not row:
                raise HTTPError(404, "Unknown order")
            return 200, dict(row)
        if req.command != "POST":
            raise HTTPError(405, "Method not supported")
        sku, qty = validate_order(req.read_json())
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "INSERT OR IGNORE INTO orders VALUES (?,?,?,?)", (key, sku, qty, "PENDING")
        )
        row = db.execute("SELECT * FROM orders WHERE id=?", (key,)).fetchone()
        if (row["sku"], row["quantity"]) != (sku, qty):
            raise HTTPError(409, "Order ID conflicts with existing request")
        db.commit()
        if row["status"] == "PENDING":
            outcome = reserve(key, sku, qty, req)
            if outcome:
                db.execute(
                    "UPDATE orders SET status=? WHERE id=? AND status='PENDING'",
                    ("CONFIRMED" if outcome == "RESERVED" else "REJECTED", key),
                )
        row = db.execute("SELECT * FROM orders WHERE id=?", (key,)).fetchone()
        return (202 if row["status"] == "PENDING" else 200), dict(row)


if __name__ == "__main__":
    init()
    serve("orders", int(os.getenv("PORT", "8000")), app)
