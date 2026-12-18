# H2 confirmatory run: pre-specification

Written before any confirmatory run exists. The pilot (seeds 0 to 19, stages A to F) is exploratory; nothing from it
is re-analysed here. The confirmatory run uses **new seeds 20 to 59** (40 seeds), which no earlier stage used.
This file, `analysis/h2_conf.py` and the stage definition in `experiments/h2_experiments.py` (`--preset CONF`) are committed before the
run; the analysis is `python -m analysis.h2_conf results/h2/h2_CONF.jsonl --pilot results/h2/h2_A.jsonl`. No seed is added or removed
after the data are seen; a run that fails is reported, not replaced.

## 1. Claims being tested

The pilot gave small, uncorrected signals (docs/h2/h2_results_summary.md, sections 2, 5b, 5c). Two claims are tested.

- **Claim 1 (C2 against C1).** For the attacks with a pilot signal, attack-specific detection (C2) lowers the orders
  lost relative to generic handling (C1), at 8 and at 12 robots: comm_loss/drop and actuation_stop/random.
- **Claim 2 (which detector).** The benefit comes from one detector: `anomaly` for drop, `stall` for the random
  actuation stop. Tested by removing that detector from C2 (stage F design): the orders lost rise.

## 2. Outcome and tests

- **Primary outcome:** orders lost against the paired no-attack run of the same configuration, summed over the whole
  run (1,500 ticks): `sum(base_series) - sum(series)`. It does not depend on a recovery rule. Chosen over restore80
  because the extra analyses showed restore80 depends on its 100-tick trailing window (docs/h2/h2_results_summary.md 5b).
- **Effect for claim 1:** per seed, orders lost under C1 minus under C2 (positive = C2 better). For claim 2: orders lost
  under C2 without the detector minus under full C2 (positive = the detector helps).
- **Test:** paired sign-flip randomization test of the mean difference, two-sided, 100,000 flips, fixed seed 0
  (p = (count + 1) / (flips + 1)). It replaces the exact sign test of the pilot, which is weak when many seeds differ
  little (stage F showed the disagreement with the bootstrap interval); the change is made here, before the new data.
  Intervals: 95% percentile bootstrap of the mean over seeds (2,000 resamples, seed 0).
- **Families, Holm within each, alpha 0.05:**
  - Family 1, four tests: {drop, random actuation stop} x {8, 12 robots}, C2 against C1.
  - Family 2, four tests: {drop with anomaly removed, random actuation stop with stall removed} x {8, 12 robots}.
- **A claim counts as confirmed** only when its test has Holm-adjusted p below 0.05 and the estimate is positive.
  Otherwise it is reported as not confirmed. A negative or null result is reported as it is.

## 3. Design

| part | cells | detail |
|---|---|---|
| C1 and C2, four core attacks | 640 | drop, phantom_busy, reroute, random actuation stop; 8 and 12 robots; seeds 20 to 59 |
| ablations for claim 2 | 160 | C2 minus anomaly (drop) and C2 minus stall (random actuation stop); 8 and 12 robots; seeds 20 to 59 |

Attack from tick 400 for 150 ticks, scope 0.5, 1,500 ticks per run, as in all stages. 800 attack cells and 320 paired
baselines; by the plan's per-run times about 4.2 core-hours (the pilot ran 5 to 10 times slower than those times on the
laptop).

## 4. Secondary and exploratory

Everything below is exploratory and carries no multiplicity correction: restore80 (primary rule, 100/60) and last400
for all four attacks and both sizes; reroute and phantom_busy (no pilot signal, run to see whether the null holds); orders
lost during and after the attack; detection and action latencies. They are reported next to the pilot estimate.

## 5. Power and what the pilot estimates mean

Pilot estimates of the benefit (orders lost, mean [95% CI], 20 seeds): drop +1.4 [+0.5, +2.5] at 8 robots, +5.8
[+2.5, +9.5] at 12; random actuation stop +2.0 [-0.1, +4.2] at 8, +2.6 [-0.1, +5.3] at 12. Selecting the attacks that
showed a signal makes these estimates optimistic (winner's curse), so the true effects may be smaller and the power
below the roughly 70 to 90% that 40 seeds would give if they were exact. A non-significant result here does not show the
effects are absent; it limits their size, and the intervals say how far.

## 6. Limits that this run does not remove

One warehouse layout and task model; C2's monitors were written with the attacks; the recovery actions are fixed; the
generic timeout is 60; false alerts are natural only. The run tests whether the pilot signal replicates on new seeds of
the same simulator, nothing more.
