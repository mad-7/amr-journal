# Second-pass search: targeted queries

Status: plan. Date written 2026-11-27. Purpose: close the gaps listed in `docs/journal/journal_plan.md` section 14.5.
Run these in Consensus (quota resets 1 December), Google Scholar, IEEE Xplore, Scopus and ACM DL. For every query record:
database, exact string, date, filters, number of results, and export the full list (CSV or BibTeX) to
`docs/journal/literature_review/search_exports/`. Keep a screening table (title, year, decision, reason) as in
`search_protocol_and_screening_log.md`. Rules from the first pass apply: no reference, DOI or number without a seen
source; give the reading status; label preprints; paraphrase.

## A. Novelty and positioning

| ID | Element | Query strings (adapt syntax to the database) |
|---|---|---|
| A1 | fleet attack impact (E1 to E3) | `("autonomous mobile robots" OR AMR OR AGV OR "multi-robot") AND (cyberattack OR "cyber attack" OR "denial of service" OR spoofing OR "false data injection") AND (warehouse OR "order picking" OR "pickup and delivery") AND (throughput OR "makespan" OR "completion time")` |
| A2 | MAPF under failure or attack | `("multi-agent path finding" OR MAPF) AND (attack OR adversary OR malicious OR byzantine OR "failure" OR "delay")` |
| A3 | detection plus recovery at fleet level | `("multi-robot" OR "robot fleet") AND ("intrusion detection" OR "anomaly detection") AND (recovery OR resilience OR "fault tolerance") AND (warehouse OR logistics)` |
| A4 | oracle and upper bounds (E5) | `("perfect detector" OR "oracle detector" OR "ideal detector" OR "perfect detection") AND (upper bound OR "bound on" OR "value of detection" OR "benefit of detection") AND (cyber-physical OR robot* OR network)` ; `("hindsight" OR "perfect information") AND baseline AND (defense OR defence OR response) AND (cyber-physical OR industrial)` ; `"value of information" AND (intrusion detection OR anomaly detection) AND (recovery OR response)` |
| A5 | detection vs response separation | `("detection and response" OR "detection-response") AND (decoupl* OR separat* OR ablation) AND (cyber-physical OR robot*)` |
| A6 | resilience score for fleets (E4) | `(resilience OR resiliency) AND (metric OR index) AND ("multi-robot" OR "robot fleet" OR AGV) AND (detection OR recovery) AND (attack OR cyber)` |
| A7 | learned trigger or response policy (E6) | `("reinforcement learning") AND ("intrusion response" OR "incident response" OR "recovery policy") AND ("multi-robot" OR "multi-agent" OR "cyber-physical")` ; `("unseen attacks" OR "zero-day" OR "held-out attacks") AND ("reinforcement learning" OR "learned detector") AND (robot* OR "cyber-physical")` |
| A8 | cross-layout generalisation | `("multi-agent path finding" OR "robot fleet" OR warehouse) AND (generalization OR generalisation OR "unseen maps" OR "held-out layouts") AND ("reinforcement learning" OR "learning-based")` |
| A9 | citation chasing | Forward and backward citations of: Gong et al. 2025; Wardega et al. 2023 (HoLA); Gandhi et al. 2025 (RoboRebound); Xu et al. 2025; Puccetti and Ceccarelli 2026; Kreidl 2025; Hammar and Stadler 2023 |

## B. Parameters (in order of design impact)

| ID | Parameter | Query strings |
|---|---|---|
| B1 | order arrivals and station service times | `(warehouse OR "robotic mobile fulfillment" OR RMFS OR "goods-to-person") AND ("order arrival" OR "arrival rate" OR Poisson) AND ("pick station" OR "picking station" OR "service time")` ; `"robotic mobile fulfillment system" AND (simulation OR queueing) AND ("number of robots" OR "robot utilization")` |
| B2 | robot density, fleet size per area, speeds | `("AMR" OR AGV OR "mobile robot") AND warehouse AND ("fleet size" OR "number of robots") AND (throughput OR utilization) AND (density OR "robots per")` ; `("autonomous mobile robot" OR AGV) AND warehouse AND ("travel speed" OR "maximum speed" OR "m/s") AND (aisle OR layout)` |
| B3 | congestion and saturation curves | `("lifelong multi-agent path finding" OR LMAPF) AND (throughput) AND ("number of agents") AND (saturat* OR congestion OR deadlock) AND warehouse` |
| B4 | attack durations, intensities, incident data | `("robot" OR "industrial control" OR AGV) AND (incident OR "case study" OR "red team" OR testbed) AND ("denial of service" OR jamming OR spoofing OR injection) AND (duration OR "time to recover" OR downtime)` ; `("operational technology" OR ICS) AND ("attack duration" OR "dwell time" OR "downtime") AND (statistics OR report)` |
| B5 | detector false-alarm budgets and latency in robots and CPS | `("anomaly detection" OR "intrusion detection") AND (robot* OR "cyber-physical") AND ("false alarm rate" OR "false positives per day" OR "alert budget" OR "alarm fatigue")` ; `"detection latency" AND ("false positive rate") AND (robot* OR CPS OR ICS) AND (CUSUM OR EWMA OR "change detection")` |
| B6 | recovery times and emergency stops in warehouse AMRs | `(AMR OR AGV) AND warehouse AND ("emergency stop" OR "protective stop" OR "near miss" OR "safety event") AND (rate OR frequency OR statistics)` ; `(AMR OR AGV) AND ("recovery time" OR "mean time to recover" OR MTTR) AND (fleet OR warehouse)` |
| B7 | network loss and latency in warehouse deployments | `("industrial Wi-Fi" OR "private 5G" OR "Wi-Fi 6") AND (AMR OR AGV OR "mobile robots") AND (warehouse OR factory) AND ("packet loss" OR latency OR roaming)` |
| B8 | heartbeat and timeout values in fleet managers | Documentation search, not papers: ROS 2 QoS (liveliness, deadline), Open-RMF, VDA 5050 (heartbeat and timeout settings), vendor fleet-manager manuals. Record the exact page and version. |
| B9 | simulation replication counts and effect sizes | `("number of replications" OR "number of seeds") AND (multi-agent OR "reinforcement learning" OR robotics) AND (reproducib* OR "statistical significance")` ; for RL: `"deep reinforcement learning that matters"` and follow-up work on seed variance (check each against the publisher) |

## C. Origins and sources to resolve (not searches)

1. MovingAI benchmark page: who created the `warehouse-10-20-10-2-1/2` and `warehouse-20-40-10-2-1/2` maps and which paper to cite.
2. Yoeli, Stern, Atzmon: publisher record for year and venue.
3. VDA 5050 and Open-RMF documentation: the exact interface and timing conventions fleet managers use, to justify the status-message and timeout model.

## D. Output of the second pass

Add to `docs/journal/literature_review/`: `search_exports/` (all result lists), an updated screening log, an updated
`parameter_evidence_table.md` (rows 1c, 2, 5, 6b, 6c, 7a filled where a source exists, and "no source found, convention
declared" where not), `references_verified.bib` with every cited item checked at the publisher, and a revised verdict in
`gap_analysis_and_novelty_verdict.md` stating whether the wording of `journal_plan.md` 14.1 still stands.
