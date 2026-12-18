"""Results figures for the paper.  One command per figure family (all write PNG 300 dpi + vector PDF to docs/h1/figures/):

  python -m analysis.plots results  results/a.jsonl [results/b.jsonl ...] [--tag "text"] [--prefix name]
        -> <prefix>_retained_throughput, <prefix>_score_components, <prefix>_detect_recover
  python -m analysis.plots paired   results/archive/actuation_v2.jsonl --attack actuation_stop --a adaptive --b random
        -> paired_<a>_vs_<b>      (forest plot of matched differences, one panel per metric)
  python -m analysis.plots timeline --attack comm_loss --mode drop --n 12 --seed 0
        -> timeline_<attack>_<mode>   (rolling throughput, attack vs no-attack baseline)
  python -m analysis.plots scaling  [--run]   -> baseline_scaling   (--run first simulates the baselines)

Rules followed (dataviz skill): colour follows the entity (scenario / fleet size / score component keep their
colour in every figure), fixed categorical order from a validated palette, ordinal blue ramp for fleet size, one
axis per panel (no dual axes), thin marks, recessive grid, every series labelled directly (the palette has three
hues below 3:1 contrast on the surface, so labels carry identity), 95% confidence intervals shown, `--tag`
stamps a footer so pilot or old-code data cannot be mistaken for final results."""
from __future__ import annotations

import argparse
import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from sim.resilience import DEFAULT_WEIGHTS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "h1" / "figures"

SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
SLOTS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
ORDINAL = ["#86b6ef", "#5598e7", "#2a78d6", "#1c5cab", "#104281"]     # blue steps 250..650 (fleet size)

SCEN = [("comm_loss", "S1  Communication loss"), ("false_status", "S2  False status"),
        ("sensor_manipulation", "S3  Perception tampering"), ("command_injection", "S4  Command injection"),
        ("manager_outage", "S5  Manager outage"), ("actuation_stop", "S6  Motion termination")]
SCEN_COLOR = {a: SLOTS[i] for i, (a, _) in enumerate(SCEN)}
MODE_LABEL = {"drop": "drop messages", "delay": "delay messages (+20 ticks)",
              "phantom_idle": "report 'available' while busy", "phantom_busy": "report 'busy' while idle",
              "position_noise": "position noise", "phantom_obstacle": "false obstacle stops",
              "missed_obstacle": "missed obstacle", "hijack": "hijack idle robot", "duplicate": "duplicate task",
              "invalid": "malformed path", "reroute": "forged reroute", "default": "dispatcher down",
              "random": "random victims", "adaptive": "adaptive victims"}
MODE_ORDER = list(MODE_LABEL)
COMPONENTS = [("ops", "Throughput retained", 0), ("recovery", "Recovery", 1), ("detect", "Detection", 2),
              ("safety", "Safety", 3), ("integrity", "Integrity", 4)]
T975 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145,
        2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048,
        2.045, 2.042]


# ------------------------------------------------------------------ helpers
def style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 8, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": MUTED,
        "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "normal"})


def load(paths: list[str]) -> list[dict]:
    rows = []
    for p in paths:
        rows += [json.loads(line) for line in open(p, encoding="utf-8") if line.strip()]
    return rows


def mean_ci(xs: list[float]) -> tuple[float, float]:
    """mean and 95% half-width (t distribution); half-width 0 for a single value."""
    xs = [x for x in xs if x is not None]
    if not xs:
        return float("nan"), 0.0
    if len(xs) == 1:
        return xs[0], 0.0
    df = len(xs) - 1
    t = T975[df - 1] if df <= 30 else 1.96
    return st.mean(xs), t * st.stdev(xs) / math.sqrt(len(xs))


def finish(fig, name: str, tag: str | None, notes: tuple = ()) -> None:
    """Footnotes (tag first, then notes) stack below the figure at a fixed physical offset, so they never
    collide with axis labels whatever the figure height."""
    OUT.mkdir(parents=True, exist_ok=True)
    h = fig.get_figheight()
    for i, line in enumerate(([tag] if tag else []) + list(notes)):
        fig.text(0.005, -(0.22 + 0.16 * i) / h, line, color=MUTED, fontsize=6.5, ha="left", va="top")
    fig.savefig(OUT / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)
    print("wrote", OUT / f"{name}.png")


