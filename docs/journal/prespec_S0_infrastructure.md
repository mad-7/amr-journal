# Pre-specification S0: infrastructure and validation (journal study)

Status: **draft, not frozen**. Part of `docs/journal/journal_plan.md` (section 8). S0 produces no scientific result. It makes
the simulator ready for S1 to S3 and records the decisions those stages depend on. Nothing from S1 onward starts until
every acceptance criterion below is met and the decisions in section 3 are written into this file.

## 1. Work items

| ID | Work | Notes |
|---|---|---|
| I1 | Layouts as data | One file per layout in `configs/layouts/` (map, task region, stations, depot, parking, free-cell count, source of each choice) and a validator (`docs/journal/infrastructure.md` 3.1). L1 `warehouse-10-20-10-2-1` (region as in H1 and H2), L2 `warehouse-10-20-10-2-2`, L3 `warehouse-20-40-10-2-1`, and L4 `warehouse-20-40-10-2-2` if affordable. The map and scenario files are already in `data/benchmark/` (checked 2026-11-26); record the MovingAI citation (Stern et al., 2019) in `docs/`. |
| I2 | Open-loop task model T2 | Poisson order arrivals with a due time per order, on top of the existing `task_model` switch in `sim/config.py`. New outcomes: orders late, orders never completed. T1 is the existing closed-loop `flow` model. |
| I3 | Oracle trigger C3 and C3b | New `trigger_mode` values. C3 raises, for each robot and tick, an alert exactly when the attack tamper log marks that robot as tampered in that tick, with zero delay, no false alarms and no missed alerts. C3b is the same with `alert_delay` L. The recovery actions are the unchanged set R. |
| I4 | Severity knobs | Per attack: probability, period, scope, duration, with defaults equal to the current values. |
| I5 | Experiment presets and analysis scripts | One preset per stage S1 to S3 (names `J1`, `J2`, `J3`), analysed by scripts that reproduce the tables from the result files, with the integrity checks of `analysis.report` and `analysis.h2_report`. |
| I6 | Power and compute scripts | Section 5. |
| I7 | Cell hashes, manifest, shared-baseline cache | `docs/journal/infrastructure.md` 3.2 and 3.3. Golden cells must still match bit for bit. |
| I8 | Fast and slow test split, CI, `pyproject.toml`, data archive | `docs/journal/infrastructure.md` 3.5 to 3.7. |

Conventions kept: seeded and deterministic, paired no-attack runs, `sim/` standard library only, never exclude data,
write scripts with the Write tool.

## 2. Acceptance criteria (all must hold)

1. **Legacy reproduction.** In `legacy` mode, the four cells re-simulated for H1 match `results/h1/main_v3.jsonl` bit
   for bit, including stored series. The cells are re-chosen and listed here at the time of the check.
2. **H2 reproduction.** In `generic`, `ids` and `stat` modes, at least 4 cells per mode match the stored rows of
   `results/h2/h2_CONF.jsonl` (and `h2_E.jsonl` for `stat`) bit for bit.
3. **Existing tests pass.** All tests in `tests` (35 at the time of the H2 plan; use the current count).
4. **New tests pass:**
   - C3 raises zero alerts on clean runs and exactly the labelled robots and ticks on a hand-built attack;
   - C3b equals C3 shifted by L ticks;
   - severity defaults reproduce the existing attack behaviour;
   - T2: arrival rate and due-time distribution match their targets within sampling error; late and never-completed
     counts are consistent on a hand-built case;
   - the L2 loader gives the same data structures as L1.
5. **Baselines on L2, L3 (and L4) do not collapse.** Using seeds 4000 to 4009 (validation seeds, not result seeds),
   the density-matched fleet sizes, under T1 and under T2: no run ends with a blocked robot, no collisions, and throughput does not fall
   below the value at the next smaller fleet size by more than the seed spread. The check uses the same integrity
   code as the earlier stages. If it fails, change the map, station placement or fleet sizes and repeat. Record the
   attempts.
