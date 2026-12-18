# Prompt for the literature-review chat session

Copy everything below the line into a new chat session (one with web or literature search). It is self-contained. If the
session can read files, also attach `docs/literature/related_work_draft.md`, `docs/literature/systematic_search.md`,
`docs/literature/reference_check.md` and `docs/h2/h2_literature_notes.md` (previous searches and reading status).

---

You are helping me with the literature review for a journal paper on cyberattacks against warehouse fleets of
autonomous mobile robots (AMRs). Date: 2026-11-27. The review has two jobs: (1) position the work and check that my
novelty claim holds, and (2) give me well-supported models and numbers for the simulator, so that parameter choices
are justified by sources, not by us.

## Rules (important)

- **Never invent a reference, DOI, number or quotation.** Every reference you give must be found in a search result you
  actually saw in this session (title, authors, venue, year, DOI or arXiv ID, link). If you cannot verify one, put it
  in a separate "unverified" list and say why. An earlier AI-written guide for this project contained fabricated
  references, so verification is the main quality criterion.
- For each paper state the **reading status**: full text, abstract only, or snippet only. Do not describe results of a
  paper you only saw the abstract of, beyond what the abstract says.
- For every number you give, give the source, the exact context (what it measures, in which setting) and your
  confidence. If sources disagree, show the range, not a single value.
- Say clearly when you find nothing. "No study found in these sources with these terms" is a valid result; do not
  stretch weak matches into support.
- Preprints are allowed but must be labelled as preprints.
- Quote at most a few words from any source; paraphrase otherwise.

## The study, in short

A simulator of a warehouse AMR fleet (discrete time, one central fleet manager, robots send status messages and
receive commands, lifelong multi-agent path planning on a grid map). Benchmark maps: MovingAI warehouse maps
(`warehouse-10-20-10-2-1/-2`, `warehouse-20-40-10-2-1/-2`). Tasks: pick-to-station orders (closed loop), possibly an
open-loop order stream with due times.

- **Study 1 (H1, published as a conference paper):** six attack classes, 12 variants: S1 message loss or delay, S2 false
  robot status (phantom busy or idle), S3 sensor and navigation manipulation (position noise, false obstacle stops,
  missed obstacles), S4 command injection (hijack, duplicate, reroute), S5 fleet-manager outage, S6 motion termination
  (random or adaptive victims, after Gong et al. 2025). Outcomes: throughput retained, detection time, recovery time,
  safety events, a 0-100 resilience score. Finding: S6 costs most; two silent attacks (false busy status, false obstacle
  stops) are often undetected; no collisions.
- **Study 2 (H2):** with recovery actions held identical (abort and requeue, replan, rescue by contact, re-adopt), does
  attack-specific detection (C2) beat generic detection (watchdog plus no-progress timeout, C1)? Result: small
  benefits for some attacks, uneven across fleet sizes; faster detection did not mean faster recovery; a generic
  statistical detector (CUSUM on task progress, C2b) did not help.
- **Planned journal study:** (a) impact across several layouts; (b) an **oracle detector** (perfect, zero-latency
  alerts from the attack log) as an upper bound on the value of any detector under a fixed recovery set; (c) rule-based
  and statistical detectors measured as the share of the oracle gap they close; (d) possibly a **learned (RL) trigger
  policy** trained on some attacks, tested on held-out attacks and held-out layouts; (e) sweeps over alert delay,
  false-alarm rate and benign packet loss.

My current novelty claim, to be tested hard: *no earlier study combines a warehouse AMR fleet with congestion, several
attack classes under one protocol, fleet-level operational and safety outcomes, a resilience score with detection and
recovery parts, and a comparison of detectors against an oracle upper bound with recovery held fixed.* The previous
search for this was scoped, not systematic (one academic index plus web, one reviewer, screening mostly by abstract).

## Part A: positioning (search protocol, then findings)

First write your **search protocol**: databases and tools used (for example Google Scholar, Semantic Scholar, arXiv,
IEEE Xplore, ACM DL, Scopus if available), date range (2018 to 2026, earlier only for foundations), query strings,
inclusion and exclusion criteria, and a count of records found, screened and kept at each step. Keep a screening log
(a table of title, year, decision, reason) so that the search can be repeated.

Topics, each with a short synthesis and a table of the key papers:

1. **Cyberattacks and security of robot fleets and AMRs/AGVs in warehouses and factories** (threat models, attack
   taxonomies, ROS and ROS 2 security, fleet-management and communication attacks, sensor spoofing, command injection,
   denial of service). Which attack classes are studied empirically, with which outcome measures?
2. **Impact studies at fleet level:** any paper measuring throughput, delay, deadlock or safety under attack on
   multi-robot or multi-agent path-finding systems. Include Gong et al. 2025 (motion termination), Xu et al. 2025
   (recovery-guaranteed sensor attack detection), and anything similar.
