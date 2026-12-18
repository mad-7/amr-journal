"""One command from H2 result files to tables and figures (analysis plan: docs/h2/h2_study_plan.md, section 7).

  python -m analysis.h2_report results/h2/h2_A.jsonl [results/h2/h2_B.jsonl ...] [--preset all --seeds 20] [--outdir docs/h2]
                          [--prefix h2] [--tag TEXT] [--no-figures]

Steps (nothing is excluded or altered; problems are printed and the run ends with `DONE (WITH WARNINGS ...)`):
  1. integrity: duplicates, series length, NaN/inf, missing alert statistics, determinism of paired baselines,
     coverage against the planned design (--preset), collisions
  2. baseline health: collapsed no-attack baselines per (fleet size, condition, noise level)
  3. tables -> <outdir>/<prefix>_results_tables.md  (stage A, latency, false positives, benign loss)
  4. figures -> <outdir>/figures/<prefix>_*.png/pdf

Benefit of C2 (ids) over C1 (generic), always positive = C2 better, paired per seed:
  restore80   restoration time (ticks after the attack ends until trailing-100-tick throughput >= 80% of baseline
              for 60 ticks): C1 - C2.  A run that never restores is CENSORED at the longest observable wait
              (n_ticks - attack end); censored counts are reported next to every mean.
  last400     orders completed in the last 400 ticks (lasting damage): C2 - C1.
Intervals: percentile bootstrap of the mean paired difference over seeds (2,000 resamples, fixed seed). Sign test:
exact two-sided binomial test on the sign of the paired differences, zeros dropped. The primary family (Stage A,
attack x fleet size x {restore80, last400}) is Holm-corrected; every other test is exploratory and labelled so.
Break-even: first sign change of the mean benefit along the sweep, linearly interpolated; its interval is the
bootstrap over seeds, with the share of resamples that show no crossing."""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

from sim.evaluate import EvalParams, recovery_time
from experiments.h2_experiments import FPRS, LATENCIES, LOSSES, TIMEOUTS, build
from experiments.h1_experiments import cell_id

NEUTRAL = {"alert_delay": 0, "fpr": 0.0, "packet_loss": 0.0, "generic_timeout": 60, "unstarted_timeout": None}
NEUTRAL_K = tuple(NEUTRAL.values())     # neutral knob tuple: (alert_delay, fpr, packet_loss, generic_timeout, unstarted_timeout)
B = 2000


# ------------------------------------------------------------------ row access
def load(paths: list[str]) -> list[dict]:
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            rows += [json.loads(line) for line in f if line.strip()]
    return rows


def cond(r: dict) -> str:
    if r["cell"].get("cfg", {}).get("drop_detectors"):
        return "ABL"                                  # stage F rows: analysed by analysis.h2_ablation, never mixed with C2
    return {"generic": "C1", "ids": "C2", "stat": "C2b", "stati": "C2s", "stallonly": "C1s"}.get(r["cell"].get("cfg", {}).get("trigger_mode", "legacy"), "legacy")


def knobs(r: dict) -> tuple:
    c = r["cell"].get("cfg", {})
    return tuple(c.get(k, v) for k, v in NEUTRAL.items())          # (alert_delay, fpr, packet_loss, generic_timeout, unstarted_timeout)


def key(r: dict) -> tuple:
    return (cond(r), r["n_robots"], r["attack"], r["mode"], r["seed"]) + knobs(r)


def censor_value(r: dict) -> int:
    return r["n_ticks"] - (r["t_start"] + r["duration"])


def restore(r: dict, thresh: float = 0.8, sustain: int = 60) -> tuple[float, bool]:
    """(restoration time, censored?) for a recovery rule; the default rule equals the stored value."""
    t0 = r["t_start"]
    v = recovery_time(r["series"], r["base_series"], t0, t0 + r["duration"],
                      EvalParams(recovery_thresh=thresh, sustain=sustain))
    return (censor_value(r), True) if v is None else (v, False)


def last400(r: dict) -> int:
    return sum(r["series"][-400:])


