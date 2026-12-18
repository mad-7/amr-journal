"""H2 extra analyses on the stored result rows (no new simulation): response chain, pass-through, outcome robustness.

  python -m analysis.h2_extra results/h2/h2_A.jsonl results/h2/h2_E.jsonl [--out docs/h2/h2_extra_analyses.md]

Everything here is exploratory (the Holm family is stage A in analysis/h2_report.py). Rows are read as stored; nothing is
excluded. Definitions (all from the stored rows):
  degraded       restore80 > 0 (the paired no-attack run is the reference; 0 = throughput never fell below 80% of it)
  detect latency first true alert minus attack start (fleet level), runs with a true alert only
  action latency first necessary recovery action minus attack start, runs with such an action only
  late action    first necessary action at or after the attack end (the attack was over before anything was done)
  restore80      ticks after the attack END until trailing throughput is >= 80% of baseline for 60 ticks (censored runs
                 are counted at the longest observable wait, as in analysis/h2_report.py)
  orders lost    completions of the paired no-attack run minus completions of the attacked run, summed over a tick range
"""
from __future__ import annotations

import argparse
import random
import statistics as st
from pathlib import Path

from sim.evaluate import EvalParams, recovery_time
from analysis.h2_report import NEUTRAL_K, censor_value, fmt_ci, key, load, mean_str, restore

CONDS = ("C1", "C2", "C2b")


def lost(r: dict, lo: int, hi: int) -> int:
    return sum(r["base_series"][lo:hi]) - sum(r["series"][lo:hi])


def t_end(r: dict) -> int:
    return r["t_start"] + r["duration"]


def restore_w(r: dict, window: int, sustain: int, thresh: float = 0.8) -> int:
    """restore time with another trailing window / sustain (post-hoc sensitivity; the primary rule is 100 / 60)."""
    v = recovery_time(r["series"], r["base_series"], r["t_start"], t_end(r),
                      EvalParams(recovery_thresh=thresh, recovery_window=window, sustain=sustain))
    return censor_value(r) if v is None else v


EXTRA = {                                    # name -> (extractor, sign): benefit = sign * (second - first condition)
    "restore80": (lambda r: restore(r)[0], -1),
    "restore90": (lambda r: restore(r, 0.9)[0], -1),
    "restore80, window 50 / sustain 30": (lambda r: restore_w(r, 50, 30), -1),
    "restore80, window 20 / sustain 20": (lambda r: restore_w(r, 20, 20), -1),
    "restore_stable100": (lambda r: restore(r, 0.8, 100)[0], -1),
    "orders lost, whole run": (lambda r: lost(r, 0, r["n_ticks"]), -1),
    "orders lost, during attack": (lambda r: lost(r, r["t_start"], t_end(r)), -1),
    "orders lost, after attack": (lambda r: lost(r, t_end(r), r["n_ticks"]), -1),
}


def runs(idx: dict, cnd: str, n: int, a: str, m: str) -> list:
    return [r for k, r in idx.items() if k[:4] == (cnd, n, a, m) and k[5:] == NEUTRAL_K]


def med(xs: list) -> str:
    return f"{st.median(xs):.0f}" if xs else "n/a"


def ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for q in range(i, j + 1):
            out[order[q]] = (i + j) / 2 + 1
        i = j + 1
    return out


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3 or len(set(xs)) < 2 or len(set(ys)) < 2:
        return None
    return st.correlation(ranks(xs), ranks(ys))


