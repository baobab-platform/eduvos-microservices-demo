"""Inventory owns stock and reservation decisions. No access to Orders storage."""
import os
import time
from contextlib import closing
from common import database, serve, validate_order, HTTPError, KEY, event

DB = os.getenv('DB_PATH', 'data/inventory.sqlite')
DELAY = float(os.getenv('RESPONSE_DELAY_SECONDS', '0'))

if not 0 <= DELAY <= 10:
    raise ValueError("RESPONSE_DELAY_SECONDS must be between 0 and 10")


def init():
    with closing(database(DB)) as db:
        db.executescript('''CREATE TABLE IF NOT EXISTS stock(sku TEXT PRIMARY KEY, available INTEGER NOT NULL CHECK(available >= 0));
        CREATE TABLE IF NOT EXISTS reservations(id TEXT PRIMARY KEY, sku TEXT NOT NULL, quantity INTEGER NOT NULL, outcome TEXT NOT NULL);
        INSERT OR IGNORE INTO stock VALUES ('COFFEE', 100);''')


def app(req):
    if req.command == 'GET' and req.path == '/health':
        return 200, {'status': 'up'}
    if req.command == 'GET' and req.path.startswith('/stock/'):
        with closing(database(DB)) as db:
            row = db.execute('SELECT * FROM stock WHERE sku=?', (req.path[7:],)).fetchone()
            if row is None:
                raise HTTPError(404, 'Unknown SKU')
            return 200, dict(row)
    if req.command != 'POST' or not req.path.startswith('/reservations/'):
        raise HTTPError(404, 'Unknown endpoint')
    key = req.path[len('/reservations/'):]
    if not KEY.fullmatch(key):
        raise HTTPError(400, 'Invalid reservation ID')
    sku, qty = validate_order(req.read_json())
    with closing(database(DB)) as db:
        db.execute('BEGIN IMMEDIATE')
        old = db.execute('SELECT * FROM reservations WHERE id=?', (key,)).fetchone()
        if old:
            if (old['sku'], old['quantity']) != (sku, qty):
                raise HTTPError(409, 'Reservation ID conflicts with existing request')
            outcome = old['outcome']
        else:
            changed = db.execute('UPDATE stock SET available=available-? WHERE sku=? AND available>=?', (qty, sku, qty)).rowcount
            outcome = 'RESERVED' if changed else 'REJECTED'
            db.execute('INSERT INTO reservations VALUES (?,?,?,?)', (key, sku, qty, outcome))
        db.commit()
    event(service="inventory", event="reservation_committed", operation_id=key,
          trace_id=req.trace_id, span_id=req.span_id, outcome=outcome, replay=bool(old))
    # Deliberate post-commit latency: a timeout is not proof of rollback.
    time.sleep(DELAY)
    return 200, {'reservation_id': key, 'outcome': outcome}


if __name__ == '__main__':
    init()
    serve('inventory', int(os.getenv('PORT', '8001')), app)
