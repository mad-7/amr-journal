# Literature search protocol and results

Run on 2026-11-21 by Claude Code for the project "cyberattack impact on warehouse AMR fleets".
This is a **structured, single-reviewer scoping search**, not a full systematic review: one academic
index, one web search, title/abstract screening, no second screener. Limitations are listed at the end and
must be stated in the paper.

## 1. Research question for the search
Which prior studies evaluate the effect of cyberattacks (or adversarial manipulation) on the **operation of
a fleet of AMRs/AGVs** (preferably in a warehouse), measured with **operational and safety outcomes**,
and which quantify **cyber resilience** with performance-based scores?

## 2. Sources
- **Consensus** (semantic search over Semantic Scholar, OpenAlex, PubMed; about 400M records).
- **Web search** (general index) for arXiv preprints and records not in Consensus.
- Not searched: IEEE Xplore, ACM DL, Scopus, Web of Science, ScienceDirect, Google Scholar, patents,
  non-English sources, grey literature (industry reports other than what surfaced).

## 3. Queries (natural-language, run once each, no date filter, no other filters)
| ID | Theme | Query | Records |
|----|-------|-------|--------|
| Q1 | Warehouse fleet + attack impact | cyberattack impact on warehouse mobile robot fleet AMR AGV throughput simulation | 30 |
| Q2 | Multi-robot resilience | resilience of multi-robot systems under cyber attacks communication denial of service spoofing task completion | 30 |
| Q3 | MAPF + attacks | attack or fault injection in multi-agent path finding malicious or Byzantine agents | 30 |
| Q4 | Intralogistics security | cybersecurity robotic mobile fulfillment system or intralogistics AGV fleet attack consequences operational performance | 20 |
| Q5 | Fleet resilience simulation | resilient multi-robot fleet simulation communication-layer attack task allocation mission success warehouse | 15 |
| Q6 | Resilience metrics | quantitative cyber resilience metric cyber-physical system robot recovery time performance degradation area under curve | 12 |
| Q7 | Preprints (web) | arXiv warehouse robot fleet cyberattack simulation throughput resilience AMR denial-of-service spoofing 2026 | 10 |
| earlier | Topic searches run while drafting | delays/robust MAPF (8), lifelong MAPF (6), AGV/AMR cyberattack (8), five specific title lookups | - |

Records returned by Q1-Q7: **147**. The same papers recur across queries (e.g. Rodriguez-Garcia 2025,
Barbierato 2025, Wang 2026, Gonzales 2026 each appeared 2-3 times); exact de-duplication was not
computed. Q1 and Q2 were screened by title plus the abstract preview; Q3-Q6 by abstract.

## 4. Eligibility criteria
Include if **all** hold: (a) subject is robot/AGV/AMR/multi-robot systems, warehouse or intralogistics
fleets, or quantitative cyber-resilience of cyber-physical systems; (b) it concerns attacks or
adversarial manipulation, or (for the fleet-coordination strand) delays/failures with operational metrics;
(c) it reports simulation or experimental results or a measurement framework; (d) peer-reviewed or an
arXiv preprint (flagged), English.
Exclude: LLM-agent/"multi-agent AI" security; control-theoretic consensus/formation under DoS with no
logistics task or operational metric; component-level detection/estimation with no fleet outcome (kept
only as background); procurement or surveys not about robots.

## 5. Screening outcome
Excluded as off-topic at title/abstract level: about 90 of the 147 returned records, mainly (i) LLM
multi-agent security and Byzantine consensus (Q3, about 25), (ii) consensus/formation control under DoS
(Q2, about 25), (iii) generic warehouse design/AMR planning with no security or fault angle (Q1, Q4).
The retained records are classified in section 6.

## 6. Retained studies, by what they cover
Legend of dimensions: **W** warehouse/intralogistics fleet; **A** several attack classes; **O**
fleet-level operational metrics; **S** safety outcomes; **R** resilience score with detection/recovery.

### 6.1 Closest to this study (attack + fleet + operations)
| Study | W | A | O | S | R | Note |
|---|---|---|---|---|---|---|
| Gong et al. 2025, IEEE IoT-J, *Resilient and Efficient Multirobot Pickup and Delivery Against Strategic Attacks* | yes | single (terminate key robots) | yes | collision-free planning | no | **Closest prior work found.** Defence framework (reputation, rescue allocation, MILP paths), numerical simulation over robot scales and task loads. Full text not read. |
| Papanikolaou et al. 2024, MED | partly | comm. layer | task failure, mission success | - | no | Record only; abstract not retrieved. |
| Yoeli et al. 2021, SoCS, *Measuring the Vulnerability of a MAPF Solution* | grid MAPF | one compromised agent | damage (cost) | collisions | no | Adversary deviates from plan; maximal-damage search + robust plan selection. |
| Shepita et al. 2025, IntelITSIS | warehouse sorting cell | DDoS, MITM, data manipulation (MQTT etc.) | response time, errors | - | partial | One manipulator, MATLAB model, not a fleet. |
| Francos et al. 2026 (preprint) | taxi routing | localization spoofing | cost | - | no | Trust-aware monitor, real GPS spoofing data. |
| Sun et al. 2026 (preprint) | yes | communication loss only | task completion | safety filter | no | MARL defence. |

