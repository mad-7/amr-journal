"""Stage H analysis: a fair generic baseline and the stall rule (docs/h2/h2_fairbaseline_plan.md).

  python -m analysis.h2_fair results/h2/h2_H.jsonl [--out docs/h2/h2_fair.md]

Seeds 100 to 139. Conditions: C1, C2, C1s(T) = C1 plus the stall detector alone with persistence T in {2, 4, 8, 15, 30} ticks (no
anomaly, no deviation), and C1g(T) = C1 with a blockage-unaware no-progress timeout of T in {8, 15} ticks. `random` has all nine
conditions, `drop` has C1, C2 and C1s(8); 8 and 12 robots.

Primary family (Holm over 4, alpha 0.05, sign-flip randomization test as in analysis.h2_conf): on `random`, at 8 and 12 robots, C1s(8)
against C1 and C2 against C1, on orders lost over the whole run (effect = orders lost under C1 minus under the condition; positive =
better). Reading rule for C1s(8) against C2 (estimation only): see `reading()`. Everything else is exploratory."""
from __future__ import annotations

import argparse
from pathlib import Path

from analysis.h2_ablation import lost, paired
from analysis.h2_conf import flip_p, verdict
from experiments.h2_experiments import FIRST_H_SEED, GEN_T, STALL_T
from analysis.h2_extra import censored_latency, with_cap
from analysis.h2_report import baseline_health, bootstrap_ci, check_integrity, fmt_ci, holm, load, mean_str

SIZES = (8, 12)
RANDOM = ("actuation_stop", "random")
DROP = ("comm_loss", "drop")
BUDGET = 0.1


def label(r: dict) -> str | None:
    cfg = r["cell"].get("cfg", {})
    if set(cfg) - {"trigger_mode", "stall_ticks", "generic_timeout"}:
        return None
    mode = cfg.get("trigger_mode")
    if mode == "generic":
        t = cfg.get("generic_timeout", 60)
        return "C1" if t == 60 else f"C1g-{t}"
    if mode == "ids":
        return "C2"
    if mode == "stallonly":
        return f"C1s-{cfg.get('stall_ticks', 8)}"
    return None


def index(rows: list[dict]) -> dict:
    idx = {}
    for r in rows:
        lab = label(r)
        if lab is not None:
            idx[(lab, r["n_robots"], r["attack"], r["mode"], r["seed"])] = r
    return idx


def runs(idx: dict, lab: str, n: int, atk: str, mode: str) -> list:
    return [r for k, r in idx.items() if k[:4] == (lab, n, atk, mode)]


def mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else float("nan")


def primary(idx: dict) -> tuple[list[str], dict]:
    rows = []
    for cond in ("C1s-8", "C2"):
        for n in SIZES:
            d = paired(idx, "C1", cond, n, *RANDOM, lost)          # orders lost under C1 minus under the condition
            if d:
                rows.append((cond, n, d, flip_p(d)))
    adj = holm([r[3] for r in rows]) if rows else []
    out = ["## 1. Primary family: C1s(8) and C2 against C1 on random (orders lost, whole run; Holm over 4)", "",
           "Effect = orders lost under C1 minus under the condition, paired per seed (positive = the condition is better). C1s(8) is C1 plus the "
           "stall detector alone (persistence 8 ticks, no anomaly, no deviation). The tests of C2 are a third replication of the confirmed "
           "comparison. Sign-flip randomization test, two-sided.", "",
           "| condition | robots | pairs | effect, orders (mean [95% CI]) | p | p_Holm | verdict |", "|---|---|---|---|---|---|---|"]
    res = {}
    for (cond, n, d, p), pa in zip(rows, adj):
        v = verdict(mean(d), pa)
        res[(cond, n)] = (mean(d), pa, v)
        out.append(f"| {cond} | {n} | {len(d)} | {fmt_ci(d)} | {p:.4f} | {pa:.4f} | {v} |")
    return out + [""], res


