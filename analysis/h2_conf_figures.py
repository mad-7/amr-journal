"""Figures of the confirmatory run (docs/h2/h2_confirmatory_plan.md). Numbers come from analysis.h2_conf; nothing is recomputed here.

  python -m analysis.h2_conf_figures results/h2/h2_CONF.jsonl --pilot results/h2/h2_A.jsonl --pilot-f results/h2/h2_F.jsonl

  h2_conf_forest        the two pre-specified families: effect on orders lost with 95% CI, the pilot estimate beside it,
                        and the Holm-adjusted verdict
  h2_conf_exploratory   all four attacks, C2 against C1, on orders lost and on restore80 (exploratory, uncorrected)
"""
from __future__ import annotations

import argparse
from pathlib import Path

from analysis import plots
from analysis.h2_ablation import index, lost, paired
from analysis.h2_conf import ALL_ATTACKS, FAMILY1, FAMILY2, SIZES, family, verdict
from analysis.h2_report import bootstrap_ci, load, restore

CONF_COLOR = "#0b0b0b"
PILOT_COLOR = "#898781"


def label(attack: str, mode: str, n: int, removed: str | None = None) -> str:
    base = plots.MODE_LABEL.get(mode, mode)
    return f"{base}, {removed} removed ({n})" if removed else f"{base} ({n})"


def draw_row(ax, y: float, d: list[float], color: str, pil: list[float] | None = None) -> None:
    mean, lo, hi = bootstrap_ci(d)
    ax.errorbar(mean, y, xerr=[[mean - lo], [hi - mean]], fmt="o", ms=4, lw=1.3, color=color, zorder=3)
    if pil:
        pm, plo, phi = bootstrap_ci(pil)
        ax.errorbar(pm, y + 0.22, xerr=[[pm - plo], [phi - pm]], fmt="D", ms=3, lw=0.8, mfc="none", mec=PILOT_COLOR,
                    color=PILOT_COLOR, zorder=2)


def forest(f1: list, f2: list, pilot_f: dict | None, tag: str, outdir: Path) -> None:
    plots.OUT = outdir
    plots.style()
    plt = plots.plt
    fig, axes = plt.subplots(2, 1, figsize=(6.6, 5.0))
    panels = [(axes[0], f1, "Claim 1: C2 against C1\n(orders lost under C1 minus under C2)"),
              (axes[1], f2, "Claim 2: detector removed from C2\n(orders lost without it minus with full C2)")]
    for ax, rows, title in panels:
        ys, labels = [], []
        for i, (it, n, d, p, pa, pil) in enumerate(rows):
            if len(it) == 3 and pilot_f is not None:
                pil = paired(pilot_f, f"C2-{it[2]}", "C2", n, it[0], it[1], lost)
            y = len(rows) - 1 - i
            draw_row(ax, y, d, plots.SCEN_COLOR.get(it[0], plots.SLOTS[0]), pil or None)
            ok = verdict(sum(d) / len(d), pa) == "confirmed"
            ptxt = "< 0.001" if pa < 0.001 else f"{pa:.3f}"
            ax.text(1.02, y, f"p_Holm {ptxt}  {'confirmed' if ok else 'not confirmed'}", transform=ax.get_yaxis_transform(),
                    fontsize=6.3, color=plots.INK if ok else plots.MUTED, va="center", ha="left")
            ys.append(y)
            labels.append(label(it[0], it[1], n, it[2] if len(it) == 3 else None))
        ax.axvline(0, color=plots.MUTED, lw=0.8)
        ax.set_yticks(ys)
        ax.set_yticklabels(labels, fontsize=6.8)
        ax.set_ylim(-0.6, len(rows) - 0.3)
        ax.set_title(title, fontsize=7.2, loc="left")
        ax.set_xlabel("orders per run (positive = C2 / the detector better)")
    fig.subplots_adjust(hspace=0.75, right=0.74)
    plots.finish(fig, "h2_conf_forest", tag,
                 ("Filled circle: confirmatory run (seeds 20 to 59, 40 pairs), mean with 95% bootstrap CI. Open diamond: pilot (seeds 0 to 19, "
                  "20 pairs), shifted up.",
                  "Sign-flip randomization test, Holm within each family of four, alpha 0.05; confirmed = p_Holm below 0.05 and a positive estimate."))


def exploratory(idx: dict, tag: str, outdir: Path) -> None:
    plots.OUT = outdir
    plots.style()
    plt = plots.plt
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0))
    rows = [(a, m, n) for a, m in ALL_ATTACKS for n in SIZES]
    specs = [("Orders lost: C1 minus C2", lambda r: lost(r)), ("restore80: C1 minus C2 (ticks)", lambda r: restore(r)[0])]
    for ax, (title, f) in zip(axes, specs):
        for i, (a, m, n) in enumerate(rows):
            d = paired(idx, "C1", "C2", n, a, m, f)
            if d:
                draw_row(ax, len(rows) - 1 - i, d, plots.SCEN_COLOR.get(a, plots.SLOTS[0]))
        ax.axvline(0, color=plots.MUTED, lw=0.8)
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([label(a, m, n) for a, m, n in reversed(rows)] if ax is axes[0] else [], fontsize=6.8)
        ax.set_ylim(-0.6, len(rows) - 0.4)
        ax.set_title(title, fontsize=7.4, loc="left")
        ax.set_xlabel("benefit of C2 (positive = better)")
    plots.finish(fig, "h2_conf_exploratory", tag,
                 ("Exploratory, no multiplicity correction. Mean paired difference over 40 seeds (20 to 59) with 95% bootstrap CI.",
                  "restore80 uses a 100-tick trailing window and depends on it (docs/h2/h2_results_summary.md section 5b)."))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--pilot", default=None, help="stage A file (pilot, seeds 0-19)")
    ap.add_argument("--pilot-f", default=None, help="stage F file (pilot ablation, seeds 0-19); needs --pilot for C2")
    ap.add_argument("--outdir", default=str(Path(__file__).resolve().parent.parent / "docs" / "h2" / "figures"))
    a = ap.parse_args(argv)
    idx = index(load(a.files))
    pilot = index(load([a.pilot])) if a.pilot else None
    pilot_f = index(load([a.pilot, a.pilot_f])) if a.pilot and a.pilot_f else None
    f1, f2 = family(idx, FAMILY1, pilot), family(idx, FAMILY2, None)
    seeds = sorted({k[4] for k in idx})
    tag = f"Confirmatory run: seeds {seeds[0]} to {seeds[-1]}; the analysis was fixed and committed before the data"
    out = Path(a.outdir)
    forest(f1, f2, pilot_f, tag, out)
    exploratory(idx, tag, out)


if __name__ == "__main__":
    main()
