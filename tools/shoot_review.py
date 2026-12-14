"""Capture desktop/mobile screenshots of the CleanLoad dashboard for self-review.

Runs the Flask app in a thread and drives Chromium with Playwright so both the
served dashboard and the judge-visible static build can be checked at the two
widths the quality standard requires (390px phone, 1440px desktop).
"""
import json
import os
import socket
import sys
import threading
import time
from pathlib import Path

# System libraries and browsers are unpacked into the workspace, not installed.
os.environ["LD_LIBRARY_PATH"] = ":".join(
    ["/workspace/syslibs/usr/lib/x86_64-linux-gnu", os.environ.get("LD_LIBRARY_PATH", "")]
)
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "screens"
OUT.mkdir(exist_ok=True)


def serve():
    sys.path.insert(0, str(ROOT))
    from cleanload.api import create_app

    app = create_app()
    app.run(host="127.0.0.1", port=5077, threaded=True, use_reloader=False)


def wait_port(port, timeout=25):
    end = time.time() + timeout
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.15)
    return False


PROBE = """() => ({
    scrollW: document.documentElement.scrollWidth,
    innerW: window.innerWidth,
    kpis: (document.querySelector('#kpis')||{}).innerText || '',
    compare: (document.querySelector('#compare-body')||{}).innerText || '',
    auc: (document.querySelector('#model-auc')||{}).innerText || '',
    audits: (document.querySelector('#audit-list')||{}).innerText || '',
    mapSummary: (document.querySelector('#map-summary')||{}).innerText || '',
    navDisplay: document.querySelector('.nav') ? getComputedStyle(document.querySelector('.nav')).display : 'missing',
    fontSmall: [...document.querySelectorAll('body *')]
        .filter(e => e.textContent && e.textContent.trim() && parseFloat(getComputedStyle(e).fontSize) < 12)
        .length,
    tapTargets: [...document.querySelectorAll('button, a')]
        .filter(e => { const r = e.getBoundingClientRect();
                       return r.width > 0 && (r.height < 40 || r.width < 40); })
        .map(e => (e.textContent || e.tagName).trim().slice(0, 24)),
})"""


def main():
    from playwright.sync_api import sync_playwright

    threading.Thread(target=serve, daemon=True).start()
    print("server:", "up" if wait_port(5077) else "down", flush=True)

    targets = [
        ("app", "http://127.0.0.1:5077/"),
        ("static", "https://jin010511.github.io/CleanLoad/"),
    ]
    report = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, url in targets:
            for label, w, h in (("desktop", 1440, 900), ("mobile", 390, 844)):
                page = browser.new_page(
                    viewport={"width": w, "height": h},
                    device_scale_factor=2 if label == "mobile" else 1,
                    is_mobile=label == "mobile",
                    has_touch=label == "mobile",
                )
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on(
                    "console",
                    lambda m: errors.append(m.text) if m.type == "error" else None,
                )
                resp = page.goto(url, wait_until="networkidle", timeout=60000)
                page.wait_for_timeout(1500)
                path = OUT / f"{name}-{label}-{w}.png"
                page.screenshot(path=str(path), full_page=True)
                info = page.evaluate(PROBE)
                report[f"{name}-{label}"] = {
                    "url": url,
                    "status": resp.status if resp else None,
                    "overflow_px": info["scrollW"] - info["innerW"],
                    "kpis": info["kpis"].replace("\n", " | ")[:500],
                    "compare": info["compare"].replace("\n", " | ")[:400],
                    "auc": info["auc"],
                    "audit_rows": len([l for l in info["audits"].split("\n") if l.strip()]),
                    "map_summary": info["mapSummary"],
                    "nav_display": info["navDisplay"],
                    "tiny_text_nodes": info["fontSmall"],
                    "small_targets": info["tapTargets"],
                    "errors": errors[:5],
                    "screenshot": str(path.relative_to(ROOT)),
                }
                page.close()
        browser.close()
    print(json.dumps(report, ensure_ascii=False, indent=1))
    (OUT / "review-capture.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
