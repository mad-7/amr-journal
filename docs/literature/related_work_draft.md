# Related work (draft)

> Status: draft. Every cited paper below was found in Consensus/arXiv/web search and its abstract (or, for
> two items, only its bibliographic record) was read - see the key list at the end. A structured scoping
> search was run (`docs/literature/systematic_search.md`; one academic index plus web search); statements about what
> "is missing" hold for that search only and must be re-checked in IEEE Xplore, Scopus and Google Scholar
> before submission. Preprints are marked.

## 1. Cybersecurity of robots and AGV/AMR fleets

Surveys of robot security catalogue vulnerabilities, attack classes and countermeasures across the
physical, network and application layers [Yaacoub 2021; Botta 2023]. For warehouses specifically, an
integrative review identifies cyberattacks as one of five disruption types in highly automated warehouse
systems and 48 technology-related vulnerabilities, stressing the growing complexity of multi-robot AMR
networks, cloud dependence and the cascading effect of attacks across interconnected systems; it ends with
a research agenda on prevention, detection, mitigation and recovery [Rodriguez-Garcia 2025]. A review of
risk research on AGV systems found a gap in risk identification and assessment methods that reflect the
specifics of AGV operation in cyber-physical logistics systems [Tubis 2022].

Technical studies tend to address one mechanism at a time. At the sensing level, a robust Kalman filter
protects AGV position estimates against false-data-injection and denial-of-service attacks on measurements
[Elsisi 2023]. At the planning level, adversarial obstacles added to a cost map make an A*-planned robot take
longer routes, with an average 36% delay in simulation and larger delays in real-robot tests, most strongly
in constrained spaces such as tunnels [Szvoren 2025]. At the control level, a Trojan network running beside
a neural controller can override wheel commands when a trigger fires, shown in simulation on a
differential-drive robot [Younesi 2026, preprint]. At the communication level, a ROS 2 fleet testbed
evaluates denial-of-service and man-in-the-middle command injection together with hardware attestation and
timing-watermark detection [Gonzales 2026, preprint], and a 2024 study of a multi-robot fleet under
communication-layer attacks measures task failure and mission success [Papanikolaou 2024; content to be
verified]. At the fleet level, an analytical mean-field model estimates the consequences of attacks on AGV
systems and the effect of countermeasures quickly, without simulating individual vehicles
[Barbierato 2025].

Closest to our setting, Gong et al. study multirobot pickup and delivery in an intelligent storage system
under "strategic attacks" that terminate the motion of a fraction of key robots (via denial-of-service or
false-data injection, or by tampering with controller parameters); an adaptive attacker chooses which robots
to disable to maximize predicted damage, and disabled robots stay down until another robot physically
reboots them. Their three-layer defence combines counterfactual "rescue" decisions, reputation-based task
assignment (bi-level MILP) and collision-free MILP path finding, and is compared with four rescue policies
over 6-20 robots and 20-100 tasks on a 16 x 13 grid in MATLAB, reporting rescue distance, total
completion time and punctual-completion ratio [Gong 2025]. In multi-agent path finding, the damage a compromised agent can do by
deviating from its plan has been formalized as a graph-search problem, together with a method for choosing
plans that are robust to such deviations [Yoeli 2021]. Localization spoofing has been studied for online
multi-robot routing with a trust-aware monitor [Francos 2026, preprint], communication loss for hierarchical
warehouse coordination [Sun 2026, preprint], and a mathematical model quantifies the effect of DDoS,
man-in-the-middle and data-manipulation attacks on a robotic sorting cell [Shepita 2025]. Penetration
testing of a mobile robot in a production network shows how security failures translate into safety
hazards [Reithner 2021], and attacks on AMR navigation have been classified by effect and intensity
[Basan 2024].

These works establish the threat classes we use (communication loss, forged status, tampered perception,
injected commands) but mostly examine a single robot or a single channel, or reason analytically, and they
rarely report fleet-level operational outcomes such as throughput, order cycle time and safety events in a
congested layout.

