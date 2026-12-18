# Comparison with Gong et al. 2025 (closest prior work found)

Gong, Li, Gui, Shu, Huang, "Resilient and Efficient Multirobot Pickup and Delivery Against Strategic Attacks:
A Three-Layered Framework", IEEE Internet of Things Journal 12(20), pp. 42317-42336, 15 Oct 2025
(published 31 Jul 2025), DOI 10.1109/JIOT.2025.3593317. Full text read from the PDF in `docs/literature/gong2025.pdf`.
Page numbers below are the journal's.

## 1. What the paper does
**Problem (p. 42318-42320).** Multirobot pickup and delivery (MRPD) in an intelligent storage system: robots
pick parcels from shelves and deliver them to warehouses/receiving stations; tasks arrive online with time
windows; each robot has battery limits and a task capacity (3 in the experiments). Three robot modes: pickup,
delivery, rescue.

**Attack model (p. 42320-42322; also p. 42334).** "Strategic attacks" terminate the motion of a fraction of
robots by subverting their motor input signals. Section I-A and the discussion cite denial-of-service and
false-data-injection attacks as ways to get there, and Section IV-E describes exploiting a Modbus TCP stack
overflow via Trojans and setting extreme PID parameters. The attacker is *adaptive*: a feedforward-feedback
scheme predicts the damage of hypothetical attacks over a horizon and picks the robots that maximize the lower
bound of damage, favouring robots near task completion and in less critical map areas. Limits: at most N_a
robots per attack, attack frequency F_a. Compromised robots stay disabled until another robot **hard-reboots**
them by physical contact (soft reboot is assumed blockable).

**Defence (p. 42322-42328).** Three layers solved in sequence each time step:
1. *Active defence*: a counterfactual rescue mode allocation (MILP) that simulates "rescue" and "no rescue"
   futures and rescues only when the predicted benefit exceeds the cost; plus reputation updating from path
   deviation and task-time performance.
2. *Passive defence*: reputation-weighted pickup/delivery mode allocation and task assignment (bi-level MILP).
3. *Path finding*: conflict-free paths by MILP on a reduced graph, with clique decomposition for speed.

**Experiments (p. 42328-42334).** MATLAB, Yalmip + Gurobi, laptop CPU; 16 x 13 grid of 1 m cells, time step
1 s; robots 6/8/12/16/20 (default 12), tasks 20/40/60/80/100 (default 60), attack interval 10-30 s (default 20 s);
**20 random runs** per setting, mean +- std. Compared against four rescue policies (Time-Cost, Time-Satisfaction,
Risk-Deferral, Scale-Makespan) and three ablations (no defence, no passive, no active). Metrics: average rescue
distance, total completion time, punctual task-completion ratio, battery consumption, number of communications
(decision changes), computation time (78-382 ms for 6-20 robots; 32-115 ms with their acceleration).
Sensitivity to rescue trigger, prediction horizon, reputation weights and task priority.

**Stated limits (Section IV-E, V).** Numerical simulation only; hardware-in-the-loop and real-robot validation,
sensor noise and communication delay are future work; scalability to large fleets via reinforcement learning is
future work.

## 2. Side-by-side
| Dimension | Gong 2025 | This study |
|---|---|---|
| Attack classes | One: motion termination of selected robots (actuation attack), adaptive choice of victims | Five scenarios, ten variants: communication loss/delay, forged status (2), perception tampering (3), command injection (4), manager outage; scripted, non-adaptive |
| Attack channel | Robot controller/actuation | Message channel (status, commands), perception, dispatcher |
| Attacker intelligence | Optimizes victim selection with prediction | Fixed windows, scope and probability; no optimization (limitation) |
| Detection | **Not modelled**: the compromised set R_a is an input to the algorithm (Alg. 1) | Manager infers attacks from heartbeat, task-mismatch and route-deviation monitors; detection time measured |
| Recovery | Rescue by physical hard reboot (cooperative) | Requeue, replan, yield, abort/adopt; recovery time measured |
| Layout | 16 x 13 grid, small | 100 x 33 sub-region of a 161 x 63 benchmark map, congestion-capable |
| Fleet size | 6-20 | 4-20 |
| Task model | Pickup/delivery with time windows, battery, capacity | Closed-loop pick-to-station orders, no time windows, no battery |
| Planner | MILP (optimal-ish, 78-382 ms per step) | Prioritized space-time A* with reservations and replanning |
| Metrics | Rescue distance, completion time, punctual completion ratio, battery, communications | Throughput, cycle time, utilization, safety stops, collisions, wrong/duplicate deliveries, detection time, recovery time |
| Safety outcomes | Collision-free by constraint; not evaluated as an outcome | Safety stops and collisions counted; veto in the score |
| Resilience score | No (resilience = keeping robots available and tasks on time) | Normalized score from AUC index, recovery, detection, safety, integrity; sensitivity analysis planned |
| Baselines | Four rescue policies and ablations | No-attack paired baseline per cell; defences not yet ablated |
| Replications | 20 runs per setting | 1-5 seeds per cell (sampled design) |
| Tools | MATLAB + Gurobi | Python standard library only |

## 3. What this means for our claims
- The earlier inference "reports no detection or recovery times and no resilience score" is **confirmed**.
  Stronger: the paper does **not model detection** at all, and does not report safety events.
- Gong 2025 is *stronger* than us on: the adaptive attacker, optimization-based defence, battery/time-window
  realism, 20 replications per setting, and a systematic sensitivity analysis of the defence parameters.
- We are *broader* on: attack classes and channels (message-level integrity and availability), detection and
  recovery as measured quantities, safety outcomes, a normalized resilience score, a larger congested layout.
- The paper does **not** support claiming that "no one studied attacks on a pickup-and-delivery fleet". It
  supports claiming that the *message-level and perception attacks, detection/recovery measurement and the
  resilience score* are not covered in this paper, and that our defence is a deliberately simple
  non-optimizing baseline against which stronger defences (such as theirs) can be compared.

## 4. Concrete actions
1. Cite Gong 2025 as closest prior work and use the side-by-side table (shortened) in the paper.
2. ~~Add an adaptive attacker~~ **DONE (S6 `actuation_stop`, mode `adaptive`)**: victims ranked by a damage
   heuristic (task progress, item on board, distance to the nearest other robot). It is a simple scoring rule,
   **not** Gong's feedforward-feedback optimization of predicted damage; state this in the paper.
3. ~~Add a motion-termination attack~~ **DONE (S6 `actuation_stop`)**: frozen robots stay down until a
   rescuer stands adjacent for 2 ticks (their "hard reboot by contact"). Differences: our rescuer is chosen by
   path length with a fixed penalty for abandoning a task (not their counterfactual simulation), and our
   manager must first *detect* the stall (they assume the compromised set is known).
4. Add **time windows** and a "punctual completion ratio" metric (cheap to compute) for comparability.
5. Increase replications toward their 20 runs per setting for the headline scenarios.
6. Do not claim our manager defence is optimal; frame it as a baseline.
7. Their reference list is a source of related work to screen: Pu 2023 (security of industrial robots),
   Hristov 2023 (CyberAttacks and robotics), Li 2023 (physical attack on mobile robots with obstacle
   avoidance), Abdi 2019 (preserving physical safety under cyber attacks), Burbano 2023 (online attack
   recovery) - not yet read.