def items_of(rows: list[dict]) -> list[tuple[str, str]]:
    seen = {(r["attack"], r["mode"] or "default") for r in rows}
    ao = {a: i for i, (a, _) in enumerate(SCEN)}
    return sorted(seen, key=lambda k: (ao.get(k[0], 99), MODE_ORDER.index(k[1]) if k[1] in MODE_ORDER else 99))


def layout_rows(items: list[tuple[str, str]]):
    """y position of each item (top to bottom) with one header row per scenario."""
    y, pos, headers, last = 0.0, {}, {}, None
    for it in items:
        if it[0] != last:
            y += 0.45 if last is not None else 0.0
            headers[it[0]] = y
            y += 0.8
            last = it[0]
        pos[it] = y
        y += 1.0
    return pos, headers, y


def row_axes(fig_h: float, items: list[tuple[str, str]]):
    pos, headers, ymax = layout_rows(items)
    fig, ax = plt.subplots(figsize=(7.2, 0.30 * ymax + 1.3))
    ax.set_ylim(ymax, -0.8)
    ax.set_yticks([pos[i] for i in items])
    ax.set_yticklabels([MODE_LABEL.get(i[1], i[1]) for i in items], fontsize=7.5)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    scen_name = dict(SCEN)
    for a, y in headers.items():
        ax.text(-0.66, y, scen_name.get(a, a), transform=ax.get_yaxis_transform(), ha="left", va="center",
                fontsize=8, fontweight="bold", color=INK)
    return fig, ax, pos


# ------------------------------------------------------------------ results figures
def fig_retained_throughput(rows: list[dict], tag: str | None, prefix: str) -> None:
    style()
    items = items_of(rows)
    sizes = sorted({r["n_robots"] for r in rows})
    fig, ax, pos = row_axes(0, items)
    colors = dict(zip(sizes, ORDINAL[-len(sizes):] if len(sizes) <= len(ORDINAL) else ORDINAL))
    for it in items:
        for k, n in enumerate(sizes):
            xs = [100 * r["tp_ratio"] for r in rows if (r["attack"], r["mode"] or "default") == it
                  and r["n_robots"] == n and r["tp_ratio"] is not None]
            if not xs:
                continue
            m, h = mean_ci(xs)
            y = pos[it] + (k - (len(sizes) - 1) / 2) * 0.27
            ax.plot([m - h, m + h], [y, y], color=colors[n], lw=1.1, solid_capstyle="round")
            ax.plot([m], [y], "o", ms=3.9, color=colors[n], mec=SURFACE, mew=0.5)
    ax.axvline(100, color=INK2, lw=0.9, ls=(0, (4, 3)))
    ax.text(100.8, ax.get_ylim()[1] + 0.05, "baseline = 100%", color=INK2, fontsize=6.5, ha="left", va="top")
    ax.set_xlabel("Throughput retained under attack (% of baseline; mean and 95% CI)")
    handles = [Line2D([], [], marker="o", ls="-", color=colors[n], mec=SURFACE, ms=5, label=f"{n} robots")
               for n in sizes]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False, fontsize=7,
              ncol=len(sizes), handlelength=1.6, columnspacing=1.4)
    fig.subplots_adjust(left=0.40)
    finish(fig, f"{prefix}_retained_throughput", tag)


def _weights(parts: dict) -> dict:
    w = dict(DEFAULT_WEIGHTS)
    if "detect" not in parts:
        w.pop("detect")
        z = sum(w.values())
        w = {k: v / z for k, v in w.items()}
    return w


