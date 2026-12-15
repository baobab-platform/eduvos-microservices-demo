"""Optional live Edge qualification. Requires the guided ports and local Docker."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:18190"


def run():
    launcher = subprocess.Popen(
        [sys.executable, "-B", str(ROOT / "scripts" / "lab.py"), "--no-browser"],
        cwd=ROOT, stdout=subprocess.PIPE, text=True,
    )
    token = None
    try:
        for line in launcher.stdout:
            if match := re.search(r"#operator=([A-Za-z0-9_-]{43})", line):
                token = match[1]
                break
        if not token:
            raise AssertionError("The local guided launcher failed to prepare.")
        with sync_playwright() as driver:
            browser = driver.chromium.launch(channel="msedge")
            page = browser.new_page(viewport={"width":1440,"height":900}, accept_downloads=True)
            page.set_default_timeout(30000)
            external, errors = [], []
            page.on("pageerror", lambda error: errors.append(str(error)))

            def gate(route):
                if route.request.url.startswith(BASE + "/"):
                    route.continue_()
                else:
                    external.append(route.request.url)
                    route.abort()

            page.route("**/*", gate)
            page.goto(BASE + "/guided-demo#operator=" + token)
            expect(page.locator("#controller-state")).to_contain_text("authorised", timeout=70000)
            assert "#operator=" not in page.url
            started = time.monotonic()

            def execute(name):
                button = page.get_by_role("button", name=name, exact=True)
                button.click()
                expect(button).to_be_enabled(timeout=110000)
                expect(page.locator("#guide-verdict")).to_have_text("Passed", timeout=8000)

            def next_step():
                page.get_by_role("button", name="Next", exact=True).click()

            execute("Verify services")
            page.get_by_label("No other users").check()
            execute("Capture baseline stock")
            next_step()
            execute("Submit two units")
            page.reload()
            expect(page.locator("#controller-state")).to_contain_text("authorised", timeout=70000)
            execute("Retrieve original")
            next_step()
            execute("Replay exact request")
            execute("Replay conflicting request")
            next_step()
            execute("Stop Inventory")
            execute("Submit during outage")
            execute("Retrieve outage order")
            next_step()
            execute("Replay while stopped")
            execute("Inspect policy and events")
            next_step()
            execute("Restore Inventory defaults")
            execute("Retrieve outage order")
            execute("Replay pending order")
            next_step()
            execute("Apply response delay")
            next_step()
            execute("Submit delayed order")
            expect(page.locator("#guide-feedback")).to_contain_text("reservation effect committed")
            execute("Restore Inventory defaults")
            execute("Replay timed-out order")
            execute("Verify final stock")
            expect(page.locator("#guide-progress")).to_contain_text("core verified")
            session = page.evaluate("JSON.parse(sessionStorage.getItem('tradelab-guided-session'))")
            for button, suffix in [("Export JSON", ".json"), ("Export Markdown", ".md")]:
                with page.expect_download() as download:
                    page.get_by_role("button", name=button).click()
                assert download.value.suggested_filename.endswith(suffix)
            page.goto(BASE + "/evidence")
            expect(page.locator("#guided-evidence")).to_contain_text("core verified")
            assert not external and not errors, (external,errors)
            print(f"Guided Edge core verified in {time.monotonic() - started:.2f}s, stock "
                  f"{session['baseline']} -> {session['results'][-1]['after']}", flush=True)
            output = os.getenv("TRADELAB_GUIDED_EVIDENCE")
            if output:
                Path(output).write_text(json.dumps(session, indent=2), encoding="utf-8")
            page.goto(BASE + "/guided-demo")
            expect(page.locator("#controller-state")).to_contain_text("authorised", timeout=70000)
            execute("Abort and restore defaults")
            expect(page.locator("#guide-progress")).to_contain_text("aborted; defaults restored")
            browser.close()
    finally:
        if token:
            probe = urllib.request.Request(BASE + "/lab/status", headers={"X-TradeLab-Token": token})
            try:
                with urllib.request.urlopen(probe, timeout=62) as response:
                    status = json.load(response)
                if status["restoration_required"]:
                    restore = urllib.request.Request(BASE + "/lab/action", data=b'{"action":"restore-defaults"}',
                        headers={"X-TradeLab-Token":token,"Origin":BASE,"Content-Type":"application/json"})
                    urllib.request.urlopen(restore, timeout=100).close()
            finally:
                launcher.terminate()
                launcher.wait(timeout=10)
        else:
            launcher.terminate()
            launcher.wait(timeout=10)


if __name__ == "__main__":
    run()
