# Pre-specification S1: impact and blind spots (journal study)

Status: **draft, not frozen**. Written before any S1 cell exists. Depends on `docs/journal/prespec_S0_infrastructure.md`
(layout, task model, fleet sizes, headline variants, seeds, power). Answers RQ1 and RQ2 of `docs/journal/journal_plan.md`.
H1 and H2 results are pilot evidence for this design only; no H1 or H2 row is analysed here.

## 1. Claims being tested

- **J-H1a.** Under the baseline defence C1, every attack variant loses orders compared with the paired no-attack run.
  (Some variants may not; that is a result.)
- **J-H1b.** Motion termination with random victims (S6 random) loses more orders than every other variant, on L1 and
  on L2, at 12 robots.
- **J-H2 (blind spots, descriptive).** Some variants are not noticed by C1 in a large share of runs. For those, the
  share undetected, the orders lost and the safety events are reported together.

## 2. Conditions and outcomes

- **Condition:** C1 only (heartbeat watchdog plus generic no-progress timeout of 60 ticks; recovery set R).
- **Attack window:** starts at tick 400, lasts 150 ticks, scope 0.5, 1,500 ticks per run, unless a sweep says
  otherwise.
- **Primary outcome:** orders lost against the paired no-attack run of the same configuration and seed, summed over
  the whole run: `sum(base_series) - sum(series)`.
- **Secondary (exploratory):** orders lost during and after the attack; orders in the last 400 ticks; detection latency
  and share of attacked robots detected; share of runs with no detection; safety events (near-collisions, emergency
  stops, obstruction blocks, wrong deliveries) against the baseline; for T2, orders late and never completed; runs
  that end with a frozen or blocked robot.
- **The 0-100 resilience score** is computed and reported in an appendix with its sensitivity analysis. It is not an
  outcome of any test.

## 3. Design

| Part | Layout x task | Variants | Sizes | Seeds | Purpose |
|---|---|---|---|---|---|
| P1 | L1 x T1 | all 12 variants of the H1 main preset (`experiments/h1_experiments.py`, preset `main`) | 8, 12 | 3000 to 3039 | main impact table |
| P2 | L2 x T1 | all 12 | 8, 12 | 3000 to 3019 | replication on a second layout |
| P3 | L1 x T2 | all 12 | 8, 12 | 3000 to 3019 | second task model |
| P4 | L1 x T1 | 5 headline variants | 16 | 3000 to 3019 | larger fleet, if S0 criterion 5 and 7 allow |
| P5 | L1 x T1 | 5 headline variants x {duration 60, 300; scope 0.25, 1.0} (one factor at a time, defaults otherwise) | 12 | 3000 to 3019 | severity |
| P6 | L3 x T1 (and L4 x T1 if affordable) | 5 headline variants | density-matched to L1 at 8 and 12 robots | 3000 to 3019 | scale (and scale x width) |

If S0 changes seed counts after the power calculation, the table above is edited there and in this file before the
freeze. Each attack run has its paired no-attack run on the same seed. No seed is added or removed after data are
seen; a run that fails is reported, not replaced.

## 4. Tests and families

- **Test:** paired sign-flip randomization test of the mean per-seed difference, two-sided, 100,000 flips, fixed seed
  0, p = (count + 1) / (flips + 1). Intervals: 95% percentile bootstrap of the mean over seeds, 2,000 resamples, seed
  0. Holm within each family, alpha 0.05.
- **Family F1a (J-H1a):** orders lost differs from zero, for each of the 12 variants, at 12 robots on L1 x T1 (P1).
  12 tests. Repeated on L2 x T1 (P2) as its own family of 12.
- **Family F1b (J-H1b):** orders lost under S6 random minus orders lost under each of the other 11 variants, paired by
  seed (same seed and configuration), at 12 robots. 11 tests on L1 x T1, 11 on L2 x T1, each its own family.
  J-H1b is **supported** only if all 11 differences are positive with Holm p below 0.05 on both layouts. It is
  **partly supported** if that holds on one layout. Otherwise it is not supported.
- Everything else, including 8 robots, P3, P4, P5, secondary outcomes and the ranking of the non-S6 variants, is
  exploratory and carries no correction. Pairwise ranking of the non-S6 variants is not tested; intervals are shown.

## 5. Reporting rules

- Per cell (variant x size x layout x task): runs, mean orders lost, 95% interval, relative loss as a percentage of
  the reference orders, share of runs with no detection, mean detection latency among detected runs, safety events
  per 100 orders against the baseline.
- Variants with a small loss and a large share undetected (blind spots) are flagged by a rule fixed here:
  undetected share of at least 30% of the runs where detection applies. The rule is mine; confirm before freeze.
- Runs that never recover or end with a blocked robot are counted per cell and never dropped.
- Baselines: orders in the no-attack runs, and the share of baselines with safety events, per cell. Part of the
  safety counts at high density comes from the baseline itself (H1 finding); safety outcomes are always differences
  from it.

## 6. Compute (nominal, from the H2 plan's single-run times; re-measure in S0)

| Part | Runs | Core-hours (nominal) |
|---|---|---|
| P1 | 12 x 2 x 40 = 960 | about 3.6 |
| P2 | 12 x 2 x 20 = 480 | about 1.8 |
| P3 | 480 | about 1.8 |
| P4 | 5 x 20 = 100 (plus 20 baselines) | about 4.4 |
| P5 | 20 configurations x 20 seeds = 400 | about 2.3 |
| P6 | 5 x 2 x 20 = 200 per large layout | not estimated: depends on the S0 speed check for the 20-40 maps |
| Total | | about 14, up to 10 times more if the earlier slowdown repeats; double if baselines are re-run per attack run |

## 7. Limits this stage does not remove

Two layouts and two task models only; attacks are scripted effects; the attacker of S6 adaptive is a simple heuristic;
the recovery set R and the generic timeout are our choices; safety events are simulation proxies.
