"""CLI:  python -m experiments.run --robots 8 --ticks 1800 [--attack comm_loss --start 600 --duration 60 --scope 0.25]"""
from __future__ import annotations

import argparse
import json
import math

from sim.attacks import ATTACKS
from sim.config import SimConfig, scen_path
from sim.simulation import Simulation


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--robots", type=int, default=8)
    ap.add_argument("--ticks", type=int, default=1800)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--scen-kind", choices=["even", "random"], default="even")
    ap.add_argument("--scen-index", type=int, default=1)
    ap.add_argument("--attack", choices=sorted(ATTACKS), default=None)
    ap.add_argument("--start", type=int, default=600)
    ap.add_argument("--duration", type=int, default=60)
    ap.add_argument("--mode", default=None, help="attack variant (e.g. phantom_idle, hijack, ...)")
    ap.add_argument("--prob", type=float, default=1.0, help="per-opportunity attack probability")
    ap.add_argument("--scope", type=float, default=0.25, help="fraction of robots targeted")
    ap.add_argument("--out", default=None, help="write JSON summary to this file")
    a = ap.parse_args(argv)

    cfg = SimConfig(n_robots=a.robots, n_ticks=a.ticks, seed=a.seed,
                    scen_path=scen_path(a.scen_kind, a.scen_index))
    attacks = []
    if a.attack:
        k = max(1, math.ceil(a.scope * a.robots))
        attacks.append(ATTACKS[a.attack](a.start, a.duration, list(range(k)),
                                         mode=a.mode, prob=a.prob, seed=a.seed))
    result = Simulation(cfg, attacks).run()
    result["attack"] = a.attack
    result["attack_mode"] = attacks[0].mode if attacks else None
    text = json.dumps(result, indent=2)
    if a.out:
        open(a.out, "w").write(text)
    print(text)


if __name__ == "__main__":
    main()