### 6.2 Attacks on single robots / mechanisms
Szvoren 2025 (obstacle attacks on A*), Younesi 2026 (preprint, Trojan controller), Gonzales 2026
(preprint, zero-trust ROS 2 fleet), Reithner 2021 (penetration test of a mobile robot in a production
network; safety-security interaction), Basan 2024 (classification and intensity of attacks on AMR
navigation), Elsisi 2021 and 2023 (AGV attack detection and robust state estimation), Barbierato 2025
(analytical mean-field model), Papoutsakis 2025 (SESAME security assessment of multi-robot systems),
Offensive Robot Cybersecurity (arXiv 2506.15343, MiR100 case; web snippet only).

### 6.3 Reviews and risk framing
Rodriguez-Garcia 2025 (HAWS review), Tubis 2022 (AGV risk review), Yaacoub 2021 and Botta 2023 (robot
security surveys), Prorok 2021 (taxonomy of resilient multi-robot systems).

### 6.4 Warehouse fleets under delays/failures (no adversary)
Li 2021, Ma 2017, Atzmon 2020, Zhang 2025, Zheng 2026, Wang 2026, Hu 2026 (proactive fault recovery,
warehouse simulation), Ogorelysheva 2026; WareRover (arXiv 2602.13999, simulation platform with failure
injection; web snippet only). Title-screened but **abstract not read yet**: Lienert et al. 2019
(failure-handling strategies for mobile robots in automated warehouses), Huang et al. 2026 (cross-layer
resilient control of 5G-enabled mobile robots), Sadu et al. 2026 (resilient AGV/AMR fleet coordination).

### 6.5 Quantifying resilience
Weisman 2025, Kott 2022, Ellis 2022, Cho 2025 (AUC-based NRI with RTO), Cadet 2025 (preprint), Cao 2025
(CPS resilience framework), Segovia 2020 and 2024 (CPS cyber-resilience metrics and survey), Cassottana
2023 (CPS resilience assessment review), Cheng 2021 (resilience metrics review, IJPR), Yeligeti 2025
(composite metric for non-ideal performance curves), Imrell 2026 (RobResilience, arXiv 2609.17349),
Osma 2026 (time-to-detect / time-to-recover in ICS).

## 7. What the search shows
1. **No retained study combines all of W, A, O, S and R.** Studies with attacks and a fleet cover one
   attack class (Gong), a single compromised agent (Yoeli), a single cell (Shepita) or a non-warehouse
   domain (Francos). Studies with a warehouse fleet and operational metrics treat failures, not
   attackers. Resilience-scoring papers use trucks, servers, controllers or single robots.
2. **The claim must be modest.** Gong et al. 2025 is close enough that the paper has to compare against
   it explicitly. The defensible contribution is the integrated protocol: several availability and
   integrity attacks, one congestion-capable warehouse model, manager-side detection/recovery measured
   as detection and recovery time, and a normalized score with safety veto.
3. The "gap" statement is valid only for **this search**. It is not proof of absence.

## 8. Limitations
Single reviewer; one academic index; no Scopus/IEEE/WoS/Google Scholar; natural-language queries with
no controlled vocabulary and no pre-registered protocol; Q1-Q2 title-level screening; most papers judged
from abstracts; several records are 2026 preprints with no citations; Consensus ranking is semantic and
may miss papers using different wording (e.g. "AGV dispatching under false data injection").

## 9. To do before submission
0. **UPDATE: the project owner supplied the Gong 2025 PDF and it has been read in full; see
   `docs/literature/gong2025_comparison.md`. The inferences below were checked and one point corrected: the paper does
   not model detection at all (the compromised set is an input to its algorithm).**
   *Original note:* Gong 2025 full text could not be obtained (2026-11-21). OpenAlex lists it as closed access with no
   repository copy (DOI 10.1109/jiot.2025.3593317, published 2025-07-31; authors Gong, Li, Gui, Shu, Huang).
   The Bohrium listing of an earlier related version (Li and Gong, "Efficient Rescue for Resilient
   Multi-Robot Systems against Actuation Attacks", 2024) is behind an anti-bot challenge and the browser
   pane blocked that site; Semantic Scholar returned HTTP 429. Everything above about this paper rests on
   its abstract (three layers: reputation + counterfactual rescue allocation; bi-level pickup/delivery mode
   allocation and task assignment; MILP collision-free paths; numerical simulations over robot scales and
   task burdens). Its attack model details, metrics, baselines, defences' detection behaviour and limitations
   are **unknown**, so the claim "no detection/recovery times or resilience score" is an inference from the
   abstract only. Obtain the PDF through a university library or the authors, then redo the comparison.
1. Read Gong 2025, Papanikolaou 2024, Yoeli 2021 in full and add a comparison table to the paper.
2. Repeat Q1-Q6 as boolean queries in IEEE Xplore, Scopus and Google Scholar; add forward/backward
   citation chasing from Gong 2025 and Rodriguez-Garcia 2025; log counts in a PRISMA-style flow diagram.
3. Read the abstracts of Lienert 2019, Huang 2026, Sadu 2026.
4. Have a second person screen a random 20% sample.
5. Re-run the search just before submission (new preprints appear monthly).
