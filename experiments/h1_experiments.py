"""Batch runner: python -m experiments.h1_experiments --preset quick --workers 4 --out results/scratch/quick.jsonl
Resumable (cells already in --out are skipped); baselines are cached per (n_robots, seed, ticks)."""
from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import random
from multiprocessing import Pool
from pathlib import Path

from sim.attacks import ATTACKS
from sim.config import flow_config
from sim.evaluate import EvalParams, evaluate, run_baseline

VARIANTS = [("comm_loss", "drop"), ("comm_loss", "delay"),
            ("false_status", "phantom_idle"), ("false_status", "phantom_busy"),
            ("sensor_manipulation", "position_noise"), ("sensor_manipulation", "phantom_obstacle"),
            ("command_injection", "hijack"), ("command_injection", "duplicate"),
            ("command_injection", "reroute"), ("manager_outage", None)]
# missed_obstacle is inert unless another fault already causes conflicts -> studied as a combination
PROB = {"position_noise": 0.3, "phantom_obstacle": 0.05}

ACTUATION_VARIANTS = [("actuation_stop", "random"), ("actuation_stop", "adaptive")]

# Sensitivity design: one-at-a-time changes of simulation-level parameters around the defaults, only for the
# scenarios where the parameter matters. (Scoring choices - weights, RTO, recovery rule, detection target,
# safety budget - are NOT here: they are tested offline from the stored series, see experiments/sensitivity.py.)
_ATTACK_LEVELS = [("scope", 0.25), ("scope", 1.0), ("duration", 60), ("duration", 300)]
SENS_FACTORS = {
    ("comm_loss", "drop"): [("watchdog_timeout", 5), ("watchdog_timeout", 20), ("latency", 3),
                            ("replan_on_block", False)] + _ATTACK_LEVELS,
    ("false_status", "phantom_idle"): [("latency", 3), ("replan_on_block", False)] + _ATTACK_LEVELS,
    ("command_injection", "reroute"): [("latency", 3), ("replan_on_block", False)] + _ATTACK_LEVELS,
    ("actuation_stop", "random"): [("stall_ticks", 4), ("stall_ticks", 16), ("reboot_ticks", 4),
                                   ("rescue_on_stall", False)] + _ATTACK_LEVELS,
    ("manager_outage", None): [("latency", 3), ("duration", 60), ("duration", 300)],
}

PRESETS = {
    # pipeline smoke test (small fleets, 2 seeds): used to test analysis/figures before the real batches arrive
    "check": dict(n=[4, 8], scope=[0.5], duration=[150], seeds=[0, 1], ticks=1500, start=400,
                  variants=VARIANTS + ACTUATION_VARIANTS),
    "sensitivity": dict(kind="sensitivity", n=[8, 12], seeds=[0, 1, 2], ticks=1500, start=400),
    # motion termination (Gong 2025-style); kept separate so the existing "full" sample stays reproducible
    "actuation": dict(n=[8, 12, 16], scope=[0.5, 1.0], duration=[150], seeds=[0, 1, 2, 3, 4], ticks=1200,
                      start=400, variants=ACTUATION_VARIANTS),
    # headline design: every attack variant (incl. motion termination) x 5 fleet sizes x 5 seeds, one scope/duration
    "main": dict(n=[4, 8, 12, 16, 20], scope=[0.5], duration=[150], seeds=[0, 1, 2, 3, 4], ticks=1500, start=400,
                 variants=VARIANTS + ACTUATION_VARIANTS),
    "quick": dict(n=[8, 16], scope=[0.5], duration=[150], seeds=[0, 1], ticks=1200, start=400),
    "full": dict(n=[4, 8, 12, 16, 20], scope=[0.25, 0.5, 1.0], duration=[60, 150, 300],
                 seeds=[0, 1, 2, 3, 4], ticks=1800, start=500),
}


def build_sensitivity(p: dict) -> list[dict]:
    cells = []
    for (a, m), factors in SENS_FACTORS.items():
        for n in p["n"]:
            for sd in p["seeds"]:
                base = dict(n_robots=n, attack=a, mode=m, scope=0.5, duration=150, seed=sd, ticks=p["ticks"],
                            start=p["start"], cfg={}, factor="default", level=None)
                cells.append(base)
                for f, v in factors:
                    c = dict(base, factor=f, level=v)
                    if f in ("scope", "duration"):
                        c[f] = v
                    else:
                        c["cfg"] = {f: v}
                    cells.append(c)
    return cells


