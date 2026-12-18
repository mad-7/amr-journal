# Pre-specification S3: rule-based and statistical detectors against the oracle (journal study)

Status: **draft, not frozen**. Depends on `prespec_S0_infrastructure.md`, reuses the C1 runs of S1 and the C3 runs of
S2. Answers RQ3 (value of real detectors) and RQ5 (conditions). The learned detector (C2c) is S4 and S5 and is not part
of this file. No H1 or H2 row is analysed here; H2 results only motivate the design.

## 1. Claims being tested

- **J-H3 (continued).** Real detectors close part of the gap between C1 and the oracle C3. The share closed is
  reported for each detector, attack, size and layout.
- **Replication.** C2 over C1 on drop and on the random actuation stop, found in H2 (confirmed for drop at 8 robots
  and for the random stop at 12 robots), is re-tested on new seeds, on L1 and on L2. Whether the C2 benefit
  generalises to a second layout is the question; H2 does not answer it.
- **J-H5.** The benefit of a detector falls as its alert delay and its false-alarm rate rise. The break-even point,
  if it exists, is estimated with an interval.

## 2. Conditions

| ID | Trigger |
|---|---|
| C1 | generic: watchdog plus no-progress timeout 60 (from S1) |
| C2 | C1 plus rule-based alerts: task mismatch, route deviation, stall |
| C2b | C1 plus per-robot CUSUM on task progress, **refitted** on clean runs of L1 and of L2 with fit seeds 2250 to 2269 (checked on 2270 to 2279), no attack label read, threshold fixed so that the clean-run alert rate is at most 0.1 per 1,000 robot-ticks |
| C3 | oracle (from S2) |

All conditions use the same recovery set R. C2 and C2b use only the detectors named; no detector is tuned on test
seeds. Detector parameters (C2 thresholds, CUSUM fit) are fixed before the test cells run and stored in this file.

## 3. Design

| Part | Layout x task | Conditions | Variants | Sizes | Seeds |
|---|---|---|---|---|---|
| D1 | L1 x T1 | C2, C2b | all 12 | 8, 12 | 3000 to 3039 |
| D2 | L2 x T1 | C2, C2b | all 12 | 8, 12 | 3000 to 3019 |
| D3 | L1 x T1 | C2, alert delay {10, 30, 60} | S1 drop, S6 random | 12 | 3000 to 3039 |
| D4 | L1 x T1 | C2, injected false-alarm rate {1, 5, 20} per 1,000 robot-ticks | S1 drop, S6 random | 12 | 3000 to 3039 |
| D5 | L1 x T1 | C1 and C2, benign packet loss {0.1, 0.3} | S1 drop, S6 random | 12 | 3000 to 3039 |
| D6 | L1 x T1 and L2 x T1 | all four conditions, no attack (clean runs) | none | 8, 12 | 3000 to 3019 |
| D7 | L3 x T1 (and L4 if affordable) | C2, C2b (CUSUM refitted on that layout) | 5 headline | density-matched | 3000 to 3019 |

D6 reports, per condition, the false alerts per 1,000 robot-ticks and the unnecessary recovery actions on clean runs.
It is run before D1 to D5 are analysed, and the false-alarm budget of 0.1 per 1,000 robot-ticks is checked on it.

## 4. Outcomes and tests

- **Primary outcome:** orders lost against the paired no-attack run, whole run (as in S1, S2). The effect of
  detector D over C1 is `loss(C1) - loss(D)`, positive = D better, paired by seed.
- **Gap closed (descriptive):** `(loss(C1) - loss(D)) / (loss(C1) - loss(C3))`, reported only where the C1 minus C3
  gap of S2 is material (section 4 of `prespec_S2_oracle.md`); interval by bootstrap over seeds of the ratio of the
  means. Where the gap is not material, only the absolute difference is reported.
- **Test:** paired sign-flip randomization test of the mean effect, two-sided, 100,000 flips, seed 0; 95% percentile
  bootstrap interval, 2,000 resamples, seed 0.
- **Family F3:** `loss(C1) - loss(D)` for D in {C2, C2b} and the 5 headline variants, at 12 robots on L1 x T1 (D1).
  10 tests, Holm. The same family on L2 x T1 (D2) as its own family of 10.
- **A detector effect counts as confirmed** only if its Holm p is below 0.05 and the estimate is positive. The
  replication of the H2 results is confirmed only if the same two cells (drop, random stop) are confirmed with
  positive estimates on L1; the result on L2 is reported next to it.
- **Exploratory, no correction:** 8 robots; the remaining 7 variants; D3 to D5 (the effect as a function of delay, of
  false-alarm rate and of packet loss, with the break-even point interpolated and its bootstrap interval; if the
  difference never crosses zero, that is stated); secondary outcomes as in S1 (last 400 ticks, during and after the
  attack, restoration time under several windows, detection latency, unnecessary recovery actions, safety events).
  Restoration time is always shown with its window sensitivity (50/30, 100/60, as in `docs/h2/h2_extra_analyses.md`),
  because H2 found it depends on the window.

## 5. Compute (nominal; re-measure in S0)

| Part | Runs | Core-hours (nominal) |
|---|---|---|
| D1 | 2 x 12 x 2 x 40 = 1,920 | about 7.2 |
| D2 | 2 x 12 x 2 x 20 = 960 | about 3.6 |
| D3 | 2 x 3 x 40 = 240 | about 1.4 |
| D4 | 2 x 3 x 40 = 240 | about 1.4 |
| D5 | 2 x 2 x 2 x 40 = 320 | about 1.9 |
| D6 | 4 x 2 x 2 x 20 = 320 | about 1.3 |
| Total | | about 17, up to 10 times more if the earlier slowdown repeats |

## 6. Limits

C2's monitors were written together with the attacks, so a C2 advantage is partly by construction; C2b is the
attack-agnostic comparison, and S5 adds held-out attacks and a learned detector. False alarms in D4 are injected on
random robots and model alert noise, not a real detector. Two layouts and two task models only; effects are for
recovery set R and the stated generic timeout.
