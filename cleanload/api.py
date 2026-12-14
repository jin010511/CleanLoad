"""Flask app: dashboard + JSON API."""
from __future__ import annotations

from flask import Flask, Response, jsonify, send_from_directory

from . import service

ROOT_WEB = __import__("pathlib").Path(__file__).resolve().parent.parent / "web"


def _csv_response(body: str, filename: str) -> Response:
    """CSV with a BOM: the districts that open these files use Excel, which needs one."""
    return Response("\ufeff" + body, mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


def create_app() -> Flask:
    app = Flask(__name__, static_folder=str(ROOT_WEB), static_url_path="/static")

    @app.get("/")
    def index():
        return send_from_directory(ROOT_WEB, "index.html")

    @app.get("/api/overview")
    def overview():
        return jsonify(service.overview())

    @app.get("/api/plan")
    def plan():
        return jsonify(service.sample_day())

    @app.get("/api/audits")
    def audits():
        return jsonify({"priority": service.audit_priority(8),
                        "model": service.metrics()})

    @app.get("/api/stops")
    def stops():
        return jsonify({"stops": service.stops_snapshot()})

    @app.get("/api/export/plan.csv")
    def export_plan():
        return _csv_response(service.route_sheet_csv(), "cleanload-route-sheet.csv")

    @app.get("/api/export/audit-queue.csv")
    def export_queue():
        return _csv_response(service.audit_queue_csv(24), "cleanload-audit-queue.csv")

    @app.get("/healthz")
    def health():
        return {"ok": True}

    return app


app = create_app()

if __name__ == "__main__":
    app.run(port=5000, debug=False)