def fig_score_components(rows: list[dict], tag: str | None, prefix: str) -> None:
    style()
    items = items_of(rows)
    fig, ax, pos = row_axes(0, items)
    for it in items:
        rs = [r for r in rows if (r["attack"], r["mode"] or "default") == it]
        contrib = defaultdict(list)
        for r in rs:
            w = _weights(r["parts"])
            for key, _, _ in COMPONENTS:
                contrib[key].append(100 * w.get(key, 0.0) * r["parts"].get(key, 0.0))
        left = 0.0
        for key, _, slot in COMPONENTS:
            v = st.mean(contrib[key])
            ax.barh(pos[it], v, left=left, height=0.62, color=SLOTS[slot], edgecolor=SURFACE, linewidth=1.4)
            left += v
        ax.text(left + 1.0, pos[it], f"{st.mean(r['score'] for r in rs):.0f}", va="center", fontsize=7.5,
                color=INK, fontweight="bold")
    ax.set_xlim(0, 105)
    ax.set_xlabel("Resilience score (mean); segments = weighted components")
    handles = [Patch(fc=SLOTS[s], ec=SURFACE, label=lab) for _, lab, s in COMPONENTS]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=5, frameon=False, fontsize=7,
              handlelength=1.2, columnspacing=1.2)
    fig.subplots_adjust(left=0.40)
    outage = any(a == "manager_outage" for a, _ in items)
    finish(fig, f"{prefix}_score_components", tag,
           notes=("Detection is omitted for the dispatcher outage (weights renormalised).",) if outage else ())


def fig_detect_recover(rows: list[dict], tag: str | None, prefix: str) -> None:
    style()
    items = items_of(rows)
    pos, headers, ymax = layout_rows(items)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 0.30 * ymax + 1.3), sharey=True)
    a1.set_ylim(ymax, -0.8)
    a1.set_yticks([pos[i] for i in items])
    a1.set_yticklabels([MODE_LABEL.get(i[1], i[1]) for i in items], fontsize=7.5)
    scen_name = dict(SCEN)
    for a, y in headers.items():
        a1.text(-1.20, y, scen_name.get(a, a), transform=a1.get_yaxis_transform(), ha="left", va="center",
                fontsize=8, fontweight="bold", color=INK)
        a1.plot([-1.245], [y], marker="s", ms=5, color=SCEN_COLOR.get(a, MUTED), transform=a1.get_yaxis_transform(),
                clip_on=False)
    for ax in (a1, a2):
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="y", length=0)
    for it in items:
        rs = [r for r in rows if (r["attack"], r["mode"] or "default") == it]
        col = SCEN_COLOR.get(it[0], INK2)
        for ax, key, applicable in ((a1, "mttd", lambda r: "detect" in r["parts"]),
                                    (a2, "recovery_time", lambda r: True)):
            sub = [r for r in rs if applicable(r)]
            vals = [r[key] for r in sub if r[key] is not None]
            missing = len(sub) - len(vals)
            if vals and len(vals) >= 0.5 * len(sub):      # a mean of a few stray values would mislead
                m, h = mean_ci(vals)
                ax.plot([max(0, m - h), m + h], [pos[it]] * 2, color=col, lw=1.2, solid_capstyle="round")
                ax.plot([m], [pos[it]], "o", ms=4.8, color=col, mec=SURFACE, mew=0.6)
            note = ("n/a" if not sub else (f"{missing}/{len(sub)} " + ("undetected" if key == "mttd" else "never recovered"))
                    if (missing or not sub) else "")
            if note:
                ax.text(0.99, pos[it] + 0.42, note, transform=ax.get_yaxis_transform(), ha="right", va="center",
                        fontsize=6.5, color=INK2)
    a1.set_xlabel("Detection time (ticks after attack start)")
    a2.set_xlabel("Recovery time (ticks after attack end)")
    a1.set_xlim(left=0)
    a2.set_xlim(left=0)
    fig.subplots_adjust(left=0.37, right=0.97, wspace=0.08)
    finish(fig, f"{prefix}_detect_recover", tag)


# ------------------------------------------------------------------ paired comparison (forest plot)
PAIRED_METRICS = [("score", "Resilience score", lambda r: r["score"]),
                  ("tp", "Throughput retained (pp)", lambda r: 100 * r["tp_ratio"] if r["tp_ratio"] is not None else None),
                  ("events", "Safety events", lambda r: r.get("safety_events", r["safety_stops"])),
                  ("recovery", "Recovery time (ticks)", lambda r: r["recovery_time"])]


