# Method (draft)

> Status: draft written from the implemented simulator (`sim/`). Citation keys in [brackets] refer to
> papers verified in `docs/literature/reference_check.md`; entries marked (unverified) must be read before use.
> Numbers in the Results section are intentionally absent: experiments are still running.

## 1. Overview

We study the operational and safety impact of cyberattacks on a fleet of autonomous mobile robots (AMRs)
in a warehouse by simulation. Following the effect-based approach of [Weisman 2025], each attack injects a
controlled cyber effect into an otherwise unchanged system, and the consequence is measured against a
no-attack baseline run under identical conditions. Attacks are never executed against real robots or
production networks; every experiment is a seeded, reproducible simulation.

## 2. Simulated warehouse and task model

**Layout.** We use the `warehouse-10-20-10-2-1` map of the MovingAI benchmark (161 x 63 grid), restricted
to the sub-region x < 100, y < 33: an open depot area (x <= 24) and six blocks of shelving separated by
one-cell-wide aisles. Robots move on a 4-connected grid; one simulation tick equals one cell move.

**Orders.** In the flow model each order has a *pickup* drawn uniformly from storage-aisle cells (x >= 27)
and a *drop-off* at one of six packing stations on the left wall (x = 1, y in {1, 7, 13, 19, 25, 31}).
Orders are released in closed loop: the backlog is kept equal to the fleet size, so the fleet is always
saturated and throughput measures capacity. A second model replays the benchmark start/goal pairs over the
whole map; it produces almost no congestion and is not used for the main experiments. Robots start on
distinct depot cells (3 <= x <= 22). Idle robots standing on a station are moved to a free bay in the depot.

## 3. Fleet control (system under attack)

A central fleet manager communicates with the robots over a message channel (baseline latency 1 tick).

- **Status and belief.** Each robot reports position, state, current task, whether the item is picked up,
  and how long it has been blocked. The manager plans from its *belief* built from these messages, not
  from ground truth.
- **Allocation and planning.** Each pending order goes to the nearest idle robot (Manhattan distance). Paths
  are computed by prioritized planning with space-time A* over a shared reservation table (vertex and edge
  reservations, open-ended holds for parked robots); the plan covers pickup (with a one-tick service wait)
  and drop-off. At most four assignments are planned per tick.
- **Robot execution and local safety.** A robot follows the received path. Its local safety layer blocks a
  move if the target cell is occupied or would swap with another robot; the event is counted as a safety
  stop. A path is rejected if it is inconsistent with the robot's true position or malformed (non-adjacent
  steps, impassable cells).
- **Defences available to the manager.** (i) A heartbeat watchdog marks robots silent for more than 10
  ticks as offline and requeues their task. (ii) A task-mismatch check detects a robot executing a task
  the manager did not assign and aborts it. (iii) A route monitor detects a robot outside its planned
  route and re-issues the task. (iv) Robots blocked for five or more ticks are replanned; if no plan
  exists the robot yields to the nearest junction and its task is requeued. (v) A stall detector flags a
  robot that reports intent to move, is not blocked, and has not changed position for 8 ticks; the manager
  then sends the cheapest robot (path length, plus a penalty if it must abandon a task, which is requeued)
  next to the victim until it moves again or 60 ticks pass. (vii) A robot on a repositioning move (parking, yield or rescue approach), which holds no task and therefore cannot be replanned like a task robot, aborts the move after 5 blocked ticks and becomes idle where it stands; without this rule such robots could meet head-on and deadlock the depot for the rest of a run at high fleet density. (vi) A requeued task that a
  reconnecting robot is still executing is adopted instead of aborted. No message authentication is
  assumed (the weakest realistic baseline); authentication is an obvious follow-up.

## 4. Threat model

A layered, effect-based model; for each scenario we state asset, attacker position, capability and limits
(template of the planning guide). The attacker never moves robots physically, never breaks
authentication-free logic beyond the stated capability, and acts only during a defined window.

| ID | Scenario (layer) | Attacker capability | Variants |
|----|------------------|---------------------|----------|
| S1 | Communication loss (network) | Drop or delay all messages to/from targeted robots | `drop`, `delay` (+20 ticks) |
| S2 | False robot status (status integrity) | Forge status reports of targeted robots | `phantom_idle` (claims available while busy), `phantom_busy` (claims busy while idle) |
| S3 | Sensor/navigation manipulation (perception) | Tamper with perception of targeted robots | `position_noise` (reported position off by one cell, p = 0.3 per report), `phantom_obstacle` (false emergency stop, p = 0.05 per tick); `missed_obstacle` implemented but inert unless conflicts already exist, therefore studied as a combination only |
| S4 | Command injection (command/control) | Put commands on the bus, try every tick | `hijack` (idle robot sent to a wrong cell), `duplicate` (idle robot sent to execute a task another robot holds), `invalid` (malformed path), `reroute` (forged re-plan for a busy robot to a wrong destination) |
| S5 | Fleet-manager outage (fleet management) | Dispatcher unavailable (inputs ignored, no assignments) | - |
| S6 | Motion termination (actuation) | Kill the motors of selected robots every 20 ticks (one victim per strike); a frozen robot keeps reporting its intent to move but cannot move, and stays down until a rescuer robot stands next to it for 2 ticks (hard reboot by contact) | `random` (uniform among targeted robots with a task), `adaptive` (victims ranked by predicted damage: task progress, item on board, distance to the nearest other robot, i.e. rescue cost) |

