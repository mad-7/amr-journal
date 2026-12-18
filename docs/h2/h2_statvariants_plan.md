# H2 stage G: statistical detectors and recovery actions (pre-specification)

Written before stage G was run. Fresh seeds **60 to 99** (40 seeds), disjoint from the pilot (0 to 19) and the confirmatory
run (20 to 59). This file, `analysis/h2_statvar.py`, the stage definition (`--preset G`) and the detector code are committed before
the run. Analysis: `python -m analysis.h2_statvar results/h2/h2_G.jsonl`. No seed is added or removed after the data are seen.

## 1. Why this stage

Stage E (C2b, a CUSUM on the progress toward the goal of the assigned task) recovered like the generic condition C1, and the
extra analyses showed C2's advantage on the random actuation stop depends on the hand-written `stall` detector. Two things
could explain the gap between C2b and C2, and stage E cannot separate them:

1. **The signal.** `stall` uses the controller's wants-to-move flag and the blocked streak; C2b uses goal progress only.
2. **The action.** C2's stall alert triggers rescue by contact; C2b's alert triggered abort-and-requeue (stage E).

A clean-run probe on 4 training runs (8 robots, seeds 1000 to 1003, no attack, no label) also showed that a short-memory (window)
detector on the goal-progress signal cannot detect a frozen robot at the clean false-alarm budget unless its window is about 60
ticks or more, which is the scale of the generic no-progress timer; windows of 10 to 45 ticks have a threshold above the largest
deficit a frozen robot can accumulate (reported as a result of the probe, not a model). The window detector was therefore dropped
and replaced by a detector on a better signal.

## 2. Conditions

| label | trigger | recovery action of its alert |
|---|---|---|
| C1 | generic (watchdog + no-progress timeout) | the generic ones |
| C2 | rule-based (anomaly, deviation, stall) | requeue for anomaly and deviation, rescue for stall |
| C2b-{requeue, rescue, both} | generic + CUSUM on goal progress (stage E detector) | the named action |
| C2s-{requeue, rescue, both} | generic + CUSUM on the **stall signal** | the named action |

- **C2s signal:** z = 1 when a robot the manager expects to move (assigned task, reported moving) wants to move, is not
  blocked and did not change position since the previous status, else 0. This is the observable the rule-based stall detector uses.
- **C2s statistic:** s = max(0, s + z - k), alert when s > h, restart after an alert; k = 0.5 fixed in advance.
- **h:** the smallest value on the grid 0.5 to 60 with at most 0.1 clean-run alerts per 1,000 robot-ticks on the training runs
  (seeds 1000 to 1009, 8 and 12 robots, no attack, no label), the same rule as the progress CUSUM; checked on seeds 1010 to 1019.
  Fitted by `python -m experiments.stat_detector`; the fitted value replaces the placeholder in `sim/config.py` before stage G is run.
- **Actions:** `requeue` = abort and requeue the task; `rescue` = rescue by contact (the action of stall and no-progress alerts);
  `both` = requeue, then rescue. `both` is the generic escalation: it uses no knowledge of the attack.

## 3. Design

Two silent attacks (command_injection/reroute, actuation_stop/random), 8 and 12 robots, 40 seeds, attack from tick 400 for 150
ticks, scope 0.5, 1,500 ticks. Eight conditions per cell: 1,280 attack cells, 640 paired baselines; about 7.2 core-hours by the
plan's per-run times.

## 4. Outcome and tests

- **Primary outcome:** orders lost against the paired no-attack run over the whole run (as in the confirmatory run).
- **Primary family (Holm over 8, alpha 0.05):** C2b-both and C2s-both against C1, for {reroute, random actuation stop} x
  {8, 12 robots}; effect = orders lost under C1 minus under the variant (positive = the variant is better). Sign-flip
  randomization test, two-sided, 100,000 flips, seed 0, as in `analysis/h2_conf.py`. Confirmed = p_Holm below 0.05 and a positive
  estimate. The attack-agnostic action `both` is used so that the test concerns a detector with no attack knowledge.
- **Exploratory, no correction:** the other actions, the gap to C2, detection and action latency with undetected robots counted
  at the cap, unnecessary actions, clean-run alerts, restore80 (rule-dependent, as before), and the effect of the action for the
  same detector (rescue and both against requeue).

## 5. Expectations written down in advance (so they can be wrong)

- E1: C2s detects a frozen robot much earlier than C1 and C2b (its latency is close to that of the rule-based stall detector).
- E2: on the random actuation stop, C2s-rescue and C2s-both recover better than C2s-requeue and better than C1.
- E3: on reroute no condition improves on C1 (as in every earlier stage), whatever the detector or action.
- E4: for C2b the action matters little because its detection time is about the generic timeout.

These are expectations, not hypotheses with a decision rule: only the primary family is a confirmatory test.

## 6. Limits that this stage does not remove

One layout and task model; C2s uses the controller's wants-to-move flag, so it is not independent of the system's design as a
detector using only positions would be; two detector designs and three actions are a small slice of the possible space; false
alerts are natural only; the recovery actions are fixed by design. A positive result for C2s would show that the signal, not the
rule, carries the advantage; it would not show that an unrelated statistical detector would do as well.

## 7. Addendum: result of the fit (2026-11-25, before any stage G data)

`python -m experiments.stat_detector` was run on the training seeds 1000 to 1009 and checked on 1010 to 1019 (8 and 12 robots, 20 runs each,
no attack). The C2b values are unchanged (mu 0.9177, k 0.4589, h 31). For the stall-signal CUSUM the rule of section 2 gave
**h = 0.5, the lowest value of the grid**, with 0.0 clean-run alerts per 1,000 robot-ticks on both the training and the check runs,
at both fleet sizes. In these runs the stall signal was never 1 on two consecutive ticks, so the budget was met at once. With k = 0.5
the statistic exceeds 0.5 after two consecutive stall ticks: C2s is in effect a stall rule with a persistence of two ticks, against
eight ticks (`stall_ticks`) for the rule-based detector. The fitting rule is applied as specified and the specification above is
not changed. What this means for the reading of the stage:

- The budget was not binding for C2s; the threshold is a consequence of how clean the signal is, not of tuning.
- C2s differs from the rule-based `stall` mainly in persistence (2 ticks against 8) and in the accumulation form, so the
  comparison of C2s with C2 tests the signal and the persistence together, and no longer separates a statistical form from a rule.
- Expectation E1 is strengthened (C2s should detect a frozen robot within a few ticks); the risk is a higher false-alert rate in
  attacked or loaded runs than the clean runs show, which the clean-run alert columns of the analysis report.