def fig_paired(rows: list[dict], attack: str, a: str, b: str, tag: str | None) -> None:
    style()
    key = lambda r: (r["n_robots"], r["cell"]["scope"], r["seed"])           # noqa: E731
    A = {key(r): r for r in rows if r["attack"] == attack and (r["mode"] == a)}
    B = {key(r): r for r in rows if r["attack"] == attack and (r["mode"] == b)}
    ks = sorted(set(A) & set(B))
    sizes = sorted({k[0] for k in ks})
    groups = [("all pairs", lambda k: True)] + [(f"{n} robots", (lambda n: lambda k: k[0] == n)(n)) for n in sizes]
    fig, axes = plt.subplots(1, len(PAIRED_METRICS), figsize=(7.2, 0.42 * len(groups) + 1.6), sharey=True)
    col = SCEN_COLOR.get(attack, SLOTS[0])
    for ax, (_, title, f) in zip(axes, PAIRED_METRICS):
        for gi, (gname, sel) in enumerate(groups):
            d = [f(A[k]) - f(B[k]) for k in ks if sel(k) and f(A[k]) is not None and f(B[k]) is not None]
            if len(d) >= 2:
                m, h = mean_ci(d)
                ax.plot([m - h, m + h], [gi, gi], color=col, lw=1.2, solid_capstyle="round")
                ax.plot([m], [gi], "o", ms=4.8 if gi else 6, color=col, mec=SURFACE, mew=0.6)
                ax.text(1.0, gi - 0.33, f"n={len(d)}", transform=ax.get_yaxis_transform(), ha="right",
                        va="center", fontsize=6, color=MUTED)
        ax.axvline(0, color=INK2, lw=0.9)
        ax.set_title(title, fontsize=7.5, color=INK, loc="left")
        ax.grid(axis="y", visible=False)
        ax.set_yticks(range(len(groups)))
        ax.set_yticklabels([g for g, _ in groups], fontsize=7.5)
        ax.tick_params(axis="y", length=0)
        ax.set_ylim(len(groups) - 0.4, -0.6)
    fig.subplots_adjust(bottom=0.27, top=0.86, wspace=0.12)
    fig.supxlabel(f"{a.capitalize()} minus {b} victims: mean and 95% CI of matched differences",
                  fontsize=7.5, color=INK2, y=0.08)
    finish(fig, f"paired_{a}_vs_{b}", tag)


# ------------------------------------------------------------------ one-run timeline
def fig_timeline(attack: str, mode: str | None, n: int, seed: int, start: int, duration: int, ticks: int,
                 scope: float, tag: str | None) -> None:
    """One paired run. Top: orders completed (cumulative), the gap is the work lost. Bottom: rolling throughput
    with the detection and recovery times. Event labels sit in the top margin, series labels outside the plot."""
    from itertools import accumulate

    from sim.attacks import ATTACKS
    from sim.config import flow_config
    from sim.evaluate import EvalParams, detection_time, recovery_time, rolling, run_baseline
    from sim.simulation import Simulation
    style()
    cfg = flow_config(n_robots=n, n_ticks=ticks, seed=seed, warmup_ticks=0)
    base = run_baseline(cfg)
    ids = list(range(max(1, math.ceil(scope * n))))
    kw = {"period": 1} if attack == "command_injection" else ({"period": 20, "n_victims": 1}
                                                              if attack == "actuation_stop" else {})
    atk = ATTACKS[attack](start, duration, ids, mode=mode, seed=seed, **kw)
    sim = Simulation(cfg, [atk])
    sim.run()
    att = sim.metrics.completions_per_tick
    p = EvalParams()
    w = p.recovery_window                     # same window as the recovery rule, so the curve matches the marker
    per_hour = 3600.0 / w
    cb, ca = list(accumulate(base["completions"])), list(accumulate(att))
    rb = [v * per_hour for v in rolling(base["completions"], w)]
    ra = [v * per_hour for v in rolling(att, w)]
    rec = recovery_time(att, base["completions"], start, start + duration, p)
    det = detection_time(sim.manager.events, start, ticks)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 5.0), sharex=True, gridspec_kw={"height_ratios": [1, 1]})
    x = list(range(ticks))
    for ax in (ax1, ax2):
        ax.axvspan(start, start + duration, color=GRID, alpha=0.9, lw=0)
    ax1.plot(x, cb, color=SLOTS[0], lw=1.7)
    ax1.plot(x, ca, color=SLOTS[1], lw=1.7)
    ax2.plot(x[w:], rb[w:], color=SLOTS[0], lw=1.5)
    ax2.plot(x[w:], ra[w:], color=SLOTS[1], lw=1.5)
    y1 = max(cb[-1], ca[-1]) * 1.05
    ax1.set_ylim(0, y1)
    ax1.text(start + duration / 2, y1 * 0.97, "attack\nwindow", ha="center", va="top", fontsize=7, color=INK2)
    for xv, lab in ([(start + det, f"detected\n+{det} ticks")] if det is not None else []) + \
                   ([(start + duration + rec, f"recovered\n+{rec} ticks after attack ends")]
                    if rec is not None else []):
        for ax in (ax1, ax2):
            ax.axvline(xv, color=INK2, lw=0.9, ls=(0, (2, 2)))
        ax1.text(xv, y1 * 1.04, lab, ha="center", va="bottom", fontsize=7, color=INK2)
    # series labels outside the plot, at the line ends
    for val, col, name in ((cb[-1], SLOTS[0], "no attack"), (ca[-1], SLOTS[1], "under attack")):
        ax1.text(ticks + 12, val, name, color=INK2, fontsize=7.5, va="center", ha="left", clip_on=False)
        ax1.plot([ticks + 2, ticks + 9], [val, val], color=col, lw=1.7, clip_on=False)
    ax1.set_ylabel("Orders completed\n(cumulative)")
    ax2.set_ylabel(f"Throughput\n(orders/hour, {w}-tick window)")
    ax2.set_ylim(bottom=0)
    ax2.set_xlim(0, ticks)
    ax2.set_xlabel("Simulated time (ticks, 1 tick = 1 s)")
    scen = dict(SCEN).get(attack, attack).strip()
    fig.suptitle(f"{scen}: {MODE_LABEL.get(mode or 'default', mode)} ({n} robots, seed {seed})", x=0.02, y=0.995,
                 ha="left", fontsize=8.5, color=INK)
    fig.subplots_adjust(right=0.86, top=0.84, hspace=0.12)
    finish(fig, f"timeline_{attack}_{mode or 'default'}_n{n}", tag,
           notes=(f"recovered = trailing {w}-tick throughput >= {int(100 * p.recovery_thresh)}% of baseline "
                  f"for {p.sustain} ticks",))


