# Related-work synthesis (topics 1 to 8)

Reading status codes: **R-A** abstract/record seen this session; **R-S** web snippet only; **R-P** read in full per your project notes (not re-read here). Nothing marked R-A or R-S is described beyond what its abstract states. Preprints are labelled.
Everything said about "no study found" holds only for the sources listed in `search_protocol_and_screening_log.md`.

## 1. Security of robot fleets, AMRs and AGVs
**Synthesis.** The warehouse-fleet security literature is thin and fragmented. Three strands exist:
(a) *Surveys and risk framings* (Yaacoub 2021, Botta 2023, Rodriguez-Garcia 2025, Tubis 2022; carried over from your draft, R-P/R-A as recorded there).
(b) *Single-mechanism technical studies*: sensor attacks on one robot (Ajeigbe 2025, TurtleBot testbed, camera/LiDAR/position; R-A), Kalman filtering for AGVs under attack (Elsisi 2023, from your draft), ROS 2 middleware attacks (DDS discovery DoS 2026, R-A; "On the (In)Security of Secure ROS2" 2022, R-A; supply-chain compromise of SROS 2, 2025, R-A).
(c) *Multi-robot plan-level attacks* by the Boston University and Penn groups: a masquerading agent defeats ordinary MAPF plans (Wardega, Tron, Li 2019, R-A), co-observation planning detects it (2019, 2020, 2024), HoLA Robots adds horizon-limiting announcements and is evaluated on a large automated-warehouse benchmark (2023, R-A and R-S), and RoboRebound (EuroSys 2025, R-S) proposes bounded-time defence for multi-robot systems.

**Empirically studied attack classes.** Motion termination or actuation (Gong 2025 R-P; Li and Gong 2024 R-A), plan deviation or masquerade (Wardega line), MQTT-broker DoS and man-in-the-middle (Papanikolaou 2024, R-P), sensor spoofing, delay and replay on one robot (Ajeigbe 2025), DDS discovery DoS (2026), bursty delay and Sybil attacks in exploration (Sagwal and Gupta 2026, R-A).
**Outcome measures used.** Mostly guarantees (can the attacker reach a region undetected), mission success rate, completion time, tracking error. Throughput, safety events and detection and recovery times together appear in none of the records I saw.

| Paper | Year | Setting | Attack | Outcome | Status |
|---|---|---|---|---|---|
| Gong et al., IEEE IoT-J | 2025 | MRPD in storage, 16x13 grid, 6 to 20 robots | Adaptive motion termination | Rescue distance, completion time, punctual ratio | R-P |
| Li and Gong | 2024 | Same, earlier version | Actuation attacks | Rescue framework | R-A |
| Wardega et al. (HoLA Robots) | 2023 | Centralized MRS, warehouse benchmark | Plan deviation by compromised robots | Detection and prevention guarantees | R-A, R-S |
| Wardega, Tron, Li | 2019 | MAPF | Physical masquerade | Resilient plans | R-A |
| Gandhi et al. (RoboRebound) | 2025 | Multi-robot systems | Byzantine behaviour | Bounded-time defence | R-S |
| Papanikolaou et al., MED | 2024 | Hospital fleet, 4 robots, 12 tasks | MQTT DoS, MitM | Mission success | R-P |
| Ajeigbe et al. | 2025 | One TurtleBot3 testbed | Camera, LiDAR, position attacks | Tracking performance | R-A |
| Basan et al., Robotics | 2024 | AMR navigation | Spoofing classes with intensity | Classification | R-A |
| Reithner et al. | 2021 | Mobile robot in production network | Safety-security interaction | Hazard analysis | R-A |

## 2. Fleet-level impact under attack
**Synthesis.** Gong 2025 is the nearest fleet-level impact study (R-P). Per your notes it models one attack class with an adaptive attacker, assumes the compromised set is known (no detection), and reports no safety events or resilience score. Yoeli, Stern and Atzmon measure the worst-case damage one deviating agent can cause in a MAPF solution (R-A; index says 2019, your notes say 2021: check). Papanikolaou 2024 (R-P) reports mission success under broker attacks with one run per scenario. Xu et al. 2025 (RTAS; R-P) is about control-loop sensor attacks, not fleets. Fleet studies with failures but no adversary are Wang 2026, Hu 2026, Ogorelysheva 2026 and "When agents break down in MAPF" (Fioravantes et al. 2025, R-A; delays and malfunctions, bounded makespan increase).
**Finding.** No record combined several attack classes with throughput, delay, deadlock and safety on a congested layout.

## 3. Detection, latency and the detection-response split
**Synthesis.** Latency is under-reported in IDS research: Puccetti and Ceccarelli (ISSRE 2024; EMSE 2026) argue for it and tie it to false-positive rate; Dash and Acken (2026) split it into attacker-controlled, detector and post-detection parts (R-A). Clark and Zonouz (2019) define a resilience metric that is conditional on the attack being found within a fixed interval, plus recovery cost (R-A). Xu et al. 2025 (R-P) compares three detectors with the same fixed recovery controller on single control loops: this is the closest published design to a "detector under fixed recovery" comparison. Osma 2026 (R-A, low-visibility venue) reports that IDS shortens detection but recovery capability dominates downtime in a Monte Carlo model. Robot-specific: RoboADS, PID-Piper, DeLorean, ROSPaCe (from your notes, R-A level).
**Operational benefit of detection.** Evaluated at single-vehicle level (Xu 2025, PID-Piper) or in Monte Carlo ICS models (Osma 2026). No robot-fleet study found.

