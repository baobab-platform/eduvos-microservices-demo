"""Real process / HTTP / SQLite tests; no mocked dependency."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def call(base, path, data=None):
    req = urllib.request.Request(
        base + path,
        data=None if data is None else json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status, json.load(r), r.headers["X-Trace-Id"]
    except urllib.error.HTTPError as r:
        return r.code, json.load(r), r.headers["X-Trace-Id"]


class Integration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ports = {name: port() for name in ("orders", "inventory")}
        self.urls = {n: f"http://127.0.0.1:{p}" for n, p in self.ports.items()}
        self.procs = {}
        self.addCleanup(self.stop_all)
        self.start("inventory")
        self.start("orders")

    def start(self, name, **overrides):
        env = {
            **os.environ,
            "PORT": str(self.ports[name]),
            "DB_PATH": str(Path(self.tmp.name) / (name + ".sqlite")),
            "INVENTORY_URL": self.urls["inventory"],
            "DEPENDENCY_TIMEOUT_SECONDS": "0.15",
            "DEPENDENCY_RETRIES": "1",
            "BREAKER_COOLDOWN_SECONDS": "0.5",
            "RESPONSE_DELAY_SECONDS": "0",
            **overrides,
        }
        log = open(Path(self.tmp.name) / (name + ".log"), "a")
        self.addCleanup(log.close)
        self.procs[name] = subprocess.Popen(
            [sys.executable, str(ROOT / "services" / f"{name}.py")],
            env=env,
            stdout=log,
            stderr=log,
        )
        for _ in range(100):
            try:
                if call(self.urls[name], "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail(f"{name} did not start")

    def stop(self, name):
        p = self.procs.pop(name, None)
        if p:
            p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()

    def stop_all(self):
        for name in list(self.procs):
            self.stop(name)

    def order(self, key, qty=2):
        return call(
            self.urls["orders"], "/orders/" + key, {"sku": "COFFEE", "quantity": qty}
        )

    def stock(self):
        return call(self.urls["inventory"], "/stock/COFFEE")[1]["available"]

    def test_success_replay_conflict_and_rejection(self):
        code, body, trace = self.order("a")
        self.assertEqual((code, body["status"]), (200, "CONFIRMED"))
        self.assertEqual(self.order("a")[1]["status"], "CONFIRMED")
        self.assertEqual(self.stock(), 98)
        self.assertEqual(self.order("a", 3)[0], 409)
        self.assertEqual(self.order("b", 100)[1]["status"], "REJECTED")
        self.assertEqual(self.stock(), 98)
        self.assertIn(trace, (Path(self.tmp.name) / "inventory.log").read_text())

    def test_outage_breaker_and_recovery(self):
        self.stop("inventory")
        self.assertEqual(self.order("a")[0], 202)
        self.assertEqual(self.order("b")[0], 202)
        self.assertEqual(self.order("c")[0], 202)
        self.assertIn("circuit_open", (Path(self.tmp.name) / "orders.log").read_text())
        self.assertEqual(call(self.urls["orders"], "/health")[0], 200)
        self.start("inventory")
        time.sleep(0.6)
        self.assertEqual(self.order("a")[1]["status"], "CONFIRMED")
        self.assertEqual(self.stock(), 98)

    def test_ambiguous_post_commit_timeout(self):
        self.stop("inventory")
        self.start("inventory", RESPONSE_DELAY_SECONDS="0.5")
        self.assertEqual(self.order("lost")[0], 202)
        self.assertEqual(self.stock(), 98)
        self.stop("inventory")
        self.start("inventory")
        self.assertEqual(self.order("lost")[1]["status"], "CONFIRMED")
        self.assertEqual(self.stock(), 98)

    def test_validation(self):
        self.assertEqual(
            call(self.urls["orders"], "/orders/a", {"sku": "COFFEE", "quantity": True})[
                0
            ],
            400,
        )
        self.assertEqual(call(self.urls["orders"], "/orders/a")[0], 404)

    def test_dashboard_and_live_snapshot(self):
        with urllib.request.urlopen(self.urls["orders"] + "/", timeout=2) as response:
            self.assertEqual(response.status, 200)
            self.assertIn("text/html", response.headers["Content-Type"])
            self.assertIn(b"TradeLab", response.read())
        status, snapshot, _ = call(self.urls["orders"], "/api/dashboard")
        self.assertEqual(status, 200)
        self.assertEqual(snapshot["services"], {"orders": "UP", "inventory": "UP"})
        self.assertEqual(snapshot["stock"], 100)
        self.assertEqual(snapshot["orders_list"], [])
        self.assertEqual(
            snapshot["order_counts"], {"confirmed": 0, "pending": 0, "rejected": 0}
        )
        self.assertEqual(snapshot["resilience"]["breaker"], "CLOSED")

    def test_dashboard_remains_available_during_inventory_outage(self):
        self.stop("inventory")
        status, snapshot, _ = call(self.urls["orders"], "/api/dashboard")
        self.assertEqual(status, 200)
        self.assertEqual(snapshot["services"], {"orders": "UP", "inventory": "DOWN"})
        self.assertIsNone(snapshot["stock"])
        self.assertEqual(call(self.urls["orders"], "/health")[0], 200)


if __name__ == "__main__":
    unittest.main()
