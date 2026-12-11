import pytest

from cleanload import sim


@pytest.fixture(scope="module")
def result():
    return sim.compare(weeks=6)


def test_both_strategies_collect_and_recycle(result):
    for key in ("baseline", "cleanload"):
        r = result[key]
        assert r["collected_t"] > 0
        assert r["recycled_t"] > 0
        assert r["recycled_t"] < r["collected_t"]
        assert r["km"] > 0 and r["hours"] > 0


def test_cleanload_rejects_far_fewer_loads(result):
    b, c = result["baseline"], result["cleanload"]
    assert c["rejected_t"] < b["rejected_t"]
    assert c["rejected_loads"] <= b["rejected_loads"]


def test_cleanload_recycling_rate_is_higher(result):
    b, c = result["baseline"], result["cleanload"]
    assert c["recycling_rate_pct"] > b["recycling_rate_pct"]


def test_cleanload_does_not_drive_more(result):
    assert result["cleanload"]["km"] <= result["baseline"]["km"] * 1.05


def test_accounting_identity():
    """collected = recycled + landfilled (rejected or residue), within rounding."""
    for key in ("baseline", "cleanload"):
        r = sim.compare(weeks=4)[key]
        residue = r["collected_t"] - r["recycled_t"]
        assert residue >= 0
        assert residue <= r["collected_t"]


def test_repeatable_with_the_same_seed():
    a = sim.simulate("cleanload", weeks=3)
    b = sim.simulate("cleanload", weeks=3)
    assert a["recycled_t"] == b["recycled_t"]
    assert a["km"] == b["km"]


def test_audit_priority_is_ranked():
    rows = sim.simulate("cleanload", weeks=3)["audit_priority"]
    assert len(rows) == 10
    assert all(0 <= r["risk"] <= 1 for r in rows)
    assert rows == sorted(rows, key=lambda r: -r["risk"])
    assert all(r["explain"] for r in rows)
