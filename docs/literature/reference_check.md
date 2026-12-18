# Reference check of the 8 core papers in the Perplexity guide

Checked 2026-11-21 against Consensus (Semantic Scholar/OpenAlex) and web search. "Exists" means the
bibliographic record was found; "content" means the abstract was read. Only the 8 "core" papers
(pages 11-12 of the guide) were checked, **not** the ~107 reference-list entries.

| # | Paper (as named in the guide) | Exists? | Correct record | Discrepancy / note |
|---|---|---|---|---|
| 1 | Papanikolaou et al., "Exploring Resilient Operation of Multi-Robot Fleet in Various Attack Scenarios" (2024) | Yes (bibliographic only) | Papanikolaou, Sotiropoulos, Rizou, Fraile, Julia, Ramdani; 32nd Mediterranean Conf. on Control and Automation (MED), June 2024, pp. 676-681 (IEEE Xplore record; HAL copy hal-04543010) | **Abstract not retrieved.** The guide's claims (4-robot fleet, 12 tasks, slow DoS against an MQTT broker, CPU exhaustion) are unverified. Read the HAL PDF before relying on them. Not indexed in Consensus. |
| 2 | Weisman et al., "Quantitative Measurement of Cyber Resilience: Modeling and Experimentation" (2025) | Yes, content read | ACM Transactions on Cyber-Physical Systems, 2025 | Matches: truck mission under malware, "bonware", resilience from performance curves. The guide's "area under the curve / baseline area" formula is consistent with the abstract but check the paper for the exact definition. |
| 3 | "Managing technology-related disruptions and vulnerabilities in highly automated warehouse systems" ("2026") | Yes | Rodriguez-Garcia, Kembro, Betts, Ponce-Cueto; Int. J. Production Research, online 5 Sep 2025, vol. 64 issue 5 (Mar 2026) | Year: online 2025, issue 2026. Review lists 5 disruption types incl. cyberattacks, 48 vulnerabilities; related MIT report (Feb 2025) says 26 - cite the journal article and the exact count from it. |
| 4 | "Modeling Cyber Threats in Autonomous Guided Vehicles" (2025) | Yes (title differs) | "Modeling Cyber Threats in Autonomous Guided Vehicles Using Mean Field Models", ECMS 2025, DOI 10.7148/2025-0613 | Barbierato et al.; title truncated in the guide. The abstract (read via Consensus) describes a generic AGV mean-field model for estimating attack consequences and countermeasure effects; it does **not** mention ports, so the guide's "large-scale port environments" claim is unsupported by the abstract. |
| 5 | "Exploring Adversarial Obstacle Attacks in Search-based Path Planning for Autonomous Mobile Robots" | Yes, content read | Szvoren, Liu, Kanoulas, Tuptuk; arXiv 2504.06154 (v2 Dec 2025); ICRA 2025 | Matches: A* cost-map obstacle attack, average 36% delay in Gazebo/TurtleBot, also real-robot tests (Unitree Go1). |
| 6 | "Trojan Attacks on Neural Network Controllers for Robotic Systems" | Yes, content read | Younesi, Lucia, Youssef; arXiv 2602.05121 (Feb 2026); submitted to IEEE CCTA 2026 | Preprint. Validated **in simulation only** - the guide's "physical-disruption outcomes" overstates it. |
| 7 | "Practical Zero-Trust for Mission-Critical Robotic Fleets..." | Yes, content read | "...via Hardware Attestation and Packet Timing Watermarking"; Gonzales et al., Texas A&M; arXiv 2609.05741 (Sep 2026) | Preprint. Abstract mentions a live ROS 2 testbed, DoS and man-in-the-middle command injection, as the guide says. |
| 8 | "Cybersecurity of robots: A comprehensive survey" | Yes (title differs) | "Cyber security of robots: A comprehensive survey", Botta, Rotbei, Zinno, Ventre; Intelligent Systems with Applications 18 (2023) | Full text not read. Also relevant: Yaacoub et al., "Robotics cyber security: vulnerabilities, attacks, countermeasures, and recommendations", Int. J. Information Security (2022). |

## Papers found that the guide missed (directly relevant to the resilience score)
- Cho et al., "Quantifying Cyber Resilience: A Framework Based on Availability Metrics and AUC-Based
  Normalization", *Electronics*, 2025 - introduces an AUC-based **Normalized Resilience Index using the
  Recovery Time Objective as reference**, which is essentially the index used in this project. Cite it
  next to Weisman et al.
- Kott et al., "Mathematical Modeling of Cyber Resilience", MILCOM 2022, and Ellis et al., "An
  Experimentation Infrastructure for Quantitative Measurements of Cyber Resilience", MILCOM 2022 -
  precursors of Weisman et al. (same group).
- Cadet et al., "Quantitative Resilience Modeling for Autonomous Cyber Defense", arXiv 2025 - weighted
  multi-goal resilience formulation (relevant to the score weights).

## Verdict
- All 8 core papers exist, so none is hallucinated. Three titles were shortened or altered, one year is
  off by the publication/issue date, and two claims are overstated or unconfirmed (items 1, 4, 6).
- Items 6 and 7 are **preprints**; label them as such in the bibliography.
- The remaining reference-list entries are mostly vendor blogs and web pages (e.g. security-vendor
  glossaries, press pages). Do not cite those in a paper; replace them with peer-reviewed sources.
- Still to do: read item 1 in full (closest prior work), confirm item 4's scope, and run literature
  searches for warehouse AMR/AGV fleet resilience and multi-agent path-finding under faults, which the
  guide does not cover.
