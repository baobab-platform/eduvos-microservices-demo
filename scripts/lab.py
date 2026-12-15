"""Optional host-only controller for the isolated, browser-driven TradeLab."""
import argparse
from decimal import Decimal
from hashlib import sha256
from hmac import compare_digest
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import threading
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "tradelab-guided-" + sha256(str(ROOT).encode()).hexdigest()[:10]
STATE = ROOT / "data" / (PROJECT + ".recovery")
PORT, ORDERS_PORT, INVENTORY_PORT = 18190, 18192, 18193
HOST = f"127.0.0.1:{PORT}"
ORIGIN = f"http://{HOST}"
PAGES = frozenset(("/", "/architecture", "/topology", "/transactions", "/resilience", "/observability",
                   "/api/docs", "/evidence", "/guided-demo", "/health", "/observations", "/openapi.yaml",
                   "/api/dashboard", "/api/resilience", "/api/inventory/health", "/api/inventory/stock/COFFEE"))
ORDER = re.compile(r"/orders/[A-Za-z0-9_-]{1,80}")
ASSET = re.compile(r"/assets/[a-z0-9][a-z0-9-]*\.[a-z0-9]+")
DELAY_SETTING = re.compile(r"RESPONSE_DELAY_SECONDS=(\d+(?:\.\d+)?)")
RESPONSE_HEADERS = frozenset(("content-type", "content-security-policy", "x-content-type-options", "x-trace-id"))


