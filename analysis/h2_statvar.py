"""Stage G analysis: statistical detectors (C2b on goal progress, C2s on the stall signal) with three recovery actions.

  python -m analysis.h2_statvar results/h2/h2_G.jsonl [--out docs/h2/h2_statvariants.md]

Pre-specified in docs/h2/h2_statvariants_plan.md before the stage was run. Seeds 60 to 99, the two silent attacks (reroute, random
actuation stop), 8 and 12 robots. Conditions: C1, C2, and {C2b, C2s} x {requeue, rescue, both}.

Primary family (Holm over 8, alpha 0.05, sign-flip randomization test as in analysis.h2_conf): the attack-agnostic variants
C2b-both and C2s-both against C1 on orders lost over the whole run, for {reroute, random actuation stop} x {8, 12 robots}.
"Both" is the generic action (requeue the task, then rescue by contact); it uses no knowledge of the attack. Everything else
(other actions, the gap to C2, latencies, false alerts, restore80) is exploratory and labelled so."""
from __future__ import annotations

import argparse
from pathlib import Path

from analysis.h2_conf import flip_p, verdict
from experiments.h2_experiments import ACTIONS, FIRST_G_SEED, SILENT_ATTACKS, build
from analysis.h2_extra import censored_latency, with_cap
from analysis.h2_report import baseline_health, check_integrity, fmt_ci, holm, load, mean_str, restore

SIZES = (8, 12)
DETECTORS = ("C2b", "C2s")
ORDER = ["C1", "C2"] + [f"{d}-{a}" for d in DETECTORS for a in ACTIONS]


def lost(r: dict) -> int:
    return sum(r["base_series"]) - sum(r["series"])


def label(r: dict) -> str | None:
    cfg = r["cell"].get("cfg", {})
    mode, act = cfg.get("trigger_mode"), cfg.get("cusum_action", "requeue")
    if set(cfg) - {"trigger_mode", "cusum_action"}:
        return None
    return {"generic": "C1", "ids": "C2"}.get(mode) if mode in ("generic", "ids") else \
        {"stat": f"C2b-{act}", "stati": f"C2s-{act}"}.get(mode)


def index(rows: list[dict]) -> dict:
    idx = {}
    for r in rows:
        lab = label(r)
        if lab is not None:
            idx[(lab, r["n_robots"], r["attack"], r["mode"], r["seed"])] = r
    return idx


def paired(idx: dict, a: str, b: str, n: int, atk: str, mode: str, f) -> list[float]:
    """f(a-run) - f(b-run) per seed (sorted by seed), over seeds present in both."""
    out = []
    for seed in sorted({k[4] for k in idx}):
        x, y = idx.get((a, n, atk, mode, seed)), idx.get((b, n, atk, mode, seed))
        if x is not None and y is not None:
            out.append(f(x) - f(y))
    return out


def runs(idx: dict, lab: str, n: int, atk: str, mode: str) -> list:
    return [r for k, r in idx.items() if k[:4] == (lab, n, atk, mode)]


def primary(idx: dict) -> list[str]:
    rows = []
    for det in DETECTORS:
        for atk, mode in SILENT_ATTACKS:
            for n in SIZES:
                d = paired(idx, "C1", f"{det}-both", n, atk, mode, lost)      # orders lost under C1 minus under the variant
                if d:
                    rows.append((det, atk, mode, n, d, flip_p(d)))
    adj = holm([r[5] for r in rows]) if rows else []
    out = ["## 1. Primary family: attack-agnostic statistical detectors against C1 (orders lost, whole run; Holm over 8)", "",
           "Effect = orders lost under C1 minus under the variant, paired per seed (positive = the variant is better). The variant "
           "uses the generic action 'both' (requeue the task, then rescue by contact). Sign-flip randomization test, two-sided.", "",
           "| detector | attack | robots | pairs | effect, orders (mean [95% CI]) | p | p_Holm | verdict |", "|---|---|---|---|---|---|---|---|"]
    for (det, atk, mode, n, d, p), pa in zip(rows, adj):
        out.append(f"| {det}-both | {atk} / {mode} | {n} | {len(d)} | {fmt_ci(d)} | {p:.4f} | {pa:.4f} | "
                   f"{verdict(sum(d) / len(d), pa)} |")
    return out + [""]