def slope(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3 or len(set(xs)) < 2:
        return None
    return st.linear_regression(xs, ys).slope


def boot(pairs: list[tuple], f, reps: int = 2000, seed: int = 0) -> tuple[float | None, float | None, float | None]:
    """f(list of (x, y) pairs) with a percentile 95% bootstrap interval over pairs."""
    pt = f(pairs)
    if pt is None:
        return None, None, None
    rng = random.Random(seed)
    vals = []
    for _ in range(reps):
        v = f([pairs[rng.randrange(len(pairs))] for _ in pairs])
        if v is not None:
            vals.append(v)
    if len(vals) < reps // 2:
        return pt, None, None
    vals.sort()
    return pt, vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def fmt3(t: tuple, nd: int = 2) -> str:
    return "n/a" if t[0] is None else (f"{t[0]:+.{nd}f}" if t[1] is None else f"{t[0]:+.{nd}f} [{t[1]:+.{nd}f}, {t[2]:+.{nd}f}]")


def chain_table(idx: dict) -> list[str]:
    out = ["## 1. Response chain per condition", "",
           "Per attack, fleet size and condition: how often the attack caused any measurable degradation, when the first true "
           "alert and the first necessary recovery action happened (ticks after the attack start; medians over the runs "
           "where they happened, with the share of runs in brackets), how often the first action came only after the attack "
           "had ended, and the restoration time (ticks after the attack end, mean over all runs, censored counted).", "",
           "| attack | robots | cond | runs | degraded | detect latency | action latency | late action | restore80 (all runs) | restore80 (degraded runs) |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    keys = sorted({(k[2], k[3], k[1]) for k in idx if k[5:] == NEUTRAL_K}, key=lambda x: (x[0], x[1], x[2]))
    for a, m, n in keys:
        for c in CONDS:
            rs = runs(idx, c, n, a, m)
            if not rs:
                continue
            rv = [restore(r)[0] for r in rs]
            deg = [v for v in rv if v > 0]
            dl = [r["alert_stats"]["first_tp_alert_latency"] for r in rs if r["alert_stats"]["first_tp_alert_latency"] is not None]
            al = [r["alert_stats"]["first_necessary_action_latency"] for r in rs
                  if r["alert_stats"]["first_necessary_action_latency"] is not None]
            late = sum(1 for r in rs if r["alert_stats"]["first_necessary_action_latency"] is not None
                       and r["alert_stats"]["first_necessary_action_latency"] >= r["duration"])
            out.append(f"| {a} / {m} | {n} | {c} | {len(rs)} | {len(deg)} ({100 * len(deg) / len(rs):.0f}%) | "
                       f"{med(dl)} ({len(dl)}/{len(rs)}) | {med(al)} ({len(al)}/{len(rs)}) | {late} ({100 * late / len(rs):.0f}%) | "
                       f"{mean_str(rv)} | {mean_str(deg)} |")
    return out + [""]


def distribution_table(idx: dict) -> list[str]:
    out = ["## 0. Distribution of restore80 and the structure of the rule", "",
           "restore80 is the number of ticks after the attack end until the trailing 100-tick throughput has been at least 80% "
           "of the paired no-attack run for 60 ticks (`EvalParams.recovery_window = 100`, `sustain = 60`). A fleet that "
           "recovered the moment the attack ended can still need most of those 100 + 60 ticks to show it, because the "
           "trailing window still contains the attack period. Values close to 160 therefore say little about the recovery "
           "action. Min / quartiles / max over the runs of each cell:", "",
           "| attack | robots | cond | min | q25 | median | q75 | max | runs with restore80 <= 170 |", "|---|---|---|---|---|---|---|---|---|"]
    keys = sorted({(k[2], k[3], k[1]) for k in idx if k[5:] == NEUTRAL_K}, key=lambda x: (x[0], x[1], x[2]))
    for a, m, n in keys:
        for c in CONDS:
            rs = runs(idx, c, n, a, m)
            if not rs:
                continue
            v = sorted(restore(r)[0] for r in rs)
            q = lambda p: v[min(len(v) - 1, int(p * len(v)))]            # noqa: E731
            near = sum(1 for x in v if x <= 170)
            out.append(f"| {a} / {m} | {n} | {c} | {v[0]} | {q(0.25)} | {q(0.5)} | {q(0.75)} | {v[-1]} | {near} ({100 * near / len(v):.0f}%) |")
    return out + [""]


def kinds_table(idx: dict) -> list[str]:
    out = ["## 4. Detection events by kind (mean per run)", "",
           "From the stored `detect_events` of each run: every detection event that reached the recovery layer, true or false "
           "(natural false alerts included), by alert kind. It shows which detector produced the recovery actions of each "
           "condition. A count is not a causal contribution: removing one detector would need new runs (an ablation).", "",
           "| attack | robots | cond | offline | noprogress | stall | anomaly | deviation | cusum |", "|---|---|---|---|---|---|---|---|---|"]
    keys = sorted({(k[2], k[3], k[1]) for k in idx if k[5:] == NEUTRAL_K}, key=lambda x: (x[0], x[1], x[2]))
    for a, m, n in keys:
        for c in CONDS:
            rs = runs(idx, c, n, a, m)
            if not rs:
                continue
            cnt = {k: sum(1 for r in rs for e in r["detect_events"] if e[1] == k) / len(rs)
                   for k in ("offline", "noprogress", "stall", "anomaly", "deviation", "cusum")}
            out.append(f"| {a} / {m} | {n} | {c} | " + " | ".join(f"{v:.1f}" for v in cnt.values()) + " |")
    return out + [""]


def censored_latency(stats: dict, kind: str = "detect") -> float | None:
    """Mean latency per attacked robot of one run, with a robot that was never detected (or never acted on) counted at the
    largest latency the label rule could have given it, `CAP = attack duration + label window`. Same convention as the
    journal version of Puccetti and Ceccarelli (undetected sequences counted at their full length). Reconstructed from the
    stored mean over detected robots: mean_detected * n_detected + CAP * n_undetected, over the attacked robots."""
    n_att = stats.get("robots_attacked", 0)
    if not n_att:
        return None
    n_ok = stats["robots_detected"] if kind == "detect" else stats["robots_acted"]
    mean_ok = stats["latency_robot_mean"] if kind == "detect" else stats["action_latency_robot_mean"]
    total = (mean_ok * n_ok if n_ok else 0.0) + stats["_cap"] * (n_att - n_ok)
    return total / n_att


def with_cap(r: dict) -> dict:
    return dict(r["alert_stats"], _cap=r["duration"] + r["alert_stats"]["window"])


def latency_table(idx: dict) -> list[str]:
    out = ["## 5. Per-robot latency with undetected robots counted at the cap", "",
           "Per attack, fleet size and condition: the share of attacked robots detected (pooled over runs), the mean latency "
           "over the detected robots only (as in the other tables), and the mean when a robot that was never detected is "
           "counted at the cap = attack duration + label window (150 + 200 = 350 ticks, the largest latency the label rule "
           "can assign). Same for the first necessary action per robot. The two paired columns give the difference in the "
           "censored detection latency per seed (positive = the second condition is faster), mean [95% bootstrap CI]. "
           "Exploratory. Caveat: the cap is applied from the attack start, while a robot first tampered with later has a "
           "shorter sequence, so the censored means are upper-end summaries; they are meant for comparing conditions.", "",
           "| attack | robots | cond | detected | latency, detected only | latency, censored | acted on | action latency, censored | "
           "censored latency: C1 minus C2 | censored latency: C1 minus C2b |", "|" + "---|" * 10]
    keys = sorted({(k[2], k[3], k[1]) for k in idx if k[5:] == NEUTRAL_K}, key=lambda x: (x[0], x[1], x[2]))
    for a, m, n in keys:
        pair_c2 = pair_c2b = None
        for c in CONDS:
            rs = runs(idx, c, n, a, m)
            if not rs:
                continue
            att = sum(r["alert_stats"]["robots_attacked"] for r in rs)
            det = sum(r["alert_stats"]["robots_detected"] for r in rs)
            act = sum(r["alert_stats"]["robots_acted"] for r in rs)
            ldet = [r["alert_stats"]["latency_robot_mean"] for r in rs if r["alert_stats"]["latency_robot_mean"] is not None]
            cdet = [v for v in (censored_latency(with_cap(r)) for r in rs) if v is not None]
            cact = [v for v in (censored_latency(with_cap(r), "act") for r in rs) if v is not None]
            cells = ""
            if c in ("C2", "C2b"):
                d = []
                for k, r1 in sorted(idx.items(), key=lambda kv: kv[0][4]):
                    if k[:4] == ("C1", n, a, m) and k[5:] == NEUTRAL_K:
                        r2 = idx.get((c,) + k[1:])
                        v1, v2 = censored_latency(with_cap(r1)), censored_latency(with_cap(r2)) if r2 else None
                        if r2 is not None and v1 is not None and v2 is not None:
                            d.append(v1 - v2)
                if c == "C2":
                    pair_c2 = fmt_ci(d)
                else:
                    pair_c2b = fmt_ci(d)
            out.append(f"| {a} / {m} | {n} | {c} | {det}/{att} ({100 * det / att:.0f}%) | {mean_str(ldet)} | {mean_str(cdet)} | "
                       f"{act}/{att} ({100 * act / att:.0f}%) | {mean_str(cact)} | "
                       f"{pair_c2 or '-' if c == 'C2' else '-'} | {pair_c2b or '-' if c == 'C2b' else '-'} |{cells}")
    return out + [""]


def passthrough_table(idx: dict, first: str, second: str) -> list[str]:
    out = [f"## 2. Pass-through from earlier action to faster restoration: {first} minus {second}", "",
           "Per seed, the difference in the first necessary action latency (ticks, positive = the second condition acted "
           "earlier) against the difference in restore80 (ticks, positive = the second condition restored faster), over seeds "
           "where both runs have a necessary action. The slope is ticks of restoration gained per tick of earlier action; "
           "Spearman rho is the rank correlation. 95% bootstrap intervals over seeds. A slope near zero with a large "
           "action-latency gain means that acting earlier did not make the fleet recover earlier.", "",
           "| attack | robots | pairs | mean action-latency gain | mean restore80 gain | slope | Spearman rho |",
           "|---|---|---|---|---|---|---|"]
    keys = sorted({(k[2], k[3], k[1]) for k in idx if k[0] == second and k[5:] == NEUTRAL_K}, key=lambda x: (x[0], x[1], x[2]))
    for a, m, n in keys:
        pr = []
        for k, r in sorted(idx.items(), key=lambda kv: kv[0][4]):
            if k[:4] == (first, n, a, m) and k[5:] == NEUTRAL_K:
                o = idx.get((second,) + k[1:])
                la, lo = r["alert_stats"]["first_necessary_action_latency"], o["alert_stats"]["first_necessary_action_latency"] if o else None
                if o is not None and la is not None and lo is not None:
                    pr.append((la - lo, restore(r)[0] - restore(o)[0]))
        if len(pr) < 3:
            out.append(f"| {a} / {m} | {n} | {len(pr)} | n/a | n/a | n/a | n/a |")
            continue
        sl = boot(pr, lambda p: slope([x for x, _ in p], [y for _, y in p]))
        rho = boot(pr, lambda p: spearman([x for x, _ in p], [y for _, y in p]))
        out.append(f"| {a} / {m} | {n} | {len(pr)} | {st.mean(x for x, _ in pr):+.1f} | {st.mean(y for _, y in pr):+.1f} | "
                   f"{fmt3(sl)} | {fmt3(rho)} |")
    return out + [""]


def robustness_table(idx: dict, first: str, second: str) -> list[str]:
    out = [f"## 3. Outcome robustness: benefit of {second} over {first}", "",
           "Paired per seed, positive = the second condition is better. The first five columns are recovery-time rules "
           "(restore80 with window 100 / sustain 60 is the primary outcome of stage A; the two shorter windows are a post-hoc "
           "sensitivity check, not part of the plan); the last three are orders lost against the paired no-attack run "
           "over the whole run, during the attack window and after it. Mean [95% bootstrap CI]; exploratory.", "",
           "| attack | robots | pairs | " + " | ".join(EXTRA) + " |", "|" + "---|" * (3 + len(EXTRA))]
    keys = sorted({(k[2], k[3], k[1]) for k in idx if k[0] == second and k[5:] == NEUTRAL_K}, key=lambda x: (x[0], x[1], x[2]))
    for a, m, n in keys:
        cells, npairs = [], 0
        for f, sign in EXTRA.values():
            pv = [sign * (f(o) - f(r)) for r, o in
                  [(r, idx.get((second,) + k[1:])) for k, r in sorted(idx.items(), key=lambda kv: kv[0][4]) if k[:4] == (first, n, a, m) and k[5:] == NEUTRAL_K]
                  if o is not None]
            npairs = len(pv)
            cells.append(fmt_ci(pv))
        out.append(f"| {a} / {m} | {n} | {npairs} | " + " | ".join(cells) + " |")
    return out + [""]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", default="docs/h2/h2_extra_analyses.md")
    a = ap.parse_args(argv)
    rows, seen = [], set()
    for r in load(a.files):                      # stages share cells: keep each cell once
        if r["id"] not in seen:
            seen.add(r["id"])
            rows.append(r)
    idx = {key(r): r for r in rows}
    lines = ["# H2 extra analyses (stored rows only, no new simulation; exploratory)", "",
             f"Generated by `python -m analysis.h2_extra` from {', '.join(Path(f).name for f in a.files)} ({len(rows)} unique runs).", ""]
    lines += distribution_table(idx)
    lines += chain_table(idx)
    lines += passthrough_table(idx, "C1", "C2") + passthrough_table(idx, "C1", "C2b")
    lines += kinds_table(idx)
    lines += latency_table(idx)
    lines += robustness_table(idx, "C1", "C2") + robustness_table(idx, "C1", "C2b") + robustness_table(idx, "C2", "C2b")
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {a.out}: {len(rows)} unique runs")


if __name__ == "__main__":
    main()
