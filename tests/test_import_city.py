"""A district's own log is what a pilot actually feeds in, so the import path is tested."""
import csv

import pytest

from tools import import_city


def write_district(path, stops, audits, stop_header=None, audit_header=None):
    path.mkdir(parents=True, exist_ok=True)
    for name, rows, header in (("stops.csv", stops, stop_header), ("audits.csv", audits, audit_header)):
        cols = header or list(rows[0].keys())
        with (path / name).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
    return path


STOPS = [
    {"stop_id": "A1", "name": "한빛마을 1", "type": "apartment", "zone": 1, "x": 100, "y": 120,
     "capacity_kg": 900, "base_rate_kg_day": 50},
    {"stop_id": "B1", "name": "중앙상가 1", "type": "commercial", "zone": 2, "x": 900, "y": 400,
     "capacity_kg": 240, "base_rate_kg_day": 18},
]


def audits_for(weeks=42):
    rows = []
    for week in range(1, weeks + 1, 4):
        for sid, c in (("A1", 0.05), ("B1", 0.22)):
            rows.append({"stop_id": sid, "week": week, "contamination": c, "fill_ratio": 0.7})
    return rows


def test_a_usable_log_loads(tmp_path):
    d = write_district(tmp_path / "district", STOPS, audits_for())
    stops, audits, warnings = import_city.load_district(d)
    assert len(stops) == 2 and len(audits) == len(audits_for())
    assert not [w for w in warnings if "no audit" in w]
    assert import_city.report(d) is True


def test_missing_column_is_named(tmp_path):
    d = write_district(tmp_path / "district", STOPS, audits_for(),
                       stop_header=[c for c in STOPS[0] if c != "capacity_kg"])
    with pytest.raises(import_city.LogError) as e:
        import_city.load_district(d)
    assert "capacity_kg" in str(e.value)


def test_bad_number_is_named_with_its_line(tmp_path):
    bad = [dict(STOPS[0], capacity_kg="nine hundred"), STOPS[1]]
    d = write_district(tmp_path / "district", bad, audits_for())
    with pytest.raises(import_city.LogError) as e:
        import_city.load_district(d)
    assert "line 2" in str(e.value) and "capacity_kg" in str(e.value)


def test_contamination_outside_a_share_is_rejected(tmp_path):
    rows = audits_for()
    rows[0] = dict(rows[0], contamination=45)
    d = write_district(tmp_path / "district", STOPS, rows)
    with pytest.raises(import_city.LogError):
        import_city.load_district(d)


def test_cold_start_stop_is_a_warning_not_a_failure(tmp_path):
    stops = STOPS + [{"stop_id": "C1", "name": "새봄초 1", "type": "school", "zone": 3, "x": 50,
                      "y": 50, "capacity_kg": 400, "base_rate_kg_day": 22}]
    rows = [r for r in audits_for() if r["stop_id"] != "A1"]
    d = write_district(tmp_path / "district", stops, rows)
    _, _, warnings = import_city.load_district(d)
    assert any("no audit at all" in w for w in warnings)
