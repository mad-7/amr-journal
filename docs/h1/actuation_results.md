# Motion-termination attack (S6): results of the `actuation` preset (final code)

Data: `results/archive/actuation_v2.jsonl` (60 runs), produced with the final simulator code (stall detection + rescue,
split safety counters). The earlier file `results/archive/actuation.jsonl` used the old safety definition and is kept
only for reference. Setup: 3 fleet sizes (8, 12, 16) x 2 attacker modes (`random`, `adaptive`) x 2 scopes (50% /
100% of robots attackable) x 5 seeds; 1200 ticks, attack from tick 400 for 150 ticks, one victim every 20 ticks
(about 8 strikes per run); flow task model; every run paired with a no-attack baseline of the same seed.
Reproduce: `python -m experiments.h1_experiments --preset actuation --workers 6 --out results/archive/actuation_v2.jsonl`,
`python -m analysis.summarize results/archive/actuation_v2.jsonl`, figures with `python -m analysis.plots results|paired ...`
(see `sim/README.md`). Figures: `docs/h1/figures/actuation_*.png`, `paired_adaptive_vs_random.png`.

## Per mode and fleet size (mean +- 95% CI, 10 runs each)
| mode | n | score | throughput vs baseline % | detection (ticks) | recovery (ticks) | obstruction blocks (sum) | near-collisions (sum) |
|---|---|---|---|---|---|---|---|
| adaptive | 8 | 75.5 +- 11.2 | 72.2 +- 9.6 | 8.0 | 219 +- 65 | 103 | 67 |
| adaptive | 12 | 72.5 +- 13.3 | 71.8 +- 10.2 | 8.0 | 218 +- 89 | 395 | 54 |
| adaptive | 16 | 83.7 +- 6.9 | 89.5 +- 11.6 | 8.0 | 232 +- 84 | 300 | 77 |
| random | 8 | 72.8 +- 11.3 | 72.4 +- 7.9 | 8.0 | 203 +- 54 | 72 | 29 |
| random | 12 | 80.1 +- 8.6 | 77.2 +- 7.6 | 10.0 +- 3.9 | 204 +- 64 | 220 | 36 |
| random | 16 | 84.8 +- 8.7 | 99.6 +- 26.7 | 8.0 | 208 +- 62 | 379 | 90 |
No emergency stops (this attack has no false-stop mechanism), no collisions, no wrong deliveries, no safety veto.

## Paired comparison, adaptive minus random (30 matched fleet-size/scope/seed pairs)
| metric | difference | 95% CI | adaptive higher / lower |
|---|---|---|---|
| resilience score | -2.0 | -10.3 .. +6.3 | 12 / 18 |
| throughput retained (pp) | -5.3 | -15.5 .. +4.9 | 12 / 18 |
| safety events (hazard-type) | +1.4 | -2.1 .. +4.9 | 14 / 14 |
| obstruction blocks (delays) | +4.2 | -3.6 .. +12.1 | 16 / 13 |
| recovery time (ticks, 23 pairs) | +31.7 | -37.6 .. +100.9 | 11 / 12 |
| reboots | -0.1 | -0.9 .. +0.6 | 10 / 13 |

## Findings
1. **Detection is fast and complete**: the stall detector fires 8 ticks after a victim freezes (its threshold) in
   all 60 runs (one run took 28); nothing went undetected.
2. **The attack costs about a quarter of throughput** at 8-12 robots (72-77% retained). At 16 robots the fleet is
   more saturated and loses less (90-100%, wide intervals).
3. **Rescue works but restoring throughput is slow**: about 6.5 reboots per run for about 8 victims, recovery of
   80% of baseline throughput about 200-230 ticks after the attack ends, 8 of 60 runs never recovered.
4. **Adaptive is not measurably stronger than random.** The score difference is -2.0 (CI -10.3..+6.3); every
   interval spans zero. The data cannot separate "no difference" from a moderate difference either way. The
   heuristic (task progress, item on board, isolation) may simply be a poor proxy for damage; Gong 2025 optimizes
   predicted damage, which we do not.
5. **Score composition after the safety fix**: mean components ops 0.68, recovery 0.84, detection 1.00,
   safety 0.57, integrity 1.00. The safety component was 0.13 under the old definition; most of that gap was
   queueing behind frozen robots, now counted as obstruction rather than hazard.
6. **The no-attack baseline already has some near-collisions**: mean 2.8 safety events per run (the flow model
   at 8-16 robots saturates the aisles, and timed plans desynchronise slightly). The safety component is a
   difference from this baseline, but its floor is not zero; state it when reporting.
7. **Reproducibility check**: throughput, detection and recovery figures are identical to the first run (same
   seeds, deterministic simulator), so the safety-counter change altered only the safety/score numbers.

## Caveats
1. 5 seeds per cell; intervals are wide; the adaptive-vs-random result is inconclusive, not negative.
2. Rescue policy (cheapest by path length, fixed 15-cell penalty for abandoning a task), recovery rule (80% /
   100 ticks / 60 sustained), the safety budget (10 extra events per 100 tasks) and the strike schedule
   (`period=20`, `n_victims=1`, `reboot_ticks=2`, `stall_ticks=8`) are our choices and were not varied.
3. Near-collision means "two robots about to enter the same cell or swap, stopped by the safety layer"; it is a
   simulation-level proxy, not a measured proximity distance.