def reading(idx: dict, res: dict) -> list[str]:
    out = ["## 2. Reading rule: does the stall rule alone reproduce the C2 benefit?", "",
           "Reading (fixed in the plan): 'reproduces' if C1s(8) against C1 is confirmed at every size at which C2 against C1 is confirmed and the 95% "
           "interval of (orders lost under C1s(8) minus under C2) lies inside plus or minus the estimated C2-against-C1 effect at that size; "
           "'not shown to reproduce' otherwise; 'not applicable' if C2 against C1 is confirmed at no size. No equivalence is claimed.", "",
           "| robots | C2 against C1 | C1s(8) against C1 | C1s(8) minus C2 [95% CI] | interval inside +/- the C2 effect |", "|---|---|---|---|---|"]
    verdicts = []
    for n in SIZES:
        c2, c1s = res.get(("C2", n)), res.get(("C1s-8", n))
        d = paired(idx, "C1s-8", "C2", n, *RANDOM, lost)
        if not (c2 and c1s and d):
            continue
        m, lo, hi = bootstrap_ci(d)
        eff = c2[0]
        inside = eff > 0 and (-eff <= lo) and (hi <= eff)
        out.append(f"| {n} | {c2[0]:+.1f} ({c2[2]}) | {c1s[0]:+.1f} ({c1s[2]}) | {fmt_ci(d)} | {'yes' if inside else 'no'} |")
        if c2[2] == "confirmed":
            verdicts.append(c1s[2] == "confirmed" and inside)
    reading_text = "not applicable" if not verdicts else ("reproduces" if all(verdicts) else "not shown to reproduce")
    return out + ["", f"**Reading: {reading_text}.**", ""]


def sweep(idx: dict) -> list[str]:
    out = []
    labels = ["C1", "C2"] + [f"C1s-{t}" for t in STALL_T] + [f"C1g-{t}" for t in GEN_T]
    for n in SIZES:
        out += [f"## 3. Exploratory: persistence sweep on random, {n} robots", "",
                "Per condition: orders lost (mean over runs), benefit against C1 and the difference to C2 (orders lost of the condition minus C2; "
                "positive = worse than C2), the share of attacked robots detected, the censored detection latency (undetected counted at 350 ticks), "
                "unnecessary recovery actions and clean-run alerts per run. No multiplicity correction.", "",
                "| condition | runs | orders lost | benefit against C1 [95% CI] | condition minus C2 [95% CI] | detected | censored detection latency | "
                "unnecessary actions | clean-run alerts |", "|" + "---|" * 9]
        for lab in labels:
            rs = runs(idx, lab, n, *RANDOM)
            if not rs:
                continue
            att = sum(r["alert_stats"]["robots_attacked"] for r in rs)
            det = sum(r["alert_stats"]["robots_detected"] for r in rs)
            cl = [v for v in (censored_latency(with_cap(r)) for r in rs) if v is not None]
            vs1 = fmt_ci(paired(idx, "C1", lab, n, *RANDOM, lost)) if lab != "C1" else "-"
            vs2 = fmt_ci(paired(idx, lab, "C2", n, *RANDOM, lost)) if lab not in ("C1", "C2") else "-"
            out.append(f"| {lab} | {len(rs)} | {mean_str([lost(r) for r in rs])} | {vs1} | {vs2} | {det}/{att} ({100 * det / att:.0f}%) | "
                       f"{mean_str(cl)} | {mean_str([r['alert_stats']['actions_unnecessary'] for r in rs])} | "
                       f"{mean_str([r['base_alert_stats']['alerts'] for r in rs])} |")
        out.append("")
    return out


def blockage(idx: dict) -> list[str]:
    out = ["## 4. Exploratory: blockage-unaware timer against the stall rule at the same persistence (random)", "",
           "Orders lost under C1g(T) minus under C1s(T), paired per seed (positive = the blockage-unaware timer is worse), and clean-run alerts per run.", "",
           "| T (ticks) | robots | pairs | C1g(T) minus C1s(T) [95% CI] | clean-run alerts C1g / C1s |", "|---|---|---|---|---|"]
    for t in GEN_T:
        for n in SIZES:
            d = paired(idx, f"C1g-{t}", f"C1s-{t}", n, *RANDOM, lost) if t in STALL_T else []
            g, s = runs(idx, f"C1g-{t}", n, *RANDOM), runs(idx, f"C1s-{t}", n, *RANDOM)
            if g:
                out.append(f"| {t} | {n} | {len(d)} | {fmt_ci(d) if d else 'n/a'} | "
                           f"{mean_str([r['base_alert_stats']['alerts'] for r in g])} / {mean_str([r['base_alert_stats']['alerts'] for r in s])} |")
    return out + [""]


def drop_table(idx: dict) -> list[str]:
    out = ["## 5. Exploratory: drop (C1, C2 and C1s(8))", "",
           "Orders lost per condition and the paired differences (benefit against C1: orders lost under C1 minus under the condition; "
           "condition minus C2: positive = worse than C2).", "",
           "| robots | condition | runs | orders lost | benefit against C1 [95% CI] | condition minus C2 [95% CI] |", "|---|---|---|---|---|---|"]
    for n in SIZES:
        for lab in ("C1", "C2", "C1s-8"):
            rs = runs(idx, lab, n, *DROP)
            if not rs:
                continue
            vs1 = fmt_ci(paired(idx, "C1", lab, n, *DROP, lost)) if lab != "C1" else "-"
            vs2 = fmt_ci(paired(idx, lab, "C2", n, *DROP, lost)) if lab not in ("C1", "C2") else "-"
            out.append(f"| {n} | {lab} | {len(rs)} | {mean_str([lost(r) for r in rs])} | {vs1} | {vs2} |")
    return out + [""]


