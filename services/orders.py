"""Orders owns order lifecycle; Inventory owns stock. Replay reconciles ambiguity."""

import http.client
import json
import os
import threading
import time
import urllib.request
import urllib.error
from contextlib import closing
from pathlib import Path
from common import database, serve, validate_order, HTTPError, KEY, event, observations

DB = os.getenv("DB_PATH", "data/orders.sqlite")
INVENTORY = os.getenv("INVENTORY_URL", "http://127.0.0.1:8001")
TIMEOUT = float(os.getenv("DEPENDENCY_TIMEOUT_SECONDS", "0.35"))
RETRIES = int(os.getenv("DEPENDENCY_RETRIES", "1"))
FAILURE_THRESHOLD = 2
COOLDOWN = float(os.getenv("BREAKER_COOLDOWN_SECONDS", "3"))
if not (0.05 <= TIMEOUT <= 5 and 0 <= RETRIES <= 2 and 0.1 <= COOLDOWN <= 60):
    raise ValueError("Invalid resilience settings")
# One process-local breaker; a lock permits one half-open probe and serialises calls.
# Deliberate teaching trade-off: this limits throughput; not a production bulkhead.
lock = threading.Lock()
failures = 0
opened_until = 0.0
last_failure = None
resilience = {"failures": 0, "opened_until": 0.0, "last_failure": None}


def init():
    with closing(database(DB)) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, sku TEXT NOT NULL, quantity INTEGER NOT NULL, status TEXT NOT NULL)"
        )


