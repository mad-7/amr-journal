"""Paper-size figures for the AINA-2027 (Springer LNCS, 12.2 cm text width) version.

  python -m analysis.paper_figures results/h1/main_v3.jsonl [--out papers/aina2027/figures]

Writes vector PDF + 300 dpi PNG at the exact printed size (4.8 in wide, 6.5-7 pt text), so nothing is scaled down in
the manuscript: paper_map, paper_retained, paper_detect_recover. Numbers are the same pooled per-variant means and
95% CIs as Table 2 of the paper (25 runs per variant)."""
from __future__ import annotations

import argparse
import statistics as st
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

from sim.config import DEFAULT_MAP, FLOW_REGION  # noqa: E402
from analysis.plots import (AXIS, GRID, INK, INK2, MODE_LABEL, MUTED, SCEN, SCEN_COLOR, SURFACE, items_of, load,  # noqa: E402
                    mean_ci)
from sim.world import Grid, shortest_path  # noqa: E402

W = 4.8   # inches = 12.2 cm, the LNCS text width
# Row order of Table 2 in the paper: scenario, then variant label alphabetically (delay before drop, and so on).
TABLE_MODE_ORDER = ["delay", "drop", "phantom_idle", "phantom_busy", "phantom_obstacle", "position_noise",
                    "duplicate", "reroute", "hijack", "default", "adaptive", "random"]
ROOT = Path(__file__).resolve().parent.parent


def style() -> None:
    plt.rcParams.update({
        # embed TrueType (not Type 3) fonts: crisp in every viewer and accepted by publisher PDF checks
        "pdf.fonttype": 42, "ps.fonttype": 42,
        "font.family": "DejaVu Sans", "font.size": 7, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.labelsize": 7,
        "xtick.color": MUTED, "ytick.color": INK2, "xtick.labelsize": 6.5, "ytick.labelsize": 6.5,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False})


