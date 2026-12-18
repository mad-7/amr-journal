"""H2 experiment designs and runner (docs/h2/h2_study_plan.md, section 5).

  python -m experiments.h2_experiments --preset A --seeds 20 --workers 7 --out results/h2/h2_A.jsonl [--dry-run]

Conditions: C1 = trigger_mode "generic", C2 = "ids" (same recovery actions, different triggers). The paired no-attack
run (C0 reference) is computed by the runner for every configuration and stored in the row (series, alert stats).

Stages (all attacks: start 400, 150 ticks, scope 0.5, 1,500 ticks, fleet sizes 8 and 12 unless stated):
  A  core        S1 drop (watchdog-visible control), S2 phantom_busy, S4 reroute, S6 random  x {C1, C2}
  B  latency     S4 reroute, S6 random; C2 only; 12 robots; alert_delay in LATENCIES
  C  false pos.  S4 reroute, S6 random; C2 only; 12 robots; fpr in FPRS (per 1,000 robot-ticks)
  D  benign loss S4 reroute, S6 random; {C1, C2}; 12 robots; packet_loss in LOSSES
  T  generic     all four stage A attacks; {C1, C2} both using the same generic_timeout in TIMEOUTS; 12 robots
                 (the plan's risk 3: the timeout decides how strong C1 is, so C1 is reported per setting)
  R  requeue     S4 reroute, S6 random; {C1, C2}; packet_loss in {0, 0.1}; unstarted_timeout in UNSTARTED; 12 robots.
                 The base protocol requeues a task whose command never started; delaying it turns that bookkeeping into a
                 slow generic detector, so the open question 'is it part of C1?' is answered by sensitivity, not by choice.
  H  fair baseline: C1, C2, C1s (C1 + the stall detector alone, persistence 2, 4, 8, 15, 30 ticks) and C1g (C1 with a blockage-unaware
                 timeout of 8 and 15 ticks) on the random actuation stop; C1, C2 and C1s(8) on drop; 8 and 12 robots; new seeds
                 100..(99 + --seeds); use --seeds 40. Not part of `all`; analysed by analysis.h2_fair (docs/h2/h2_fairbaseline_plan.md).
  G  statistical variants: C1, C2 and the two statistical detectors (C2b on goal progress, C2s on the stall signal) each with three
                 recovery actions (requeue, rescue, both); the two silent attacks; 8 and 12 robots; new seeds 60..(59 + --seeds); use
                 --seeds 40. Not part of `all`; analysed by analysis.h2_statvar (pre-specification: docs/h2/h2_statvariants_plan.md).
  CONF confirmatory run: stage A and the two matched ablations on NEW seeds 20..(19 + --seeds); use --seeds 40.
                 Not part of `all`; analysed by analysis.h2_conf (pre-specification: docs/h2/h2_confirmatory_plan.md).
  F  ablation    C2 minus one attack-specific detector (anomaly, deviation, stall) at a time; the four stage A attacks;
                 8 and 12 robots. Not part of `all`; analysed by analysis.h2_ablation against the stage A cells of C1 and C2.
  E  independent IDS (plan WP6): C2b = generic detectors + a statistical CUSUM detector fitted on clean runs of
                 training seeds (never an attack label); the two silent attacks, 8 and 12 robots. C1 and C2 for the same
                 configurations are the stage A cells, so stage E only adds the C2b cells.
`smoke` is a tiny pipeline test (2 seeds, 8 robots, 600 ticks): its rows are NOT results.

Stage B-D attacks (the two silent attacks with the largest expected effect) and the sweep levels were fixed here,
before any stage was run. Cells identical across stages (e.g. latency 0 = stage A C2 at 12 robots) are run once.
Output files must be named results/h2/h2_*.jsonl: this module never writes any other result file."""
from __future__ import annotations

import argparse
import json
import os
from multiprocessing import Pool
from pathlib import Path

from experiments.h1_experiments import _baseline_task, _bkey, _task, cell_id

CORE_ATTACKS = [("comm_loss", "drop"), ("false_status", "phantom_busy"),
                ("command_injection", "reroute"), ("actuation_stop", "random")]