# metric name -> (extractor, sign): benefit = sign * (C2 - C1)
METRICS = {
    "restore80": (lambda r: restore(r)[0], -1),
    "last400": (last400, +1),
    "restore90": (lambda r: restore(r, 0.9)[0], -1),
    "restore_stable100": (lambda r: restore(r, 0.8, 100)[0], -1),
    "retained": (lambda r: r["tp_ratio"], +1),
    "tp_base": (lambda r: r["tp_base"], +1),     # clean (no-attack) throughput of the same configuration
}
PRIMARY = ("restore80", "last400")


# ------------------------------------------------------------------ statistics
def bootstrap_ci(xs: list[float], seed: int = 0) -> tuple[float, float, float]:
    """mean and percentile 95% interval of the mean."""
    if not xs:
        return float("nan"), float("nan"), float("nan")
    rng = random.Random(seed)
    n = len(xs)
    means = sorted(sum(xs[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return sum(xs) / n, means[int(0.025 * B)], means[int(0.975 * B) - 1]


def sign_test_p(xs: list[float]) -> float:
    xs = [x for x in xs if x != 0]
    n = len(xs)
    if n == 0:
        return 1.0
    k = sum(x > 0 for x in xs)
    tail = sum(math.comb(n, i) for i in range(min(k, n - k) + 1)) / 2.0 ** n
    return min(1.0, 2 * tail)


def holm(ps: list[float]) -> list[float]:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = run
    return adj


def break_even(xs: list[float], ys: list[float]) -> float | None:
    """First point where the benefit changes from > 0 to <= 0, linearly interpolated; None if it never does."""
    for (x0, y0), (x1, y1) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
        if y0 > 0 >= y1:
            return x0 + (x1 - x0) * y0 / (y0 - y1)
    return None


def break_even_ci(xs: list[float], per_seed: list[list[float]], seed: int = 0) -> tuple[float | None, float | None, float | None, float]:
    """per_seed[i][j] = benefit of seed i at level xs[j]. Returns (estimate, lo, hi, share of resamples with no crossing)."""
    n = len(per_seed)
    est = break_even(xs, [sum(s[j] for s in per_seed) / n for j in range(len(xs))])
    rng = random.Random(seed)
    found = []
    for _ in range(B):
        samp = [per_seed[rng.randrange(n)] for _ in range(n)]
        be = break_even(xs, [sum(s[j] for s in samp) / n for j in range(len(xs))])
        if be is not None:
            found.append(be)
    none = 1 - len(found) / B
    if len(found) < 0.05 * B:
        return est, None, None, none
    found.sort()
    return est, found[int(0.025 * len(found))], found[int(0.975 * len(found)) - 1], none


# ------------------------------------------------------------------ pairing
def pairs(idx: dict, c2: tuple, c1: tuple, metric: str) -> list[float]:
    """Benefits per seed. c2/c1 are key tails without the seed: (cond, n, attack, mode, knobs...)."""
    f, sign = METRICS[metric]
    out = []
    for seed in sorted({k[4] for k in idx}):
        a, b = idx.get(c2[:4] + (seed,) + c2[4:]), idx.get(c1[:4] + (seed,) + c1[4:])
        if a is not None and b is not None:
            out.append(sign * (f(a) - f(b)))
    return out


def fmt_ci(xs: list[float]) -> str:
    if not xs:
        return "n/a"
    m, lo, hi = bootstrap_ci(xs)
    return f"{m:+.1f} [{lo:+.1f}, {hi:+.1f}]"


def mean_str(xs: list[float]) -> str:
    return f"{st.mean(xs):.1f}" if xs else "n/a"


def lat_cell(rs: list) -> str:
    """Detection latency per attacked robot (first true alert on a robot minus that robot's first tamper), mean over runs
    of the per-run mean over DETECTED robots, with the share of attacked robots that were detected at all (pooled over
    runs). Undetected robots do not enter the mean; the share is what reports them."""
    xs = [r["alert_stats"]["latency_robot_mean"] for r in rs if r["alert_stats"].get("latency_robot_mean") is not None]
    att = sum(r["alert_stats"].get("robots_attacked", 0) for r in rs)
    det = sum(r["alert_stats"].get("robots_detected", 0) for r in rs)
    return f"{mean_str(xs)} ({100 * det / att:.0f}%)" if att else f"{mean_str(xs)} (n/a)"


# ------------------------------------------------------------------ integrity
def check_integrity(rows: list[dict], preset: str | None, seeds: int) -> bool:
    ok = True
    ids = [r["id"] for r in rows]
    print(f"[1] integrity: {len(rows)} rows, {len(set(ids))} unique ids")
    if len(ids) != len(set(ids)):
        print("    PROBLEM: duplicate ids (a cell appears twice; files may overlap)")
        ok = False
    short = sum(1 for r in rows if "series" not in r or len(r["series"]) != r["n_ticks"])
    nan = sum(1 for r in rows for v in r.values() if isinstance(v, float) and (math.isnan(v) or math.isinf(v)))
    noalert = sum(1 for r in rows if "alert_stats" not in r or r.get("base_alert_stats") is None)
    legacy = sum(cond(r) == "legacy" for r in rows)
    print(f"    rows with missing/short series: {short}; NaN/inf fields: {nan}; rows without alert statistics: "
          f"{noalert}; rows not in C1/C2: {legacy}; collisions: {sum(r['collisions'] for r in rows)}")
    ok &= not (short or nan or noalert or legacy)
    base: dict = defaultdict(set)                       # the no-attack run of a configuration must be one run
    for r in rows:
        base[(r["n_robots"], r["seed"], json.dumps(r["cell"].get("cfg", {}), sort_keys=True), r["cell"]["ticks"])] \
            .add((r["tasks_completed_base"], tuple(r["base_series"])))
    inconsistent = [k for k, v in base.items() if len(v) > 1]
    print(f"    paired baselines: {len(base)} configurations, {len(inconsistent)} inconsistent")
    if inconsistent:
        print("    PROBLEM: baselines of one configuration differ between rows:", inconsistent[:5])
        ok = False
    if preset:
        want = {cell_id(c) for c in build(preset, seeds)}
        miss, extra = want - set(ids), set(ids) - want
        print(f"    design '{preset}' x {seeds} seeds: {len(want)} planned, {len(miss)} missing, {len(extra)} unexpected")
        ok &= not (miss or extra)
    return ok


def baseline_health(rows: list[dict]) -> list:
    seen: dict = {}
    for r in rows:
        seen[(r["n_robots"], cond(r), knobs(r), r["seed"])] = r["tp_base"]
    groups: dict = defaultdict(dict)
    for (n, c, k, s), v in seen.items():
        groups[(n, c, k)][s] = v
    flagged = []
    print("[2] baseline health (no-attack throughput; flag = below 50% of the median of its group)")
    for g in sorted(groups, key=str):
        med = st.median(groups[g].values())
        bad = [(s, v) for s, v in groups[g].items() if v < 0.5 * med]
        flagged += [(g, s, v) for s, v in bad]
    print("    FLAGGED collapsed baselines:", flagged if flagged else f"none ({len(groups)} groups)")
    return flagged


# ------------------------------------------------------------------ tables
def stage_a(idx: dict) -> tuple[list[str], list]:
    keys = sorted({(k[1], k[2], k[3]) for k in idx if k[0] == "C2" and k[5:] == NEUTRAL_K},
                  key=lambda x: (x[1], x[0]))
    out = ["## Stage A: C2 (ids) versus C1 (generic), same recovery actions", "",
           "Benefit = improvement of C2 over C1 (positive = C2 better), paired per seed, mean [95% bootstrap CI]. "
           "`p` = exact sign test, `p_Holm` = Holm-corrected over the primary family below (all other columns are "
           "exploratory). Censored = runs that never restored (counted at the longest observable wait).", "",
           "| attack | variant | robots | pairs | restore80 C1 | restore80 C2 | cens. C1 / C2 | benefit restore80 | p | p_Holm "
           "| last400 C1 | last400 C2 | benefit last400 | p | p_Holm | frozen at end C1 / C2 | detection latency per attacked robot, ticks (share detected) C1 / C2 "
           "| unnecessary actions C1 / C2 | clean-run false alerts C1 / C2 |",
           "|" + "---|" * 19]
    rows_out, pvals = [], []
    for n, a, m in keys:
        c1k, c2k = ("C1", n, a, m) + NEUTRAL_K, ("C2", n, a, m) + NEUTRAL_K
        r1 = [idx[k] for k in idx if k[:4] == c1k[:4] and k[5:] == c1k[4:]]
        r2 = [idx[k] for k in idx if k[:4] == c2k[:4] and k[5:] == c2k[4:]]
        ben = {mt: pairs(idx, c2k, c1k, mt) for mt in PRIMARY}
        p = {mt: sign_test_p(ben[mt]) for mt in PRIMARY}
        pvals += [p[mt] for mt in PRIMARY]
        rows_out.append((n, a, m, r1, r2, ben, p))
    adj = holm(pvals)
    for i, (n, a, m, r1, r2, ben, p) in enumerate(rows_out):
        f1 = lambda rs, mt: [METRICS[mt][0](r) for r in rs]            # noqa: E731
        cen = lambda rs: sum(restore(r)[1] for r in rs)                # noqa: E731
        out.append(f"| {a} | {m} | {n} | {len(ben['restore80'])} | {mean_str(f1(r1, 'restore80'))} | "
                   f"{mean_str(f1(r2, 'restore80'))} | {cen(r1)} / {cen(r2)} | {fmt_ci(ben['restore80'])} | "
                   f"{p['restore80']:.3f} | {adj[2 * i]:.3f} | {mean_str(f1(r1, 'last400'))} | "
                   f"{mean_str(f1(r2, 'last400'))} | {fmt_ci(ben['last400'])} | {p['last400']:.3f} | {adj[2 * i + 1]:.3f} | "
                   f"{sum(r['frozen_at_end'] > 0 for r in r1)} / {sum(r['frozen_at_end'] > 0 for r in r2)} | "
                   f"{lat_cell(r1)} / {lat_cell(r2)} | "
                   f"{mean_str([r['alert_stats']['actions_unnecessary'] for r in r1])} / "
                   f"{mean_str([r['alert_stats']['actions_unnecessary'] for r in r2])} | "
                   f"{mean_str([r['base_alert_stats']['alerts'] for r in r1])} / "
                   f"{mean_str([r['base_alert_stats']['alerts'] for r in r2])} |")
    return out + [""], rows_out


def sweep(idx: dict, name: str, knob: int, levels: list, label: str, n: int = 12) -> tuple[list[str], dict]:
    """C2 benefit over the C1 reference (knobs neutral) along one knob (0 = alert_delay, 1 = fpr)."""
    attacks = sorted({(k[2], k[3]) for k in idx if k[0] == "C2" and k[1] == n and k[5:][knob] != NEUTRAL_LIST[knob]})
    out = [f"## {name}", "", f"C2 with {label} versus the C1 reference (no {label}), {n} robots, paired per seed. "
           "Exploratory (not part of the Holm family). Break-even = first point where the mean benefit reaches zero.", ""]
    data: dict = {}
    for a, m in attacks:
        c1 = ("C1", n, a, m) + NEUTRAL_K
        out += [f"### {a} / {m}", "", f"| {label} | pairs | benefit restore80 | benefit last400 | clean-run false alerts | unnecessary actions |",
                "|---|---|---|---|---|---|"]
        per_seed: dict = {mt: {} for mt in PRIMARY}
        for lv in levels:
            kn = list(NEUTRAL_K)
            kn[knob] = lv
            c2 = ("C2", n, a, m) + tuple(kn)
            b = {mt: pairs(idx, c2, c1, mt) for mt in PRIMARY}
            rs = [idx[k] for k in idx if k[:4] == c2[:4] and k[5:] == c2[4:]]
            for mt in PRIMARY:
                seeds = sorted({k[4] for k in idx if k[:4] == c2[:4] and k[5:] == c2[4:]})
                per_seed[mt][lv] = dict(zip([s for s in seeds if idx.get(c1[:4] + (s,) + c1[4:])], b[mt]))
            out.append(f"| {lv} | {len(b['restore80'])} | {fmt_ci(b['restore80'])} | {fmt_ci(b['last400'])} | "
                       f"{mean_str([r['base_alert_stats']['alerts'] for r in rs])} | "
                       f"{mean_str([r['alert_stats']['actions_unnecessary'] for r in rs])} |")
        for mt in PRIMARY:
            common = sorted(set.intersection(*[set(per_seed[mt][lv]) for lv in levels])) if per_seed[mt] else []
            if len(common) >= 3:
                est, lo, hi, none = break_even_ci(levels, [[per_seed[mt][lv][s] for lv in levels] for s in common])
                txt = "no crossing in the swept range" if est is None else \
                    f"{est:.1f} (95% CI {'n/a' if lo is None else f'{lo:.1f} to {hi:.1f}'}; no crossing in {100 * none:.0f}% of resamples)"
                out.append(f"\nBreak-even {label}, {mt}: {txt} ({len(common)} seeds).")
                data[(a, m, mt)] = (est, lo, hi)
        out.append("")
    return out, data


NEUTRAL_LIST = list(NEUTRAL_K)


def stage_d(idx: dict, n: int = 12) -> list[str]:
    attacks = sorted({(k[2], k[3]) for k in idx if k[0] == "C2" and k[1] == n and k[7] != 0.0})
    out = ["## Stage D: benign packet loss", "",
           "Benefit of C2 over C1 at the same loss level (both runs and their no-attack references share the loss). "
           "Interaction = benefit at this loss minus benefit at no loss, paired per seed. Exploratory.", ""]
    for a, m in attacks:
        out += [f"### {a} / {m}", "", "| packet loss | pairs | benefit restore80 | interaction restore80 | benefit last400 "
                "| interaction last400 | clean-run alerts C1 / C2 |", "|---|---|---|---|---|---|---|"]
        for lv in LOSSES:
            c1, c2 = ("C1", n, a, m, 0, 0.0, lv, 60, None), ("C2", n, a, m, 0, 0.0, lv, 60, None)
            c1z, c2z = ("C1", n, a, m) + NEUTRAL_K, ("C2", n, a, m) + NEUTRAL_K
            cells = []
            for mt in PRIMARY:
                b = pairs(idx, c2, c1, mt)
                bz = pairs(idx, c2z, c1z, mt)
                inter = [x - y for x, y in zip(b, bz)] if len(b) == len(bz) else []
                cells += [fmt_ci(b), fmt_ci(inter) if lv else "-"]
            r1 = [idx[k] for k in idx if k[:4] == c1[:4] and k[5:] == c1[4:]]
            r2 = [idx[k] for k in idx if k[:4] == c2[:4] and k[5:] == c2[4:]]
            out.append(f"| {lv} | {len(pairs(idx, c2, c1, 'restore80'))} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} | "
                       f"{mean_str([r['base_alert_stats']['alerts'] for r in r1])} / "
                       f"{mean_str([r['base_alert_stats']['alerts'] for r in r2])} |")
        out.append("")
    return out


def rows_of(idx: dict, c: tuple) -> list:
    return [idx[k] for k in idx if k[:4] == c[:4] and k[5:] == c[4:]]


def stage_t(idx: dict, n: int = 12) -> list[str]:
    """Stage T: the generic no-progress timeout. C1 and C2 both use the same timeout at each level."""
    attacks = sorted({(k[2], k[3]) for k in idx if k[0] == "C1" and k[1] == n and k[8] != NEUTRAL_K[3]})
    levels = sorted({k[8] for k in idx if k[1] == n})
    out = ["## Stage T: generic no-progress timeout", "",
           f"C1 (generic) and C2 (ids) both use the same `generic_timeout`; {n} robots; default {NEUTRAL_K[3]}. Benefit = C2 over C1 at the "
           "same timeout (positive = C2 better), paired per seed, mean [95% bootstrap CI]. 'C1 vs default' is C1's own change "
           "relative to its default timeout (restoration time; positive = faster). A short timeout makes C1 stronger against "
           "frozen robots but can fire on robots that are only waiting; the clean-run columns show that cost. Exploratory.", ""]
    for a, m in attacks:
        out += [f"### {a} / {m}", "",
                "| timeout | pairs | restore80 C1 | cens. C1 | benefit restore80 | benefit last400 | C1 vs default (restore80) | "
                "clean-run false alerts C1 | unnecessary actions C1 | detection latency per attacked robot (share detected) C1 / C2 | frozen at end C1 / C2 |",
                "|" + "---|" * 11]
        ref = ("C1", n, a, m) + NEUTRAL_K
        for t in levels:
            kn = list(NEUTRAL_K)
            kn[3] = t
            c1, c2 = ("C1", n, a, m) + tuple(kn), ("C2", n, a, m) + tuple(kn)
            r1, r2 = rows_of(idx, c1), rows_of(idx, c2)
            if not r1:
                continue
            ben = {mt: pairs(idx, c2, c1, mt) for mt in PRIMARY}
            out.append(f"| {t} | {len(ben['restore80'])} | {mean_str([restore(r)[0] for r in r1])} | "
                       f"{sum(restore(r)[1] for r in r1)} | {fmt_ci(ben['restore80'])} | {fmt_ci(ben['last400'])} | "
                       f"{fmt_ci(pairs(idx, c1, ref, 'restore80')) if t != NEUTRAL_K[3] else '-'} | "
                       f"{mean_str([r['base_alert_stats']['alerts'] for r in r1])} | "
                       f"{mean_str([r['alert_stats']['actions_unnecessary'] for r in r1])} | "
                       f"{lat_cell(r1)} / {lat_cell(r2)} | "
                       f"{sum(r['frozen_at_end'] > 0 for r in r1)} / {sum(r['frozen_at_end'] > 0 for r in r2)} |")
        out.append("")
    return out


def stage_r(idx: dict, n: int = 12) -> list[str]:
    """Stage R: delay of the base protocol's requeue of tasks whose command never started."""
    attacks = sorted({(k[2], k[3]) for k in idx if k[0] == "C1" and k[1] == n and k[9] is not None})
    losses = sorted({k[7] for k in idx if k[1] == n})
    levels = [None] + sorted({k[9] for k in idx if k[1] == n and k[9] is not None})
    out = ["## Stage R: delay of the requeue of tasks whose command never started", "",
           "The base protocol requeues a task whose command never started (robot reports idle) at once. Delaying it by "
           "`unstarted_timeout` ticks turns it into a slow generic detector. Both conditions use the same value. Benefit = C2 over "
           "C1 at the same setting (positive = C2 better). 'C1 vs default' is C1's own change relative to the immediate requeue "
           "at the same loss, paired per seed (positive = better); clean throughput is the paired no-attack run. Exploratory.", ""]
    for a, m in attacks:
        out += [f"### {a} / {m}", "",
                "| packet loss | unstarted timeout | pairs | benefit restore80 | benefit last400 | C1 last400 vs default | "
                "C1 clean throughput vs default (orders/h) | requeued tasks C1 / C2 | clean-run false alerts C1 |",
                "|" + "---|" * 9]
        for lv in losses:
            ref = ("C1", n, a, m, 0, 0.0, lv, NEUTRAL_K[3], None)
            for u in levels:
                c1, c2 = ("C1", n, a, m, 0, 0.0, lv, NEUTRAL_K[3], u), ("C2", n, a, m, 0, 0.0, lv, NEUTRAL_K[3], u)
                r1, r2 = rows_of(idx, c1), rows_of(idx, c2)
                if not r1:
                    continue
                ben = {mt: pairs(idx, c2, c1, mt) for mt in PRIMARY}
                own = u is not None
                out.append(f"| {lv} | {'immediate' if u is None else u} | {len(ben['restore80'])} | {fmt_ci(ben['restore80'])} | "
                           f"{fmt_ci(ben['last400'])} | {fmt_ci(pairs(idx, c1, ref, 'last400')) if own else '-'} | "
                           f"{fmt_ci(pairs(idx, c1, ref, 'tp_base')) if own else '-'} | "
                           f"{mean_str([r['requeued'] for r in r1])} / {mean_str([r['requeued'] for r in r2])} | "
                           f"{mean_str([r['base_alert_stats']['alerts'] for r in r1])} |")
        out.append("")
    return out


def stage_e(idx: dict) -> list[str]:
    """Stage E (plan WP6): C2b, the statistical detector fitted on clean runs, against C1 and against C2."""
    keys = sorted({(k[1], k[2], k[3]) for k in idx if k[0] == "C2b" and k[5:] == NEUTRAL_K}, key=lambda x: (x[1], x[0]))
    out = ["## Stage E: independent statistical detector (C2b)", "",
           "C2b = generic detectors plus a CUSUM on the progress toward the goal of the assigned task, fitted on clean runs of "
           "seeds disjoint from the test seeds (no attack, no attack label). Same recovery actions as C1 and C2. Benefit = "
           "improvement of C2b over the other condition (positive = C2b better), paired per seed, mean [95% bootstrap CI]. "
           "Exploratory (the Holm family is stage A).", "",
           "| attack | variant | robots | pairs | restore80 C1 / C2 / C2b | cens. C1 / C2 / C2b | C2b over C1: restore80 | C2b over C1: last400 "
           "| C2b over C2: restore80 | C2b over C2: last400 | detection latency per attacked robot (share detected) C1 / C2 / C2b "
           "| unnecessary actions C1 / C2 / C2b | clean-run false alerts C1 / C2 / C2b |",
           "|" + "---|" * 13]
    for n, a, m in keys:
        ck = {c: (c, n, a, m) + NEUTRAL_K for c in ("C1", "C2", "C2b")}
        rs = {c: rows_of(idx, ck[c]) for c in ck}
        b1 = {mt: pairs(idx, ck["C2b"], ck["C1"], mt) for mt in PRIMARY}
        b2 = {mt: pairs(idx, ck["C2b"], ck["C2"], mt) for mt in PRIMARY}
        cen = lambda r: sum(restore(x)[1] for x in r)                     # noqa: E731
        mean = lambda r, f: mean_str([f(x) for x in r])                   # noqa: E731
        cols = ("C1", "C2", "C2b")
        out.append(f"| {a} | {m} | {n} | {len(b1['restore80'])} | "
                   + " / ".join(mean(rs[c], lambda x: METRICS["restore80"][0](x)) for c in cols) + " | "
                   + " / ".join(str(cen(rs[c])) for c in cols) + " | "
                   f"{fmt_ci(b1['restore80'])} | {fmt_ci(b1['last400'])} | {fmt_ci(b2['restore80'])} | {fmt_ci(b2['last400'])} | "
                   + " / ".join(lat_cell(rs[c]) for c in cols) + " | "
                   + " / ".join(mean(rs[c], lambda x: x["alert_stats"]["actions_unnecessary"]) for c in cols) + " | "
                   + " / ".join(mean(rs[c], lambda x: x["base_alert_stats"]["alerts"]) for c in cols) + " |")
    return out + [""]


# ------------------------------------------------------------------ figures
def figures(a_rows: list, prefix: str, tag: str, outdir: Path, idx: dict, sweep_data: dict) -> None:
    from analysis import plots
    plots.OUT = outdir / "figures"
    plots.style()
    plt = plots.plt
    if a_rows:
        fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.6))
        for ax, mt, ttl in zip(axes, PRIMARY, ("Restoration time: C1 minus C2 (ticks)", "Orders in last 400 ticks: C2 minus C1")):
            labels = []
            for i, (n, at, m, _r1, _r2, ben, _p) in enumerate(a_rows):
                mean, lo, hi = bootstrap_ci(ben[mt])
                ax.errorbar(mean, i, xerr=[[mean - lo], [hi - mean]], fmt="o", ms=3, lw=1,
                            color=plots.SCEN_COLOR.get(at, plots.SLOTS[0]))
                labels.append(f"{plots.MODE_LABEL.get(m, m)} ({n})")
            ax.axvline(0, color=plots.MUTED, lw=0.8)
            ax.set_yticks(range(len(a_rows)))
            ax.set_yticklabels(labels if ax is axes[0] else [])
            ax.set_title(ttl, fontsize=7.5, loc="left")
            ax.set_xlabel("benefit of C2 (positive = better)")
        plots.finish(fig, f"{prefix}_stageA_benefit", tag, ("Mean paired difference over seeds with 95% bootstrap CI; labels give "
                                                          "(fleet size). Same recovery actions in both conditions.",))
    for name, knob, levels, xl in (("latency", 0, LATENCIES, "alert delay (ticks)"), ("fpr", 1, FPRS, "false alerts per 1,000 robot-ticks")):
        fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.6))
        drawn = False
        for ax, mt in zip(axes, PRIMARY):
            for i, (at, m) in enumerate(sorted({(k[2], k[3]) for k in idx if k[0] == "C2" and k[5:][knob] != NEUTRAL_LIST[knob]})):
                xs, ys, lo, hi = [], [], [], []
                for lv in levels:
                    kn = list(NEUTRAL_K)
                    kn[knob] = lv
                    b = pairs(idx, ("C2", 12, at, m) + tuple(kn), ("C1", 12, at, m) + NEUTRAL_K, mt)
                    if b:
                        mean, l_, h_ = bootstrap_ci(b)
                        xs.append(lv); ys.append(mean); lo.append(mean - l_); hi.append(h_ - mean)
                if xs:
                    drawn = True
                    ax.errorbar(xs, ys, yerr=[lo, hi], fmt="-o", ms=3, lw=1, color=plots.SCEN_COLOR.get(at, plots.SLOTS[i]))
                    ax.text(xs[-1], ys[-1], f" {plots.MODE_LABEL.get(m, m)}", fontsize=6.5, color=plots.INK2, va="center")
            ax.axhline(0, color=plots.MUTED, lw=0.8)
            ax.set_xlabel(xl)
            ax.set_ylabel("restoration: C1 - C2 (ticks)" if mt == "restore80" else "last-400 orders: C2 - C1")
        if drawn:
            plots.finish(fig, f"{prefix}_sweep_{name}", tag, ("C2 versus the C1 reference, 12 robots, mean and 95% bootstrap CI over seeds.",))
        else:
            plt.close(fig)

    pts_attacks = sorted({(k[2], k[3]) for k in idx if k[0] == "C1" and k[1] == 12 and k[8] != NEUTRAL_K[3]})
    if pts_attacks:
        fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.6))
        for ax, mt in zip(axes, PRIMARY):
            for i, (at, m) in enumerate(pts_attacks):
                xs, ys, lo, hi = [], [], [], []
                for t in sorted(TIMEOUTS):
                    kn = list(NEUTRAL_K)
                    kn[3] = t
                    b = pairs(idx, ("C2", 12, at, m) + tuple(kn), ("C1", 12, at, m) + tuple(kn), mt)
                    if b:
                        mean, l_, h_ = bootstrap_ci(b)
                        xs.append(t); ys.append(mean); lo.append(mean - l_); hi.append(h_ - mean)
                if xs:
                    ax.errorbar(xs, ys, yerr=[lo, hi], fmt="-o", ms=3, lw=1, color=plots.SCEN_COLOR.get(at, plots.SLOTS[i]))
                    ax.text(xs[-1], ys[-1], f" {plots.MODE_LABEL.get(m, m)}", fontsize=6.5, color=plots.INK2, va="center")
            ax.axhline(0, color=plots.MUTED, lw=0.8)
            ax.set_xlabel("generic no-progress timeout (ticks)")
            ax.set_ylabel("restoration: C1 - C2 (ticks)" if mt == "restore80" else "last-400 orders: C2 - C1")
        plots.finish(fig, f"{prefix}_sweep_timeout", tag, ("Benefit of C2 over C1 with both using the same timeout, 12 robots, 95% bootstrap CI.",))


