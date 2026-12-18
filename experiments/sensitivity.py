"""Sensitivity of the conclusions to the scoring choices, computed offline from stored rows.

  python -m experiments.sensitivity results/archive/main.jsonl [more.jsonl ...] [--draws 500] [--csv out.csv]

Question answered: if the weights, RTO, recovery rule, detection target or safety budget were different, would the
RANKING of attack variants by mean resilience score change? Reported as Spearman rank correlation with the ranking
under the default choices (1.0 = identical ranking), plus how far the mean scores move.

Simulation-level parameters (watchdog, latency, stall threshold, defences on/off, attack scope/duration) are studied
by the separate `sensitivity` experiment preset (python -m experiments.h1_experiments --preset sensitivity ...), summarised
by `python -m experiments.sensitivity --factors results/archive/sensitivity.jsonl`."""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
import sys
from collections import defaultdict

from sim.evaluate import EvalParams
from experiments.h1_experiments import SENS_FACTORS
from sim.resilience import DEFAULT_WEIGHTS
from sim.rescore import has_series, rescore


def load(paths: list[str]) -> list[dict]:
    rows = []
    for p in paths:
        rows += [json.loads(line) for line in open(p, encoding="utf-8") if line.strip()]
    return rows


def _ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a: list[float], b: list[float]) -> float:
    ra, rb = _ranks(a), _ranks(b)
    ma, mb = st.mean(ra), st.mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else float("nan")


def group_means(rows: list[dict], params: EvalParams, weights: dict) -> dict:
    g = defaultdict(list)
    for r in rows:
        g[(r["attack"], r["mode"] or "default")].append(rescore(r, params, weights)["score"])
    return {k: st.mean(v) for k, v in g.items()}


def dirichlet(rng: random.Random, alpha: list[float]) -> list[float]:
    xs = [rng.gammavariate(a, 1.0) for a in alpha]
    z = sum(xs)
    return [x / z for x in xs]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--draws", type=int, default=500)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--concentration", type=float, default=20.0,
                    help="Dirichlet concentration around the default weights (larger = closer to default)")
    ap.add_argument("--factors", default=None, help="summarise a `sensitivity` preset results file")
    a = ap.parse_args(argv)
    if a.factors:
        return summarise_factors(a.factors)

    rows = [r for r in load(a.files) if has_series(r)]
    if not rows:
        raise SystemExit("no rows with stored series (rows must come from a run made after the series fields were added)")
    print(f"{len(rows)} rows with series")
    ref = group_means(rows, EvalParams(), DEFAULT_WEIGHTS)
    keys = sorted(ref)
    ref_v = [ref[k] for k in keys]
    print(f"{len(keys)} attack variants; default ranking top-3 weakest (lowest score):",
          [f"{k[0]}/{k[1]}" for k in sorted(keys, key=lambda k: ref[k])[:3]])

    # offline score identical to the stored one?
    diff = max(abs(rescore(r)["score"] - r["score"]) for r in rows)
    print(f"max |rescored - stored| with default choices: {diff:.2e}")

    print("\nOne-at-a-time changes of the scoring parameters:")
    print(f"{'parameter':<22}{'value':>8}  {'rank corr':>9}  {'mean score shift':>16}")
    base = EvalParams()
    variants = [("rto", [150, 450, 600]), ("detect_target", [15, 60]), ("recovery_thresh", [0.7, 0.9]),
                ("recovery_window", [50, 200]), ("sustain", [30, 120]), ("safety_budget", [5, 20])]
    for name, values in variants:
        for v in values:
            pr = EvalParams(**{**base.__dict__, name: v})
            m = group_means(rows, pr, DEFAULT_WEIGHTS)
            mv = [m[k] for k in keys]
            print(f"{name:<22}{v:>8}  {spearman(ref_v, mv):>9.3f}  {st.mean(mv) - st.mean(ref_v):>+16.2f}")

    rng = random.Random(a.seed)
    names = list(DEFAULT_WEIGHTS)
    rhos, shifts = [], []
    for _ in range(a.draws):
        w = dict(zip(names, dirichlet(rng, [a.concentration * DEFAULT_WEIGHTS[n] for n in names])))
        m = group_means(rows, base, w)
        mv = [m[k] for k in keys]
        rhos.append(spearman(ref_v, mv))
        shifts.append(st.mean(mv) - st.mean(ref_v))
    rhos.sort()
    print(f"\nRandom weights ({a.draws} Dirichlet draws, concentration {a.concentration} around the defaults):")
    print(f"  rank correlation: median {st.median(rhos):.3f}, 5th percentile {rhos[int(0.05 * len(rhos))]:.3f}, "
          f"min {rhos[0]:.3f}")
    print(f"  mean score shift: median {st.median(shifts):+.2f}, range {min(shifts):+.2f} .. {max(shifts):+.2f}")


def summarise_factors(path: str) -> None:
    rows = load([path])
    ref = {}
    for r in rows:
        c = r["cell"]
        if c.get("factor") == "default":
            ref[(c["attack"], c["mode"], c["n_robots"], c["seed"])] = r
    g = defaultdict(list)
    for r in rows:
        c = r["cell"]
        if c.get("factor") in (None, "default"):
            continue
        d = ref.get((c["attack"], c["mode"], c["n_robots"], c["seed"]))
        if d is not None:
            g[(c["attack"], c["mode"], c["factor"], c["level"])].append((r, d))
    print(f"{'attack/mode':<34}{'factor':<18}{'level':>7} {'runs':>4}  {'d score':>8} {'d tput pp':>9} {'d recov':>8}")
    for k, pairs in sorted(g.items(), key=lambda kv: (str(kv[0][0]), kv[0][2], str(kv[0][3]))):
        ds = st.mean(r["score"] - d["score"] for r, d in pairs)
        dt = st.mean(100 * (r["tp_ratio"] - d["tp_ratio"]) for r, d in pairs if r["tp_ratio"] and d["tp_ratio"])
        rec = [r["recovery_time"] - d["recovery_time"] for r, d in pairs
               if r["recovery_time"] is not None and d["recovery_time"] is not None]
        print(f"{k[0] + '/' + str(k[1]):<34}{k[2]:<18}{str(k[3]):>7} {len(pairs):>4}  {ds:>+8.1f} {dt:>+9.1f} "
              f"{(st.mean(rec) if rec else float('nan')):>+8.0f}")
    print("\nAll changes are paired with the default configuration of the same attack, fleet size and seed.")
    n_cfg = sum(len(v) for v in SENS_FACTORS.values())
    print(f"(design: {n_cfg} one-at-a-time changes over {len(SENS_FACTORS)} attack variants)")


if __name__ == "__main__":
    main(sys.argv[1:])
