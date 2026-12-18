# AMR fleet cyberattack simulator

This folder holds the simulator library. Batch runners are in `experiments/`, tables and figures in `analysis/`, tests in `tests/`.

Run from the repo root (stdlib only, Python >= 3.10).

```
python -m experiments.run --robots 12 --attack command_injection --mode reroute --start 600 --duration 150
python -m experiments.h1_experiments --preset quick --workers 7 --out results/scratch/quick.jsonl   # paired baseline/attack batch (resumable)
python -m analysis.summarize results/scratch/quick.jsonl                                       # mean +- 95% CI per attack/mode/fleet size
python -m unittest discover -s tests -t .                                     # tests (~90 s)
```

Tick order: attacks -> deliver messages -> fleet manager (belief, watchdog, route monitor, recovery,
allocation, planning) -> robots move (local safety layer) -> status messages -> ground-truth metrics.

## Task models
- `scen` (default of `SimConfig`): benchmark start/goal pairs over the whole map. Little congestion.
- `flow` (`flow_config(...)`, used by the experiments): pick in storage aisles, deliver to 6 packing
  stations, region x<100, y<33. Throughput saturates with fleet size (congestion), so fleet size matters.

## Attacks (`attacks.py`) - knobs: `mode`, `prob`, `seed`
| Scenario | Modes |
|---|---|
| S1 `comm_loss` | `drop`, `delay` |
| S2 `false_status` | `phantom_idle`, `phantom_busy` |
| S3 `sensor_manipulation` | `position_noise`, `phantom_obstacle`, `missed_obstacle` (inert unless conflicts already exist) |
| S4 `command_injection` | `hijack`, `duplicate`, `invalid`, `reroute` (use `period=1`; idle windows last 1-2 ticks) |
| S5 `manager_outage` | - |
| S6 `actuation_stop` (motion termination, cf. Gong 2025) | `random`, `adaptive` - every `period` ticks (default 20) up to `n_victims` robots are frozen until a rescuer reboots them; `adaptive` picks victims by predicted damage (robots far along their task, carrying the item, and far from other robots) |

## Manager defences / recovery (all in `fleet_manager.py`)
heartbeat watchdog (`offline`), task-mismatch detection + abort (`anomaly`), route-deviation monitor
(`deviation`), replan of robots blocked >= 5 ticks, head-on `yield` to a junction, re-adoption of requeued
tasks after reconnect, parking bays so idle robots do not sit on stations, stall detection (`stall`:
robot wants to move, nothing blocks it, position unchanged for 8 ticks) with rescue dispatch (cheapest robot
stands next to the victim for 2 ticks = hard reboot by contact; a busy rescuer abandons its task, which is
requeued; `rescue_on_stall=False` disables it). `replan_on_block=False`
disables replanning (recovery-mode factor).

## Evaluation (`evaluate.py`, `resilience.py`)
Every attack run is paired with a no-attack baseline of the same config/seed. Outputs: detection time
(first `offline|anomaly|deviation` after attack start), recovery time (ticks after the attack ends until
trailing-100-tick throughput >= 80% of baseline for 60 ticks), normalized resilience index, and the 0-100
score (weights 0.35/0.25/0.20/0.15/0.05; detection dropped and weights renormalized for the manager
outage and for inert attacks; safety veto caps the score at 60 if the attack adds collisions).
Thresholds (`EvalParams`: RTO 300, detect target 30, safety budget 10 events/100 tasks) are
assumptions - vary them in a sensitivity analysis.

## One command from result files to the paper's tables and figures
```
python -m analysis.report --main results/h1/main_v3.jsonl --sens results/h1/sensitivity_v2.jsonl --preset main
```
Checks integrity (coverage against the planned design, duplicates, series lengths, NaN), flags collapsed no-attack
baselines, writes `docs/h1/results_tables.md`, all figures in `docs/h1/figures/`, `docs/h1/sensitivity_scoring.txt` and
`docs/h1/sensitivity_factors.txt`. It never excludes or alters data; problems are printed and the run ends with
`DONE (WITH WARNINGS ...)`. Tested end to end on the `check` preset (48 small cells; `--preset check`).
Older figures made from superseded data are in `docs/h1/figures/superseded/`.
`python -m analysis.make_summary` (from the project root) writes `docs/h1/results_summary.md`: every headline number
computed from the stored rows, for filling the paper's placeholders.

## Sensitivity analysis
Two complementary parts (everything is paired and deterministic):
1. **Scoring choices, offline** - every result row stores the per-tick throughput series, the baseline series and
   the detection events, so weights, RTO, recovery rule (window / threshold / sustain), detection target and
   safety budget can be changed without re-simulating (`sim/rescore.py`; with default choices the re-computed score
   equals the stored one exactly). `python -m experiments.sensitivity results/h1/main_v3.jsonl` reports how the ranking of
   attack variants changes (Spearman rank correlation vs. the default ranking; random weights from a Dirichlet
   distribution around the defaults).