## 4. Upper-bound and oracle analyses
**Result: no study found** that bounds the benefit of detection with a perfect, zero-latency detector for a robot fleet, MAPF with failures, or CPS fleets in these sources.
Closest items:
- Kreidl 2025, MDP model for intrusion tolerance (R-A): the abstract states that even with perfect detectors, defensive responses during an attack can be sub-optimal. This supports the idea that an oracle gap is informative, but it is an abstract model.
- Yoeli et al. (R-A): an upper bound on attacker damage, not on detector value.
- Toker 2024, "Cyberattack detection and detector limitations for stochastic processes" (R-A): bounds on detector performance vs number of observations, statistical not operational.
- Hammar and Stadler (R-A): optimal-stopping formulations give threshold policies, which relates to when to trigger a response.
The oracle idea is common in other fields (perfect-information or hindsight baselines); I did not search outside this topic and make no claim about them.

## 5. Learned detectors and learned response
**Synthesis.** RL for intrusion response is established in IT security: Hammar and Stadler formulate prevention as optimal stopping and learn threshold policies, including against adaptive attackers (2021 to 2023, IEEE TNSM 2023; R-A). Multi-agent versions exist for IDS (several 2021 to 2025 papers, R-A) and for ICS response (SAFE-HGX 2025, R-A). In robotics: Bozkurt et al. 2021 (secure planning against stealthy actuator attacks with model-free RL; R-A), Kazari et al. 2023 and 2025 (detecting a compromised agent in cooperative MARL; R-A), a 2026 RL-based attack detector for robotic arms (R-A). None of these learns a *trigger policy over fixed recovery actions in a warehouse fleet*.
**Generalisation to unseen attacks.** Claimed in several abstracts; I read none of the evaluations. Leakage and split practice: random splits inflate IDS results (Zizzo 2019; Mesca et al. 2026; ROS 2 source-file-aware split report 2026, a technical report; time-aware ICS study 2026; all R-A). For your held-out attacks and held-out layouts design, the relevant practice is attack-disjoint and layout-disjoint splits, which matches what these papers recommend in spirit.
**Adversarial robustness of learned detectors.** Zizzo 2019 (R-A) examines adversarial attacks on an LSTM IDS. Not searched further.

## 6. Resilience metrics and critiques
**Synthesis.** Metrics based on the performance curve are standard: Weisman 2025, Kott 2022, Ellis 2022, Cho 2025 (AUC with recovery-time objective), Cadet 2025, Segovia 2020 and 2024, Yeligeti 2025 (from your draft; Cho and Segovia 2020 also seen here, R-A). Clark and Zonouz 2019 add detection-conditioned recovery. Critiques: composite indices depend on weighting, aggregation and normalization choices (Greco et al. 2019, a review of weighting, aggregation and robustness; Lindén et al. 2021 on weighting; Beccari 2016 on variety of construction practices; all R-A, outside CPS). Demmer et al. 2026 argue that the performance curve alone can mislead (R-A). Poulin and Kane 2022 review curve summary metrics across 273 publications (R-A, repository).
**Implication.** Your 0-100 score should be reported with its components and a weight-sensitivity analysis. The composite-index literature supports that practice; I found no robot-fleet critique specifically.

## 7. Lifelong MAPF and warehouse simulation
**Synthesis.** Lifelong MAPF with windowed planning (RHCR; Li et al. 2021, R-A) is the standard model; MovingAI-style warehouse maps are introduced alongside the Stern et al. benchmark (R-A, SoCS 2019; check which paper first released your exact `warehouse-10-20-10-2-x` files). Newer work scales to thousands of agents (He et al. 2024; Chen et al. 2024; Kim et al. 2026, all R-A) and studies guidance and highways to reduce congestion (Zhang et al. 2024; Li and Sun 2023, R-A). Throughput versus fleet size rises, then saturates or falls from congestion (Park et al. 2024, abstract; Teli et al. 2026 on deadlocks in dense LMAPF, R-A). Realism critiques: planners assume synchronous unit-time actions (Kim et al. 2026). Your planner (prioritized space-time A* with reservations) is a simple backbone and is not the state of the art; say so.
**Robustness of throughput results to planner and task model.** Not found in these sources beyond the qualitative statements above.

## 8. Simulation methodology
**Synthesis.** ODD (Grimm et al. 2020, R-A; twenty-year review 2026, R-A) is the standard description protocol for agent-based models. For confirmatory protocol, the ADEMP framework (Morris et al. 2019) and the ADEMP-PreReg template (Siepe et al. 2024, Psychological Methods) give a structure for aims, data-generating mechanisms, estimands, methods and performance measures; Pawel et al. 2022 document questionable practices that allow spurious claims of superiority. All come from statistics and psychology, not robotics (R-A). A design-of-experiments view of simulation studies exists (2022, Canadian Journal of Statistics, R-A). I did not find robotics-specific guidance on paired seeds or multiple-comparison practice; paired designs and multiplicity control should be justified from the statistics sources.