SILENT_ATTACKS = [("command_injection", "reroute"), ("actuation_stop", "random")]
TRIGGER = {"C1": "generic", "C2": "ids"}
# C2b (WP6): generic detectors plus a statistical CUSUM detector fitted on clean runs of other seeds (experiments/stat_detector.py).
# Only stage E uses it; the loops over TRIGGER in the other stages stay C1/C2.
TRIGGER_ALL = {**TRIGGER, "C2b": "stat", "C2s": "stati", "C1s": "stallonly"}
# C1s (stage H): C1 plus the stall detector alone (no anomaly, no deviation), with persistence cfg stall_ticks. docs/h2/h2_fairbaseline_plan.md
# C2s (stage G): the same CUSUM form on the signal of the rule-based stall detector. Statistical detectors can send their alerts
# to three recovery actions (cfg cusum_action): requeue, rescue, both. docs/h2/h2_statvariants_plan.md
LATENCIES = [0, 10, 30, 60]
FPRS = [0.0, 1.0, 5.0, 20.0]
# benign packet loss levels: a probe (8 robots, 2 seeds, clean) showed no alerts at 5% and 20% loss, a few at 40%;
# 0.1 and 0.3 are chosen to span that range. Fixed before running stage D.
LOSSES = [0.0, 0.1, 0.3]
# generic no-progress timeout (ticks) of the generic detector; 60 is the default and equals stage A. The plan (risk 3) asks
# for a sweep because the timeout decides how strong C1 is. 30 is about four times the stall detector's 8 ticks.
TIMEOUTS = [30, 60, 120]
# requeue-after-unstarted-command timeout of the base protocol (None = immediate, the original behaviour). A probe
# (8 robots, seed 0, clean) showed no effect at 0% loss and a throughput loss under 10% loss, so stage R crosses it with loss.
UNSTARTED = [None, 30, 120]
# approximate single-run cost in seconds (author's laptop, 1,500 ticks; plan section 5)
COST = {8: 6, 12: 21, 16: 132}
# stage F: attack-specific detectors removed from C2 one at a time (see analysis/h2_ablation.py for the hypotheses fixed in advance)
ABLATE = ["anomaly", "deviation", "stall"]
# confirmatory run (docs/h2/h2_confirmatory_plan.md): seeds FIRST_CONF_SEED .. FIRST_CONF_SEED + seeds - 1, disjoint from the pilot seeds 0..19
FIRST_CONF_SEED = 20
# stage G (docs/h2/h2_statvariants_plan.md): seeds FIRST_G_SEED .., disjoint from the pilot (0-19) and the confirmatory run (20-59)
FIRST_G_SEED = 60
ACTIONS = ["requeue", "rescue", "both"]
# stage H (docs/h2/h2_fairbaseline_plan.md): seeds FIRST_H_SEED .., disjoint from every earlier stage and from the fit seeds
FIRST_H_SEED = 100
STALL_T = [2, 4, 8, 15, 30]      # persistence (ticks) of the stall detector in C1s
GEN_T = [8, 15]                  # blockage-unaware no-progress timeout (ticks) of C1g


def make_cell(n, attack, mode, seed, cond, ticks=1500, start=400, duration=150, scope=0.5, **extra) -> dict:
    """One design cell. `extra` are SimConfig overrides (alert_delay, fpr, packet_loss); neutral values are left out so
    that identical configurations get identical cell ids."""
    neutral = {"alert_delay": 0, "fpr": 0.0, "fnr": 0.0, "packet_loss": 0.0, "generic_timeout": 60,
               "unstarted_timeout": None, "drop_detectors": [], "cusum_action": "requeue", "stall_ticks": 8}
    cfg = {"trigger_mode": TRIGGER_ALL[cond]}
    cfg.update({k: v for k, v in extra.items() if v != neutral.get(k)})
    return dict(n_robots=n, attack=attack, mode=mode, scope=scope, duration=duration, seed=seed, ticks=ticks,
                start=start, cfg=cfg)


