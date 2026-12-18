"""Confirmatory analysis of the H2 run on new seeds, exactly as pre-specified in docs/h2/h2_confirmatory_plan.md.

  python -m analysis.h2_conf results/h2/h2_CONF.jsonl --pilot results/h2/h2_A.jsonl [--out docs/h2/h2_confirmatory_results.md]

Primary outcome: orders lost against the paired no-attack run over the whole run. Test: paired sign-flip randomization
test of the mean difference, two-sided, N_FLIPS flips, seed 0. Family 1 (C2 against C1: drop and random actuation stop,
8 and 12 robots) and family 2 (the matched detector removed: anomaly under drop, stall under the random actuation stop,
8 and 12 robots) are each Holm-corrected at alpha 0.05. A claim is confirmed only if p_Holm < 0.05 and the estimate is
positive. Everything else (restore80, last400, reroute, phantom_busy, other splits) is exploratory and labelled so."""
from __future__ import annotations

import argparse
import random
from pathlib import Path

from analysis.h2_ablation import index, lost, paired
from experiments.h2_experiments import FIRST_CONF_SEED, build
from analysis.h2_report import baseline_health, check_integrity, fmt_ci, holm, load, restore, last400

N_FLIPS = 100_000
ALPHA = 0.05
FAMILY1 = [("comm_loss", "drop"), ("actuation_stop", "random")]
FAMILY2 = [("comm_loss", "drop", "anomaly"), ("actuation_stop", "random", "stall")]
SIZES = (8, 12)
ALL_ATTACKS = [("comm_loss", "drop"), ("false_status", "phantom_busy"), ("command_injection", "reroute"),
               ("actuation_stop", "random")]


def flip_p(d: list[float], flips: int = N_FLIPS, seed: int = 0) -> float:
    """Two-sided paired sign-flip randomization test of mean(d) = 0, p = (count + 1) / (flips + 1)."""
    if not d or all(x == 0 for x in d):
        return 1.0
    obs = abs(sum(d))
    rng = random.Random(seed)
    cnt = 0
    for _ in range(flips):
        if abs(sum(x if rng.random() < 0.5 else -x for x in d)) >= obs - 1e-9:
            cnt += 1
    return (cnt + 1) / (flips + 1)


def verdict(mean: float, p_adj: float) -> str:
    return "confirmed" if (p_adj < ALPHA and mean > 0) else "not confirmed"


def mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else float("nan")


def family(idx: dict, items: list, pilot: dict | None) -> list[tuple]:
    """Rows of one confirmatory family. items: (attack, mode) for family 1, (attack, mode, detector) for family 2."""
    rows = []
    for it in items:
        for n in SIZES:
            atk, mode = it[0], it[1]
            if len(it) == 2:
                d = paired(idx, "C1", "C2", n, atk, mode, lost)
                pil = paired(pilot, "C1", "C2", n, atk, mode, lost) if pilot else []
            else:
                d = paired(idx, f"C2-{it[2]}", "C2", n, atk, mode, lost)
                pil = []
            rows.append((it, n, d, flip_p(d), pil))
    adj = holm([r[3] for r in rows])
    out = []
    for (it, n, d, p, pil), pa in zip(rows, adj):
        out.append((it, n, d, p, pa, pil))
    return out


def fmt_row(it, n, d, p, pa, pil) -> str:
    name = f"{it[0]} / {it[1]}" + (f", {it[2]} removed" if len(it) == 3 else "")
    pm = f"{mean(pil):+.1f}" if pil else "-"
    return (f"| {name} | {n} | {len(d)} | {fmt_ci(d)} | {pm} | {p:.4f} | {pa:.4f} | {verdict(mean(d), pa)} |")


HEAD = ("| comparison | robots | pairs | effect, orders (mean [95% CI]) | pilot estimate (seeds 0-19) | p | p_Holm | verdict |\n"
        "|---|---|---|---|---|---|---|---|")


def exploratory(idx: dict) -> list[str]:
    out = ["## 3. Exploratory: all four attacks, C2 against C1 (no multiplicity correction)", "",
           "Benefit of C2 over C1, paired per seed, mean [95% bootstrap CI]; positive = C2 better. restore80 uses the primary "
           "rule (100-tick window, 60 sustain), which depends on that window (docs/h2/h2_results_summary.md 5b). Unadjusted "
           "p of the sign-flip test on orders lost.", "",
           "| attack | robots | pairs | orders lost, whole run | p | restore80 | last400 | orders lost, during attack | orders lost, after attack |",
           "|---|---|---|---|---|---|---|---|---|"]
    for atk, mode in ALL_ATTACKS:
        for n in SIZES:
            d = paired(idx, "C1", "C2", n, atk, mode, lost)
            if not d:
                continue
            rr = paired(idx, "C1", "C2", n, atk, mode, lambda r: restore(r)[0])
            l4 = [-x for x in paired(idx, "C1", "C2", n, atk, mode, last400)]
            dur = paired(idx, "C1", "C2", n, atk, mode, lambda r: sum(r["base_series"][r["t_start"]:r["t_start"] + r["duration"]])
                         - sum(r["series"][r["t_start"]:r["t_start"] + r["duration"]]))
            aft = paired(idx, "C1", "C2", n, atk, mode, lambda r: sum(r["base_series"][r["t_start"] + r["duration"]:])
                         - sum(r["series"][r["t_start"] + r["duration"]:]))
            out.append(f"| {atk} / {mode} | {n} | {len(d)} | {fmt_ci(d)} | {flip_p(d):.4f} | {fmt_ci(rr)} | {fmt_ci(l4)} | "
                       f"{fmt_ci(dur)} | {fmt_ci(aft)} |")
    return out + [""]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--pilot", default=None, help="stage A file of the pilot (seeds 0-19), shown next to the estimates")
    ap.add_argument("--seeds", type=int, default=40)
    ap.add_argument("--out", default="docs/h2/h2_confirmatory_results.md")
    a = ap.parse_args(argv)
    rows = load(a.files)
    ok = check_integrity(rows, "CONF", a.seeds)
    flagged = baseline_health(rows)
    seeds = {r["seed"] for r in rows}
    if min(seeds) < FIRST_CONF_SEED:
        print(f"    PROBLEM: seeds below {FIRST_CONF_SEED} in the confirmatory file (they belong to the pilot)")
        ok = False
    idx = index(rows)
    pilot = index(load([a.pilot])) if a.pilot else None
    f1 = family(idx, FAMILY1, pilot)
    f2 = family(idx, FAMILY2, None)
    lines = ["# H2 confirmatory results (new seeds; analysis as pre-specified in docs/h2/h2_confirmatory_plan.md)", "",
             f"Generated by `python -m analysis.h2_conf` from {', '.join(Path(f).name for f in a.files)}: {len(rows)} rows, "
             f"seeds {min(seeds)} to {max(seeds)}. Integrity: {'passed' if ok else 'PROBLEMS (see the console output)'}; "
             f"collapsed baselines: {'none' if not flagged else 'PRESENT'}.", "",
             "## 1. Family 1: C2 against C1 on orders lost (Holm over 4)", "",
             "Effect = orders lost under C1 minus under C2, paired per seed (positive = C2 better).", "", HEAD]
    lines += [fmt_row(*r) for r in f1] + ["",
             "## 2. Family 2: matched detector removed from C2 (Holm over 4)", "",
             "Effect = orders lost without the detector minus with full C2 (positive = the detector helps).", "", HEAD]
    lines += [fmt_row(*r) for r in f2] + [""]
    lines += exploratory(idx)
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {a.out}")
    for r in f1 + f2:
        print(fmt_row(*r))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
