"""Point CleanLoad at a district's own collection log instead of the synthetic district.

    python -m tools.import_city --check path/to/district
    python -m tools.import_city --train path/to/district

The district directory holds exactly `stops.csv` and `audits.csv`, with the columns in
docs/DATA-CONTRACT.md. `--check` reports what is missing or out of range and exits non-zero
if the log cannot be used; `--train` writes `model.json` and `metrics.json` next to the log,
and `python -m cleanload.cli simulate --data-dir <dir>` or `sim.compare(base_dir=dir)` then
runs the same 12-week comparison on that district.

Nothing here needs the synthetic generator: this is the path a real pilot takes.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path as _Path

sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))

from decimal import Decimal, InvalidOperation
from pathlib import Path

STOP_COLUMNS = {
    "stop_id": str, "name": str, "type": str, "zone": int, "x": float, "y": float,
    "capacity_kg": float, "base_rate_kg_day": float,
}
AUDIT_COLUMNS = {"stop_id": str, "week": int, "contamination": float, "fill_ratio": float}
STOP_TYPES = {"apartment", "commercial", "school", "market", "clinic"}


class LogError(Exception):
    pass


def _rows(path: Path, required: dict) -> list[dict]:
    if not path.exists():
        raise LogError(f"{path.name} is missing")
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        missing = [c for c in required if c not in header]
        if missing:
            raise LogError(f"{path.name}: missing column(s) {', '.join(missing)}")
        return list(reader)


def _cast(row: dict, columns: dict, where: str) -> dict:
    out = {}
    for name, kind in columns.items():
        raw = (row.get(name) or "").strip()
        try:
            out[name] = kind(Decimal(raw)) if kind in (int, float) else kind(raw)
        except (ValueError, InvalidOperation):
            raise LogError(f"{where}: column {name!r} has value {raw!r}, which is not a {kind.__name__}")
    return out


def load_district(district: Path) -> tuple[list[dict], list[dict], list[str]]:
    """Return (stops, audits, warnings) or raise LogError with the first problem found."""
    stops_raw = _rows(district / "stops.csv", STOP_COLUMNS)
    audits_raw = _rows(district / "audits.csv", AUDIT_COLUMNS)
    warnings: list[str] = []

    stops, seen = [], set()
    for i, row in enumerate(stops_raw, start=2):
        s = _cast(row, STOP_COLUMNS, f"stops.csv line {i}")
        if s["stop_id"] in seen:
            raise LogError(f"stops.csv line {i}: duplicate stop_id {s['stop_id']!r}")
        if s["type"] not in STOP_TYPES:
            warnings.append(f"stop {s['stop_id']}: unknown type {s['type']!r} "
                            f"(known: {', '.join(sorted(STOP_TYPES))})")
        if s["capacity_kg"] <= 0 or s["base_rate_kg_day"] < 0:
            raise LogError(f"stops.csv line {i}: capacity_kg must be > 0 and base_rate_kg_day >= 0")
        seen.add(s["stop_id"])
        stops.append(s)

    audits, unknown = [], 0
    for i, row in enumerate(audits_raw, start=2):
        a = _cast(row, AUDIT_COLUMNS, f"audits.csv line {i}")
        if a["stop_id"] not in seen:
            unknown += 1
            continue
        if not 0.0 <= a["contamination"] <= 1.0:
            raise LogError(f"audits.csv line {i}: contamination {a['contamination']} is not a 0–1 share")
        if a["week"] < 1:
            raise LogError(f"audits.csv line {i}: week must be 1 or later")
        audits.append(a)

    if unknown:
        warnings.append(f"{unknown} audit row(s) reference stops that are not in stops.csv and were skipped")
    if not audits:
        raise LogError("audits.csv has no usable rows")

    with_audit = {a["stop_id"] for a in audits}
    cold = [s["stop_id"] for s in stops if s["stop_id"] not in with_audit]
    if cold:
        warnings.append(f"{len(cold)} stop(s) have no audit at all; they start on the model prior")

    weeks = sorted({a["week"] for a in audits})
    if len(weeks) < 40:
        warnings.append(f"only {len(weeks)} distinct weeks; the time split needs at least 40 "
                        f"to hold out the last 14")
    per_stop = defaultdict(int)
    for a in audits:
        per_stop[a["stop_id"]] += 1
    thin = [sid for sid, n in per_stop.items() if n < 3]
    if thin:
        warnings.append(f"{len(thin)} stop(s) have fewer than 3 audits; their risk scores will lean on the prior")
    return stops, audits, warnings


def report(district: Path) -> bool:
    try:
        stops, audits, warnings = load_district(district)
    except LogError as e:
        print(f"FAIL  {e}")
        return False
    weeks = sorted({a["week"] for a in audits})
    print(f"OK    {len(stops)} stops, {len(audits)} audits across weeks {weeks[0]}–{weeks[-1]}")
    positives = sum(1 for a in audits if a["contamination"] >= 0.15)
    print(f"      {100 * positives / len(audits):.1f}% of audits are at or above a 15% contamination limit")
    for w in warnings:
        print(f"WARN  {w}")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="validate or train on a district's own collection log")
    ap.add_argument("district", help="directory holding stops.csv and audits.csv")
    ap.add_argument("--check", action="store_true", help="validate only")
    ap.add_argument("--train", action="store_true", help="validate, then train and write model.json")
    args = ap.parse_args()
    district = Path(args.district)
    if not report(district):
        return 1
    if args.train:
        from tools import train
        metrics = train.main(district)
        print(f"model written to {district / 'model.json'} (held-out AUC {metrics['auc']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
