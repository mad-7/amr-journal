"""Fit of the statistical detector of trigger_mode "stat" (C2b, H2 plan WP6).

  python -m experiments.stat_detector --workers 7 --out results/h2/h2_cusum_fit.jsonl

The detector is a per-robot one-sided CUSUM on the progress x of a robot toward the goal of its assigned task
(cells closer per tick, measured by the manager from the reported positions): s = max(0, s + (mu - x) - k),
alert when s > h (fleet_manager.FleetManager._cusum). It knows no attack.

Fit, using CLEAN runs only (no attack, no attack label ever read) of TRAIN seeds that are disjoint from the test
seeds 0..19 of the H2 experiments:
  mu = mean progress while the manager expects the robot to move
  k  = mu / 2                       (reference value: the usual half-shift rule)
  h  = the smallest value on a grid for which the clean-run alert rate is at most BUDGET alerts per 1,000 robot-ticks
BUDGET is fixed in advance (0.1). It is about the clean-run false-alert rate of the generic detector (reported next
to it), so the comparison with C1 is not decided by a more or less trigger-happy threshold.
The fit is checked on further clean seeds (CHECK_SEEDS) that were not used for the choice of h."""
from __future__ import annotations

import argparse
import json
import os
from multiprocessing import Pool
from pathlib import Path

from sim.config import flow_config
from sim.simulation import Simulation

TRAIN_SEEDS = list(range(1000, 1010))
CHECK_SEEDS = list(range(1010, 1020))
SIZES = (8, 12)
TICKS = 1500
BUDGET = 0.1                       # clean-run alerts per 1,000 robot-ticks
H_GRID = [x / 2 for x in range(2, 201)]   # 1 .. 100


def replay(log: list, mu: float, k: float, h: float) -> int:
    """Number of alerts the CUSUM gives on a recorded progress log [(robot, tick, x or None)] (None = new episode)."""
    s: dict[int, float] = {}
    n = 0
    for rid, _t, x in log:
        if x is None:
            s[rid] = 0.0
            continue
        v = max(0.0, s.get(rid, 0.0) + (mu - x) - k)
        if v > h:
            v, n = 0.0, n + 1
        s[rid] = v
    return n


def replay_intent(zlog: list, k: float, h: float) -> int:
    """Number of alerts of the stall-signal CUSUM (stage G) on a recorded log [(robot, tick, z or None)]: s = max(0, s + z - k),
    alert and restart when s > h; None starts a new episode."""
    s: dict[int, float] = {}
    n = 0
    for rid, _t, z in zlog:
        if z is None:
            s[rid] = 0.0
            continue
        v = max(0.0, s.get(rid, 0.0) + z - k)
        if v > h:
            v, n = 0.0, n + 1
        s[rid] = v
    return n


def _run(args: tuple) -> dict:
    n, seed = args
    cfg = flow_config(n_robots=n, n_ticks=TICKS, seed=seed, trigger_mode="generic", cusum_record=True)
    sim = Simulation(cfg)
    sim.run()
    m = sim.manager
    return {"n": n, "seed": seed, "log": m.cs_log, "zlog": m.ci_log, "robot_ticks": n * TICKS,
            "generic_alerts": len([a for a in m.alerts if not a.injected])}


def _collect(seeds: list, workers: int) -> list:
    jobs = [(n, s) for n in SIZES for s in seeds]
    jobs.sort(key=lambda j: -j[0])
    with Pool(workers) as pool:
        return list(pool.imap_unordered(_run, jobs, chunksize=1))


def fit(train: list, budget: float = BUDGET) -> dict:
    xs = [x for r in train for (_rid, _t, x) in r["log"] if x is not None]
    mu = sum(xs) / len(xs)
    sd = (sum((x - mu) ** 2 for x in xs) / len(xs)) ** 0.5
    k = mu / 2
    rt = sum(r["robot_ticks"] for r in train)
    h = None
    for cand in H_GRID:
        alerts = sum(replay(r["log"], mu, k, cand) for r in train)
        if 1000.0 * alerts / rt <= budget:
            h = cand
            break
    if h is None:
        raise SystemExit("no threshold on the grid meets the clean-run budget")
    return {"mu": mu, "sd": sd, "k": k, "h": h, "n_obs": len(xs)}


INTENT_K = 0.5                                 # reference value of the stall-signal CUSUM, fixed in advance (docs/h2/h2_statvariants_plan.md)
INTENT_GRID = [x / 2 for x in range(1, 121)]   # 0.5 .. 60


def fit_intent(train: list, k: float = INTENT_K, budget: float = BUDGET) -> float:
    """Smallest threshold h with at most `budget` clean-run alerts per 1,000 robot-ticks (same rule as the progress CUSUM)."""
    rt = sum(r["robot_ticks"] for r in train)
    for h in INTENT_GRID:
        if 1000.0 * sum(replay_intent(r["zlog"], k, h) for r in train) / rt <= budget:
            return h
    raise SystemExit("no stall-signal threshold on the grid meets the clean-run budget")


def rates(runs: list, p: dict) -> dict:
    out = {}
    for n in SIZES:
        rs = [r for r in runs if r["n"] == n]
        rt = sum(r["robot_ticks"] for r in rs)
        out[n] = {"runs": len(rs),
                  "cusum_per_1000_robot_ticks": 1000.0 * sum(replay(r["log"], p["mu"], p["k"], p["h"]) for r in rs) / rt,
                  "generic_detectors_per_1000_robot_ticks": 1000.0 * sum(r["generic_alerts"] for r in rs) / rt}
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--out", default="results/h2/h2_cusum_fit.jsonl")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if not (out.name.startswith("h2_") and out.suffix == ".jsonl"):
        raise SystemExit(f"refusing to write {out}: H2 result files must be named h2_*.jsonl")
    train = _collect(TRAIN_SEEDS, a.workers)
    p = fit(train)
    check = _collect(CHECK_SEEDS, a.workers)
    h_int = fit_intent(train)
    irate = {str(n): {"train": 1000.0 * sum(replay_intent(r["zlog"], INTENT_K, h_int) for r in train if r["n"] == n)
                      / sum(r["robot_ticks"] for r in train if r["n"] == n),
                      "check": 1000.0 * sum(replay_intent(r["zlog"], INTENT_K, h_int) for r in check if r["n"] == n)
                      / sum(r["robot_ticks"] for r in check if r["n"] == n)} for n in SIZES}
    rec = {"fit": p, "intent_fit": {"k": INTENT_K, "h": h_int}, "intent_rates_per_1000_robot_ticks": irate,
           "budget_per_1000_robot_ticks": BUDGET, "train_seeds": TRAIN_SEEDS, "check_seeds": CHECK_SEEDS,
           "sizes": list(SIZES), "ticks": TICKS, "train_rates": rates(train, p), "check_rates": rates(check, p)}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec) + "\n")
    print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main()
