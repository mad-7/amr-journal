# Research Plan: Cyberattack Impact on Warehouse AMR Fleets

**Working title:** A simulation-based assessment of the operational and safety resilience of warehouse AMR fleets under communication, data-integrity and fleet-manager cyberattacks.

**Reference:** `docs/literature/how to stydy the impact of cyberscurty attaks in AMR fleets.pdf` (AI-generated guide; references must be verified before citing).
**Benchmark:** `data/benchmark/map/warehouse-10-20-10-2-1.map` (161x63 grid) + 25 "even" and 25 "random" scenario files (450 start/goal pairs each).
**Stack:** custom Python simulator (discrete time, seeded RNG).

## 1. Research questions
1. How much do throughput, cycle time and safety degrade per attack type vs. a no-attack baseline?
2. How does degradation scale with fleet size (4, 8, 12, 16, 20) and share of robots affected (10/25/50/100%)?
3. Which attacks cascade into fleet-wide disruption (deadlock, congestion)?
4. Which recovery mode (auto-retry, robot reboot, manager restart) restores baseline fastest?
5. Is the resilience score stable under different weightings?

## 2. Simulator architecture (Python)
```
sim/
  world.py        # loads .map, grid, obstacles, zones (pick/charge/outbound)
  tasks.py        # order stream from .scen files (even/random), Poisson or fixed arrival
  planner.py      # lifelong MAPF: prioritized planning (A* w/ space-time reservations), later CBS option
  fleet_manager.py# task allocation (nearest-idle), traffic control, status table, watchdog timeouts
  robot.py        # state machine: idle/moving/loading/charging/stopped; battery; safety stop rule
  channel.py      # message bus robot<->manager with latency, loss, corruption hooks  <-- attack injection point
  attacks.py      # 5 attack classes wrapping channel/status/sensor/command/manager
  detector.py     # simple rule-based detectors (status inconsistency, invalid command, heartbeat) -> MTTD
  metrics.py      # throughput, cycle time (mean/p95), completion rate, utilization, idle, stops, MTTD, MTTR
  resilience.py   # weighted score, safety veto, normalized resilience index (AUC)
  run_experiments.py  # config-driven batch runner, parallel via multiprocessing, writes parquet/CSV
  analysis/       # notebooks: tables, figures, CIs, sensitivity
configs/          # YAML per experiment
results/          # raw outputs (gitignored)
```
Design rules: fixed time step (e.g. 0.5 s), every run reproducible from `(config, seed)`, attacks only act through `channel`/`status`/`sensor`/`command` hooks so the baseline code stays untouched.

## 3. Threat model (per scenario, 7 elements)
Asset, attacker position, capability, mechanism, scope, assumptions/limits, expected effect. Layered, effect-based:
network / status-integrity / perception-navigation / command-control / fleet-management.

| # | Scenario | Simulated effect |
|---|----------|------------------|
| 1 | Comms loss | drop/delay robot<->manager messages |
| 2 | False status | robot reports wrong state (available/moving/charging) |
| 3 | Nav/sensor manipulation | small plausible position/obstacle errors |
| 4 | Command injection | invalid/duplicate destination or task |
| 5 | Fleet-manager outage | dispatcher down or slow |

## 4. Experimental design
- Factors: fleet size x scenario x scope x duration (30 s / 2 min / 10 min) x timing (low/normal/peak load) x location x recovery mode.
- Use a fractional/Latin-hypercube design; full factorial is too large.
- Order: baseline -> S1 -> S2 -> S3 -> S4 -> S5 (single robot before fleet-wide).
- 5-10 replications per cell (different scenario files + seeds); report mean and 95% CI.
- Baseline run: >= 30-60 simulated minutes or fixed order count; warm-up period discarded.

## 5. Metrics
Primary (8): throughput, mean + p95 cycle time, completion rate, utilization, idle/wait time, #/duration of stopped robots, MTTD, MTTR.
Derived: throughput degradation %, task delay, recovery ratio, safety-impact index (events per 100 tasks).
Score: `100 * (0.35 Pops + 0.25 Prec + 0.20 Pdet + 0.15 Psafe + 0.05 Pint)`, safety veto cap 60, plus AUC-based normalized resilience index over [t_d, t_d + 2*RTO].
Sensitivity: sweep weights (e.g. Dirichlet samples) and report rank stability of scenarios.

## 6. Timeline (~18 weeks)
| Weeks | Phase | Output |
|---|---|---|
| 1-3 | Literature: verify references, read core 5 papers | bibliography, related work |
| 3-4 | Threat model, finalize metrics/score definitions | threat-model table |
| 4-8 | Build simulator (world, planner, manager, channel) | working baseline |
| 8-9 | Baseline validation (sanity, sensitivity to fleet size) | baseline dataset |
| 9-13 | Attack experiments | raw results |
| 13-15 | Analysis, figures, sensitivity | tables/figures |
| 15-18 | Writing | draft |

## 7. Milestones / definition of done
- M1: simulator runs 20 robots on the benchmark map with no deadlock for 1 h simulated.
- M2: baseline throughput scales sensibly 4 -> 20 robots and saturates by congestion.
- M3: all five attacks implemented and unit-tested at the channel level.
- M4: full experiment grid reproducible with one command.

## 8. Risks
- PDF citations may be hallucinated -> verify each one (DOI/arXiv) before use.
- Lifelong MAPF deadlocks in narrow aisles -> start with prioritized planning + wait rules; add CBS only if needed.
- Score weights arbitrary -> sensitivity analysis is mandatory.
- Simulation realism -> state assumptions; do not claim real-world validity without hardware data.
- Ethics/safety: simulation only; no attack traffic on real fleets.

## 9. Immediate next steps
1. Verify the ~7 core references (Papanikolaou 2024, Weisman 2025, warehouse-disruption review, AGV threat model, adversarial obstacle, zero-trust fleet, robot-security survey).
2. Scaffold repo layout above; write `world.py` to parse the `.map` and `.scen` files.
3. Implement single-robot A* + one-robot task loop, then multi-robot reservations.
