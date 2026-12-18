# Pre-specification S2: the oracle upper bound (journal study)

Status: **draft, not frozen**. Depends on `prespec_S0_infrastructure.md` (oracle trigger I3, seeds, headline variants)
and reuses the C1 runs of `prespec_S1_impact.md`. Answers RQ3 (upper bound) and gives the gate for S4. No H1 or H2 row
is analysed here.

## 1. Question and claims

How many orders could any detector recover, if it were perfect? The oracle C3 (every attacked robot alerted in the
tick it is tampered with, no false alarms, no missed alerts, same recovery set R as C1) gives the answer. C3b adds an
alert delay.

- **J-H3.** The oracle removes only part of the loss under C1. The gap `G = (orders lost under C1) - (orders lost
  under C3)`, paired per seed, is the largest benefit any detector can give under recovery set R.
- **Latency.** Under C3b, the gap shrinks as the delay L grows (L = 10, 30, 60). The delay at which the gap's interval
  includes zero, if any, is reported. No threshold is assumed.

## 2. Conditions and design

| Part | Layout x task | Condition | Variants | Sizes | Seeds |
|---|---|---|---|---|---|
| Q1 | L1 x T1 | C3 | all 12 | 8, 12 | 3000 to 3039 |
| Q2 | L2 x T1 | C3 | all 12 | 8, 12 | 3000 to 3019 |
| Q3 | L1 x T1 | C3b, L in {10, 30, 60} | 5 headline | 12 | 3000 to 3039 |
| Q4 | L3 x T1 (and L4 if affordable) | C3 | 5 headline | density-matched | 3000 to 3019 |

C1 comes from the S1 runs of the same cells and seeds, so every gap is paired by seed. The no-attack baseline of C3 is
run under C3 as well (it should equal the C1 baseline when no tampered robot exists; a difference is an error to
investigate before any analysis, because the oracle never fires on a clean run).

## 3. Outcome, tests, families

- **Outcome:** the gap G in orders, per seed, per variant and size.
- **Test:** paired sign-flip randomization test of the mean gap, two-sided, 100,000 flips, seed 0; 95% percentile
  bootstrap interval of the mean, 2,000 resamples, seed 0.
- **Family F2:** G differs from zero for the 5 headline variants at 12 robots on L1 x T1 (Q1), Holm over 5. The same on
  L2 x T1 (Q2) as its own family of 5.
- **Exploratory:** the other 7 variants, 8 robots, and Q3. G as a share of C1's loss (reported only where the C1 loss
  is clearly above zero, by its interval).

## 4. Reading the result (fixed in advance; the thresholds are mine, confirm before freeze)

- A variant has a **material oracle gap** if its mean G is at least 2 orders and the interval excludes zero. For
  reference, orders lost under C1 were between about 3 and 15 per run in H2 at 8 and 12 robots, out of about 70 to 100
  completed orders, and the H2 effects of C2 over C1 that were confirmed were 1.3 to 4.4 orders. Two orders is about
  2% of the reference throughput at 12 robots.
- **Gate for S4.** If fewer than 3 of the 12 variants have a material oracle gap at 12 robots on L1 x T1, detection
  cannot be shown to matter at this operating point. Then S4 does not start until one of these is decided and written
  here: stronger or longer attacks, a higher load, a different recovery set, or a paper whose finding is the bound
  itself. The oracle gap does not depend on the S4 results, so this decision is not tied to a favourable outcome.
- A gap that is large for a variant that C1 already detects well means recovery speed, not detection, limits the
  fleet. A gap that is large for a variant that C1 rarely detects means detection is the limit. Both readings are
  reported per variant using the S1 detection shares.

## 5. Compute (nominal; re-measure in S0)

Q1: 960 runs, about 3.6 core-hours. Q2: 480 runs, about 1.8. Q3: 5 x 3 x 40 = 600 runs at 12 robots, about 3.5. Total
about 9 core-hours nominal, up to 10 times that if the earlier slowdown repeats.

## 6. Limits

The oracle uses the attacker's tamper log, which no real detector has; it bounds detection under recovery set R, not
recovery in general. A different set R changes the bound. The gap says how much can be gained by detection with this
R; it does not say how much recovery capability could add.
