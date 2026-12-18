"""Compact two-panel figure for the ICICDC paper (papers/icicdc). Numbers come from the repository's analysis functions; nothing is recomputed here.

  python -m analysis.icicdc_figures results/h2/h2_CONF.jsonl results/h2/h2_H.jsonl [--out papers/icicdc/figures/fig_results.pdf]

(a) the eight confirmatory tests (effect on orders lost, 95% bootstrap interval; filled = confirmed in the plan's two families of four)
(b) the stall rule alone against C1 on random as a function of its persistence, at 8 and 12 robots, with C2 as a dashed line
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from analysis import plots
from analysis.h2_ablation import index as abl_index
from analysis.h2_ablation import lost, paired
from analysis.h2_conf import FAMILY1, FAMILY2, family, verdict
from experiments.h2_experiments import STALL_T
from analysis.h2_fair import index as fair_index
from analysis.h2_report import bootstrap_ci, load

COLORS = {8: "#2a78d6", 12: "#eb6834"}


def conf_rows(idx: dict) -> list[tuple]:
    rows = []
    for fam, items in ((1, FAMILY1), (2, FAMILY2)):
        for it, n, d, _p, pa, _pil in family(idx, items, None):
            mode = it[1]
            lab = (f"{mode}, {n}" if fam == 1 else f"{mode} $-$ {it[2]}, {n}")
            rows.append((fam, lab, n, d, verdict(sum(d) / len(d), pa) == "confirmed"))
    return rows


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("conf")
    ap.add_argument("fair")
    ap.add_argument("--out", default="papers/icicdc/figures/fig_results.pdf")
    a = ap.parse_args(argv)
    plots.style()
    plt.rcParams.update({"pdf.fonttype": 42, "font.size": 7, "axes.labelsize": 7, "xtick.labelsize": 6.5, "ytick.labelsize": 6.5, "axes.titlesize": 7.5})
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.1, 2.45), gridspec_kw={"width_ratios": [1.15, 1]})

    rows = conf_rows(abl_index(load([a.conf])))
    y = 0
    ticks, labels = [], []
    for fam in (1, 2):
        for _f, lab, n, d, ok in [r for r in rows if r[0] == fam]:
            m, lo, hi = bootstrap_ci(d)
            ax.errorbar(m, y, xerr=[[m - lo], [hi - m]], fmt="o", ms=3.6, lw=1.1, color=COLORS[n], mfc=COLORS[n] if ok else "white", mew=1.1, capsize=1.5)
            ticks.append(y)
            labels.append(lab)
            y += 1
        y += 0.6
    ax.axvline(0, color=plots.MUTED, lw=0.8)
    ax.set_yticks(ticks)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlabel("effect on orders lost (orders per run; positive = better)")
    ax.set_title("(a) confirmatory run", loc="left")

    fidx = fair_index(load([a.fair]))
    for n in (8, 12):
        xs, ms, los, his = [], [], [], []
        off = 0.95 if n == 8 else 1.05
        for t in STALL_T:
            d = paired(fidx, "C1", f"C1s-{t}", n, "actuation_stop", "random", lost)
            m, lo, hi = bootstrap_ci(d)
            xs.append(t * off)
            ms.append(m)
            los.append(m - lo)
            his.append(hi - m)
        bx.errorbar(xs, ms, yerr=[los, his], fmt="-o", ms=3.2, lw=1, color=COLORS[n], capsize=1.5, label=f"stall rule alone, {n} robots")
        c2 = paired(fidx, "C1", "C2", n, "actuation_stop", "random", lost)
        bx.axhline(sum(c2) / len(c2), color=COLORS[n], ls="--", lw=0.9)
    bx.axhline(0, color=plots.MUTED, lw=0.8)
    bx.set_xscale("log")
    bx.set_xticks(STALL_T)
    bx.set_xticklabels([str(t) for t in STALL_T])
    bx.minorticks_off()
    bx.set_xlabel("persistence of the stall rule (ticks)")
    bx.set_ylabel("benefit against C1 (orders)")
    bx.set_title("(b) stall rule alone, random", loc="left")
    bx.legend(fontsize=6, frameon=False, loc="lower left")
    fig.tight_layout(pad=0.4)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    fig.savefig(out.with_suffix(".png"), dpi=200, bbox_inches="tight")
    print("wrote", out)


if __name__ == "__main__":
    main()
