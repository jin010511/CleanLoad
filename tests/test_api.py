import pytest

from cleanload.api import create_app


@pytest.fixture(scope="module")
def client():
    app = create_app()
    app.config.update(TESTING=True)
    with app.test_client() as c:
        yield c


def test_index_serves_the_dashboard(client):
    r = client.get("/")
    assert r.status_code == 200
    body = r.get_data(as_text=True)
    assert "CleanLoad" in body
    assert "/static/app.js" in body


def test_overview_shape(client):
    r = client.get("/api/overview")
    assert r.status_code == 200
    d = r.get_json()
    assert {"baseline", "cleanload", "delta"} <= set(d)
    for k in ("km", "recycled_t", "rejected_t", "cost_krw", "recycling_rate_pct"):
        assert k in d["baseline"]


def test_plan_has_routes_and_paths(client):
    r = client.get("/api/plan")
    assert r.status_code == 200
    d = r.get_json()
    assert d["stops"] and d["routes"]
    for route in d["routes"]:
        assert len(route["path"]) == len(route["stop_ids"]) + 2
        assert route["load_kg"] > 0
        assert route["km"] > 0


def test_plan_keeps_risky_stops_out_of_clean_routes(client):
    d = client.get("/api/plan").get_json()
    risk = {s["stop_id"]: s["risk"] for s in d["stops"]}
    for route in d["routes"]:
        if route["clean"]:
            assert all(risk[sid] < 0.8 for sid in route["stop_ids"])


def test_audits_endpoint(client):
    d = client.get("/api/audits").get_json()
    assert len(d["priority"]) == 8
    assert d["model"]["auc"] > 0.7
    assert d["priority"][0]["risk"] >= d["priority"][-1]["risk"]


def test_healthz(client):
    assert client.get("/healthz").get_json() == {"ok": True}
