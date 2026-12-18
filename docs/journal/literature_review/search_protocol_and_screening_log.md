# Search protocol and screening log (literature review for the journal study)

Date of search: 2026-11-27. Reviewer: one (Claude, in this session). This is a **scoping search**, not a systematic review.
It extends, and does not replace, `docs/literature/systematic_search.md` and `docs/h2/h2_literature_notes.md`.

## 1. Reading-status codes used in all files
| Code | Meaning |
|---|---|
| **R-A** | Abstract or index record (title, authors, venue, abstract excerpt) seen in this session. Nothing beyond the abstract is claimed. |
| **R-S** | Web-search snippet only (a few lines of the page). |
| **R-P** | Read in full by you or an earlier session, per the project notes (`gong2025_comparison.md`, `h2_literature_notes.md`). **Not re-read in this session.** Claims about these papers are copied from those notes. |

## 2. Tools and sources
| Source | Used? | Notes |
|---|---|---|
| SciSpace (about 280M records) | Yes, 17 queries | Natural-language queries with year filters. Shows abstract excerpts, not full text. |
| Web search (general index) | Yes, 5 queries | Used to verify named papers (HoLA Robots, Puccetti and Ceccarelli), ROS 2 QoS documentation, ISO 3691-4, MAPF benchmark paper. |
| Consensus | **No** (free quota exhausted on the first attempt; resets 1 Dec) | Earlier sessions used it; this one could not. |
| Google Scholar, IEEE Xplore, ACM DL, Scopus, Web of Science, arXiv search | **No** | Not reachable from this session. The repeat search in these databases remains open. |
| Project files | Read | `related_work_draft.md`, `systematic_search.md`, `reference_check.md`, `h2_literature_notes.md`, `gong2025_comparison.md`, `literature_review_prompt.md`. |

Date range: 2018 to 2026; earlier items only for foundations (ODD 2020 update, composite-indicator critiques).

## 3. Queries (SciSpace unless marked WEB)
| ID | Topic | Query (shortened) | Records returned (approx.) |
|---|---|---|---|
| S1 | 1 | cyberattacks on AMR fleets in warehouses | 30 |
| S2 | 2 | impact of attacks on MAPF / multi-robot systems, throughput and safety | 30 |
| S3 | 3 | detection latency of IDS and operational outcomes in CPS | 30 |
| S4 | 5 | RL for intrusion response or anomaly detection in multi-robot systems, unseen attacks | 30 |
| S5 | 2 | Gong motion termination attack, pickup and delivery | 20 |
| S6 | 2/3 | recovery-guaranteed sensor attack detection, multi-robot | 20 |
| S7 | 4 | perfect or oracle detector as upper bound on benefit of detection and response | 20 |
| S8 | 6 | resilience metrics for CPS and multi-robot, area under curve, recovery time | 20 |
| S9 | 7 | lifelong MAPF warehouse benchmark, throughput vs agents | 20 |
| S10 | 1/B4 | ROS 2 security, DDS DoS, fleet management | 20 |
| S11 | 6 | pitfalls of composite resilience indices, weighting sensitivity | 15 |
| S12 | 8 | ODD protocol and reporting of simulation models | 15 |
| S13 | 7 | MAPF benchmarks, MovingAI warehouse maps | 15 |
| S14 | 5 | label leakage and split pitfalls in anomaly and intrusion detection | 15 |
| S15 | B4 | packet loss and latency of industrial Wi-Fi and 5G for AMRs | 15 |
| S16 | 8 | simulation studies: preregistration, ADEMP, replications | 15 |
| S17 | 5 | RL intrusion response as optimal stopping | 10 |
| W1 | 2 | WEB: Gong 2025 motion termination warehouse arXiv | 10 |
| W2 | 3 | WEB: Puccetti and Ceccarelli detection latency | 10 |
| W3 | B4 | WEB: ROS 2 DDS liveliness lease duration defaults | 17 |
| W4 | B7 | WEB: ISO 3691-4 scope, emergency stop | 10 |
| W5 | 7 | WEB: Stern et al. MAPF benchmarks, warehouse map | 10 |

**Counts.** About 330 records were returned across the 17 SciSpace queries and about 60 web results. I did not export or de-duplicate the lists, so these are approximate. The same paper often appears 2 to 3 times (preprint, proceedings and repository versions). Roughly 60 distinct records were kept for the synthesis; the rest were excluded at title or abstract level for the reasons below.

**Not covered yet:** Part B items on workload and order arrivals (B2), AMR speeds and station service times (B1), robot density (B1), IEC 62443 and ISO 10218 (B7), incident-based attack statistics (B5) and published alert budgets (B6) received **no dedicated search**. They are marked "not searched" in `parameter_evidence_table.md`.

## 4. Eligibility
Include: (a) robots, robot fleets, AGV/AMR or CPS; (b) attacks, detection, detection latency, response/recovery, resilience metrics, MAPF with delays or failures, or simulation methodology; (c) simulation, experiment, measurement framework or formal bound; (d) peer-reviewed or arXiv/repository (flagged as preprint); (e) English.
Exclude: LLM-agent security; consensus or formation control without an operational outcome (background only); procurement and decision-making papers; flood, social and environmental resilience indices (kept only as methodological critiques of composite indices).

## 5. Screening log (key records only; the full result lists were not exported)
Decision codes: K = kept in synthesis, N = near-miss (background), X = excluded.

