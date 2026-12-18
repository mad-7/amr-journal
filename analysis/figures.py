"""Paper figures. Run:  python -m analysis.figures map        -> docs/h1/figures/map_overview.{png,pdf}

Conventions: vector PDF + 300 dpi PNG, colours with direct labels (never colour alone), shelves/aisles use a
neutral ramp, one accent colour per role. Coordinates are grid cells (x to the right, y down)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from sim.config import DEFAULT_MAP, FLOW_REGION
from sim.world import Grid, shortest_path

OUT = Path(__file__).resolve().parent.parent / "docs" / "h1" / "figures"

INK = "#1f2933"          # text
MUTED = "#52606d"
SHELF = "#3e4c59"        # shelving (obstacles)
OUTSIDE = "#cbd2d9"      # shelving outside the study region
FREE = "#ffffff"
DEPOT = "#dcebf7"        # open depot area
STUDY = "#0b6e69"        # study-region outline
STATION = "#c2410c"      # packing stations
PATH = "#1f5fbf"         # example robot path


def _grid_array(g: Grid) -> np.ndarray:
    return np.array(g.free, dtype=bool).reshape(g.height, g.width)


def fig_map(save: bool = True):
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch, Rectangle

    plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans", "axes.edgecolor": MUTED,
                         "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED})
    full = Grid.from_map_file(DEFAULT_MAP)
    study = Grid.from_map_file(DEFAULT_MAP, FLOW_REGION)
    free_full, free_study = _grid_array(full), _grid_array(study)
    x0, y0, x1, y1 = FLOW_REGION

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 6.3), gridspec_kw={"height_ratios": [63, 44]})

    # ---- (a) full benchmark map, study region highlighted
    base = np.where(free_full, 1, 0)
    ax1.imshow(base, cmap=ListedColormap([OUTSIDE, FREE]), interpolation="nearest", aspect="equal",
               extent=(-0.5, full.width - 0.5, full.height - 0.5, -0.5))
    mask_study = np.zeros_like(free_full)
    mask_study[y0:min(y1, full.height), x0:min(x1, full.width)] = True
    shelves_in = (~free_full) & mask_study
    overlay = np.where(shelves_in, 1.0, np.nan)
    ax1.imshow(overlay, cmap=ListedColormap([SHELF]), interpolation="nearest", aspect="equal",
               extent=(-0.5, full.width - 0.5, full.height - 0.5, -0.5), vmin=0, vmax=1)
    ax1.add_patch(Rectangle((x0 - 0.5, y0 - 0.5), x1 - x0, y1 - y0, fill=False, ec=STUDY, lw=1.6))
    ax1.text(12.5, 16, "Study region\nx < 100\ny < 33", color=STUDY, fontsize=8.5, fontweight="bold",
             ha="center", va="center")
    ax1.text(full.width - 2, full.height - 3, "Grey shelving: excluded from the study",
             color=MUTED, fontsize=7, ha="right", va="bottom")
    ax1.set_title("(a) Benchmark map warehouse-10-20-10-2-1 (161 x 63 cells)", loc="left", fontsize=9, color=INK)
    ax1.set_xlabel("x (cells)")
    ax1.set_ylabel("y (cells)")

    # ---- (b) study region zoom
    ex0, ex1, ey0, ey1 = -0.5, x1 - 0.5, y1 - 0.5, -0.5
    crop = free_study[y0:y1, x0:x1]
    ax2.imshow(np.where(crop, 1, 0), cmap=ListedColormap([SHELF, FREE]), interpolation="nearest",
               aspect="equal", extent=(ex0, ex1, ey0, ey1))
    ax2.add_patch(Rectangle((2.5, -0.5), 20, y1, fc=DEPOT, ec="none", alpha=0.9, zorder=1))
    ax2.imshow(np.where(crop, np.nan, 1.0), cmap=ListedColormap([SHELF]), interpolation="nearest", aspect="equal",
               extent=(ex0, ex1, ey0, ey1), zorder=2, vmin=0, vmax=1)
    stations = [(1, y) for y in range(1, y1, 6) if study.passable((1, y))][:6]
    ax2.scatter([s[0] for s in stations], [s[1] for s in stations], marker="s", s=34, c=STATION, zorder=5,
                edgecolors="white", linewidths=0.8)
    for i, (sx, sy) in enumerate(stations, 1):
        ax2.text(sx + 1.6, sy, f"P{i}", color=STATION, fontsize=7, va="center", fontweight="bold", zorder=6)

    # example task: pickup in a storage aisle -> station P3, shortest path
    pickup, drop = (80, 16), stations[2]
    path = shortest_path(study, pickup, drop)
    if path:
        ax2.plot([p[0] for p in path], [p[1] for p in path], color=PATH, lw=1.4, zorder=4)
        ax2.scatter([pickup[0]], [pickup[1]], marker="o", s=26, c=PATH, zorder=6, edgecolors="white", linewidths=0.8)
        ax2.annotate("example pickup", pickup, xytext=(pickup[0] - 14, pickup[1] + 1.2), color=PATH, fontsize=7,
                     ha="right", va="center", zorder=8,
                     bbox=dict(fc="white", ec="none", pad=1.2),
                     arrowprops=dict(arrowstyle="-", color=PATH, lw=0.6))

    ax2.text(12.5, 25.0, "Depot\nrobot start cells\nand parking bays\n(3 ≤ x ≤ 22)", color="#1b4f72",
             fontsize=7, ha="center", va="center", zorder=6)
    ax2.text(62, -2.3, "Storage aisles (x ≥ 27): pickup cells, one-cell-wide aisles", color=MUTED,
             fontsize=7, ha="center", va="center")
    ax2.set_title("(b) Study region: pick in the aisles, deliver to packing stations", loc="left", fontsize=9,
                  color=INK)
    ax2.set_xlabel("x (cells)")
    ax2.set_ylabel("y (cells)")
    ax2.set_xlim(ex0, ex1)
    ax2.set_ylim(ey0, -4.0)
    ax2.set_yticks([0, 5, 10, 15, 20, 25, 30])

    handles = [Patch(fc=SHELF, label="Shelving (obstacle)"), Patch(fc=FREE, ec=MUTED, lw=0.5, label="Aisle / free cell"),
               Patch(fc=DEPOT, label="Depot area"),
               Line2D([], [], marker="s", ls="", color=STATION, markeredgecolor="white", label="Packing station (drop-off)"),
               Line2D([], [], color=PATH, lw=1.4, label="Example shortest path")]
    ax2.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=5, frameon=False, fontsize=7,
               handlelength=1.4, columnspacing=1.4)
    for ax in (ax1, ax2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.tight_layout(h_pad=1.2)
    if save:
        OUT.mkdir(parents=True, exist_ok=True)
        fig.savefig(OUT / "map_overview.png", dpi=300, bbox_inches="tight")
        fig.savefig(OUT / "map_overview.pdf", bbox_inches="tight")
    return fig


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "map"
    if what == "map":
        fig_map()
        print("wrote", OUT / "map_overview.png")
    else:
        raise SystemExit(f"unknown figure: {what}")
