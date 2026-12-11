"""Flask app: dashboard + JSON API."""
from __future__ import annotations

from flask import Flask, jsonify, send_from_directory

from . import service

ROOT_WEB = __import__("pathlib").Path(__file__).resolve().parent.parent / "web"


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

    @app.get("/healthz")
    def health():
        return {"ok": True}

    return app


app = create_app()

if __name__ == "__main__":
    app.run(port=5000, debug=False)
