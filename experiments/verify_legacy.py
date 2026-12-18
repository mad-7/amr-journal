"""WP1 acceptance check: re-simulate cells of a stored result file and compare every stored field bit for bit
(including the per-tick series). Usage: python -m experiments.verify_legacy results/h1/main_v3.jsonl [--cells all|default]
Read-only: writes nothing."""
from __future__ import annotations

import argparse
import json
import sys

from experiments.h1_experiments import cell_id, run_cell

# (n_robots, attack, mode, seed): 12 robots S6 random seed 2 plus one cell for each attack scenario
DEFAULT_CELLS = [
    (12, "actuation_stop", "random", 2),
    (12, "comm_loss", "drop", 1),
    (12, "false_status", "phantom_busy", 1),
    (12, "command_injection", "reroute", 2),
    (8, "command_injection", "hijack", 1),
    (8, "actuation_stop", "adaptive", 2),
    (8, "sensor_manipulation", "phantom_obstacle", 1),
    (8, "manager_outage", None, 0),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stored")
    a = ap.parse_args(argv)
    rows = {r["id"]: r for r in (json.loads(l) for l in open(a.stored) if l.strip())}
    bad = 0
    for n, atk, mode, seed in DEFAULT_CELLS:
        hits = [r for r in rows.values() if (r["cell"]["n_robots"], r["cell"]["attack"], r["cell"]["mode"],
                                             r["cell"]["seed"]) == (n, atk, mode, seed)]
        if len(hits) != 1:
            print(f"NOT FOUND/AMBIGUOUS in stored file: {n} {atk} {mode} seed {seed}")
            bad += 1
            continue
        stored = hits[0]
        new = run_cell(stored["cell"])
        # every stored field must match exactly (compared through JSON, as the file stores tuples as lists);
        # fields added after the stored file was written (e.g. alert_stats, WP3) are listed, not compared
        diff = [k for k in sorted(stored) if json.loads(json.dumps(new.get(k))) != stored.get(k)]
        extra = sorted(set(new) - set(stored))
        ok = not diff and new["id"] == stored["id"]
        bad += not ok
        print(f"{'IDENTICAL' if ok else 'DIFFERENT'}  n={n} {atk}/{mode} seed={seed}  "
              f"stored fields={len(stored)} series_len={len(stored['series'])} new fields={extra}"
              + ("" if ok else f"  differing: {diff}"), flush=True)
    print("ALL IDENTICAL" if not bad else f"{bad} PROBLEM(S)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