| Title (short) | Year | Dec. | Reason |
|---|---|---|---|
| HoLA Robots: plan-deviation attacks, co-observations | 2023 | K | Centralized warehouse MRS; detection plus prevention; new relative to earlier searches |
| Resilience of MRS to physical masquerade attacks (Wardega, Tron, Li) | 2019 | K | MAPF vulnerable to masquerading agent; new |
| Masquerade attack detection through observation planning | 2019 | K | Detection built into MAPF; new |
| Multi-agent path planning under observation schedule constraints | 2020 | N | Same line of work |
| Enhancing security in MRS: co-observation, reachability, network flow | 2024 | N | Same line of work; preprint |
| RoboRebound: MRS defence with bounded-time interaction | 2025 | K | Defence for MRS, bounded time; snippet only |
| Efficient rescue for resilient MRS against actuation attacks (Li, Gong) | 2024 | K | Precursor of Gong 2025; pickup and delivery |
| Measuring the vulnerability of a MAPF solution | 2019 per index | K | Worst-case damage of a deviating agent. Project notes say 2021: **check** |
| Resilient monitoring in MRS against DoS (Long, Gong) | 2024 | N | Network reconfiguration, not warehouse |
| Analysis of attack intensity on AMRs (Basan) | 2024 | N | Taxonomy by intensity |
| Strengthening cyber defenses for networked autonomous robots | 2025 | N | Single-robot testbed, three sensor attacks |
| Bursty delay attacks in cooperative MRS | 2026 | N | Exploration, not warehouse |
| Cybersecurity of robotic sorting systems (Shepita) | 2025 | N | Single cell, strong claims, weak venue |
| Detection latencies of anomaly detectors (Puccetti, Ceccarelli) | 2024 / 2026 | K | Latency vs FPR; journal version read by you (R-P) |
| Intrusion detection latency: the neglected metric (Dash, Acken) | 2026 | K | Latency decomposition |
| Cyber-physical resilience: definition and metric (Clark, Zonouz) | 2019 | K | Detection-conditioned resilience metric |
| A Markov decision process model for intrusion tolerance (Kreidl) | 2025 | K | Perfect-detector case; closest to an oracle analysis |
| Impact assessment of defense architectures in CPS (Osma) | 2026 | N | Low-visibility venue; same direction as our finding |
| Learning near-optimal intrusion responses (Hammar, Stadler) | 2023 | K | RL response as optimal stopping with threshold structure |
| Decentralized anomaly detection in cooperative MARL (Kazari et al.) | 2023 | K | Detecting a compromised agent; learned detector |
| Secure planning against stealthy attacks via model-free RL (Bozkurt et al.) | 2021 | K | RL against stealthy actuator attacks |
| SAFE-HGX: hierarchical safety-aware RL for intrusion response in ICS | 2025 | N | Abstract only; ICS |
| Auditing label leakage; four sins; protocol effects (several 2026) | 2026 | N | Leakage and split pitfalls; mostly repository-level venues |
| Intrusion detection for ICS: evaluation and adversarial attacks (Zizzo) | 2019 | K | Leakage and adversarial attacks on a learned IDS |
| Rigorous evaluation of ML IDS on SWaT (Mesca et al.) | 2026 | K | Random vs stricter splits |
| On the methodological framework of composite indices (Greco et al.) | 2019 | K | Weighting, aggregation, robustness critique |
| Why the system performance curve may fall short (Demmer et al.) | 2026 | K | Critique of the performance-curve metric |
| Quantifying cyber resilience, AUC normalization (Cho et al.) | 2025 | K | RTO-referenced index; already in your draft |
| ODD protocol, second update (Grimm et al.) | 2020 | K | Reporting standard |
| Using simulation studies to evaluate statistical methods (Morris et al.) | 2019 | K | ADEMP framework |
| ADEMP-PreReg template (Siepe et al.) | 2024 | K | Preregistration template |
| Pitfalls in simulation studies (Pawel et al.) | 2022 | K | Questionable practices in comparative simulations |
| Lifelong MAPF in large-scale warehouses (Li et al.) | 2021 | K | Planner foundation |
| MAPF: definitions, variants, benchmarks (Stern et al.) | 2019 | K | Benchmark reference for MovingAI maps |
| Scalable LMAPF with asynchronous actions (Kim et al.) | 2026 | N | Real-robot timing mismatch; up to 1,000 robots |
| A practical evaluation of MAPF in automated warehouse (Park et al.) | 2024 | N | Qualitative throughput saturation; venue not shown |
| Private 5G for mobile industrial robots (Sossalla et al.) | 2022 | K | Delay figure for fleet management traffic |
| Warehouse deployment: Wi-Fi vs CBRS measurement (Sathya et al.) | 2023 | N | Warehouse wireless measurement; numbers not read |
| Abusing DDS discovery: DoS against ROS 2 | 2026 | K | ROS 2 DoS evidence |
| On the (in)security of secure ROS 2 (Deng et al.) | 2022 | K | ROS 2 security analysis |
| Byzantine threats in MRS (Deng et al.) | 2021 | N | ROS-based methodology |
| Consensus, formation control and swarm attack papers (about 40) | various | X | No fleet operational outcome |
| LLM or "agentic" incident-response papers | various | X | Out of scope |
| Flood, disaster and social resilience indices | various | X | Not CPS (except as composite-index critiques) |
| Wi-Fi 6 vs private 5G techno-economic comparison (Bangera) | 2026 | N | Single author, repository-level; low confidence |

## 6. Limitations
One reviewer; one academic index plus web; no Consensus, Scopus, IEEE Xplore, ACM DL or Google Scholar; abstract-level screening; counts not exported; several 2026 items are preprints or in venues I could not assess; index metadata can be wrong (for example year or venue), so every reference needs a check against the publisher record before it goes into the paper.
