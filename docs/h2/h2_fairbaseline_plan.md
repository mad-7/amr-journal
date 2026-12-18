# H2 stage H: a fair generic baseline and the stall rule (pre-specification, draft)

Status: DRAFT, written before any code or data for stage H exists. It becomes a pre-specification when it is committed (together
with the stage definition and analysis script) before the stage is run. Fresh seeds **100 to 139** (40 seeds), disjoint from the pilot
(0 to 19), the confirmatory run (20 to 59), stage G (60 to 99) and the fit seeds (1000 to 1019). No seed is added or removed after the
data are seen. Planned analysis: `python -m analysis.h2_fair results/h2/h2_H.jsonl` (not yet written).

## 1. Why this stage

An independent review of the paper draft raised the strongest objection to its central comparison: C1's no-progress timer (60 ticks,
blockage-unaware) and C2's `stall` detector (8 ticks, only counts a robot that wants to move and is not blocked) differ in two ways at
once, threshold and blockage awareness, and neither refers to an attack. Stage T varied the timer (30, 60, 120 ticks) but never gave C1
a blockage-aware rule, and stage G showed that a CUSUM on the stall signal behaves as a stall rule with a persistence of two ticks. So the
confirmed C2 advantage on the random actuation stop may be "a blockage-aware short no-progress rule beats a 60-tick timer", with no
attack knowledge involved. This stage tests exactly that.

Also from the review: the `anomaly` and `deviation` detectors are the only monitors that use information about how an attack manifests
(task identity mismatch, route membership). The stall rule uses only reported intent, blocking and position.

## 2. Conditions

All conditions use the same recovery actions and the same alert-to-action mapping as before (a stall or no-progress alert triggers
rescue by contact).

| label | trigger | what it isolates |
|---|---|---|
| C1 | watchdog + no-progress timer, 60 ticks, blockage-unaware | reference (as in every earlier stage) |
| C2 | C1 + `anomaly` + `deviation` + `stall` (8 ticks) | reference (as before) |
| C1s(T), T in {2, 4, 8, 15, 30} | C1 + the `stall` detector with persistence T ticks, **no `anomaly`, no `deviation`** | the stall rule alone, swept over its persistence |
| C1g(T), T in {8, 15} | C1 with its blockage-unaware no-progress timer set to T ticks (no stall detector) | whether blockage awareness matters at a short timeout |

C1s(8) is C2 without `anomaly` and `deviation`. It is implemented as a new trigger mode (`stallonly`: watchdog, no-progress timer and
stall) with `stall_ticks` = T; no other code changes. C1g(T) uses the existing `generic_timeout`.

## 3. Design

- Attacks: `actuation_stop/random` with all nine conditions; `comm_loss/drop` with C1, C2 and C1s(8) only. 8 and 12 robots, attack from
  tick 400 for 150 ticks, scope 0.5, 1,500 ticks, 40 seeds. `command_injection/reroute` is not run: a rerouted robot keeps moving, so the
  stall rule never fires (shown by C2s in stage G) and C1s(T) would equal C1 there.
- Cells: 720 (random) + 240 (drop) = 960 attack cells; 720 paired baselines (a baseline depends on fleet size, seed and detector
  configuration: 9 configurations x 2 sizes x 40 seeds). About 6 core-hours by the plan's per-run times; the dry run of the stage gives the
  figure. No fitting step is needed: the persistence values are fixed above.

## 4. Outcome, tests and decision rules

- **Primary outcome:** orders lost against the paired no-attack run over the whole run (as in the confirmatory run and stage G).
- **Primary family (Holm over 4, alpha 0.05, sign-flip randomization test as in `analysis/h2_conf.py`):** against C1, on `random`, at 8 and at
  12 robots: (i) C1s(8) and (ii) C2. Effect = orders lost under C1 minus under the condition (positive = better). The tests of C2 are a
  third replication of the confirmed comparison; the tests of C1s(8) answer the question of this stage. Confirmed = p_Holm below 0.05 and a
  positive estimate.
- **Reading rule for C1s(8) against C2 (estimation, no equivalence claim):** at each size, the paired difference of orders lost (C1s(8)
  minus C2) with its 95% bootstrap interval. "The stall rule reproduces the C2 benefit" is the reading when C1s(8) against C1 is confirmed at
  every size at which C2 against C1 is confirmed and the interval of C1s(8) minus C2 lies inside the interval of plus or minus the estimated C2
  against C1 effect at that size. Otherwise the reading is "not shown to reproduce". A sample of 40 seeds cannot show equivalence within one
  order, so no equivalence margin is claimed.
- **Exploratory, no correction:** the sweep over T (benefit, censored detection latency, clean-run alerts, unnecessary actions against
  persistence); C1g(T) against C1s(T) at the same T; `drop` with C1s(8) against C1 and against C2; restore80 and last400 as secondary
  outcomes (restore80 depends on its window).
- **Budget-matched persistence (descriptive, no tuning on attack outcomes):** the smallest T in the grid whose clean-run alert rate, pooled
  over both fleet sizes and measured on the clean (paired baseline) runs of this stage, is at most 0.1 per 1,000 robot-ticks. It is reported
  next to the sweep and not used to select a condition for the primary family.

## 5. Expectations written down in advance (so they can be wrong)

- E1: detection latency of C1s(T) on `random` is close to T plus a few ticks; C1s(T) for T up to 8 is much faster than C1.
- E2: C1s(8) reproduces most of the C2 benefit on `random` (by the reading rule above), and the benefit falls as T grows towards 30 (C1s(30)
  is close to C1).
- E3: C1g(8) and C1g(15) raise many more clean-run alerts and unnecessary actions than C1s at the same T, and recover no better than C1s.
- E4: on `drop`, C1s(8) does not reproduce the C2 benefit, because that benefit came from `anomaly` (stage F and the confirmatory claim 2).

These are expectations, not hypotheses with a decision rule; only the primary family is confirmatory.

## 6. What each outcome would mean for the paper

- If C1s(8) reproduces the C2 benefit on `random`: the confirmed advantage is a property of a short blockage-aware no-progress rule that
  uses no knowledge of any attack. The paper must say that `stall` is a generic motion-fault detector and that, on `random`, "attack-specific"
  detection adds nothing beyond it; the question about attack-specific detection then rests on `anomaly` (for `drop`) and on `deviation`
  (no benefit shown).
- If it does not: the benefit needs the combination of detectors in C2 or the specific timing, and the paper can state that a generic
  blockage-aware rule at the same persistence was tried and did not match it.
- Either way, the two conditions C1g and C1s answer whether the "not blocked" test or the threshold carries the difference between C1's
  timer and C2's stall rule.

## 7. Limits that this stage does not remove

One layout and task model; the alert-to-action mapping is fixed (rescue by contact for a stall alert); a persistence below the controller's
timing resolution is not meaningful; 40 seeds cannot show equivalence; the stall rule still depends on the controller's wants-to-move flag,
so it is not independent of the design of the system (as C2s); the stage does not test a statistical detector independent of that flag.

## 8. Planned work before the run

Add `stallonly` to `sim/alerts.py`; add the stage and its seed constant to `experiments/h2_experiments.py` (not part of `all`); write
`analysis/h2_fair.py` (integrity, primary family, sweep tables); tests for the mode, the design and the analysis; run the legacy bit-identity check
and the full test suite; commit the plan, code and analysis before the run.