# ------------------------------------------------------------------ baseline scaling
def run_scaling(sizes: list[int], seeds: list[int], ticks: int, path: Path) -> None:
    from sim.config import flow_config
    from sim.simulation import Simulation
    done = {(r["n"], r["seed"]) for r in load([str(path)])} if path.exists() else set()
    with open(path, "a", encoding="utf-8") as f:
        for n in sizes:
            for s in seeds:
                if (n, s) in done:
                    continue
                r = Simulation(flow_config(n_robots=n, n_ticks=ticks, seed=s)).run()
                f.write(json.dumps({"n": n, "seed": s, "ticks": ticks, "tp": r["throughput_per_hour"],
                                    "cycle": r["cycle_time_mean_s"], "util": r["robot_utilization"],
                                    "wait": r["robot_waiting_share"]}) + "\n")
                f.flush()
                print("baseline", n, s, round(r["throughput_per_hour"]), flush=True)


def fig_scaling(path: Path, tag: str | None, name: str = "baseline_scaling") -> None:
    style()
    rows = load([str(path)])
    sizes = sorted({r["n"] for r in rows})
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9))
    for ax, key, lab in ((axes[0], "tp", "Throughput (orders/hour)"), (axes[1], "cycle", "Mean order cycle time (s)")):
        for n in sizes:
            for r in rows:
                if r["n"] == n and r[key] is not None:
                    ax.plot([n], [r[key]], "o", ms=3.2, color=SLOTS[0], alpha=0.35, mec="none")
        means = [mean_ci([r[key] for r in rows if r["n"] == n])[0] for n in sizes]
        ax.plot(sizes, means, "-o", color=SLOTS[0], lw=1.6, ms=4.5, mec=SURFACE, mew=0.6)
        ax.set_xlabel("Fleet size (robots)")
        ax.set_ylabel(lab)
        ax.set_xticks(sizes)
        ax.set_ylim(bottom=0)
    axes[0].set_title("No-attack baseline: throughput by fleet size", loc="left", fontsize=8.5, color=INK)
    axes[1].set_title("No-attack baseline: order cycle time by fleet size", loc="left", fontsize=8.5, color=INK)
    fig.subplots_adjust(bottom=0.2, wspace=0.28)
    finish(fig, name, tag, notes=("dots = individual seeds, line = mean",))