2. **Simulation parameters, by re-simulation** - preset `sensitivity` (216 cells: 5 attack variants x fleet sizes
   8 and 12 x 3 seeds x one-at-a-time changes of watchdog timeout, message latency, replan on/off, stall threshold,
   reboot time, rescue on/off, attack scope and duration). `python -m experiments.sensitivity --factors results/h1/sensitivity_v2.jsonl`
   tabulates the change versus the default configuration of the same attack, fleet size and seed. Baselines are
   re-run for every overridden configuration (they depend on it).

## Figures (`figures.py`, `plots.py`)
All write a 300 dpi PNG and a vector PDF to `docs/h1/figures/`.
```
python -m analysis.figures map                                        # map / study region / stations (method figure)
python -m analysis.plots results results/<run>.jsonl [...] --prefix X  # retained throughput, score components, detection & recovery
python -m analysis.plots paired  results/archive/actuation_v2.jsonl --attack actuation_stop --a adaptive --b random
python -m analysis.plots timeline --attack comm_loss --mode drop --n 12 --seed 0   # one paired run, cumulative + rolling throughput
python -m analysis.plots scaling --run                                # no-attack baselines for fleet sizes 4..20, then the figure
```
Use `--tag "text"` to stamp a footer (e.g. `PILOT DATA`) so non-final data cannot be mistaken for results.
Colour rules: scenario colours (S1-S6) appear only where scenario is the encoded entity; fleet size uses an
ordinal blue ramp; score components use fixed palette slots 1-5; the palette was run through the dataviz
validator (colour-blind separation passes; three hues are under 3:1 contrast, so every series is labelled
directly). `docs/h1/figures/pilot_*`, `paired_*` and `timeline_*` made before the final batches are pilot output.

## Safety counters
`safety_stops` is the total number of times a robot was held back (kept for compatibility). It is split by
cause: `obstruction_blocks` (waiting behind a stationary, frozen or waiting robot: a delay), `near_collisions`
(two robots about to enter the same cell or swap: prevented by the safety layer) and `emergency_stops` (false
stops injected by `phantom_obstacle`). `safety_events = near_collisions + emergency_stops + collisions` is what
the safety component of the score uses. A forced stop is treated as stationary by the conflict check, so
followers do not run into it.

## Fix history that changes results
- **Depot gridlock (found 2026-11-22):** repositioning robots (parking, yield, rescue approach) carry no task and
  were never replanned when blocked; at 16-20 robots some no-attack baselines collapsed (e.g. 16 robots seed 2:
  98 orders/hour instead of ~340; 20 robots seed 4: 116 instead of ~320) because head-on repositioning pairs stayed
  blocked for 1000+ ticks. Fixed in `fleet_manager.py` (`_unblock`: a repositioning robot blocked >= `block_patience`
  ticks aborts its move; counter `move_aborts`), regression test `DepotGridlockRegressionTests`. All result files made
  before this fix (`main_v2`, `sensitivity`, `actuation*`, `quick`, `pilot_*`) are superseded: rerun everything
  (`--preset main`, `--preset sensitivity`) with the fixed code.

## Known limitations
- Planned paths are timed and fixed; desynchronisation is repaired by replan/yield, not prevented.
- Phantom emergency stops count as safety events.
- Detection time can be spuriously short/long when an unrelated defence event falls in the window.
- A 20-robot flow run takes ~1-2 min; use `--sample` for the full design.

## H2 study (detection vs recovery; plan in `docs/h2/h2_study_plan.md`)
Config: `trigger_mode` (`legacy` default = first study, bit-identical; `generic` = watchdog + no-progress timeout
`generic_timeout`; `ids` = generic + attack-specific alerts), detector controls `alert_delay`, `fnr`, `fpr`
(`sim/alerts.py`, `FleetManager._raise/_act`), benign `packet_loss`. Attack knobs via `cell["atk"]`
(`prob`, `period`, `n_victims`); `unstarted_timeout` delays the base protocol's requeue of tasks whose command never started
(default `None` = immediate, the original behaviour; stage R). Ground truth: `Attack.tamper_log`; labelled counters in `sim/labels.py`
(`alert_stats`, stored in every row as `alert_stats` / `base_alert_stats`).
```
python -m experiments.verify_legacy results/h1/main_v3.jsonl                      # legacy mode == stored rows, bit for bit (8 cells)
python -m experiments.h2_experiments --preset A --seeds 20 --dry-run           # design + cost estimate (A, B, C, D, T, R, all, smoke)
python -m experiments.h2_experiments --preset A --seeds 20 --workers 7 --out results/h2/h2_A.jsonl   # only results/h2/h2_*.jsonl allowed
python -m analysis.h2_report results/h2/h2_A.jsonl --preset A --seeds 20       # integrity, tables, figures (docs/h2_*)
```
`results/archive/h2_smoke.jsonl` is a pipeline test (16 tiny runs), not a result.
