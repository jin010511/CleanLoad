"""Capture the gallery images the Devpost submission shows: one per section of the dashboard."""
import json
import os
import socket
import sys
import threading
import time
from pathlib import Path

os.environ["LD_LIBRARY_PATH"] = ":".join(
    ["/workspace/syslibs/usr/lib/x86_64-linux-gnu", os.environ.get("LD_LIBRARY_PATH", "")]
)
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "gallery"
OUT.mkdir(exist_ok=True)


def serve():
    sys.path.insert(0, str(ROOT))
    from cleanload.api import create_app

    create_app().run(host="127.0.0.1", port=5078, threaded=True, use_reloader=False)


def wait_port(port, timeout=25):
    end = time.time() + timeout
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.15)
    return False


SHOTS = [
    ("01-hero", "section.hero", 1440, 620),
    ("02-plan", "#plan", 1440, 900),
    ("03-impact", "#impact", 1440, 900),
    ("04-audit", "#audit", 1440, 900),
]


def main():
    from playwright.sync_api import sync_playwright

    threading.Thread(target=serve, daemon=True).start()
    assert wait_port(5078), "server did not start"
    made = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1440, "height": 900})
        page.goto("http://127.0.0.1:5078/", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(1800)
        for name, sel, w, h in SHOTS:
            el = page.locator(sel)
            path = OUT / f"{name}.png"
            el.screenshot(path=str(path))
            made.append(str(path.relative_to(ROOT)))
        page.close()
        mob = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True)
        mob.goto("http://127.0.0.1:5078/", wait_until="networkidle", timeout=60000)
        mob.wait_for_timeout(1500)
        path = OUT / "05-phone.png"
        mob.screenshot(path=str(path), full_page=False)
        made.append(str(path.relative_to(ROOT)))
        b.close()
    print(json.dumps(made, indent=1))


if __name__ == "__main__":
    main()
