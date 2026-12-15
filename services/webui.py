"""Render the Orders-owned teaching workspaces and serve their local assets."""
from functools import lru_cache
from html import escape
from pathlib import Path
import re

from common import HTTPError

ROOT = Path(__file__).with_name("web")
PAGES = {
    "/": ("overview", "Overview", "layout-dashboard", "Live system state"),
    "/architecture": ("architecture", "Architecture", "building-arch", "Compare architecture styles and design decisions."),
    "/topology": ("topology", "Service topology", "topology-star", "Inspect boundaries, dependencies and service-owned data."),
    "/transactions": ("transactions", "Transaction explorer", "receipt", "Submit, replay and inspect an order across service boundaries."),
    "/resilience": ("resilience", "Resilience laboratory", "flask", "Run controlled experiments and compare expected and observed behaviour."),
    "/observability": ("observability", "Observability", "activity", "Explore correlated events emitted by Orders and Inventory."),
    "/api/docs": ("api", "API explorer", "code", "Inspect the local contracts and send real requests."),
    "/guided-demo": ("guided", "Guided Demonstration", "flask", "Run real orders, failures and recovery one step at a time."),
    "/evidence": ("evidence", "Testing and evidence", "clipboard-check", "Review current-session results and recorded qualification."),
}
TYPES = {
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".woff2": "font/woff2",
    ".svg": "image/svg+xml",
    ".txt": "text/plain; charset=utf-8",
    ".yaml": "application/yaml",
}
ASSET_NAME = re.compile(r"[a-z0-9][a-z0-9-]*\.[a-z0-9]+")


@lru_cache(maxsize=len(PAGES))
def page(path):
    slug, title, icon, description = PAGES[path]
    navigation = []
    for route, (_, label, item_icon, _) in PAGES.items():
        selected = ' aria-current="page"' if route == path else ""
        navigation.append(f'<a href="{route}"{selected}><img src="/assets/icon-{item_icon}.svg" alt="">{escape(label)}</a>')
    content = (ROOT / "pages" / f"{slug}.html").read_text(encoding="utf-8")
    for name in ("topology",):
        token = f"{{{{{name}}}}}"
        if token in content:
            content = content.replace(token, (ROOT / f"{name}.html").read_text(encoding="utf-8"))
    shell = (ROOT / "shell.html").read_text(encoding="utf-8")
    for token, value in {
        "SLUG": slug, "TITLE": title, "DESCRIPTION": description,
        "NAVIGATION": "".join(navigation), "CONTENT": content,
    }.items():
        shell = shell.replace("{{" + token + "}}", value)
    return shell.encode()


def route(path):
    if path in PAGES:
        return 200, page(path), "text/html; charset=utf-8"
    if path == "/openapi.yaml":
        contract = ROOT / "openapi.yaml"  # Built container
        if not contract.is_file():
            contract = ROOT.parent.parent / "docs" / "openapi.yaml"
        return 200, contract.read_bytes(), TYPES[".yaml"]
    if path.startswith("/assets/"):
        name = path.removeprefix("/assets/")
        if ASSET_NAME.fullmatch(name):
            root = (ROOT / "assets").resolve()
            file = (root / name).resolve()
            media_type = TYPES.get(file.suffix)
            if file.parent == root and media_type and file.is_file():
                return 200, file.read_bytes(), media_type
        raise HTTPError(404, "Asset not found")
    return None