def exploratory(idx: dict) -> list[str]:
    out = []
    for atk, mode in SILENT_ATTACKS:
        for n in SIZES:
            out += [f"## 2. Exploratory: {atk} / {mode}, {n} robots", "",
                    "Per condition: orders lost over the whole run (mean over runs), the benefit against C1 and the difference to C2 "
                    "(positive = better than C1 / worse than C2 for the last column: orders lost of the variant minus C2), "
                    "detection and action latency per attacked robot with undetected robots counted at the cap, unnecessary recovery "
                    "actions and clean-run alerts per run. No multiplicity correction.", "",
                    "| condition | runs | orders lost | benefit against C1 [95% CI] | variant minus C2 [95% CI] | detected | censored detection "
                    "latency | unnecessary actions | clean-run alerts | restore80 benefit against C1 |", "|" + "---|" * 10]
            for lab in ORDER:
                rs = runs(idx, lab, n, atk, mode)
                if not rs:
                    continue
                att = sum(r["alert_stats"]["robots_attacked"] for r in rs)
                det = sum(r["alert_stats"]["robots_detected"] for r in rs)
                cl = [v for v in (censored_latency(with_cap(r)) for r in rs) if v is not None]
                vs1 = fmt_ci(paired(idx, "C1", lab, n, atk, mode, lost)) if lab != "C1" else "-"
                vs2 = fmt_ci(paired(idx, lab, "C2", n, atk, mode, lost)) if lab not in ("C1", "C2") else "-"
                rb = fmt_ci(paired(idx, "C1", lab, n, atk, mode, lambda r: restore(r)[0])) if lab != "C1" else "-"
                out.append(f"| {lab} | {len(rs)} | {mean_str([lost(r) for r in rs])} | {vs1} | {vs2} | "
                           f"{det}/{att} ({100 * det / att:.0f}%) | {mean_str(cl)} | "
                           f"{mean_str([r['alert_stats']['actions_unnecessary'] for r in rs])} | "
                           f"{mean_str([r['base_alert_stats']['alerts'] for r in rs])} | {rb} |")
            out.append("")
    return out


def action_effect(idx: dict) -> list[str]:
    out = ["## 3. Exploratory: effect of the recovery action for the same detector", "",
           "Orders lost with the action in the first column minus orders lost with 'requeue' (positive = the action is better than "
           "requeue), paired per seed, mean [95% bootstrap CI].", "",
           "| detector | attack | robots | rescue against requeue | both against requeue |", "|---|---|---|---|---|"]
    for det in DETECTORS:
        for atk, mode in SILENT_ATTACKS:
            for n in SIZES:
                cells = [fmt_ci(paired(idx, f"{det}-requeue", f"{det}-{a}", n, atk, mode, lost)) for a in ("rescue", "both")]
                out.append(f"| {det} | {atk} / {mode} | {n} | {cells[0]} | {cells[1]} |")
    return out + [""]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--seeds", type=int, default=40)
    ap.add_argument("--out", default="docs/h2/h2_statvariants.md")
    a = ap.parse_args(argv)
    rows = load(a.files)
    ok = check_integrity(rows, "G", a.seeds)
    flagged = baseline_health(rows)
    seeds = {r["seed"] for r in rows}
    if min(seeds) < FIRST_G_SEED:
        print(f"    PROBLEM: seeds below {FIRST_G_SEED} in the stage G file (they belong to earlier stages)")
        ok = False
    idx = index(rows)
    lines = ["# H2 stage G: statistical detectors and recovery actions", "",
             f"Generated by `python -m analysis.h2_statvar` from {', '.join(Path(f).name for f in a.files)}: {len(rows)} rows, seeds "
             f"{min(seeds)} to {max(seeds)}. Integrity: {'passed' if ok else 'PROBLEMS (see the console output)'}; collapsed baselines: "
             f"{'none' if not flagged else 'PRESENT'}. Pre-specification: docs/h2/h2_statvariants_plan.md.", ""]
    lines += primary(idx) + exploratory(idx) + action_effect(idx)
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {a.out}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
