"""Build a single-file static dashboard (docs/index.html) for GitHub Pages.

The live app calls /api/*; the static build embeds the same three payloads so the
page works with no server. Handy for judges who just want to click a link.
"""
from __future__ import annotations

import sys
from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))

import json
from pathlib import Path
from urllib.parse import quote

from cleanload import service

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


def _data_uri(csv_text: str) -> str:
    """Inline the export so the download button also works with no server behind the page."""
    return "data:text/csv;charset=utf-8," + quote("\ufeff" + csv_text, safe="")


def main() -> None:
    overview = service.overview()
    plan = service.sample_day()
    audits = {"priority": service.audit_priority(8), "model": service.metrics()}
    payload = json.dumps({"overview": overview, "plan": plan, "audits": audits},
                         ensure_ascii=False, separators=(",", ":"))

    html = (WEB / "index.html").read_text(encoding="utf-8")
    css = (WEB / "styles.css").read_text(encoding="utf-8")
    js = (WEB / "app.js").read_text(encoding="utf-8")

    html = html.replace('<link rel="stylesheet" href="/static/styles.css" />',
                        f"<style>\n{css}\n</style>")
    html = html.replace('<script src="/static/app.js"></script>',
                        f"<script>window.__CLEANLOAD__ = {payload};</script>\n<script>\n{js}\n</script>")
    # exports: the live app serves these from /api; the static build carries them inline
    html = html.replace('href="/api/export/plan.csv"',
                        f'href="{_data_uri(service.route_sheet_csv(plan))}"')
    html = html.replace('href="/api/export/audit-queue.csv"',
                        f'href="{_data_uri(service.audit_queue_csv(24))}"')
    out = ROOT / "docs" / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