def build_design(preset: str, sample: int | None, seed: int) -> list[dict]:
    p = PRESETS[preset]
    if p.get("kind") == "sensitivity":
        cells = build_sensitivity(p)
        return random.Random(seed).sample(cells, sample) if sample and sample < len(cells) else cells
    cells = [dict(n_robots=n, attack=a, mode=m, scope=sc, duration=d, seed=s, ticks=p["ticks"], start=p["start"])
             for n, (a, m), sc, d, s in itertools.product(p["n"], p.get("variants", VARIANTS), p["scope"],
                                                          p["duration"], p["seeds"])]
    if sample and sample < len(cells):
        cells = random.Random(seed).sample(cells, sample)
    return cells


def cell_id(c: dict) -> str:
    return json.dumps(c, sort_keys=True)


_BASELINES: dict = {}


def _bkey(c: dict) -> tuple:
    """Baselines depend on the robot count, seed, length and any simulation-parameter override (not on the attack)."""
    return (c["n_robots"], c["seed"], c["ticks"], json.dumps(c.get("cfg", {}), sort_keys=True))


def _baseline_task(key: tuple):
    n, seed, ticks, cfgj = key
    return key, run_baseline(flow_config(n_robots=n, n_ticks=ticks, seed=seed, **json.loads(cfgj)))


def _task(args: tuple) -> dict:
    return run_cell(*args)


def run_cell(c: dict, base: dict | None = None) -> dict:
    cfg = flow_config(n_robots=c["n_robots"], n_ticks=c["ticks"], seed=c["seed"], **c.get("cfg", {}))
    key = _bkey(c)
    if base is not None:
        _BASELINES[key] = base
    if key not in _BASELINES:
        _BASELINES[key] = run_baseline(cfg)
    ids = list(range(max(1, math.ceil(c["scope"] * c["n_robots"]))))
    # idle windows last 1-2 ticks in a saturated fleet, so the attacker must try every tick
    kw = {"period": 1} if c["attack"] == "command_injection" else {}
    if c["attack"] == "actuation_stop":
        kw = {"period": 20, "n_victims": 1}          # one victim every 20 ticks (Gong's default interval)
    # severity knobs (H2, WP4): optional cell["atk"] = {"prob": .., "period": .., "n_victims": ..}; absent = defaults above
    kw.update({k: v for k, v in c.get("atk", {}).items() if k != "prob"})
    prob = c.get("atk", {}).get("prob", PROB.get(c["mode"], 1.0))
    atk = ATTACKS[c["attack"]](c["start"], c["duration"], ids, mode=c["mode"],
                               prob=prob, seed=c["seed"], **kw)
    out = evaluate(cfg, atk, EvalParams(), baseline=_BASELINES[key])
    out["cell"] = c
    out["id"] = cell_id(c)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", choices=sorted(PRESETS), default="quick")
    ap.add_argument("--sample", type=int, default=None, help="random subset of the design")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--out", default="results/experiments.jsonl")
    ap.add_argument("--seed", type=int, default=0, help="seed of the design sampler")
    a = ap.parse_args(argv)

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        done = {json.loads(line)["id"] for line in out.read_text().splitlines() if line.strip()}
    cells = [c for c in build_design(a.preset, a.sample, a.seed) if cell_id(c) not in done]
    cells.sort(key=lambda c: (-c["n_robots"], c["seed"]))      # slowest (largest fleets) first: better balance
    print(f"{len(cells)} cells to run ({len(done)} already done) on {a.workers} workers", flush=True)
    with Pool(a.workers) as pool, out.open("a") as f:
        keys = sorted({_bkey(c) for c in cells}, key=lambda k: -k[0])
        baselines = dict(pool.imap_unordered(_baseline_task, keys))      # each baseline computed exactly once
        print(f"{len(baselines)} baselines ready", flush=True)
        tasks = [(c, baselines[_bkey(c)]) for c in cells]
        for i, r in enumerate(pool.imap_unordered(_task, tasks, chunksize=1), 1):
            f.write(json.dumps(r) + "\n")
            f.flush()
            print(f"[{i}/{len(cells)}] {r['attack']}/{r['mode']} n={r['n_robots']} score={r['score']:.1f}", flush=True)


if __name__ == "__main__":
    main()
