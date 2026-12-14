"""Acquire the pinned browser distributions. Run only to refresh vendored assets."""
import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile
from urllib.parse import quote
from urllib.request import urlopen

ASSETS = Path(__file__).resolve().parents[1] / "services" / "web" / "assets"
PACKAGES = {
    "@tabler/core": ("1.8.2", {"dist/css/tabler.min.css": "tabler.css"}),
    "@kurkle/color": ("0.6.6", {"LICENSE": "color-license.txt"}),
    "bootstrap": ("5.3.8", {"LICENSE": "bootstrap-license.txt"}),
    "chart.js": ("4.6.3", {"dist/chart.umd.min.js": "chart.js", "LICENSE.md": "chart-license.txt"}),
    "@fontsource-variable/inter": ("5.3.2", {"files/inter-latin-wght-normal.woff2": "inter.woff2", "LICENSE": "inter-license.txt"}),
    "@fontsource/jetbrains-mono": ("5.3.1", {"files/jetbrains-mono-latin-400-normal.woff2": "jetbrains-mono.woff2", "LICENSE": "jetbrains-license.txt"}),
    "@tabler/icons": ("3.58.0", {"LICENSE": "icons-license.txt", **{
        f"icons/outline/{name}.svg": f"icon-{name}.svg"
        for name in ("layout-dashboard", "building-arch", "topology-star", "receipt", "flask", "activity", "code", "clipboard-check", "menu-2", "layers-linked")
    }}),
}

for package, (version, files) in PACKAGES.items():
    with urlopen(f"https://registry.npmjs.org/{quote(package, safe='')}/{version}", timeout=25) as response:
        distribution = json.load(response)["dist"]
    with urlopen(distribution["tarball"], timeout=30) as response:
        archive = response.read()
    digest = base64.b64encode(hashlib.sha512(archive).digest()).decode()
    if distribution["integrity"] != f"sha512-{digest}":
        raise ValueError(f"Integrity mismatch for {package}@{version}")
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for source, target in files.items():
            content = tar.extractfile(f"package/{source}").read()
            if target.endswith((".js", ".css")):
                content = b"\n".join(line for line in content.split(b"\n") if b"sourceMappingURL=" not in line)
            (ASSETS / target).write_bytes(content)

with urlopen("https://raw.githubusercontent.com/tabler/tabler/b040224aced2f74246ad65f7e0217a9fa22c7a9e/LICENSE", timeout=20) as response:
    (ASSETS / "tabler-license.txt").write_bytes(response.read())
