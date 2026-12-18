# H2 literature search: protocol, results and consequences for the open questions

Run on 2026-11-23 by Claude Code for the H2 follow-up study ("when does attack-specific detection improve fleet
recovery over generic failure handling, with identical recovery actions?"). Like `docs/literature/systematic_search.md` this is a
**structured, single-reviewer scoping search**, not a systematic review. It supersedes the earlier, shorter version of
this file. Nothing here supports a claim of novelty or of absence of prior work.

## 1. Research question for the search
Which prior work studies, for robot fleets or cyber-physical systems (CPS):
(a) detection that triggers recovery, compared with generic failure handling, **with the recovery actions held fixed**;
(b) the effect of **detection latency** on recovery or downtime;
(c) **false positives** and the cost of the unnecessary recovery they trigger;
(d) **benign disturbances** (packet loss, congestion) as a source of false alarms;
(e) the **co-design** of detectors with the attacks they are evaluated on (independence of the detector)?

## 2. Sources
- **Consensus** (semantic search over Semantic Scholar, OpenAlex, PubMed). The service reported 90% of this month's
  allowance used during the search, so later queries were moved to web search.
- **Web search** (general index, standard mode) for arXiv, publisher and repository pages, and to resolve the papers
  named in `docs/h2/h2_study_plan.md` section 9.
- Not searched: IEEE Xplore, ACM DL, Scopus, Web of Science, ScienceDirect, Google Scholar, grey literature.

## 3. Query log (natural language, run once each, no filters)
| ID | Strand | Query (shortened) | Source | Records | Retained |
|---|---|---|---|---|---|
| C1 | (b) latency vs recovery | detection latency of intrusion detection and recovery effectiveness in CPS | Consensus | 10 | 3 |
| C2 | robot detection+recovery | attack detection and recovery for AMR / multi-robot fleet resilience | Consensus | 10 | 1 |
| C3 | lookup | RoboADS anomaly detection sensor and actuator misbehaviours | Consensus | 5 | 1 |
| C4 | (a)(c) coordination | coordination of attack detection and recovery, false positives trigger unnecessary recovery, CPS | Consensus | 20 | 8 |
| C5 | (b) delay and downtime | effect of detection delay on recovery time and downtime in automated response | Consensus | 25 | 3 |
| C6 | fleet recovery | multi-robot or AGV warehouse fleet fault detection and recovery, timeout, rescue, throughput | Consensus | 15 | 8 |
| W1 | named paper | Puccetti, Ceccarelli, detection latency of network intrusion detectors | Web | 10 | 3 |
| W2 | named paper | Peddi, Bezzo, monitoring and recovery | Web | 10 | 4 |
| W3 | named paper | Clark, Zonouz, cyber-physical resilience | Web | 10 | 2 |
| W4 | named paper | Matos, AGV coordination under communication failures | Web | 10 | 1 |
| W5 | named paper | Basan, attack intensity on AMRs | Web | 10 | 1 |
| W6 | (c) fleet false positives | robot fleet IDS false positives, fleet throughput, response cost | Web | 10 | 1 |
| W7 | (a) generic vs specific | attack-specific vs generic fault detection, heartbeat timeout, same recovery | Web | 10 | 4 |
| W8 | (d) benign vs attack | benign network faults vs attacks, false alarms, ROS 2 detectors | Web | 10 | 3 |

About 165 records were looked at (85 from Consensus, about 80 from web results). C5 is representative of what is
noise: 21 of its 25 records are IT security-operations or "agentic AI incident response" papers and were excluded.
Consensus queries on false-alarm cost and on benign-versus-attack confusion were rate limited and replaced by W6 and W8.

## 4. Eligibility
Include if (a) subject is robots, robot fleets, AGV/AMR systems or CPS control; (b) it treats detection, detection
latency, false positives or recovery after attack or failure; (c) it reports simulation, experiment or an explicit
trade-off analysis; (d) peer-reviewed or arXiv (flagged), English. Exclude IT security-operations and LLM-agent
incident response, control-theoretic designs with no operational outcome (kept only as background), and surveys
with no robot or fleet angle.

## 5. Retained work, by strand (abstract level unless stated; see section 9 for what was read in full)
Tags: **L** latency, **F** false positives / unnecessary response, **B** benign vs attack, **R** robots or fleet,
**O** operational outcome, **S** compares trigger sources with fixed recovery.

### 5.1 Detection, recovery and their coordination (CPS)
| Work | Tags | What the abstract says | Relevance |
|---|---|---|---|
| Xu et al. 2025, *Recovery-Guaranteed Sensor Attack Detection for CPS* (venue per search index: RTAS; not printed on the PDF) | L F S | Detection and recovery are rarely co-studied. A late alarm can leave no time to recover; an early alarm brings false positives and unnecessary recovery. Adaptive-sensitivity detector, compared with two standard detectors under one fixed recovery controller. | Same trade-off as H2b and H2c and a same-recovery comparison, but for single-vehicle control loops, not fleets. **Read in full (section 9).** |
| Zhang J. et al. 2026, Electric Power Systems Research | F | False alarms unnecessarily activate backend moving-target defence (extra calls, delay, cost, failure risk). A recovery-aware verification trigger cuts unnecessary deployment among clean alarms (reported 1.0000 to 0.0696). | Precedent for **counting unnecessary recovery per clean alarm**, our WP3 counter. Power systems. |
| Osma et al. 2026, Int. J. Digital Waste Engineering | L O | Monte Carlo model of four defence set-ups: IDS cuts median detection time by over 90% but gives limited downtime reduction; recovery capability dominated. | Same direction as our earlier hint. Low-visibility venue, 0 citations: treat with caution. |
| Puccetti and Ceccarelli 2026, Empirical Software Engineering 31 (online Nov 2025); precursor ISSRE 2024, arXiv 2402.09082 | L F | Pairs a detector's false-positive rate with its detection latency and derives configuration guidelines; evaluated on three systems. | Detector-level, no recovery or fleet outcome. Supports reporting latency and FPR together. The ISSRE 2024 preprint was read in full (section 9); the journal version was not. |
| Dash and Acken 2026, Cybersecurity, *Intrusion detection latency: the neglected metric* | L | Latency is defined inconsistently; splits it into attacker-controlled, IDS-determined and post-detection parts. | Vocabulary for `alert_delay` (post-detection) versus first true alert latency. |
| Zhang L. et al. 2021, ACM TECS | R-like | Real-time recovery after attack detection with timing and safety deadlines. | Recovery is studied apart from detection; background. |
| Babar et al. 2026, ACM TCPS; Andersson et al. 2026, arXiv; Homaei et al. 2026, SSRN | F | Threshold selection between missed detection and false positives; bridging detection and recovery; fewer false alarms and lower operating cost in simulation. | Background for the detector-controls design. |

### 5.2 Robots and swarms: detection and recovery
Guo et al. 2018 (RoboADS, DSN): physical-dynamics anomaly detection for mobile robots, small detection delays.
Dash et al. (PID-Piper, DSN 2021; feed-forward-controller recovery, TDSC) and DeLorean (arXiv 2209.04554): detection,
diagnosis and **recovery** of robotic vehicles under physical or sensor attacks (taken from search summaries only).
Bonczek, Peddi, Gao and Bezzo 2022, IEEE T-RO: runtime monitoring for hidden attacks on swarms (detection only).
Tarapore et al. 2017, PLOS ONE: **generic** behaviour-based fault detection in swarms, with timeliness and false-positive
rate reported. A 2025 arXiv paper on intermittent faults in swarms argues slow generic detectors are too slow.
Basan et al. 2024, Robotics 13(7):101: attack classes and an intensity factor for AMR navigation. Not studied beyond abstracts.

### 5.3 Warehouse and AGV fleets under failures (no adversary)
Lienert et al. 2019 (four routing strategies for robot downtime in a robotic mobile fulfilment system); Wang 2026
(failure probability and fleet size); Hu et al. 2026 (proactive fault recovery, near-zero recovery latency in
warehouse simulation); Yan et al. 2018, RESS (recycling failed AGVs by towing, the analogue of our rescue);
Ogorelysheva et al. 2026 (localised isolation instead of a fleet-wide stop avoids **unnecessary downtime**, a
fleet-level cost of over-reacting); Matos et al. 2021, Robotics 10(2):55 (multi-AGV coordination tolerant to
communication failures); Huang et al. 2026 (packet loss in 5G warehouses drives stagnation; channel-aware control);
Yan et al. 2026 (LSMART, communication delays and recovery design in lifelong MAPF); Rodriguez-Garcia et al. 2025
(review of warehouse disruptions; five types including cyberattacks).

### 5.4 Resilience metrics
Clark and Zonouz, IEEE Trans. Smart Grid, **2019** (not 2017 as the plan says), a resilience metric for power systems;
Segovia et al. 2024 (survey, metrics and testbeds). The first study's metric references are in `docs/literature/systematic_search.md`.

### 5.5 Alarms and benign conditions in robot security
ROSPaCe (2024): intrusion-detection dataset for a ROS 2 system; a related paper fixes a maximum acceptable
false-positive rate and measures recall and latency against it. RIPS (arXiv 2412.19272): argues network IDS fit
robots poorly. No source was found that tests whether packet loss or congestion are mistaken for attacks.

## 6. The papers named in the study plan (section 9): status
| Plan name | Found? | Correction or note |
|---|---|---|
| Puccetti and Ceccarelli 2026 | yes | *On detection latencies of network intrusion detectors: discussion and application*, Empirical Software Engineering 31. |
| Peddi and Bezzo 2023, "monitoring and recovery" | **not found** | Closest: Bonczek, Peddi, Gao, Bezzo 2022, IEEE T-RO, detection only. Do not cite as in the deck until the reference is located. |
| Guo et al. 2018 (RoboADS) | yes | DSN 2018. |
| Clark and Zonouz 2017 | yes, other year | IEEE Trans. Smart Grid 2019; power systems, not robots. |
| Matos et al. 2021 | yes | Robotics 10(2):55; communication supervision for multi-AGV paths. |
| Basan et al. 2024 | yes | Robotics 13(7):101. |
| Gong 2025, Papanikolaou 2024 | in `docs/` | Gong compared in `docs/literature/gong2025_comparison.md`. |

## 7. What the search shows
1. The core idea is **not new**: abstracts already state that fast detection alone gives limited recovery benefit
   (Osma 2026) and that earlier alarms cost false positives and unnecessary recovery (Xu 2025, Zhang J. 2026).
2. For **robot fleets**, in these sources, I found no study that compares attack-specific with generic triggers while
   holding the recovery actions fixed, and none that measures the cost of unnecessary recovery in a fleet. This is a
   statement about this search only, from abstracts and snippets.
3. Fleet papers study failures and recovery without an adversary; detector papers study accuracy and latency without a
   fleet outcome. The two meet only in single-vehicle recovery work (PID-Piper, DeLorean) and in Gong 2025.
4. A defensible framing is narrow: a controlled, same-recovery comparison in a warehouse AMR simulator, with detector
   latency, false-positive and benign-noise sweeps.

## 8. Consequences for the open questions
| Open question | What the literature suggests | Action |
|---|---|---|
| Generic no-progress timeout (60) decides C1 | Generic detectors exist (Tarapore 2017) and are reported as a timeliness versus false-positive trade-off; ROSPaCe fixes a maximum false-positive rate and reports latency. | Sweep the timeout (for example 30, 60, 120) and report C1 per setting; do not pick one value. |
| "Command never started" requeue as base protocol | Fleet coordination work supervises timing and synchronisation as part of the baseline (Matos 2021). | Keep it in the base protocol and state it. **Implemented as stage R:** `unstarted_timeout` delays the requeue (immediate, 30, 120 ticks) crossed with packet loss, instead of switching it off, because switching it off would leave every lost command stuck for good. A first probe (8 robots, seed 0) showed no effect at 0% loss and a throughput loss under 10% loss. |
| Co-design of rule-based monitors | Xu 2025 motivates co-design; RoboADS and Bonczek-type residual monitors are independent of any one attack. | Raise WP6 (statistical detector, train and test seeds disjoint) in priority; it is the main answer to the co-design risk. |
| Meaning of "latency" | Dash 2026 separates attacker, detector and post-detection latency. | Report first true-alert latency (detector) and `alert_delay` (post-detection) separately and say so. |
| Unnecessary recovery metric | Zhang J. 2026 uses unnecessary deployment among clean alarms. | Add "share of clean alarms that trigger an action" next to our action counts. |
| Cost of over-reacting | Ogorelysheva 2026 treats unnecessary fleet-wide stops as downtime. | Keep unnecessary rescues as a throughput cost in the false-positive stage. |
| Benign noise stage | Huang 2026 shows warehouse radio loss is a real operating condition; no source on misclassification. | Keep stage D, and expect a possibly null result; consider delay or jitter if loss shows no effect. |
| Novelty | See section 7. | No novelty claim; frame as a controlled comparison. |

## 9. Second pass: full-text reading (2026-11-23)
What could and could not be read. "Read" means I looked at the pages myself, not a summary.

| Paper | Outcome | Why |
|---|---|---|
| Puccetti and Ceccarelli 2024, ISSRE preprint (arXiv 2402.09082), 11 pages | **Read in full** | Open PDF. The journal version (Empirical Software Engineering 2026) was **not** read: Springer redirects to a login. |
| Tarapore, Christensen, Timmis 2017, PLOS ONE | **Abstract and introduction read** (pages 1 to 3 of 29) | Open PDF. Results and limitations were only seen through an automated summary, so none of its numbers are used here. |
| Xu et al. 2025 (12 pages) | **Read in full** | Downloaded with your OK (11.1 MB, from par.nsf.gov; kept in the session scratchpad, not in the repository). The PDF prints no venue; "RTAS 2025" comes from the search index and is **unconfirmed**. |
| Dash and Acken 2026 | not read | Springer sign-in redirect. |
| Matos et al. 2021 | not read | MDPI host: expired certificate, then HTTP 403. |
| Zhang J. et al. 2026 | not read | No open copy found. |

### What the papers establish
**Xu, Chen, Anderson, Drager, Kong (Notre Dame, UNM, AFRL):**
- Setting: linear time-invariant control systems under **sensor attacks** (bias, delay, replay) on one vehicle or
  plant. Three numerical simulators (vehicle platoon, aircraft pitch, lane keeping) with 100 simulations per case,
  plus one 4-wheel testbed. Not a fleet task, no throughput.
- Mechanism: the detector's alarm threshold is lowered when the estimated time left to recover shrinks, so the alarm
  comes early enough for a **fixed recovery controller** to succeed, and raised again to cut false alarms.
- Evaluation: it compares three detectors (theirs, a fixed window-based detector, a CUSUM detector) while the same
  recovery controller acts on the alarm. This **is** a same-recovery, different-trigger comparison, but at the level
  of one control loop. Metrics: false-positive rate and "recoverable time window missed" (RWM, the number of runs
  in which recovery could no longer be guaranteed at alarm time).
- Results (their Table III): RWM was 0 for their detector in all nine cases against 37 to 95 for the baselines; their
  false-positive count was lowest in seven of nine cases, not all (for aircraft pitch under bias and delay attacks a
  baseline had fewer, for example 3.55 against 5.60 under bias). Their Table IV: false positives rise with noise and with a smaller target
  set, so benign noise does raise false alarms for a threshold detector.
- Its introduction states the motivation directly: a false alarm triggers an unnecessary recovery that lowers
  control performance, and a late alarm can leave no time to recover.

**Puccetti and Ceccarelli (ISSRE 2024):**
- Latency is defined per attack sequence as the distance between the injection time and the first correctly classified
  data point (their Δl = t_d - t_i), averaged over sequences; undetected sequences are excluded from the average and
  counted by a **sequence detection rate**.
- They report latency at several false-positive-rate thresholds (0.0001 to 0.2) and state that the relation is **not
  monotone**: raising the FPR does not always shorten the latency, because more sequences get a (later) detection.
  Their procedure: pick the target FPR from the operational requirement, then read latency and detection rate.
- Their introduction motivates the work with the cost of false alarms that trigger "unnecessary responses", but the
  paper itself evaluates detectors only (two ROS 2 / embedded datasets, five detectors). **No recovery or operational
  outcome is modelled.**

**Tarapore et al. (2017):**
- The abstract and introduction describe a **generic** detector that learns normal and abnormal behaviour online and
  does not model specific faults; the evaluation reports detection ability, timeliness and false-positive rate.
- The introduction states that simple alive-signal ("heartbeat") approaches in swarms handled only **complete robot
  failures**, and describes the ALLIANCE scheme in which robots become "impatient" and abandon tasks that show no
  progress. This is an established generic progress-based mechanism, close to our no-progress timeout.

### Consequences for our design
0. **Framing.** Holding the recovery fixed while varying the detector is already done for control loops (Xu 2025). Our
   contribution can only be the fleet level: operational outcomes (restoration time, lasting throughput loss,
   unnecessary rescues), a warehouse task model, and attack-specific versus generic triggers. State this narrowly.
   Xu's metric, whether recovery was still possible at alarm time, has no direct fleet analogue; ours are the
   restoration and last-400-ticks outcomes.
0b. **Benign noise.** Xu's Table IV shows a threshold detector's false alarms rising with noise. Our rule-based
   detectors showed almost none under message loss (earlier probe), so a null result in stage D would describe our
   detectors, not noise in general. Report it that way.
1. **Latency definition.** Our `first_tp_alert_latency` is fleet-level (first true alert after the attack start). The
   literature definition is per attack sequence. A closer match is, per attacked robot, the first true alert minus the
   first tamper on that robot, averaged over robots, with the share of undetected robots reported (our robot recall is
   the analogue of their sequence detection rate). **Done:** `alert_stats` now stores `latency_robot_mean`,
   `latency_robot_median`, `action_latency_robot_mean` and `robots_acted`; the report shows the mean over detected robots
   with the detected share. The fleet-level `first_tp_alert_latency` is kept for comparison. Known limitation: a robot's
   first tamper starts its sequence, so a robot attacked twice is one sequence (documented in `sim/labels.py` and tested).
2. **Non-monotone sweeps.** Do not assume that the benefit changes smoothly with `alert_delay` or `fpr`; the analysis
   already reports each level and only interpolates a break-even if a sign change exists.
3. **Generic trigger.** The progress-based timeout is a recognised generic mechanism, and the statement that
   heartbeat alone sees only complete failures is consistent with our S6 premise (a frozen robot keeps sending
   status messages). Neither paper settles the timeout value; the sweep stays necessary.
4. **Operating-point logic.** Choosing the detector's operating point from an acceptable false-positive rate is how the
   closest detector paper proceeds; our FPR stage is the fleet-level counterpart, adding the recovery cost they omit.

## 10. Limitations and next reading
Single reviewer; two sources; natural-language queries; most records judged from abstracts; three papers read (two in
full, one only to the introduction); the Consensus allowance ended early; several 2026 records are preprints or venues
I could not assess; the Peddi and Bezzo reference was not located; the venue of Xu 2025 was unconfirmed until section 11. Still to read in
full: Dash and Acken 2026, Matos 2021, Zhang J. 2026 (if a copy exists); the journal version of Puccetti and Ceccarelli was read in section 11 except its large tables and references. Then repeat the
search on IEEE Xplore, Scopus and Google Scholar.

## 11. Third pass: copies added by the author (2026-11-25)
Three PDFs were read from the files themselves (text extracted and read in order; figures and long result tables were
looked at only where the text relied on them).

| File | What it really is | Status |
|---|---|---|
| `docs/h2/related_works/Exploring_Resilient_Operation_of_Multi-Robot_Fleet_in_Various_Attack_Scenarios.pdf` | **Xu, Chen, Anderson, Drager, Kong, "Recovery-Guaranteed Sensor Attack Detection for Cyber-Physical Systems"**, IEEE RTAS 2025 (31st), pages from 324 (13-page PDF), DOI 10.1109/RTAS65571.2025.00038. The file name is wrong: the PDF metadata and every page say Xu et al. | Read: pages 1 to 8 as page images, the evaluation section, Table III and the conclusion from the extracted text; consistent with section 9. **The venue is now confirmed** by the page headers. |
| `docs/h2/related_works/s10664-025-10766-3.pdf` | **Puccetti and Ceccarelli, "On detection latencies of network intrusion detectors - discussion and application"**, Empirical Software Engineering 31:23 (2026), DOI 10.1007/s10664-025-10766-3, accepted 3 November 2025, online 29 November 2025, 44 pages | Read: introduction, background, method, experimental design, results text (RQ1 to RQ7), conclusions and threats to validity. Large result tables and the reference list were not read line by line. |
| `docs/Exploring_Resilient_Operation_of_Multi-Robot_Fleet_in_Various_Attack_Scenarios.pdf` | **Papanikolaou et al., "Exploring Resilient Operation of Multi-Robot Fleet in Various Attack Scenarios"**, 32nd Mediterranean Conference on Control and Automation (MED), June 2024, pp. 676 to 681, DOI 10.1109/MED61351.2024.10566253 (6 pages). The genuine paper with that title | Read in full (6 pages). It was previously "record only". |

**Corrections to earlier notes (sections 8 and 9)**
1. *Xu 2025 venue* was "unconfirmed (RTAS per the index)": confirmed, IEEE RTAS 2025. The numbers recorded in section 9
   were re-checked against Table III: RWM 0 for their detector in all nine cases, 37 to 95 for the two baselines; their
   false-positive count was the lowest in seven of nine cases (not for aircraft pitch under bias and delay). The paper
   states that methods for recovering from attacks are outside its scope: recovery is a fixed component.
2. *Puccetti and Ceccarelli, false-positive rate against latency.* Section 9 says, from the ISSRE 2024 preprint, that
   the relation is "not monotone". The **journal version states the opposite as its result**: latency stays the same or
   decreases as the false-positive rate rises (Spearman rank correlation over the FPR thresholds, consistently
   negative, p below 0.05 in 83% of the cases, the rest near p = 0.13), and it explains how it gets there: sequences that are
   not detected are given their duration as latency in this analysis, and it discusses that more sequences being
   detected, later, could raise the mean latency, which it "avoids" by this convention. Cite the journal version for the
   monotone result and the convention; the preprint's wording should not be attributed to the journal paper.
   The title has a dash, not a colon.
3. *Sequence-level metrics, confirmed in the journal version.* Latency is the detection time minus the injection time per
   attack sequence; the sequence detection rate (detected sequences over all sequences) is reported with it; accuracy and
   F1 can reward repeated detections of one long sequence, and a low F1 can hide full sequence-level detection (their
   bf1 example). They argue that detecting one event is enough to start a response. This matches our per-robot latency
   with the share of robots detected and our use of the first necessary action.
4. *What the journal paper does not do:* it evaluates detectors only (ROSPaCe, Arancino, a derived DoS-MQTT dataset; XGBoost,
   Extra Trees, Isolation Forest, LSTM, LSTM-CD) and models no recovery or operational outcome; its own text says the
   datasets lack the system's functional state, so the damage of an attack is not quantified. It also reviews the metrics of
   17 papers (its Table 1) at DSN, ISSRE and USENIX Security since 2021 and finds latency rarely reported (a
   lead-detection-time metric in one entry; another work measures the input window needed to detect).

**Papanikolaou et al. 2024 (read in full)**
- Setting: a medical-robot fleet in a hospital; a centralized fleet manager with an MQTT broker, ROS, 4 robots, 12 tasks,
  36 graph nodes, a MILP task allocation solved with CPLEX; a custom simulation (one scenario per attack, no repetition
  or confidence interval stated in the text I read). Assumes the attacker has already passed security measures.
- Resilience mechanism: a filtered task-completion delay and a robot motion delay are compared with user-tuned thresholds;
  a robot that crosses the thresholds is treated as not operational and tasks are re-allocated and re-planned. This trigger is
  **generic** (it uses no attack knowledge), which makes it a fleet-level precedent for C1's no-progress timeout.
- Attacks: MQTT broker denial of service (Slowite, memory exhaustion, CPU exhaustion) and man in the middle (capture, and a
  message that deactivates a robot). Results: mission success 16.6% (memory exhaustion), 50% (CPU exhaustion); a robot
  deactivated at 25 s or 50 s gave 100% success after re-planning, at 100 s 83.33% because no feasible re-allocation was
  found. This confirms the claims the first study's guide made about this paper (4 robots, 12 tasks, slow DoS, CPU
  exhaustion), which `docs/literature/reference_check.md` row 1 listed as unverified.
- Limit for our use: no attack-specific detector, no comparison of triggers, one run per scenario.

**Consequences for the H2 paper.** (a) Cite Xu 2025 as IEEE RTAS 2025 and state that it keeps recovery fixed and
compares detectors at the level of a control loop. (b) Cite the journal version of Puccetti and Ceccarelli, not the
preprint, for latency definitions and for the false-positive-rate against latency result; do not write that their
relation is non-monotone. Our own false-alert stage (injected false alerts that trigger recovery) is a different
quantity, so its non-monotone restore80 curve should be described as our observation. (c) Papanikolaou 2024 can be
cited as a fleet-level example of a generic degradation-triggered re-planning mechanism, with its small scale stated.
(d) The first paper's reference to it (`docs/literature/reference_check.md` row 1) can now be checked against the full text.