def reserve(key, sku, qty, req):
    global failures, opened_until, last_failure, resilience
    if not lock.acquire(timeout=TIMEOUT):
        return None
    try:
        if time.monotonic() < opened_until:
            event(service="orders", event="circuit_open", trace_id=req.trace_id)
            return None
        probe = bool(opened_until)
        attempts = 1 if probe else RETRIES + 1
        if probe:
            event(service="orders", event="circuit_probe", operation_id=key, trace_id=req.trace_id)
        failure_category = None
        for attempt in range(attempts):
            try:
                request = urllib.request.Request(
                    f"{INVENTORY}/reservations/{key}",
                    data=json.dumps({"sku": sku, "quantity": qty}).encode(),
                    headers={
                        "Content-Type": "application/json",
                        "traceparent": req.traceparent,
                    },
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                    value = json.load(response)
                if not isinstance(value, dict) or value.get("reservation_id") != key or value.get("outcome") not in (
                    "RESERVED",
                    "REJECTED",
                ):
                    raise ValueError("Invalid response contract")
                failures, opened_until = 0, 0.0
                resilience = {"failures": 0, "opened_until": 0.0, "last_failure": last_failure}
                if probe:
                    event(service="orders", event="circuit_closed", operation_id=key, trace_id=req.trace_id)
                event(service="orders", event="reservation_outcome", operation_id=key,
                      trace_id=req.trace_id, attempt=attempt + 1, outcome=value["outcome"])
                return value["outcome"]
            except urllib.error.HTTPError as exc:
                exc.close()
                category = f"http_{exc.code}"
                if exc.code < 500:
                    event(
                        service="orders",
                        event="dependency_contract_refusal",
                        status=exc.code,
                        operation_id=key,
                        trace_id=req.trace_id,
                    )
                    if not probe:
                        return None
                    failure_category = category
                    break
            except (OSError, ValueError, http.client.HTTPException) as exc:
                reason = getattr(exc, "reason", exc)
                if isinstance(reason, TimeoutError):
                    category = "timeout"
                elif isinstance(reason, OSError):
                    category = "connection_failure"
                else:
                    category = "invalid_response"
            backoff = 0.05 * 2**attempt if attempt + 1 < attempts else 0
            failure_category = category
            event(
                service="orders",
                event="dependency_failure",
                attempt=attempt + 1,
                operation_id=key,
                category=category,
                backoff_seconds=backoff,
                trace_id=req.trace_id,
            )
            if backoff:
                time.sleep(backoff)
        failures += 1
        last_failure = failure_category
        if failures >= FAILURE_THRESHOLD or opened_until:
            opened_until = time.monotonic() + COOLDOWN
            event(service="orders", event="circuit_reopened" if probe else "circuit_opened",
                  operation_id=key, trace_id=req.trace_id, category=last_failure)
        resilience = {"failures": failures, "opened_until": opened_until, "last_failure": last_failure}
        return None
    finally:
        lock.release()


def breaker_status():
    breaker_snapshot = resilience
    deadline = breaker_snapshot["opened_until"]
    now = time.monotonic()
    breaker = (
        "CLOSED"
        if not deadline
        else ("OPEN" if now < deadline else "HALF_OPEN")
    )
    return {
        "timeout_seconds": TIMEOUT,
        "retries": RETRIES,
        "breaker": breaker,
        "breaker_remaining_seconds": round(max(0, deadline - now), 2),
        "failure_count": breaker_snapshot["failures"],
        "failure_threshold": FAILURE_THRESHOLD,
        "cooldown_seconds": COOLDOWN,
        "last_failure": breaker_snapshot["last_failure"],
        "max_attempts": RETRIES + 1,
    }


def dashboard_snapshot():
    timeout = max(0.1, min(TIMEOUT, 0.5))

    def inventory_get(path):
        try:
            with urllib.request.urlopen(
                f"{INVENTORY}{path}", timeout=timeout
            ) as response:
                value = json.load(response)
                return value if isinstance(value, dict) else None
        except urllib.error.HTTPError as exc:
            exc.close()
            return None
        except (OSError, ValueError, http.client.HTTPException):
            return None

    inventory_health = inventory_get("/health")
    inventory_up = bool(inventory_health and inventory_health.get("status") == "up")
    inventory_observations = inventory_get("/observations") if inventory_up else None
    stock = (inventory_get("/stock/COFFEE") or {}).get("available") if inventory_up else None
    with closing(database(DB)) as db:
        db.execute("BEGIN")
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
    return {
        "services": {
            "orders": "UP",
            "inventory": "UP" if inventory_up else "DOWN",
        },
        "stock": stock if type(stock) is int and stock >= 0 else None,
        "orders_list": orders,
        "observations": {"orders": observations(), "inventory": inventory_observations},
        "order_counts": {
            "confirmed": order_counts.get("CONFIRMED", 0),
            "pending": order_counts.get("PENDING", 0),
            "rejected": order_counts.get("REJECTED", 0),
        },
        "resilience": breaker_status(),
    }


def app(req):
    if req.command == "GET" and req.path == "/":
        return 200, Path(__file__).with_name("dashboard.html").read_bytes()
    if req.command == "GET" and req.path == "/api/resilience":
        return 200, breaker_status()
    if req.command == "GET" and req.path == "/architecture":
        return 200, Path(__file__).with_name("architecture.html").read_bytes()
    if req.command == "GET" and req.path == "/api/docs":
        return 200, Path(__file__).with_name("api.html").read_bytes()
    if req.command == "GET" and req.path in ("/api/inventory/health", "/api/inventory/stock/COFFEE"):
        path = req.path.removeprefix("/api/inventory")
        request = urllib.request.Request(
            INVENTORY + path, headers={"traceparent": req.traceparent}
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                value = json.load(response)
                if isinstance(value, dict):
                    return response.status, value
        except urllib.error.HTTPError as exc:
            with exc:
                if exc.code == 404:
                    raise HTTPError(404, "Unknown SKU")
        except (OSError, ValueError, http.client.HTTPException):
            pass
        raise HTTPError(503, "Inventory observation is unavailable")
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
                status = "CONFIRMED" if outcome == "RESERVED" else "REJECTED"
                updated = db.execute(
                    "UPDATE orders SET status=? WHERE id=? AND status='PENDING'", (status, key)
                ).rowcount
                if updated:
                    event(service="orders", event="order_transition", operation_id=key,
                          trace_id=req.trace_id, span_id=req.span_id, state=status)
        row = db.execute("SELECT * FROM orders WHERE id=?", (key,)).fetchone()
        return (202 if row["status"] == "PENDING" else 200), dict(row)


if __name__ == "__main__":
    init()
    serve("orders", int(os.getenv("PORT", "8000")), app)
