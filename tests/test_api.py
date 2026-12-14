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


def test_export_plan_csv_matches_the_plan(client):
    import csv
    import io

    plan = client.get("/api/plan").get_json()
    r = client.get("/api/export/plan.csv")
    assert r.status_code == 200
    assert r.mimetype == "text/csv"
    assert "attachment" in r.headers["Content-Disposition"]
    body = r.get_data(as_text=True).lstrip("\ufeff")
    rows = list(csv.DictReader(io.StringIO(body)))
    served = sum(len(route["stop_ids"]) for route in plan["routes"])
    assert len(rows) == served
    assert {row["route_id"] for row in rows} == {route["id"] for route in plan["routes"]}
    assert {row["facility"] for row in rows} == {"MRF", "pre-sort"}
    # every stop appears once, in the order the truck visits it
    for route in plan["routes"]:
        got = [row["stop_id"] for row in rows if row["route_id"] == route["id"]]
        assert got == route["stop_ids"]
    assert all(float(row["fill_kg"]) > 0 for row in rows)


def test_export_audit_queue_csv_is_ranked(client):
    import csv
    import io

    body = client.get("/api/export/audit-queue.csv").get_data(as_text=True).lstrip("\ufeff")
    rows = list(csv.DictReader(io.StringIO(body)))
    assert len(rows) == 24
    assert [int(r["rank"]) for r in rows] == list(range(1, 25))
    risks = [float(r["risk"]) for r in rows]
    assert risks == sorted(risks, reverse=True)
    assert rows[0]["name"] and rows[0]["top_reason"]