6. **Determinism across machines.** At least 4 cells re-simulated on a second machine match exactly.
7. **Speed measured.** Ticks per second, and seconds per 1,500-tick run, for sizes 8, 12 and 16, on L1 and L2, T1 and
   T2, on the machine that will run the stages. Stored in `docs/journal_speed.md`.

## 3. Decisions to write into this file before S1 (filled when known)

| Decision | Options | Value |
|---|---|---|
| Layouts | L1 anchor; L2 `warehouse-10-20-10-2-2`; L3 `warehouse-20-40-10-2-1`; L4 `warehouse-20-40-10-2-2` only if the speed check allows | L2 and L3 fixed here; L4 decided after criterion 7 |
| Task region and stations per layout | rule written in each layout file; TBD | |
| Density rule | `n = round(d * free_cells_in_region / 1000)`, `d` = L1 density at 8 and 12 robots | sizes to fill after the region is fixed |
| T2 arrival rate and due-time rule | TBD; set so that the baseline is neither idle nor saturated at 12 robots | |
| Fleet sizes per layout and task model | density-matched to L1 at 8 and 12 robots; 16 robots only for L1 with T1, if the speed check allows | |
| Headline variants | S1 drop, S2 phantom_busy, S3 phantom_obstacle, S4 reroute, S6 random (fixed in advance from the H1 and H2 results; the attacks of H2 plus the lowest-scoring silent variant of H1) | fixed here |
| Attack split for RQ4 | training {S1 drop, S6 random}, test {S2 phantom_busy, S3 phantom_obstacle, S4 reroute, S5 outage}; reverse split {S2 phantom_busy, S3 phantom_obstacle} to {S1 drop, S6 random, S4 reroute} | fixed here (used from S4) |
| Generic timeout of C1 | 60 ticks (H2 default; 30 raised 17 false alerts per clean run) | fixed here |

## 4. Seeds

Used before: H1 main 0 to 4; H2 pilot 0 to 19; H2 confirmatory 20 to 59; stage G 60 to 99; stage H 100 to 139;
CUSUM fit and check 1000 to 1019. The journal study uses only:

| Purpose | Seeds |
|---|---|
| S0 validation checks (not results) | 4000 to 4009 |
| S1 to S3 test cells | 3000 to 3039 (the first 20 of them where a stage says 20 seeds) |
| CUSUM refit and check (S3) | fit 2250 to 2269, check 2270 to 2279 |
| RL training, validation (S4) | 2000 to 2199, 2200 to 2249 |

## 5. Power and compute (I6)

- **Power.** From the stored H2 rows (`results/h2/h2_CONF.jsonl`, `h2_G.jsonl`), the standard deviation of the paired
  difference of orders lost per attack and size. For each family of S1 to S3, the number of seeds that gives 80%
  power at two-sided alpha 0.05 (Holm over the family size) for effects of 2 orders and of 4 orders. Selected pilot
  effects are optimistic (winner's curse), so power is computed for half the pilot estimate as well. The result
  decides whether 40 seeds are enough; if not, the seed counts of S1 to S3 are changed here and the seed table
  extended, before any test cell runs.
- **Compute.** From the measured times of acceptance criterion 7, the total core-hours of every stage. For orientation,
  the H2 plan measured on this laptop 6 s (8 robots), 21 s (12 robots) and 132 s (16 robots) per run, and the H2
  confirmatory plan noted that the pilot ran 5 to 10 times slower than those times. If a baseline run is repeated per
  attack run, the cost doubles. Re-measure before committing to cell counts.

## 6. Freeze checklist

- [ ] H1 and H2 result files archived with checksums (`results/README.md`).
- [ ] Criteria 1 to 7 met and the output stored.
- [ ] Section 3 filled.
- [ ] Section 5 numbers written into `prespec_S1_impact.md`, `prespec_S2_oracle.md`, `prespec_S3_detectors.md`.
- [ ] The four pre-specification files and the code (`sim/`, stage presets, analysis scripts) committed. The commit
      hash is written here: ____
- [ ] Only then does any S1 to S3 test cell run.
