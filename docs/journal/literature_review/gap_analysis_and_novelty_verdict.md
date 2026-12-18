# Gap analysis and novelty verdict

Claim as worded (from your prompt): *no earlier study combines a warehouse AMR fleet with congestion, several attack classes under one protocol, fleet-level operational and safety outcomes, a resilience score with detection and recovery parts, and a comparison of detectors against an oracle upper bound with recovery held fixed.*

Status codes as in the protocol file. Every judgement below rests on a scoped search (SciSpace plus web, one reviewer) and mostly on abstracts. It is evidence of absence **in these sources only**.

## Element by element
| # | Element | Closest papers | What they lack | Evidence quality |
|---|---|---|---|---|
| E1 | Warehouse AMR fleet in a congestion-capable layout | Gong 2025 (R-P; 16x13 grid, 6 to 20 robots); HoLA Robots 2023 (R-A; large warehouse benchmark); Li and Gong 2024 | Gong's layout is small; HoLA reports guarantees, not operational outcomes under several attacks | Medium |
| E2 | Several attack classes under one protocol | Papanikolaou 2024 (R-P; two families, one run each, hospital fleet); Basan 2024 (taxonomy); Ajeigbe 2025 (three sensor attacks, one robot) | None applies message, status, perception, command, manager-outage and actuation attacks to one fleet under one protocol | Medium |
| E3 | Fleet-level operational and safety outcomes | Gong 2025 (completion time, punctual ratio; collision-free by constraint, no safety events); Papanikolaou (mission success) | Throughput, delay and safety events together under attack on a congested layout not found | Medium |
| E4 | Resilience score with detection and recovery parts | Clark and Zonouz 2019 (power CPS); Cho 2025 (AUC with recovery-time objective); Weisman 2025; Osma 2026 (time to detect, time to recover; weak venue) | None is a robot-fleet score with detection and recovery components. The AUC index with recovery-time objective already exists (Cho), so only the combination is new | Medium-high for "not found"; the index itself is not new |
| E5 | Detector vs **oracle** upper bound with recovery held fixed | Xu et al. 2025 (R-P; three detectors, one fixed recovery controller, single control loops); Kreidl 2025 (R-A; perfect-detector MDP, abstract); Puccetti and Ceccarelli (detector level, no recovery) | No oracle (zero-latency, perfect) bound for a robot fleet found. Same-recovery comparison already exists at control-loop level (Xu), so it cannot be claimed as new in itself | Medium; weakest on the oracle element because oracle-style baselines may exist under other names |
| E6 (not in claim; relevant to planned study) | Learned trigger policy, held-out attacks and layouts | Hammar and Stadler 2021 to 2023 (optimal stopping RL); Kazari 2023 and 2025; Bozkurt 2021 | None is a trigger policy over fixed recovery actions for a fleet, and none was seen with held-out layouts | Low-medium; I read only abstracts |

## Verdict
**Holds with narrower wording.** Each element is partly covered somewhere, and I found no single study with the conjunction. But:
- E5 cannot lean on "recovery held fixed", because Xu et al. 2025 do that for control loops (your own notes say so).
- E4 cannot claim the AUC/RTO index as new (Cho 2025).
- E1 and E2 are narrower than "no study": Gong 2025, HoLA Robots and Papanikolaou each cover part of them.
- The claim "no earlier study" is a statement about a scoped search. State it as "to our knowledge, in the sources searched".

### Proposed safe wording
> To our knowledge, no earlier study evaluates several attack classes (message, status, perception, command, manager-outage and actuation) against a warehouse AMR fleet on congested benchmark layouts under a single protocol, reports fleet-level operational and safety outcomes, and bounds the operational value of detection with an oracle detector while holding the recovery actions fixed. Related work covers single attack classes on pickup-and-delivery fleets, detector comparisons under a fixed recovery for single control loops, and resilience scores for other cyber-physical systems.

Shorter version for the abstract: *"We bound, with an oracle detector, how much attack detection can improve recovery of a warehouse robot fleet when the recovery actions are fixed, across several attack classes and layouts."*

## New items since your earlier searches that affect the claim
- HoLA Robots (2023), Wardega et al. 2019 masquerade papers, RoboRebound (2025): warehouse-scale security for centralized multi-robot systems with detection built in. They are not in `related_work_draft.md`. They do not change the verdict but must be cited and contrasted.
- Kreidl 2025 (perfect-detector analysis) and Hammar and Stadler (optimal-stopping response) are the nearest theory for E5 and E6.
- Discrepancy to fix: Yoeli, Stern, Atzmon is dated 2019 in the index and 2021 in your draft.

## Papers to read in full first
See `reading_list.md`.