## 2. Warehouse fleet coordination and robustness to disruptions

Lifelong multi-agent path finding (MAPF) is the standard model of a warehouse fleet that is continually
assigned new goals; rolling-horizon planning scales to simulated warehouses with up to 1,000 agents
[Li 2021]. Prioritized planning with a space-time search, as used here, is a common and simple backbone of
such planners [Zheng 2026]. A separate line of work studies plans that fail in execution: MAPF with delay
probabilities and k-robust plans keep execution collision-free when some agents are delayed [Ma 2017;
Atzmon 2020], and recent work combines delay handling with continuous replanning in lifelong settings,
reporting throughput gains of up to a factor of three over simple delay policies [Zhang 2025]. In robotic
fulfilment systems, simulation studies relate failure probability and fleet size to order completion, cycle
time and congestion and show that dynamic replanning bypasses fault-blocked segments [Wang 2026]; localized
"dead zones" isolate an anomaly without stopping the whole fleet [Ogorelysheva 2026].

This literature treats delays and failures as random, exogenous events. A cyberattack differs in being
adversarial and, importantly, in corrupting the *information* the coordinator relies on: a forged status or a
spoofed route change produces conflicts the planner believes cannot happen. Our simulator reuses the
delay-and-replan machinery of this literature as the defence against attacks and evaluates how far it carries.

## 3. Quantifying cyber resilience

Cyber resilience can be measured from the performance curve of the mission during an attack. Weisman et al.
model a truck whose cyber-physical defences ("bonware") resist and recover from malware-induced degradation
and derive quantitative resilience characteristics from repeatable experiments [Weisman 2025]; their model
builds on earlier mathematical modelling and an experimentation infrastructure from the same group
[Kott 2022; Ellis 2022]. Cho et al. define an area-under-the-curve Normalized Resilience Index that uses the
recovery-time objective of each system as the reference, demonstrated on availability metrics in a
simulated denial-of-service scenario [Cho 2025]. Cadet et al. propose a resilience formulation that weights
multiple defender goals and the criticality of resources, evaluated for autonomous cyber-defence agents
[Cadet 2025, preprint]. Broader reviews and frameworks cover CPS cyber-resilience metrics and evaluation [Segovia 2020; Segovia 2024],
resilience-assessment workflows [Cassottana 2023], generic multimodal resilience metrics [Cheng 2021] and
composite metrics for non-ideal performance curves [Yeligeti 2025]; a taxonomy of resilience in multi-robot
systems stresses that resilience must be defined, measured and maintained, not only robustness [Prorok 2021].
Our score combines an AUC-based index with detection, recovery, safety and integrity
components, and a safety veto.

## 4. Positioning and contribution

A structured search (`docs/literature/systematic_search.md`; 147 records from seven queries, one academic index plus web
search) found no study that combines (i) a warehouse AMR fleet in a congestion-capable layout, (ii) several
availability and integrity attack classes under one protocol, (iii) fleet-level operational and safety
outcomes, and (iv) a normalized resilience score with explicit detection and recovery components. The nearest
work, [Gong 2025], defends a pickup-and-delivery fleet against a single, adaptive attack class (motion
termination of selected robots), assumes the set of compromised robots is known to the planner (detection
is not modelled), reports no detection/recovery times, no safety events and no resilience score, and uses
a small 16 x 13 grid with up to 20 robots; it does not consider message-level attacks (forged status,
injected commands, delayed or lost communication, manager outage) or perception tampering; [Yoeli 2021] analyses a single
deviating agent in grid path finding; fleet studies with failures [Wang 2026; Hu 2026] do not model an
adversary. We therefore contribute a reproducible simulation framework and an empirical comparison across
attack classes, fleet sizes, attack scope and duration, together with the manager-side defences that produce
the measured detection and recovery behaviour. This statement holds for the search as run and must be
re-checked after searching IEEE Xplore, Scopus and Google Scholar. The explicit comparison with Gong 2025
is in `docs/literature/gong2025_comparison.md`.