3. **Detection:** intrusion and anomaly detection for robots and cyber-physical systems; the **detection-latency**
   literature (for example Puccetti and Ceccarelli 2026); work that separates detection from response; evaluations that
   measure operational benefit of detection and not only precision and recall.
4. **Upper-bound or oracle analyses:** studies that bound the benefit of detection or defence with a perfect detector,
   including in networks, CPS or MAPF with failures. If none, say so.
5. **Learned detectors and learned response:** reinforcement learning or learned policies for intrusion response,
   anomaly detection and fault handling in multi-robot or CPS settings; generalisation to unseen attacks; adversarial
   robustness of learned detectors; label-leakage and train-test practice.
6. **Resilience metrics** for cyber-physical and multi-robot systems (area under the performance curve, recovery-time
   objective, normalized resilience index), and critiques of composite scores.
7. **Lifelong multi-agent path finding and warehouse fleet simulation** (so that the simulator can be defended): which
   planners, benchmark maps and task models are standard, and how robust throughput results are to them.
8. **Simulation methodology:** pre-registration or confirmatory protocols for simulation studies, paired designs,
   multiple-comparison practice, and reporting standards (for example the ODD protocol).

End Part A with a **gap analysis**: for each element of my novelty claim, the closest papers and what they lack; then
a verdict on the claim as worded (holds, holds with narrower wording, or fails) with a proposed safe wording. List
papers that I must read in full because they come closest.

## Part B: well-studied models and numbers for the simulator

Find published, citable values or ranges, and recommend a default plus a sensitivity range for each. Where the
literature gives nothing usable, say that and suggest how to justify the choice instead (for example by calibration or
by sensitivity analysis).

1. **Fleet and layout:** robot density (robots per 1,000 free cells, or per 1,000 m2) and fleet sizes in real and
   simulated warehouses; shelf and aisle dimensions; the cell size and speed implied by one grid cell per tick; typical
   AMR speeds, acceleration and service times at pick and drop-off stations.
2. **Workload:** order arrival models (Poisson and alternatives), orders per hour per robot, pick-to-station cycle
   times, peak-to-average load ratios, due-time or service-level definitions.
3. **Planner and congestion:** which lifelong MAPF planners and window sizes are standard; typical throughput versus
   fleet-size curves and saturation behaviour; deadlock frequency in published baselines.
4. **Network:** status-message rate, heartbeat and timeout values in fleet managers and ROS 2 (for example heartbeat and
   liveliness defaults), industrial wireless latency, jitter and packet-loss ranges (Wi-Fi, 5G), and how robot fleets
   handle disconnection.
5. **Attacks:** realistic durations, intensities and probabilities for spoofing, jamming, injection and denial of
   service, from incident reports, red-team studies or testbeds; what is known about attacker capability and scope
   (share of robots affected). Flag where values come from a testbed and where from a model.
6. **Detection:** published false-alarm rates, detection latencies, precision and recall of IDS or anomaly detectors
   for robots and industrial control systems; typical alert budgets (alerts per 1,000 time units or per day); how
   latency and false-alarm cost are traded off in practice.
7. **Safety and recovery:** published emergency-stop, near-miss and recovery-time figures for warehouse AMRs; recovery
   time objectives used in industry or standards (for example ISO 3691-4 for driverless industrial trucks, IEC 62443,
   ISO 10218 if relevant); verify any standard you cite from a primary or reliable source and say what part you read.
8. **Statistics:** typical numbers of replications and seeds in comparable simulation studies, and effect sizes
   reported, to inform power.

## Deliverables

Write each as a separate markdown block, in this order, so I can save them as files:

1. `search_protocol_and_screening_log.md`
2. `related_work_synthesis.md` (Part A topics 1 to 8, with the key-paper tables)
3. `gap_analysis_and_novelty_verdict.md`
4. `parameter_evidence_table.md`: columns: parameter, our current value (if given below), published value or range,
   source (full citation and link), setting, reading status, confidence, recommended default, sensitivity range
5. `references_verified.bib` (BibTeX, only entries you verified; a `note` field with reading status) and
   `references_unverified.md`
6. `reading_list.md`: the papers to read in full first, with the reason

Our current simulator values, for the parameter table where they apply: tick length equals one cell move; fleet sizes 8
and 12 (also 4 to 20 in the first study); attack window 150 ticks starting at tick 400 in a 1,500-tick run; attack scope
50% of robots; heartbeat watchdog timeout 10 ticks; stall threshold 8 ticks; generic no-progress timeout 60 ticks;
recovery time objective 300 ticks; false-alarm budget 0.1 per 1,000 robot-ticks; 6 pick stations; closed-loop
pick-to-station orders; no battery, no human workers, no physical dynamics.

Work in stages and keep me informed: after the search protocol and the first screening pass, show me the counts and
the 10 closest papers before you write the full synthesis. Ask me if a term or scope is unclear instead of guessing.
