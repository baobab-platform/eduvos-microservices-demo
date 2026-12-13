"""Run against a disposable Compose project with default resilience settings."""
import argparse
import os
from uuid import uuid4

from test_integration import call

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--allow-existing-stock", action="store_true",
                    help="Measure relative to the current stock of a disposable project")
args = parser.parse_args()

orders = "http://127.0.0.1:" + os.getenv("ORDERS_HOST_PORT", "8000")
inventory = "http://127.0.0.1:" + os.getenv("INVENTORY_HOST_PORT", "8001")
payload = {"sku": "COFFEE", "quantity": 2}
assert call(orders, "/health")[0] == 200
assert call(inventory, "/health")[0] == 200
before = call(inventory, "/stock/COFFEE")[1]["available"]
assert before >= 2, "The disposable lab needs at least two units"
assert args.allow_existing_stock or before == 100, "Use fresh disposable volumes"
path = "/orders/compose-smoke-" + uuid4().hex
for _ in range(2):
    status, body, _ = call(orders, path, payload)
    assert status == 200 and body["status"] == "CONFIRMED"
assert call(inventory, "/stock/COFFEE")[1]["available"] == before - 2
print(f"Compose smoke passed: stock {before} -> {before - 2} after an order and replay")
