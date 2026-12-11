"""Command line entry points: python -m cleanload.cli <command>."""
from __future__ import annotations

import argparse
import json

from . import service, sim


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cleanload", description="CleanLoad planning tools")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("simulate", help="run the 12-week comparison and print JSON")
    p.add_argument("--weeks", type=int, default=sim.TICKET["weeks"])
    p.add_argument("--out", default=None, help="write JSON to this path")

    sub.add_parser("audit", help="print the audit priority list")

    sub.add_parser("serve", help="run the dashboard on :5000")

    args = ap.parse_args(argv)

    if args.cmd == "simulate":
        result = sim.compare(args.weeks)
        blob = json.dumps(result, indent=2, ensure_ascii=False)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(blob)
            print(f"wrote {args.out}")
        else:
            print(blob)
        return 0

    if args.cmd == "audit":
        for row in service.audit_priority(10):
            print(f"{row['stop_id']}  {row['risk']:.2f}  {row['name']} ({row['type']})")
        return 0

    if args.cmd == "serve":
        from .api import create_app
        create_app().run(host="0.0.0.0", port=5000)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