---

## Citation keys (verification status)

| Key | Reference | Read |
|---|---|---|
| Yaacoub 2021 | Yaacoub et al., "Robotics cyber security: vulnerabilities, attacks, countermeasures, and recommendations", Int. J. Information Security (online 2021) - [Consensus](https://consensus.app/papers/details/w:70942054-8406-4d9b-910e-1ddea3f37434/?utm_source=claude_desktop) | abstract |
| Botta 2023 | Botta, Rotbei, Zinno, Ventre, "Cyber security of robots: A comprehensive survey", Intelligent Systems with Applications 18 (2023) - [DOAJ](https://doaj.org/article/4855802de89042b98ffdf3a56ed1d809) | record + short abstract |
| Rodriguez-Garcia 2025 | Rodriguez-Garcia, Kembro, Betts, Ponce-Cueto, IJPR (online 2025; vol. 64(5), 2026) - [Consensus](https://consensus.app/papers/details/w:01d5e389-75ad-4129-986c-514401e3d820/?utm_source=claude_desktop) | abstract |
| Tubis 2022 | Tubis et al., "Risk Related to AGV Systems - Open-Access Literature Review", Energies - [Consensus](https://consensus.app/papers/details/w:2231b142-3900-40b6-b9f1-1c8187a413ab/?utm_source=claude_desktop) | abstract |
| Elsisi 2023 | Elsisi et al., "Robust Kalman Filter for Position Estimation of AGVs Under Cyberattacks", IEEE Trans. Instrumentation and Measurement - [Consensus](https://consensus.app/papers/details/w:cda179b9-81a6-4426-9050-f8e20731ab01/?utm_source=claude_desktop) | abstract |
| Szvoren 2025 | Szvoren, Liu, Kanoulas, Tuptuk, "Exploring Adversarial Obstacle Attacks in Search-based Path Planning for Autonomous Mobile Robots", ICRA 2025 - [arXiv 2504.06154](https://arxiv.org/abs/2504.06154) | abstract |
| Younesi 2026 | Younesi, Lucia, Youssef, "Trojan Attacks on Neural Network Controllers for Robotic Systems", **preprint** - [arXiv 2602.05121](https://arxiv.org/abs/2602.05121) | abstract |
| Gonzales 2026 | Gonzales et al., "Practical Zero-Trust for Mission-Critical Robotic Fleets via Hardware Attestation and Packet Timing Watermarking", **preprint** - [arXiv 2609.05741](https://arxiv.org/pdf/2609.05741) | abstract |
| Papanikolaou 2024 | Papanikolaou et al., "Exploring Resilient Operation of Multi-Robot Fleet in Various Attack Scenarios", MED 2024, pp. 676-681 - [HAL](https://hal.science/hal-04543010) | **record only - read the paper** |
| Barbierato 2025 | Barbierato et al., "Modeling Cyber Threats In Autonomous Guided Vehicles Using Mean Field Models", ECMS 2025 - [Consensus](https://consensus.app/papers/details/w:bd73eb4d-0473-48ad-b588-0659cabef99a/?utm_source=claude_desktop) | abstract |
| Li 2021 | Li et al., "Lifelong Multi-Agent Path Finding in Large-Scale Warehouses", AAAI 2021 - [Consensus](https://consensus.app/papers/details/w:cc439a5c-1af5-4143-9b3c-c5ebc8c518b2/?utm_source=claude_desktop) | abstract |
| Zheng 2026 | Zheng et al., "Learning-guided Prioritized Planning for Lifelong MAPF in Warehouse Automation", JAIR - [Consensus](https://consensus.app/papers/details/w:e25236cb-a2b5-4d0e-b4a1-63b592e05887/?utm_source=claude_desktop) | abstract |
| Ma 2017 | Ma et al., "Multi-Agent Path Finding with Delay Probabilities", AAAI 2017 - [Consensus](https://consensus.app/papers/details/w:fbcb83ab-646b-4e39-8b6b-6ff8150ee151/?utm_source=claude_desktop) | abstract |
| Atzmon 2020 | Atzmon et al., "Robust Multi-Agent Path Finding and Executing", JAIR - [Consensus](https://consensus.app/papers/details/w:4c6116b5-fb43-4ba7-b29d-959dbd103295/?utm_source=claude_desktop) | abstract |
| Zhang 2025 | Zhang et al., "Concurrent Planning and Execution in Lifelong MAPF with Delay Probabilities", AAAI 2025 - [Consensus](https://consensus.app/papers/details/w:e7487da5-246f-4f04-b251-2b2cb2fb7c04/?utm_source=claude_desktop) | abstract |
| Wang 2026 | Wang, "Impact of Failure Probability and Fleet Size on the Performance of Robotic Warehouse Systems", ISCER 2026 - [Consensus](https://consensus.app/papers/details/w:505647a4-fbe9-4af9-8e90-6ab9ca55a628/?utm_source=claude_desktop) | abstract |
| Ogorelysheva 2026 | Ogorelysheva et al., "No Need to Stop the Fleet: Localized Anomaly Isolation via Dead Zones in AGV Fleets", EPTCS 2026 - [Consensus](https://consensus.app/papers/details/w:03203de3-1474-429e-a856-335a5bc24ad8/?utm_source=claude_desktop) | abstract |
| Weisman 2025 | Weisman et al., ACM Trans. Cyber-Physical Systems - [Consensus](https://consensus.app/papers/details/w:2cb6cdbf-b4de-47ea-ac6c-63be46cc5d78/?utm_source=claude_desktop) | abstract |
| Kott 2022 | Kott et al., "Mathematical Modeling of Cyber Resilience", MILCOM 2022 - [Consensus](https://consensus.app/papers/details/w:57b92d4d-1463-4ee3-a9e3-91cc00a18a13/?utm_source=claude_desktop) | abstract |
| Ellis 2022 | Ellis et al., "An Experimentation Infrastructure for Quantitative Measurements of Cyber Resilience", MILCOM 2022 - [Consensus](https://consensus.app/papers/details/w:0c00f843-6d64-4782-83e1-f5676e97b169/?utm_source=claude_desktop) | abstract |
| Cho 2025 | Cho et al., "Quantifying Cyber Resilience: A Framework Based on Availability Metrics and AUC-Based Normalization", Electronics - [Consensus](https://consensus.app/papers/details/w:b5eda136-cf23-41c9-82d9-b8be9a8e3399/?utm_source=claude_desktop) | abstract |
| Cadet 2025 | Cadet et al., "Quantitative Resilience Modeling for Autonomous Cyber Defense", **preprint** (arXiv) - [Consensus](https://consensus.app/papers/details/w:e4fbbdfa-0cac-49f2-b152-3ae49b0e3570/?utm_source=claude_desktop) | abstract |
| Gong 2025 | Gong, Li, Gui, Shu, Huang, "Resilient and Efficient Multirobot Pickup and Delivery Against Strategic Attacks: A Three-Layered Framework", IEEE Internet of Things Journal, published 2025-07-31, DOI [10.1109/jiot.2025.3593317](https://doi.org/10.1109/jiot.2025.3593317) (OpenAlex W4412795770; Southeast University et al.) - [Consensus](https://consensus.app/papers/details/w:71aab79e-6b0b-44b4-9441-59dbf88675fc/?utm_source=claude_desktop) | **full text read** (PDF supplied by the project owner, 2026-11-21) |
| Yoeli 2021 | Yoeli et al., "Measuring the Vulnerability of a Multi-Agent Pathfinding Solution", SoCS 2021 - [Consensus](https://consensus.app/papers/details/w:331ff087-2b49-4939-a606-b268d774675c/?utm_source=claude_desktop) | abstract |
| Shepita 2025 | Shepita et al., "Cybersecurity of robotic sorting systems of warehouse assets of a printing company", IntelITSIS 2025 - [Consensus](https://consensus.app/papers/details/w:0b04de76-1573-4cab-b6d7-bae1d0de4a49/?utm_source=claude_desktop) | abstract |
| Francos 2026 | Francos et al., "Trust-Aware Sequential Decision Making and Rollout Planning for Resilient Multi-Robot Systems", **preprint** - [Consensus](https://consensus.app/papers/details/w:65b18d8f-5186-4682-adb7-220e893ef607/?utm_source=claude_desktop) | abstract |
| Sun 2026 | Sun et al., "Hierarchical Multi-agent Reinforcement Learning for Warehouse Robot Coordination under Communication Loss", **preprint** - [Consensus](https://consensus.app/papers/details/w:62d9bfa1-6a21-4623-b7b9-2186f7a852b0/?utm_source=claude_desktop) | abstract |
| Reithner 2021 | Reithner et al., "Analysis of the Interaction Between Safety and Security Demonstrated on a Mobile Robot and a Production Network", DAAAM 2021 - [Consensus](https://consensus.app/papers/details/w:196f1b79-ac1d-4398-bb07-45a7dfca641f/?utm_source=claude_desktop) | abstract |
| Basan 2024 | Basan et al., "Analysis of Attack Intensity on Autonomous Mobile Robots", Robotics 2024 - [Consensus](https://consensus.app/papers/details/w:a90b625d-7b05-463f-a46f-272b4625aaa3/?utm_source=claude_desktop) | abstract |
| Hu 2026 | Hu et al., "A Proactive Fault-Recovery Framework for Multi-Robot Task Allocation Using Successor Pre-Assignment", CSCWD 2026 - [Consensus](https://consensus.app/papers/details/w:42d9a753-528e-4de8-a131-8fa53834ccf9/?utm_source=claude_desktop) | abstract |
| Prorok 2021 | Prorok et al., "Beyond Robustness: A Taxonomy of Approaches towards Resilient Multi-Robot Systems", arXiv - [Consensus](https://consensus.app/papers/details/w:5e54109c-3964-409b-a06a-9c04f67bdf9a/?utm_source=claude_desktop) | abstract |
| Segovia 2020 / 2024 | Segovia et al., "Cyber-Resilience Evaluation of Cyber-Physical Systems" (NCA 2020) and "A Survey on Cyber-Resilience Approaches for Cyber-Physical Systems" (ACM Computing Surveys 2024) - [2024 survey](https://consensus.app/papers/details/w:929707c3-3d5a-4b6a-a23d-8a672fdf795c/?utm_source=claude_desktop) | abstracts |
| Cassottana 2023 | Cassottana et al., "Resilience analysis of cyber-physical systems: A review of models and methods", Risk Analysis - [Consensus](https://consensus.app/papers/details/w:46b11054-e90b-40cc-bab3-df8c57ec5e9b/?utm_source=claude_desktop) | abstract |
| Cheng 2021 | Cheng et al., "Systems resilience assessments: a review, framework and metrics", IJPR - [Consensus](https://consensus.app/papers/details/w:0d96e743-92e4-4dc3-af60-9212dfcb5c06/?utm_source=claude_desktop) | abstract |
| Yeligeti 2025 | Yeligeti et al., "A composite metric for evaluating system resilience with non-idealistic performance curves", PLoS ONE - [Consensus](https://consensus.app/papers/details/w:c128e93b-ecc7-410b-ab95-43944923a707/?utm_source=claude_desktop) | abstract |

## To do before submission
1. Read Gong 2025 (closest prior work), Papanikolaou 2024, Yoeli 2021 and Botta 2023 in full; rewrite their
   sentences from the text and add a comparison table to the paper.
2. Repeat the search in IEEE Xplore, Scopus and Google Scholar (`docs/literature/systematic_search.md`, section 9).
3. Add the benchmark citation for the MovingAI warehouse map (Stern et al., MAPF benchmarks) - not searched yet.
4. Pages and volumes for journal items should be taken from the publisher records when the bibliography is built.