def build(stage: str, seeds: int) -> list[dict]:
    S = range(seeds)
    cells: list[dict] = []
    if stage in ("A", "all"):
        cells += [make_cell(n, a, m, s, c) for n in (8, 12) for a, m in CORE_ATTACKS for c in TRIGGER for s in S]
    if stage in ("B", "all"):
        cells += [make_cell(12, a, m, s, "C2", alert_delay=d) for a, m in SILENT_ATTACKS for d in LATENCIES for s in S]
    if stage in ("C", "all"):
        cells += [make_cell(12, a, m, s, "C2", fpr=f) for a, m in SILENT_ATTACKS for f in FPRS for s in S]
    if stage in ("D", "all"):
        cells += [make_cell(12, a, m, s, c, packet_loss=p) for a, m in SILENT_ATTACKS for c in TRIGGER
                  for p in LOSSES for s in S]
    if stage in ("T", "all"):
        cells += [make_cell(12, a, m, s, c, generic_timeout=t) for a, m in CORE_ATTACKS for c in TRIGGER
                  for t in TIMEOUTS for s in S]
    if stage in ("R", "all"):
        cells += [make_cell(12, a, m, s, c, packet_loss=p, unstarted_timeout=u) for a, m in SILENT_ATTACKS
                  for c in TRIGGER for p in (0.0, 0.1) for u in UNSTARTED for s in S]
    if stage == "CONF":                                 # confirmatory run: new seeds FIRST_CONF_SEED.., see docs/h2/h2_confirmatory_plan.md
        C = range(FIRST_CONF_SEED, FIRST_CONF_SEED + seeds)
        cells += [make_cell(n, a, m, s, c) for n in (8, 12) for a, m in CORE_ATTACKS for c in TRIGGER for s in C]
        cells += [make_cell(n, a, m, s, "C2", drop_detectors=[d]) for n in (8, 12)
                  for a, m, d in (("comm_loss", "drop", "anomaly"), ("actuation_stop", "random", "stall")) for s in C]
    if stage == "H":                                    # not part of "all": analysed by analysis.h2_fair
        H = range(FIRST_H_SEED, FIRST_H_SEED + seeds)
        for n in (8, 12):
            for s in H:
                cells += [make_cell(n, "actuation_stop", "random", s, c) for c in TRIGGER]
                cells += [make_cell(n, "actuation_stop", "random", s, "C1s", stall_ticks=t) for t in STALL_T]
                cells += [make_cell(n, "actuation_stop", "random", s, "C1", generic_timeout=t) for t in GEN_T]
                cells += [make_cell(n, "comm_loss", "drop", s, c) for c in TRIGGER]
                cells += [make_cell(n, "comm_loss", "drop", s, "C1s")]
    if stage == "G":                                    # not part of "all": analysed by analysis.h2_statvar
        G = range(FIRST_G_SEED, FIRST_G_SEED + seeds)
        for n in (8, 12):
            for a, m in SILENT_ATTACKS:
                for s in G:
                    cells += [make_cell(n, a, m, s, c) for c in TRIGGER]
                    cells += [make_cell(n, a, m, s, d, cusum_action=act) for d in ("C2b", "C2s") for act in ACTIONS]
    if stage == "F":                                    # not part of "all": its rows are analysed by analysis.h2_ablation
        cells += [make_cell(n, a, m, s, "C2", drop_detectors=[d]) for n in (8, 12) for a, m in CORE_ATTACKS
                  for d in ABLATE for s in S]
    if stage in ("E", "all"):
        cells += [make_cell(n, a, m, s, "C2b") for n in (8, 12) for a, m in SILENT_ATTACKS for s in S]
    if stage == "smoke":
        sm = dict(ticks=600, start=200, duration=100)
        cells += [make_cell(8, a, m, s, c, **sm) for a, m in (("comm_loss", "drop"), ("actuation_stop", "random"))
                  for c in TRIGGER for s in range(min(seeds, 2))]
        cells += [make_cell(8, "actuation_stop", "random", s, "C2", fpr=5.0, **sm) for s in range(min(seeds, 2))]
        cells += [make_cell(8, "actuation_stop", "random", s, "C2", alert_delay=10, **sm) for s in range(min(seeds, 2))]
        cells += [make_cell(8, "actuation_stop", "random", s, c, packet_loss=0.1, **sm) for c in TRIGGER
                  for s in range(min(seeds, 2))]
    if not cells:
        raise ValueError(f"unknown stage {stage!r}")
    seen, out = set(), []
    for c in cells:                                     # identical cells are run once, order kept
        if cell_id(c) not in seen:
            seen.add(cell_id(c))
            out.append(c)
    return out


def baselines_needed(cells: list[dict]) -> list[tuple]:
    return sorted({_bkey(c) for c in cells}, key=lambda k: -k[0])


def estimate_seconds(cells: list[dict]) -> float:
    """Rough serial compute cost from the plan's measured single-run times (an attack cell and a baseline are one run each)."""
    cost = lambda n, ticks: COST.get(n, 21) * ticks / 1500       # noqa: E731
    return (sum(cost(c["n_robots"], c["ticks"]) for c in cells)
            + sum(cost(k[0], k[2]) for k in baselines_needed(cells)))


def check_out(path: str) -> Path:
    p = Path(path)
    if not (p.name.startswith("h2_") and p.suffix == ".jsonl"):
        raise SystemExit(f"refusing to write {path}: H2 result files must be named h2_*.jsonl")
    return p


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", required=True, choices=["A", "B", "C", "D", "T", "R", "E", "F", "G", "H", "CONF", "all", "smoke"])
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--out", default=None)
    ap.add_argument("--dry-run", action="store_true", help="print the design and the cost estimate, run nothing")
    a = ap.parse_args(argv)
    cells = build(a.preset, a.seeds)
    est = estimate_seconds(cells)
    print(f"{len(cells)} attack cells, {len(baselines_needed(cells))} paired baselines; serial estimate "
          f"{est / 3600:.1f} core-hours (about {est / 3600 / a.workers * 60:.0f} min on {a.workers} workers; "
          f"the plan's per-run times, not re-measured)")
    if a.dry_run:
        return
    out = check_out(a.out or f"results/h2/h2_{a.preset}.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        done = {json.loads(line)["id"] for line in out.read_text().splitlines() if line.strip()}
    todo = [c for c in cells if cell_id(c) not in done]
    todo.sort(key=lambda c: (-c["n_robots"], c["seed"]))
    print(f"{len(todo)} cells to run ({len(done)} already done) on {a.workers} workers", flush=True)
    with Pool(a.workers) as pool, out.open("a") as f:
        baselines = dict(pool.imap_unordered(_baseline_task, baselines_needed(todo)))
        print(f"{len(baselines)} baselines ready", flush=True)
        for i, r in enumerate(pool.imap_unordered(_task, [(c, baselines[_bkey(c)]) for c in todo], chunksize=1), 1):
            f.write(json.dumps(r) + "\n")
            f.flush()
            print(f"[{i}/{len(todo)}] {r['attack']}/{r['mode']} n={r['n_robots']} {r['cell']['cfg']} seed={r['seed']}",
                  flush=True)


if __name__ == "__main__":
    main()
