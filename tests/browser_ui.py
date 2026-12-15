"""Optional Edge UI qualification: python tests/browser_ui.py."""
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from test_integration import Integration

WIDTHS = (1920, 1440, 1280, 768, 390)
PAGES = {
    "/": "overview", "/architecture": "architecture", "/topology": "topology",
    "/transactions": "transactions", "/resilience": "resilience",
    "/observability": "observability", "/api/docs": "api", "/evidence": "evidence",
    "/guided-demo": "guided",
}


def run():
    fixture = Integration()
    try:
        fixture.setUp()
        base = fixture.urls["orders"]
        with sync_playwright() as driver:
            browser = driver.chromium.launch(channel="msedge")
            page = browser.new_page(viewport={"width": 1440, "height": 900}, color_scheme="light")
            page.set_default_timeout(15000)
            errors, external, broken = [], [], []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("console", lambda message: errors.append(message.text) if (
                message.type == "error" and ("Content Security Policy" in message.text
                or "Refused to" in message.text)
            ) else None)
            page.on("response", lambda response: broken.append(response.url) if response.status >= 400
                    and urlsplit(response.url).path.startswith("/assets/") else None)

            def gate(route):
                if route.request.url.startswith(base + "/"):
                    route.continue_()
                else:
                    external.append(route.request.url)
                    route.abort()

            page.route("**/*", gate)
            screenshots = os.getenv("TRADELAB_SCREENSHOTS")
            if screenshots:
                Path(screenshots).mkdir(parents=True, exist_ok=True)

            def capture(name):
                if screenshots:
                    page.evaluate("Promise.all([document.fonts.ready, ...Array.from(document.images, "
                                  "image => image.decode().catch(() => {}))])")
                    page.screenshot(path=str(Path(screenshots) / (name + ".png")))

            for route, name in PAGES.items():
                page.goto(base + route)
                expect(page.locator("body")).to_have_attribute("data-page", name)
                expect(page.locator("nav[aria-label=Workspaces] a[aria-current=page]")).to_have_attribute("href", route)
                if name == "overview":
                    expect(page.locator('[data-metric="stock"]')).to_have_text("100")
                    expect(page.locator('#chart-summary')).to_contain_text('Window baseline')
                capture(name)
            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 720 if width <= 1280 else 1080 if width == 1920 else 900})
                for route in PAGES:
                    page.goto(base + route)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, route)
            page.goto(base + "/")
            page.keyboard.press("Tab")
            expect(page.get_by_text("Skip to workspace")).to_be_focused()
            page.keyboard.press("Tab")
            expect(page.locator("#toggle-nav")).to_be_focused()
            page.keyboard.press("Enter")
            expect(page.get_by_role("navigation", name="Workspaces")).to_be_visible()
            page.keyboard.press("Escape")
            expect(page.get_by_role("navigation", name="Workspaces")).to_be_hidden()
            expect(page.locator(".mobile-topology [data-service=inventory]")).to_have_text("UP")
            capture("overview-mobile")

            page.set_viewport_size({"width": 1440, "height": 900})
            page.locator("#theme").select_option("dark")
            page.reload()
            expect(page.locator("html")).to_have_attribute("data-bs-theme", "dark")
            capture("overview-dark")
            page.locator("#presentation").click()
            expect(page.get_by_role("navigation", name="Presentation sequence")).to_be_visible()
            capture("overview-presentation")
            page.locator("#presentation").click()
            page.locator("#theme").select_option("light")

            page.goto(base + "/topology")
            page.locator("#inspect-service").select_option("inventory")
            expect(page.locator("#service-detail")).to_contain_text("Inventory SQLite")
            page.locator("#expand-diagram").click()
            expect(page.get_by_role("dialog")).to_be_visible()
            page.get_by_role("button", name="Close diagram").click()
            expect(page.get_by_role("dialog")).to_be_hidden()
            page.goto(base + "/transactions")
            page.get_by_role("button", name="Submit order").click()
            expect(page.locator("#order-result")).to_contain_text("CONFIRMED")
            expect(page.locator("#order-stock")).to_contain_text("100 → 98")
            capture("transactions-live")
            observed_order_trace = page.locator("#order-trace").get_attribute("href")
            page.get_by_role("button", name="Replay exact").click()
            expect(page.locator("#order-stock")).to_contain_text("98 → 98")
            page.get_by_role("button", name="Replay with conflict").click()
            expect(page.locator("#order-result")).to_contain_text("409")
            page.goto(base + observed_order_trace)
            expect(page.locator("#timeline")).to_contain_text("orders")
            expect(page.locator("#timeline")).to_contain_text("inventory")
            capture("observability-trace")
            page.goto(base + "/evidence")
            expect(page.locator("#current-evidence")).to_contain_text("Exact replay")
            with page.expect_download() as download:
                page.locator("#export-evidence").click()
            assert download.value.suggested_filename == "tradelab-session-evidence.json"

            page.goto(base + "/api/docs")
            page.get_by_text("Optional request header").click()
            api_trace = "1" * 32
            page.locator("#traceparent").fill("00-" + api_trace + "-" + "2" * 16 + "-00")
            page.get_by_role("button", name="Send request").click()
            expect(page.locator("#api-result")).to_contain_text("HTTP 200")
            expect(page.locator("#api-headers")).to_contain_text(api_trace)
            expect(page.locator("#request-preview")).to_contain_text("GET /health")
            capture("api-live")
            page.goto(base + "/resilience#exp-09")
            expect(page.locator("#exp-09")).to_have_attribute("open", "")
            assert page.locator("#experiments details").count() == 12

            page.goto(base + "/guided-demo")
            expect(page.locator("#controller-state")).to_contain_text("Control mode is unavailable")
            page.get_by_label("No other users").check()
            page.get_by_role("button", name="Capture baseline stock").click()
            expect(page.locator("#guide-stock")).to_contain_text("Baseline: 98")
            page.get_by_role("button", name="Next", exact=True).click()
            page.reload()
            expect(page.locator("#guide-heading")).to_have_text("Successful distributed transaction")
            expect(page.locator("#guide-http")).to_contain_text("No action executed yet")
            fixture.stop("inventory")
            page.goto(base + "/")
            expect(page.locator('[data-metric="stock"]')).to_have_text("Unavailable", timeout=15000)
            page.goto(base + "/transactions")
            page.get_by_role("button", name="Submit order").click()
            expect(page.locator("#order-result")).to_contain_text("PENDING", timeout=20000)
            fixture.start("inventory")
            page.get_by_role("button", name="Replay exact").click()
            expect(page.locator("#order-result")).to_contain_text("CONFIRMED", timeout=20000)
            page.goto(base + "/")
            expect(page.locator('[data-metric="stock"]')).to_have_text("96", timeout=20000)
            page.route("**/api/dashboard", lambda route: route.abort())
            page.locator("#refresh").click()
            expect(page.locator("#live-state")).to_contain_text("Snapshot stale")
            expect(page.locator('[data-metric="stock"]')).to_have_text("Unavailable")
            assert not errors and not external and not broken, (errors, external, broken)
            browser.close()
    finally:
        fixture.doCleanups()
    print("Edge UI: nine routes, five widths, keyboard, themes, presentation, orders, replay, "
          "conflict, outage, recovery, stale data, evidence, local-only requests and API passed.")


if __name__ == "__main__":
    run()
