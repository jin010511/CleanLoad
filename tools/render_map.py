"""Render the planning map from the same payload the dashboard uses.

Used for docs/plan-map.png so the repository has a map image without a browser.
"""
from __future__ import annotations

import sys
from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))


import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle

from cleanload import service

ROOT = Path(__file__).resolve().parent.parent
GREEN, AMBER, INK, MUTED, LINE = "#0e7a5f", "#c2761a", "#0d1b17", "#5b6b66", "#dfe9e4"


def main() -> None:
    plan = service.sample_day()
    fig, ax = plt.subplots(figsize=(12, 9.4), dpi=150)
    fig.patch.set_facecolor("#f4f7f5")
    ax.set_facecolor("#f2f7f4")
    ax.set_xlim(-180, 2620)
    ax.set_ylim(-260, 2300)
    ax.set_aspect("equal")
    ax.axis("off")

    ax.add_patch(Rectangle((0, 0), 2400, 2000, fc="#f7fbf8", ec="#cfded7", lw=1.2, zorder=0))
    for x in range(200, 2400, 200):
        ax.plot([x, x], [0, 2000], color="#e6efea", lw=.6, zorder=1)
    for y in range(200, 2000, 200):
        ax.plot([0, 2400], [y, y], color="#e6efea", lw=.6, zorder=1)
    for x in (800, 1600):
        ax.plot([x, x], [0, 2000], color="#cfe0d8", lw=1.0, ls=(0, (5, 5)), zorder=1)

    for r in plan["routes"]:
        xs = [p["x"] for p in r["path"]]
        ys = [p["y"] for p in r["path"]]
        ax.plot(xs, ys, color=GREEN if r["clean"] else AMBER, lw=2.4, alpha=.55,
                solid_capstyle="round", zorder=2)
        ax.add_patch(FancyArrowPatch((xs[-2], ys[-2]), (xs[-1], ys[-1]),
                                     arrowstyle="-|>", mutation_scale=13,
                                     color=GREEN if r["clean"] else AMBER, lw=0, zorder=6))

    for s in plan["stops"]:
        if not s["due"]:
            c, ec = "#d3ded8", "#ffffff"
        elif s["risk"] >= 0.8:
            c, ec = AMBER, "#ffffff"
        else:
            c, ec = GREEN, "#ffffff"
        size = 14 + s["capacity_kg"] / 55
        ax.scatter([s["x"]], [s["y"]], s=size, c=c, edgecolors=ec, linewidths=.7, zorder=5)

    for fac, label, col in ((plan["depot"], "MRF / yard", GREEN), (plan["presort"], "Pre-sort", AMBER)):
        ax.scatter([fac["x"]], [fac["y"]], s=190, marker="s", c=col, edgecolors="white", linewidths=1.4, zorder=7)
        ax.text(fac["x"] + 45, fac["y"], label, fontsize=9, color=col, weight="bold", va="center")

    ax.text(0, 2055, "CleanLoad - today's collection plan", fontsize=19, weight="bold", color=INK)
    ax.text(0, 2010,
            f"{plan['summary']['due_stops']} stops due  |  {plan['summary']['clean_routes']} clean routes to MRF  |  "
            f"{plan['summary']['presort_routes']} pre-sort routes  |  {plan['summary']['km']} km",
            fontsize=9.5, color=MUTED)

    handles = [
        plt.Line2D([], [], color=GREEN, lw=2.6, label="Clean load -> MRF"),
        plt.Line2D([], [], color=AMBER, lw=2.6, label="Risky load -> pre-sort"),
        plt.Line2D([], [], marker="o", color="none", markerfacecolor="#d3ded8", markeredgecolor="white",
                   markersize=7, label="Not due today"),
    ]
    ax.legend(handles=handles, loc="lower left", frameon=False, fontsize=8.5, bbox_to_anchor=(0, -0.02))
    fig.tight_layout()
    out = ROOT / "docs" / "plan-map.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, facecolor=fig.get_facecolor(), bbox_inches="tight")
    print("wrote", out, json.dumps(plan["summary"]))


if __name__ == "__main__":
    main()