# ------------------------------------------------------------------ main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--preset", default=None, help="design to check coverage against (A, B, C, D, all, smoke)")
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--outdir", default=str(Path(__file__).resolve().parent.parent / "docs" / "h2"))
    ap.add_argument("--prefix", default="h2")
    ap.add_argument("--tag", default=None)
    ap.add_argument("--no-figures", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = load(a.files)
    ok = check_integrity(rows, a.preset, a.seeds)
    flagged = baseline_health(rows)
    idx = {key(r): r for r in rows}
    lines = [f"# H2 results tables (generated by `python -m analysis.h2_report`; {len(rows)} runs from {', '.join(Path(f).name for f in a.files)})", ""]
    tbl, a_rows = stage_a(idx)
    lines += tbl
    lat, _ = sweep(idx, "Stage B: alert latency", 0, LATENCIES, "alert delay (ticks)")
    fpr, _ = sweep(idx, "Stage C: false positives", 1, FPRS, "false alerts per 1,000 robot-ticks")
    lines += lat + fpr + stage_d(idx) + stage_t(idx) + stage_r(idx) + stage_e(idx)
    path = out / f"{a.prefix}_results_tables.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[3] tables written: {path}")
    if not a.no_figures:
        tag = a.tag or (f"{len(rows)} runs; seeds {len({r['seed'] for r in rows})}" + ("; COLLAPSED BASELINES PRESENT" if flagged else ""))
        figures(a_rows, a.prefix, tag, out, idx, {})
        print("[4] figures written")
    print("\nDONE" + ("" if ok and not flagged else " (WITH WARNINGS: see integrity / baseline health above)"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