Scope is the first ceil(s x N) robots (s in {0.25, 0.5, 1.0}) and the attack window has a duration of
60, 150 or 300 ticks. The attack models follow the threat classes of [Papanikolaou 2024 (unverified)],
[Szvoren 2025] (cost-map obstacle manipulation), [Younesi 2026, preprint], and [Gonzales 2026, preprint]
(command injection and DoS over ROS 2 links).

## 5. Experimental design

Factors: fleet size N in {4, 8, 12, 16, 20}; scenario/variant (10 combinations above); scope s; duration;
seed in {0, ..., 4} (seed fixes order stream, robot start cells and attack randomness). The full grid has
2,250 cells; a random sample is run (sampling seed 0), each simulating 1,800 ticks with the attack starting
at tick 500. Every cell is paired with a no-attack run of the same N and seed, which acts as the baseline
(common random numbers). Results are summarized as mean and 95% confidence interval per scenario, variant
and fleet size.

## 6. Metrics

Collected from simulator ground truth, not from the manager's belief: throughput (orders/hour after a
100-tick warm-up), mean and 95th-percentile order cycle time, robot utilization, idle/waiting/blocked
shares, number of safety stops, collisions, stuck robots (longest blocked streak), wrong deliveries (task
reported done away from its drop-off; the order is not counted as completed), duplicate completions,
requeued tasks, replans and yields.

**Detection time** is the number of ticks from attack start to the first manager detection event
(`offline`, `anomaly`, `deviation`) in the attack window; undetected attacks have no value. **Recovery
time** is the number of ticks after the attack ends until the trailing 100-tick throughput is at least 80%
of the baseline's for 60 consecutive ticks (0 if throughput never degraded; none if it never recovered).

## 7. Resilience score

We follow the AUC idea of [Weisman 2025] and the RTO-based normalized resilience index of [Cho 2025]. With
attack start t_d, attack end t_e, recovery-time objective RTO = 300 ticks and baseline/attack completion
series B(t) and A(t):

- P_ops = min(1, sum A(t) / sum B(t)) over [t_d, t_e + 2 RTO) (normalized resilience index);
- P_recovery = min(1, RTO / recovery time) (0 if never recovered, 1 if no degradation);
- P_detect = min(1, 30 ticks / detection time) (0 if undetected);
- P_safety = max(0, 1 - extra safety events per 100 tasks / 10), where safety events are near-collisions
  (two robots about to enter the same cell or swap cells, prevented by the local safety layer), emergency
  stops (false stops injected by perception attacks) and collisions. Queueing behind a stationary robot
  (including a frozen one) is counted separately as an *obstruction* and is a delay, not a safety event;
- P_integrity = 1 - (wrong deliveries + duplicate and rogue completions) / (completed orders + wrong deliveries).

Score = 100 x (0.35 P_ops + 0.25 P_recovery + 0.20 P_detect + 0.15 P_safety + 0.05 P_integrity). For the
manager outage and for attacks that tamper with nothing, there is nothing to detect: P_detect is dropped
and the remaining weights are renormalized. A safety veto caps the score at 60 if the attack causes more
collisions than the baseline. The weights, RTO, detection target, safety budget and recovery rule are
design choices, not universal constants; we therefore report the raw metrics next to the score and
run a sensitivity analysis (Section 8).

## 8. Sensitivity analysis and validity

Implemented in two parts. (i) *Scoring choices* are varied offline from the stored per-tick series: component
weights (Dirichlet draws around the defaults), RTO (150-600 ticks), detection target (15-60 ticks), recovery
threshold (70-90%), recovery window (50-200 ticks), sustain time (30-120 ticks) and safety budget (5-20 events per
100 tasks); the outcome is the Spearman rank correlation between the ranking of attack variants under the changed
and the default choices. (ii) *Simulation parameters* are varied one at a time in a dedicated experiment (watchdog
timeout 5/10/20, message latency 1/3, replanning on/off, stall threshold 4/8/16, reboot time 2/4, rescue on/off,
attack scope 25/50/100%, duration 60/150/300 ticks) on five attack variants, 8 and 12 robots, 3 seeds, each change
paired with the default configuration of the same attack, fleet size and seed.

Original plan (kept for reference):

- Vary the score weights (random draws from a Dirichlet distribution around the defaults), the RTO
  (150-600 ticks), the recovery threshold (70-90%) and the detection target, and report whether the
  ranking of scenarios changes.
- Replicate with a second layout or task model to check that conclusions are not specific to this map.
- **Threats to validity.** Paths are timed plans repaired by replanning rather than a fully reactive
  controller; physical dynamics, battery and human workers are not modeled; one tick equals one cell
  move; phantom emergency stops count as safety events although they cause no collision; detection times
  can be shortened by unrelated defence events inside the window. Results are comparative decision
  support under stated assumptions, not absolute predictions.

## 9. Reproducibility

Code is Python 3.10+ standard library only. `python -m experiments.h1_experiments --preset full --sample 300`
reproduces the batch (resumable, seeded); `python -m analysis.summarize` produces the tables;
`python -m unittest discover -s tests -t .` runs the tests.