class Rejected(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def local_environment():
    return {key: value for key, value in os.environ.items()
            if not key.upper().startswith(("COMPOSE_", "DOCKER_"))}


class Lab:
    def __init__(self, state=STATE):
        self.state = state
        self.lock = threading.Lock()
        self.token = secrets.token_urlsafe(32)

    def run(self, args, delay=0, timeout=80):
        env = local_environment()
        env.update(COMPOSE_DISABLE_ENV_FILE="1", ORDERS_HOST_PORT=str(ORDERS_PORT),
                   INVENTORY_HOST_PORT=str(INVENTORY_PORT), DEPENDENCY_TIMEOUT_SECONDS="0.35",
                   RESPONSE_DELAY_SECONDS=str(delay))
        result = subprocess.run(
            ["docker", "compose", "--project-name", PROJECT, "--project-directory", str(ROOT),
             "--file", str(ROOT / "compose.yaml"), *args],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout, check=False,
        )
        if result.returncode:
            # Do not return daemon diagnostics, environment or host paths to a browser.
            print(result.stderr.strip(), flush=True)
            raise Rejected(503, f"Compose {args[0]} failed (exit {result.returncode}). Check the launcher and use Restore defaults.")
        return result.stdout

    def status(self):
        raw = self.run(["ps", "--all", "--format", "json"], timeout=28).strip()
        records = [] if not raw else json.loads(raw) if raw.startswith("[") else [
            json.loads(line) for line in raw.splitlines()
        ]
        services = {name: {"state": "absent", "health": None} for name in ("orders", "inventory")}
        inventory_id = ""
        for record in records:
            name = record.get("Service")
            if name in services:
                services[name] = {"state": record.get("State"), "health": record.get("Health") or None}
            if name == "inventory":
                inventory_id = record.get("ID") or ""
        delay = None
        if re.fullmatch(r"[a-f0-9]{12,64}", inventory_id):
            result = subprocess.run(
                ["docker", "inspect", "--format", "{{json .Config.Env}}", inventory_id],
                cwd=ROOT, env=local_environment(), capture_output=True, text=True, timeout=23, check=False,
            )
            if result.returncode == 0:
                for setting in json.loads(result.stdout):
                    match = DELAY_SETTING.fullmatch(setting)
                    if match:
                        delay = float(match[1])
        return {"available": True, "project": PROJECT, "services": services,
                "response_delay": delay, "restoration_required": self.state.exists()}

    def mark(self):
        self.state.parent.mkdir(parents=True, exist_ok=True)
        temp = self.state.with_suffix(".pending")
        temp.write_text("Inventory may require restoration to delay 0.\n", encoding="utf-8")
        temp.replace(self.state)

    def action(self, payload):
        if not isinstance(payload, dict):
            raise Rejected(400, "Expected an action object.")
        action = payload.get("action")
        choices = ("stop-inventory", "restore-defaults", "set-delay", "restart-orders")
        if not isinstance(action, str) or action not in choices:
            raise Rejected(400, "Unknown laboratory action.")
        delay = payload.get("seconds", 0)
        if (set(payload) != ({"action", "seconds"} if action == "set-delay" else {"action"})
                or type(delay) not in (int, float)
                or not 0 <= delay <= 2
                or Decimal(str(delay)) % Decimal("0.5")):
            raise Rejected(400, "Delay must be 0–2 seconds in steps of 0.5. No additional parameters are accepted.")
        if not self.lock.acquire(blocking=False):
            raise Rejected(409, "A lifecycle operation is running. Wait before trying again.")
        try:
            self.mark()
            if action == "stop-inventory":
                self.run(["stop", "inventory"])
            elif action == "restart-orders":
                self.run(["restart", "orders"])
                self.run(["up", "--detach", "--no-build", "--no-deps", "--wait", "--wait-timeout", "55", "orders"])
            else:
                self.run(["up", "--detach", "--no-build", "--no-deps", "--force-recreate", "--wait",
                          "--wait-timeout", "55", "inventory"], delay=delay)
            observed = self.status()
            state = observed["services"]["inventory"]["state"]
            if (action == "stop-inventory" and state not in ("exited", "stopped")
                    or action in ("set-delay", "restore-defaults")
                    and (state != "running" or observed["response_delay"] != delay)
                    or action == "restart-orders" and observed["services"]["orders"]["state"] != "running"):
                raise Rejected(503, "The requested change could not be verified. Restore defaults when safe.")
            if state == "running" and observed["response_delay"] == 0:
                self.state.unlink(missing_ok=True)
                observed["restoration_required"] = False
            return observed
        finally:
            self.lock.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, value):
        data = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        raw = self.headers.get("Content-Length", "")
        if self.headers.get("Transfer-Encoding") or not re.fullmatch(r"[0-9]{1,4}", raw) or not 0 < int(raw) <= 4096:
            raise Rejected(400, "Expected a bounded JSON request body.")
        if self.headers.get_content_type() != "application/json":
            raise Rejected(415, "Expected application/json.")
        return self.rfile.read(int(raw))

    def authenticate(self):
        given = self.headers.get("X-TradeLab-Token", "")
        if not given.isascii() or not compare_digest(given, self.server.lab.token):
            raise Rejected(401, "Start the interactive launcher and open its private browser link.")

    def proxy(self, path):
        valid = ORDER.fullmatch(path)
        if self.command == "GET" and not (valid or ASSET.fullmatch(path) or path in PAGES) or self.command == "POST" and not valid:
            raise Rejected(404, "Unknown local route.")
        headers = {}
        if trace := self.headers.get("traceparent"):
            headers["traceparent"] = trace
        body = None
        if self.command == "POST":
            headers.update({"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{ORDERS_PORT}"})
            body = self.body()
        connection = http.client.HTTPConnection("127.0.0.1", ORDERS_PORT, timeout=32)
        try:
            connection.request(self.command, path, body, headers)
            upstream = connection.getresponse()
            data = upstream.read()
            self.send_response(upstream.status)
            for key, value in upstream.getheaders():
                if key.lower() in RESPONSE_HEADERS:
                    self.send_header(key, value)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        finally:
            connection.close()

    def dispatch(self):
        self.connection.settimeout(8)
        try:
            if self.headers.get_all("Host") != [HOST]:
                raise Rejected(403, "Unexpected local host.")
            origin = self.headers.get_all("Origin")
            if origin not in (None, [ORIGIN]) or (self.command == "POST" and origin != [ORIGIN]):
                raise Rejected(403, "Cross-origin requests are disabled.")
            path = self.path.split("?", 1)[0]
            if path == "/lab/recovery" and self.command == "GET":
                data = (ROOT / "scripts" / "lab-recovery.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            elif path == "/lab/recovery.js" and self.command == "GET":
                data = (ROOT / "scripts" / "lab-recovery.js").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/javascript; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            elif path == "/lab/status" and self.command == "GET":
                self.authenticate()
                self.reply(200, self.server.lab.status())
            elif path == "/lab/action" and self.command == "POST":
                self.authenticate()
                self.reply(200, self.server.lab.action(json.loads(self.body())))
            else:
                self.proxy(path)
        except (ConnectionResetError, BrokenPipeError):
            pass
        except Rejected as error:
            self.reply(error.status, {"error": str(error)})
        except (json.JSONDecodeError, UnicodeError):
            self.reply(400, {"error": "Invalid JSON request."})
        except (subprocess.TimeoutExpired, TimeoutError, OSError, http.client.HTTPException):
            self.reply(503, {"error": "Local service or Docker operation unavailable. Check the launcher or open /lab/recovery."})

    do_GET = dispatch
    do_POST = dispatch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-build", action="store_true", help="Use previously built local images.")
    parser.add_argument("--no-browser", action="store_true", help="Print the private launch URL only.")
    options = parser.parse_args()
    context = subprocess.check_output(
        ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
        env=local_environment(), text=True, timeout=15,
    ).strip()
    if not context.startswith(("npipe://", "unix://")):
        parser.error("Interactive mode requires a local Docker socket context.")
    lab = Lab()
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        server.lab = lab
        lab.run(["up", "--detach", "--build" if not options.no_build else "--no-build",
                 "--wait", "--wait-timeout", "75"], timeout=240)
        lab.state.unlink(missing_ok=True)
        url = ORIGIN + "/guided-demo#operator=" + lab.token
        print("Open this private operator URL in your browser:\n" + url, flush=True)
        if not options.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if lab.state.exists():
                try:
                    # Wait for any action whose browser client disconnected.
                    with lab.lock:
                        pass
                    lab.action({"action": "restore-defaults"})
                except (Rejected, OSError, subprocess.TimeoutExpired) as error:
                    print(f"Restoration remains pending; restart this launcher: {error}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (Rejected, OSError, subprocess.SubprocessError) as error:
        raise SystemExit(f"TradeLab launcher could not start: {error}") from error