def fig_baseline_from_rows(rows: list[dict], tag: str | None) -> None:
    """No-attack baselines of a result file (one per fleet size and seed): throughput and baseline safety events."""
    style()
    seen: dict = {}
    for r in rows:
        seen[(r["n_robots"], r["seed"])] = (r["tp_base"], 100.0 * r["safety_events_base"]
                                            / max(1, r["tasks_completed_base"]))
    sizes = sorted({n for n, _ in seen})
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9))
    for ax, idx, lab in ((axes[0], 0, "Throughput (orders/hour)"),
                         (axes[1], 1, "Safety events per 100 orders")):
        for n in sizes:
            for (m, _), v in seen.items():
                if m == n:
                    ax.plot([n], [v[idx]], "o", ms=3.4, color=SLOTS[0], alpha=0.4, mec="none")
        ax.plot(sizes, [st.mean(v[idx] for (m, _), v in seen.items() if m == n) for n in sizes], "-o",
                color=SLOTS[0], lw=1.6, ms=4.5, mec=SURFACE, mew=0.6)
        ax.set_xlabel("Fleet size (robots)")
        ax.set_ylabel(lab)
        ax.set_xticks(sizes)
        ax.set_ylim(bottom=0)
    axes[0].set_title("No-attack baseline: throughput by fleet size", loc="left", fontsize=8.5, color=INK)
    axes[1].set_title("No-attack baseline: safety events by fleet size", loc="left", fontsize=8.5, color=INK)
    fig.subplots_adjust(bottom=0.2, wspace=0.28)
    finish(fig, "baseline_scaling", tag, notes=("dots = individual seeds, line = mean",))


# ------------------------------------------------------------------ CLI
def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="analysis.plots")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("results")
    r.add_argument("files", nargs="+")
    r.add_argument("--tag", default=None)
    r.add_argument("--prefix", default="results")
    p = sub.add_parser("paired")
    p.add_argument("file")
    p.add_argument("--attack", default="actuation_stop")
    p.add_argument("--a", default="adaptive")
    p.add_argument("--b", default="random")
    p.add_argument("--tag", default=None)
    t = sub.add_parser("timeline")
    t.add_argument("--attack", default="comm_loss")
    t.add_argument("--mode", default="drop")
    t.add_argument("--n", type=int, default=12)
    t.add_argument("--seed", type=int, default=0)
    t.add_argument("--start", type=int, default=400)
    t.add_argument("--duration", type=int, default=150)
    t.add_argument("--ticks", type=int, default=1200)
    t.add_argument("--scope", type=float, default=0.5)
    t.add_argument("--tag", default=None)
    s = sub.add_parser("scaling")
    s.add_argument("--run", action="store_true")
    s.add_argument("--cache", default=str(ROOT / "results" / "h1" / "baseline_scaling.jsonl"))
    s.add_argument("--name", default="baseline_scaling")
    s.add_argument("--sizes", default="4,8,12,16,20")
    s.add_argument("--seeds", default="0,1,2")
    s.add_argument("--ticks", type=int, default=1200)
    s.add_argument("--tag", default=None)
    a = ap.parse_args(argv)

    if a.cmd == "results":
        rows = load(a.files)
        fig_retained_throughput(rows, a.tag, a.prefix)
        fig_score_components(rows, a.tag, a.prefix)
        fig_detect_recover(rows, a.tag, a.prefix)
    elif a.cmd == "paired":
        fig_paired(load([a.file]), a.attack, a.a, a.b, a.tag)
    elif a.cmd == "timeline":
        fig_timeline(a.attack, a.mode, a.n, a.seed, a.start, a.duration, a.ticks, a.scope, a.tag)
    elif a.cmd == "scaling":
        path = Path(a.cache)
        if a.run:
            run_scaling([int(x) for x in a.sizes.split(",")], [int(x) for x in a.seeds.split(",")], a.ticks, path)
        fig_scaling(path, a.tag, a.name)


if __name__ == "__main__":
    main(sys.argv[1:])