def absolute(idx: dict) -> list[str]:
    """Added AFTER the results were seen (not in the plan): orders lost is measured against the paired no-attack run of the same
    configuration, so a condition that wrecks clean-run throughput (a blockage-unaware short timer) has a wrecked reference and a small
    'loss'. Absolute orders completed under attack are comparable across conditions."""
    out = ["## 7. Absolute orders (added after the results were seen; exploratory)", "",
           "Orders lost is measured against the paired no-attack run of the same configuration. A condition that harms clean-run throughput "
           "(C1g, the blockage-unaware short timer) has a degraded reference, so its orders lost looks small while it completes far fewer "
           "orders. This table gives the mean orders completed in the no-attack reference run and in the attacked run on `random`, and the paired "
           "difference of attacked-run orders against C1 (positive = more orders than C1).", "",
           "| robots | condition | reference orders | attacked-run orders | orders lost | attacked-run orders minus C1 [95% CI] |", "|---|---|---|---|---|---|"]
    labels = ["C1", "C2"] + [f"C1s-{t}" for t in STALL_T] + [f"C1g-{t}" for t in GEN_T]
    for n in SIZES:
        for lab in labels:
            rs = runs(idx, lab, n, *RANDOM)
            if not rs:
                continue
            ref, att = mean([sum(r["base_series"]) for r in rs]), mean([sum(r["series"]) for r in rs])
            d = paired(idx, lab, "C1", n, *RANDOM, lambda r: sum(r["series"])) if lab != "C1" else []
            out.append(f"| {n} | {lab} | {ref:.1f} | {att:.1f} | {ref - att:.1f} | {fmt_ci(d) if d else '-'} |")
    return out + [""]


def budget(idx: dict) -> list[str]:
    out = ["## 6. Budget-matched persistence (descriptive)", "",
           f"Clean-run alerts per 1,000 robot-ticks of C1s(T), pooled over both fleet sizes, measured on the clean (paired baseline) runs of this stage. "
           f"The smallest T with a rate of at most {BUDGET} is the budget-matched persistence; it is reported, not used to choose a condition for the "
           "primary family.", "", "| T (ticks) | clean-run alerts per 1,000 robot-ticks | within the budget |", "|---|---|---|"]
    found = None
    for t in STALL_T:
        rs = [r for n in SIZES for r in runs(idx, f"C1s-{t}", n, *RANDOM)]
        if not rs:
            continue
        rate = 1000.0 * sum(r["base_alert_stats"]["alerts"] for r in rs) / sum(r["n_robots"] * r["n_ticks"] for r in rs)
        ok = rate <= BUDGET
        if ok and found is None:
            found = t
        out.append(f"| {t} | {rate:.3f} | {'yes' if ok else 'no'} |")
    return out + ["", f"Budget-matched persistence: {found if found is not None else 'none in the grid'}.", ""]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--seeds", type=int, default=40)
    ap.add_argument("--out", default="docs/h2/h2_fair.md")
    a = ap.parse_args(argv)
    rows = load(a.files)
    ok = check_integrity(rows, "H", a.seeds)
    flagged = baseline_health(rows)
    seeds = {r["seed"] for r in rows}
    if min(seeds) < FIRST_H_SEED:
        print(f"    PROBLEM: seeds below {FIRST_H_SEED} in the stage H file (they belong to earlier stages)")
        ok = False
    idx = index(rows)
    prim, res = primary(idx)
    lines = ["# H2 stage H: a fair generic baseline and the stall rule", "",
             f"Generated by `python -m analysis.h2_fair` from {', '.join(Path(f).name for f in a.files)}: {len(rows)} rows, seeds {min(seeds)} to {max(seeds)}. "
             f"Integrity: {'passed' if ok else 'PROBLEMS (see the console output)'}; collapsed baselines: {'none' if not flagged else 'PRESENT'}. "
             "Pre-specification: docs/h2/h2_fairbaseline_plan.md.", ""]
    lines += prim + reading(idx, res) + sweep(idx) + blockage(idx) + drop_table(idx) + budget(idx) + absolute(idx)
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {a.out}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