def save(fig, out: Path, name: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight", pad_inches=0.02)
    fig.savefig(out / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print("wrote", out / f"{name}.pdf")


def _table_order(rows):
    """Variants in the row order of Table 2 (the figures follow the table)."""
    ao = {a: i for i, (a, _) in enumerate(SCEN)}
    return sorted(items_of(rows), key=lambda k: (ao.get(k[0], 99), TABLE_MODE_ORDER.index(k[1])))


def _rows_layout(items):
    """y position per variant with a small gap between scenarios; row label 'S1 drop messages'."""
    y, pos, last = 0.0, {}, None
    for it in items:
        if last is not None and it[0] != last:
            y += 0.45
        pos[it] = y
        y += 1.0
        last = it[0]
    return pos, y


def _label(it) -> str:
    code = dict((a, n.split()[0]) for a, n in SCEN)[it[0]]
    return f"{code} {MODE_LABEL.get(it[1], it[1])}"


def fig_map(out: Path) -> None:
    """Study region only (the 161 x 63 benchmark map is described in the text)."""
    style()
    study = Grid.from_map_file(DEFAULT_MAP, FLOW_REGION)
    x0, y0, x1, y1 = FLOW_REGION
    crop = np.array(study.free, dtype=bool).reshape(study.height, study.width)[y0:y1, x0:x1]
    fig, ax = plt.subplots(figsize=(W, 2.0))
    ax.imshow(np.where(crop, 1, 0), cmap=ListedColormap(["#3e4c59", SURFACE]), interpolation="nearest",
              extent=(-0.5, x1 - 0.5, y1 - 0.5, -0.5), aspect="equal")
    ax.add_patch(Rectangle((2.5, -0.5), 20, y1, fc="#dcebf7", ec="none", zorder=1))
    ax.imshow(np.where(crop, np.nan, 1.0), cmap=ListedColormap(["#3e4c59"]), interpolation="nearest",
              extent=(-0.5, x1 - 0.5, y1 - 0.5, -0.5), zorder=2, vmin=0, vmax=1, aspect="equal")
    stations = [(1, y) for y in range(1, y1, 6) if study.passable((1, y))][:6]
    ax.scatter([s[0] for s in stations], [s[1] for s in stations], marker="s", s=14, c="#c2410c", zorder=5,
               edgecolors="white", linewidths=0.5)
    for i, (sx, sy) in enumerate(stations, 1):
        ax.text(sx + 1.8, sy, f"P{i}", color="#c2410c", fontsize=5.5, va="center", fontweight="bold", zorder=6)
    pickup, drop = (80, 16), stations[2]
    path = shortest_path(study, pickup, drop)
    if path:
        ax.plot([p[0] for p in path], [p[1] for p in path], color="#1f5fbf", lw=1.0, zorder=4)
        ax.scatter([pickup[0]], [pickup[1]], s=10, c="#1f5fbf", zorder=6, edgecolors="white", linewidths=0.4)
    ax.text(12.5, 25.5, "depot\n(start cells,\nparking bays)", color="#1b4f72", fontsize=5.8, ha="center",
            va="center", zorder=6)
    ax.set_xlim(-0.5, x1 - 0.5)
    ax.set_ylim(y1 - 0.5, -0.5)
    ax.set_xticks([0, 20, 40, 60, 80])
    ax.set_yticks([0, 10, 20, 30])
    ax.grid(False)
    ax.set_xlabel("x (cells)", labelpad=1)
    ax.set_ylabel("y (cells)", labelpad=1)
    handles = [Patch(fc="#3e4c59", label="shelving"), Patch(fc=SURFACE, ec=MUTED, lw=0.4, label="aisle"),
               Line2D([], [], marker="s", ls="", color="#c2410c", mec="white", ms=4, label="packing station P1-P6"),
               Line2D([], [], color="#1f5fbf", lw=1.0, label="example pick-to-station path")]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=4, frameon=False, fontsize=6,
              handlelength=1.2, columnspacing=1.0, handletextpad=0.4)
    save(fig, out, "paper_map")


def fig_retained(rows: list[dict], out: Path) -> None:
    style()
    items = _table_order(rows)
    pos, ymax = _rows_layout(items)
    fig, ax = plt.subplots(figsize=(W, 0.165 * ymax + 0.62))
    for it in items:
        xs = [100 * r["tp_ratio"] for r in rows if (r["attack"], r["mode"] or "default") == it
              and r["tp_ratio"] is not None]
        m, h = mean_ci(xs)
        c = SCEN_COLOR[it[0]]
        ax.plot([m - h, m + h], [pos[it]] * 2, color=c, lw=1.1, solid_capstyle="round")
        ax.plot([m], [pos[it]], "o", ms=3.6, color=c, mec=SURFACE, mew=0.5)
    ax.axvline(100, color=INK2, lw=0.7, ls=(0, (4, 3)))
    ax.set_ylim(ymax - 0.4, -0.7)
    ax.set_yticks([pos[i] for i in items])
    ax.set_yticklabels([_label(i) for i in items])
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(68, 104)
    ax.set_xlabel("Throughput retained (% of paired no-attack run; mean, 95% CI, 25 runs)", labelpad=2)
    save(fig, out, "paper_retained")


def fig_detect_recover(rows: list[dict], out: Path) -> None:
    style()
    items = _table_order(rows)
    pos, ymax = _rows_layout(items)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(W, 0.165 * ymax + 0.62), sharey=True,
                                 gridspec_kw={"width_ratios": [1, 1], "wspace": 0.08})
    for it in items:
        rs = [r for r in rows if (r["attack"], r["mode"] or "default") == it]
        c = SCEN_COLOR[it[0]]
        for ax, key, ok in ((a1, "mttd", lambda r: "detect" in r["parts"]), (a2, "recovery_time", lambda r: True)):
            sub = [r for r in rs if ok(r)]
            vals = [r[key] for r in sub if r[key] is not None]
            miss = len(sub) - len(vals)
            if vals and len(vals) >= 0.5 * len(sub):
                m, h = mean_ci(vals)
                ax.plot([max(0, m - h), m + h], [pos[it]] * 2, color=c, lw=1.1, solid_capstyle="round")
                ax.plot([m], [pos[it]], "o", ms=3.4, color=c, mec=SURFACE, mew=0.5)
            note = "n/a" if not sub else (f"{miss}/{len(sub)} " + ("undetected" if key == "mttd" else "not recovered")
                                          if miss else "")
            if key == "mttd" and vals and len(vals) < 0.5 * len(sub):
                # mean of the detected runs lies beyond the axis: give it as text, with the same value as Table 2
                ax.text(0.98, pos[it] - 0.22, note, transform=ax.get_yaxis_transform(), ha="right", va="center",
                        fontsize=5.2, color=INK2)
                ax.text(0.98, pos[it] + 0.26, f"mean of {len(vals)} detected: {mean_ci(vals)[0]:.1f} \u2192",
                        transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=5.2, color=c)
            elif note:
                ax.text(0.98, pos[it] + 0.42, note, transform=ax.get_yaxis_transform(), ha="right", va="center",
                        fontsize=5.2, color=INK2)
    a1.set_ylim(ymax - 0.4, -0.7)
    a1.set_yticks([pos[i] for i in items])
    a1.set_yticklabels([_label(i) for i in items])
    for ax in (a1, a2):
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="y", visible=False)
        ax.set_xlim(left=0)
    a1.set_xlabel("Detection (ticks after start)", labelpad=2)
    a2.set_xlabel("Recovery (ticks after end)", labelpad=2)
    save(fig, out, "paper_detect_recover")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--out", default=str(ROOT / "papers" / "aina2027" / "figures"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    rows = load([a.file])
    fig_map(out)
    fig_retained(rows, out)
    fig_detect_recover(rows, out)


if __name__ == "__main__":
    main()
