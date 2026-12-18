"""python -m analysis.summarize results/scratch/quick.jsonl  -> mean (+/- 95% CI half-width) per attack/mode/fleet size."""
from __future__ import annotations

import json
import statistics as st
import sys
from collections import defaultdict


def ci(xs: list[float]) -> float:
    return 1.96 * st.stdev(xs) / len(xs) ** 0.5 if len(xs) > 1 else float("nan")


def fmt(xs: list[float]) -> str:
    return f"{st.mean(xs):6.1f}+-{ci(xs):4.1f}" if xs else "    n/a    "


def main(path: str) -> None:
    g = defaultdict(list)
    for line in open(path):
        if line.strip():
            r = json.loads(line)
            g[(r["attack"], r["mode"] or "-", r["n_robots"])].append(r)
    print(f"{'attack':<20}{'mode':<17}{'n':>3} {'runs':>4}  {'score':>11} {'tp_ratio%':>11} {'MTTD':>11} "
          f"{'recov':>11} {'obstr':>6} {'near':>5} {'estop':>5} {'wrongdl':>7} undetected")
    for (a, m, n), rs in sorted(g.items()):
        tp = [100 * r["tp_ratio"] for r in rs if r["tp_ratio"] is not None]
        mt = [r["mttd"] for r in rs if r["mttd"] is not None]
        rc = [r["recovery_time"] for r in rs if r["recovery_time"] is not None]
        und = sum(r["mttd"] is None and "detect" in r["parts"] for r in rs)
        print(f"{a:<20}{m:<17}{n:>3} {len(rs):>4}  {fmt([r['score'] for r in rs])} {fmt(tp)} {fmt(mt)} {fmt(rc)} "
              f"{sum(r.get('obstruction_blocks', r['safety_stops']) for r in rs):>6} "
              f"{sum(r.get('near_collisions', 0) for r in rs):>5} {sum(r.get('emergency_stops', 0) for r in rs):>5} "
              f"{sum(r['wrong_deliveries'] for r in rs):>7} {und}/{len(rs)}")


if __name__ == "__main__":
    main(sys.argv[1])
