# Journal study plan: from attack impact to detection value in warehouse AMR fleets

Status: plan, nothing run. Written 2026-11-26. Supersedes nothing: `docs/h1/research_plan.md` (H1, the AINA study) and
`docs/h2/h2_study_plan.md` (H2) stay as they are. The line in `h2_study_plan.md` that calls H1 "roadmap criticality x
utilization" is a slide note, not the AINA study; H1 here means the AINA study.

## 0. Principle: a new protocol, not a merge of two result sets

The AINA study (H1, 5 seeds per cell, 300 paired runs) and the H2 study (20 pilot seeds, 40 confirmatory seeds) were run
with different designs, seeds, and some different code paths. A journal paper that stitches their tables together
inherits both sets of limits. So:

- The simulator code is reused. The **results are not**. H1 and H2 results are treated as **pilot evidence** that
  chooses the design (which attacks, which effect sizes, how many seeds). Every number in the journal paper comes from
  a new run of one pre-specified protocol, on new seeds, with the final code.
- H1 and H2 are cited as prior work of the authors. The overlap with the AINA paper is handled in section 9.
- Where the pilots disagree with a design choice below, the pilots lose. The plan is allowed to start from scratch on
  any component (layout, task model, score, detectors) if the reason is written down first.

Infrastructure (layouts as data, cell hashes and manifest, shared baselines, frozen pre-specifications, generated paper
numbers and a claims register) is specified in `docs/journal/infrastructure.md`.

## 1. Question and storyline

**Central question.** In a warehouse AMR fleet under cyberattack, how much of the damage comes from *what the attack
does*, how much from *what the fleet fails to notice*, and how much from *what the fleet can do once it notices*?

Storyline: **impact -> blind spots -> value of detection -> value of learning to detect.**

H1 and H2 each answered a piece with caveats: H1 found where the fleet is hurt or blind but did not test better
detection; H2 tested detection but on four attacks, 8 and 12 robots, one layout, with detectors written together with
the attacks. The journal paper answers the whole chain under one protocol.

### Research questions

| ID | Question | Why it is not already answered |
|---|---|---|
| RQ1 | Impact: which attack classes cost the most operational output and safety, and how does the cost scale with fleet size, attack scope and duration? | H1 has it with 5 seeds per cell; intervals overlap, so most variants are unranked. |
| RQ2 | Blind spots: which attacks does the fleet's baseline defence not notice, and at what cost? | H1 found two silent variants; H2 tested one of them (S2 busy) and not the other (S3 false stops). |
| RQ3 | Value of detection: with recovery held fixed, how much does a detector change the output lost? Upper bound first (oracle), then rule-based, statistical, learned. | H2 compared C1 and C2 only; there is no upper bound, so a small benefit cannot be read as "detection hardly matters" or "this detector is poor". |
| RQ4 | Generalisation: does a detector trained on some attacks help on attack classes it never saw? | Not tested. Rule-based C2 was co-designed with the attacks; C2b (CUSUM) did not improve recovery. |
| RQ5 | Conditions: how do the answers change with load (fleet density), layout, benign noise, false-alarm rate and alert latency? | H2 has single-factor sweeps with 20 seeds, mostly exploratory. |

### Hypotheses (pre-specified, none presupposes a result)

- **J-H1.** Attack classes differ in operational cost by more than the seed-to-seed spread, and the ranking of the
  top class (motion termination in H1) holds on a second layout.
- **J-H2.** Some attacks have low operational cost but are not noticed by the baseline defence. For these, the cost the
  oracle detector could remove is small, and the main risk is safety and integrity, not throughput.
- **J-H3.** The oracle detector (perfect, zero-latency alerts) removes only part of the loss. The gap between the
  oracle and C1 is the maximum value of any detector; the share of that gap closed by each real detector is the
  outcome that gets reported.
- **J-H4.** A learned trigger policy trained on attacks A closes more of the oracle gap on held-out attacks B than the
  CUSUM detector, at the same false-alarm budget. If it does not, that is reported as the result.
- **J-H5.** The value of any detector falls as the false-alarm rate rises and as alert latency grows; the break-even
  point, if one exists, is estimated with an interval, not assumed.

## 2. System model: what to keep, what to redesign

Keep: discrete-time simulator, seeded and deterministic, paired no-attack runs, standard-library-only `sim/`,
detection separated from recovery (`trigger_mode`), ground-truth alert labels, the tests.

Decide before running anything (each is a short written note in `docs/`, not a long project):

1. **Layouts.** Four MovingAI warehouse maps are now in `data/benchmark/` (checked 2026-11-26): L1
   `warehouse-10-20-10-2-1` (anchor), L2 `warehouse-10-20-10-2-2` (2-wide aisles), L3 `warehouse-20-40-10-2-1` (about
   4 times the area) and L4 `warehouse-20-40-10-2-2` (scale and width). They vary two factors, aisle width and scale.
   Plan: L1 full design; L2 all variants; L3 headline variants; L4 only if the S0 speed check shows its runs are
   affordable. Fleet sizes on L2 to L4 are set at equal robot density (robots per 1,000 free region cells), not equal
   robot count. Each layout, with its task region and stations, is a data file that must pass the baseline check
   (the depot-gridlock lesson from H1) before any stage uses it. Required for RQ1 and RQ5.
2. **Second task model.** Keep the closed-loop pick-to-station model. Add an open-loop order stream (Poisson arrivals,
   due times). The open-loop model allows orders late or never completed, which closes the "no punctuality metric"
   gap against [Gong 2025]. Decide whether both models run on both layouts (full crossing) or one each (cheaper).
3. **Authenticated-message option.** A flag that makes S1 loss remain possible but S2/S4 forgery fail. Gives the
   "what if the fleet authenticates" comparison H1 only mentioned. Optional; drop if compute is short.
4. **Operating regime.** Fleet sizes 8, 12, 16 (not 4: attacks barely matter; not 20: baseline at the edge of
   gridlock). Revisit after the baseline check in step 1.
5. **Score.** Keep raw metrics as primary. The 0-100 score was a design choice of ours and was inconsistent with
   raw metrics for S3. In the journal paper, orders lost against the paired baseline is the primary outcome (as in
   the H2 confirmatory run); the score becomes a secondary, with its sensitivity analysis moved to an appendix.

## 3. Threat model

Keep the effect-based classes of H1 (one-line each), restated against assets, attacker position, capability, scope:

| ID | Class | Variants |
|---|---|---|
| S1 | message loss / delay | drop, delay |
| S2 | false robot status | phantom busy, others |
| S3 | sensor / navigation manipulation | position noise, false obstacle stops |
| S4 | command injection | duplicate, hijack, reroute |
| S5 | manager outage | full, slow |
| S6 | motion termination | random victims, adaptive victims |

Changes:

- **Split attacks into a training family and a test family** for RQ4. Proposal: train on {S1 drop, S6 random};
  test on {S2 busy, S3 false stops, S4 reroute, S5 outage}. Also run the reverse split (train on S2, S3; test on S1,
  S6) so that the result does not depend on one split.
- **Severity knobs on every attack** (probability, period, scope, duration), defaults as in H1, so severity sweeps
  use the same code.
- **Optional, only after the main results**: an adaptive attacker that knows the detector (best response to C2 or the
  learned trigger). It tests whether a learned detector can be gamed. Not part of the primary claims.
- Not planned unless a reviewer asks: roadmap-criticality-targeted attacks. If wanted later, it is a separate
  extension to S6 victim selection, not a new study.

## 4. Conditions (who triggers recovery)

All conditions use the **same recovery set R** (abort and requeue, replan blocked, rescue by contact, re-adopt after
reconnect). Only the trigger differs.

| ID | Trigger | Role |
|---|---|---|
| C0 | no attack | paired reference for every run |
| C1 | heartbeat watchdog + generic no-progress timeout | generic baseline |
| C2 | C1 + attack-specific rules (task mismatch, route deviation, stall) | rule-based, co-designed |
| C2b | C1 + per-robot CUSUM on task progress, fitted on clean runs | statistical, attack-agnostic |
| **C2c** | C1 + **learned trigger policy** (section 5) | learned, attack-agnostic |
| **C3** | **oracle**: triggers on ground-truth tamper labels, zero latency, zero false alarms | upper bound for any detector |
| C3b | oracle with latency L (L in 10, 30, 60) | shows how latency erodes the upper bound |

C3 is the new anchor. Without it, a small C2 benefit cannot be interpreted.

## 5. The learned detector (C2c)

**What it is.** A trigger policy, not an alarm classifier. At each tick, for each robot, it chooses among
{no action, trigger recovery action a in R}. Recovery execution is unchanged.

**Observation (per robot, no attack labels, no tamper log):** heartbeat age, status-message interval and residual,
progress toward the assigned goal over a window, route deviation, task-state mismatch indicator, local congestion
(number of robots within r cells), time since last recovery action, task age. A fleet-level context vector (mean
progress, fraction of robots stalled) is optional.

**Reward:** orders completed (per tick) minus a fixed cost per recovery action. The cost does not depend on whether
the robot is attacked, so no label leaks into training. The cost is tuned once so that the clean-run action rate
matches the budget of C2b (0.1 alerts per 1,000 robot-ticks). The budget match is the fairness constraint. Whether an
action hit an unattacked robot is counted only at evaluation time.

**Method, staged, stop at the first that works:**
1. Contextual bandit / supervised imitation of C3 (the oracle) on training attacks. Cheap, gives a floor.
2. Offline-then-online RL (DQN or PPO, small MLP, parameter-shared across robots).
3. Only if 1 and 2 fail on held-out attacks and the reason is understood: sequence model.

**Training data:** simulator runs on **training seeds disjoint from all earlier seeds** (section 7), training attacks
only, plus clean runs. Hyperparameters are chosen on a validation seed set, never on test seeds. Report variability
over at least 5 training seeds (the policy is random; one trained policy is one sample).

**Engineering constraints.** `sim/` stays standard-library only. The RL code lives in a separate package (for
example `rl/`) that imports `sim` and may use numpy and PyTorch. Speed: H2 runs took 5 to 10 times longer than the
plan estimated, so measure ticks per second first (step 3 of the work order) and decide whether training uses full
runs or short episodes from stored states.

**Conditional stage.** C2c enters the core paper only if the S2 gate is passed and a pilot on validation seeds shows
it can beat C2b on held-out attacks. Otherwise it becomes a second paper, and the core paper is unchanged.

**Held-out layouts.** Train on L1 only and test on L2 to L4; this adds a generalisation test across layouts, next to
the held-out attacks.

**What would count as success** (pre-registered): C2c closes a larger share of the (C1 minus C3) gap than C2b on the
held-out attacks, with a paired interval excluding zero after correction, at the same false-alarm budget, in both
attack splits and on both layouts. Anything less is reported as not shown.

**Stress checks:** fit-seed sensitivity (5+ policies), attack-severity shift, benign packet loss shift (train 0,
test 0.1 and 0.3), false-alarm rate on clean runs reported next to every result.

## 6. Metrics and statistics

- **Primary outcome:** orders lost against the paired no-attack run over the whole run,
  `sum(base_series) - sum(series)`. No recovery rule involved.
- **Secondary:** orders lost during and after the attack; last-400 throughput (lasting damage); restoration time
  under several windows (always show the window sensitivity H2 found); detection latency and share detected;
  false alerts per 1,000 robot-ticks; unnecessary recovery actions; safety events (near-collisions, emergency stops,
  wrong deliveries) against the baseline; for the open-loop model: late orders and orders never completed.
- **Closing-the-gap share:** `(loss under C1 - loss under C) / (loss under C1 - loss under C3)` per attack and size,
  with a bootstrap interval on the ratio taken over seeds, computed only where the C1 minus C3 gap is clearly
  positive (state the threshold in advance; otherwise report the absolute difference).
- **Tests:** paired sign-flip randomization on the mean difference, two-sided, 100,000 flips, fixed seed; 95%
  percentile bootstrap intervals (2,000 resamples); Holm within each pre-specified family.
- **Families (fixed before the run):** F1 impact ranking within each layout; F2 value of detection (C1 vs C3, C2, C2b,
  C2c on all attacks); F3 generalisation (C2c vs C2b on held-out attacks). Everything else is labelled exploratory.
- **Power:** seeds from the pilots' observed standard deviations of paired differences; target 80% power for
  half the pilot effect (pilot estimates from selected attacks are inflated, the winner's curse noted in
  `h2_confirmatory_plan.md`). Expected: 40 seeds per cell for the headline cells. Compute the number before running.
- **Integrity checks before any analysis:** no missing or unexpected cells, no NaNs, no collisions unreported,
  baselines not collapsed, shared cells bit-identical across stage files.

## 7. Seed allocation (so nothing is reused)

Used so far (do not reuse for tests): H1 main seeds 0 to 4 (checked in `results/h1/main_v3.jsonl`), H2 pilot 0 to 19,
H2 confirmatory 20 to 59, stage G 60 to 99, stage H 100 to 139, detector fit 1000 to 1019.

| Purpose | Seeds |
|---|---|
| RL training (policies) | 2000 to 2199 |
| RL validation / hyperparameters | 2200 to 2249 |
| CUSUM refit and check (S3) | 2250 to 2269, 2270 to 2279 |
| Stage tests (confirmatory) | 3000 to 3039 per cell, adjust after the power calculation |
| Layout 2 and task model 2 checks | 4000 to 4009 |

Extend the table, never overwrite. Pre-specifications of S0 to S3: `docs/journal/prespec_S0_infrastructure.md`,
`docs/journal/prespec_S1_impact.md`, `docs/journal/prespec_S2_oracle.md`, `docs/journal/prespec_S3_detectors.md`.

## 8. Experiment stages

Each stage has a written pre-specification (as in `docs/h2/h2_confirmatory_plan.md`) committed before its run, and a
resumable runner. No seed is added or removed after seeing data; failed runs are reported, not replaced.

| Stage | Content | Needs | Output |
|---|---|---|---|
| S0 | Infrastructure: layouts as data (L1 to L3, L4 if affordable), shared-baseline cache, cell hashes and manifest, open-loop task model, severity knobs, oracle trigger C3/C3b, labels, tests; legacy mode bit-identical to `main_v3.jsonl`; baselines for all (layout, task, size); speed measurement | code | validated simulator, baseline table, `docs/journal_speed.md` |
| S1 | Impact: all attack variants x sizes x layouts x severity, C1 only, 40 seeds on headline cells, fewer elsewhere | S0 | RQ1, RQ2 tables |
| S2 | Oracle gap: C3 and C3b on every attack | S1 | upper bound per attack (RQ3) |
| S3 | Detectors: C2, C2b refit on layout 2, C1 timeout fixed in advance | S2 | RQ3, RQ5 |
| S4 | RL training on training family and validation seeds (conditional on the S2 gate and a pilot) | S0 | policies and training curves |
| S5 | Confirmatory test of C2c vs C2b vs C1/C2/C3 on held-out attacks (both splits) and held-out layouts | S3, S4 | RQ4 (pre-registered) |
| S6 | Conditions: alert latency, false-alarm rate, benign loss (single factor, exploratory unless pre-specified) | S3 | RQ5 break-even estimates |
| S7 | Optional: authenticated-message variant; detector-aware attacker | S5 | extension or future work |

Go/no-go gates:
- After S0: if baselines collapse on layout 2, change the map or fleet sizes before S1.
- After S2: if the oracle gap is small everywhere (below the seed noise), detection value cannot be shown at this
  operating point. Options: heavier attacks, higher density, or write the paper around that negative bound. Do not
  start S4 until this is decided.
- After S4: if imitation of C3 gives no gain on training attacks, stop RL escalation (step 3 above) and report.

## 9. Overlap with the AINA paper and with the ICICDC paper

- AINA covers the H1 simulator, six attacks, the score, and the 300-run table. The journal paper re-describes the
  system briefly, cites AINA, and reports **new** runs. Any figure reused from AINA is redrawn from the new data.
- Keep an `OVERLAP_NOTE.md` for the journal paper in the style of `papers/icicdc/OVERLAP_NOTE.md`, listing what is
  new: second layout and task model, oracle bound, learned trigger, held-out generalisation, pre-registered tests,
  open-loop punctuality. A reasonable target is that more than half the technical content is new.
- Check the venue's policy on extended conference papers (usual: substantial new content, explicit disclosure,
  citation of the conference paper).

## 10. Paper structure (journal, about 20 to 28 pages, adjust to the venue)

1. Introduction: problem, gap, the central question, contributions.
2. Related work: AMR fleet cybersecurity; multi-robot resilience metrics; intrusion and anomaly detection for
   robots; learned detection and response in cyber-physical systems (RL for cyber defence). Redo the literature
   search as a documented, reproducible search; the AINA search was scoped, not systematic. Verify every reference
   (`docs/literature/reference_check.md` practice).
3. System model and threat model.
4. Conditions and the learned detector.
5. Experimental protocol: layouts, tasks, seeds, outcomes, tests, pre-specification.
6. Results: impact; oracle bound; detector comparison; generalisation; conditions.
7. Discussion: what the oracle gap says about where to invest; metric pitfalls (score vs raw, restoration window);
   implications for operators.
8. Limitations and threats to validity (simulation only, own design choices, learned policy variance, co-design).
9. Conclusion.
Appendices: score sensitivity, extra analyses, hyperparameters, reproduction commands.

Figures to plan now: map overviews; impact by attack (orders lost, with intervals); oracle gap bars per attack;
share-of-gap-closed per detector; held-out generalisation; latency and false-alarm break-even curves; training curves.

## 11. Work order (next steps)

0. Archive the H1 and H2 result files (the H2 rows exist only locally), set up `pyproject.toml`, the fast and slow
   test split and CI (`docs/journal/infrastructure.md`, step 0).
1. Fix the written design: confirm layouts (L1 to L3, L4 optional), task models, density-matched fleet sizes, attack
   split, seed table (section 7), and the power calculation from pilot variances. Short note in `docs/journal/`.
2. Write the pre-specifications for S1 to S3 and S5 before running anything.
3. Measure simulator speed (ticks per second per fleet size) and estimate compute for every stage. Decide the number
   of seeds per cell from that.
4. S0: add the second layout, open-loop task model, oracle trigger, severity knobs. Prove legacy mode is
   bit-identical; run all existing tests.
5. Run S1 to S3. Review the oracle gap (gate).
6. Build and train the learned detector (S4) in the separate `rl/` package; imitation first.
7. Run the pre-registered test S5; run S6.
8. Write while the runs finish; verify claims against `papers/*/CLAIMS_CHECK.md` practice; build the overlap note.
9. Internal review, then venue selection and submission.

## 12. Risks

| Risk | Mitigation |
|---|---|
| Oracle gap is tiny: detection barely matters at this load | Gate after S2; raise load or attack strength; or report the bound as a finding |
| RL does not beat CUSUM | Pre-registered; staged method; report as a negative result; imitation of the oracle remains a useful reference |
| RL result depends on one training seed or one split | Five or more policies, two splits, validation seeds separate |
| Label leakage into training | Training reads observations only; oracle labels used only for C3 and for evaluation counters; code review of the observation builder |
| Compute too slow, in particular on the 20-40 maps | Measure first (step 3); shared baselines; reduce cells; headline variants only on L3; drop L4; short episodes for training |
| Station placement on a new layout biases results | Rule written in the layout file; the layout is reported as a design factor |
| Reviewers: simulation only | State limits; second layout; do not claim real-warehouse prediction; list hardware validation as future work |
| Reviewers: attacks and detectors co-designed | C2b, C2c, held-out attacks, oracle bound |
| Overlap with AINA | Section 9 |
| Citations from AI-written guides are wrong | Verify each reference by DOI or arXiv before use |
| Scope creep | Section 3: criticality-targeted attacks and detector-aware attackers are extensions, not core |

## 13. Definition of done

- Every number in the paper comes from a result file produced by one command from a committed config and seeds.
- Pre-specifications for the confirmatory stages are committed before their runs; deviations are listed.
- The integrity checks pass; the tests pass.
- The claims checklist is complete for the final text; the references are verified.
- Negative results are in the paper as they came out.

## 14. Literature positioning and open items

Source: `docs/journal/literature_review/` (scoping search of 2026-11-27; one reviewer; one academic index plus web; mostly
abstract-level; reviewed on the same day, with the identifiers of the key references checked against Crossref and the
arXiv API). The search is evidence of absence in those sources only.

### 14.1 Adopted claim wording (use in the abstract, introduction and contribution list)

> To our knowledge, no earlier study evaluates several attack classes (message, status, perception, command,
> manager-outage and actuation) against a warehouse AMR fleet on congested benchmark layouts under a single protocol,
> reports fleet-level operational and safety outcomes, and bounds the operational value of detection with an oracle
> detector while holding the recovery actions fixed. Related work covers single attack classes on pickup-and-delivery
> fleets, detector comparisons under a fixed recovery for single control loops, and resilience scores for other
> cyber-physical systems.

Always say "to our knowledge, in the sources searched". Do not write "no study" or "first".

### 14.2 What the paper must not claim as new

- The area-under-the-curve resilience index with a recovery-time objective (Cho 2025); we use it and add components.
- Comparing detectors under one fixed recovery action set (Xu et al. 2025, for single control loops). Our new part is
  doing it for a fleet, with an oracle upper bound.
- Any statement about learned detectors being new in general: RL for intrusion response and learned anomaly detection
  exist (Hammar and Stadler; Kazari et al.; Bozkurt et al.). The planned part is a learned trigger policy over fixed
  recovery actions in a fleet, tested on held-out attacks and layouts; the review found no earlier one.

### 14.3 Prior work to cite and contrast (new relative to the earlier searches)

HoLA Robots (Wardega et al. 2023), the Wardega masquerade papers (2019), RoboRebound (Gandhi et al. 2025), Kreidl 2025
(perfect-detector MDP; nearest theory for the oracle idea), Hammar and Stadler 2023 (optimal-stopping response), Osma
2026 (IDS shortens detection but recovery dominates downtime; low-visibility venue, so cite with care and as consistent
with our H2 finding, not as support). The full list, with reading status, is in
`literature_review/related_work_synthesis.md`; references are in `references_verified.bib` (verified identifiers) and
`references_unverified.md` (not to be cited until checked).

### 14.4 Parameters: what the literature did and did not give

Part B of the review found almost no usable numbers. Consequences for the design:

| Parameter | Literature result | Decision |
|---|---|---|
| Layout, density, robot speed, station service time | no peer-reviewed value obtained | keep the grid abstraction; declare the tick-to-metre and tick-to-second mapping as an assumption; density is varied by design (density-matched fleet sizes) |
| Order arrivals | Poisson arrivals are the modelling convention in queueing analyses (low-medium confidence); no rates extracted | T2 open-loop with Poisson arrivals at several utilisation levels; the levels are a sweep, justified by the queueing literature for the model form only |
| Heartbeat and timeouts | ROS 2 DDS has no useful default liveliness lease (documentation snippet); heartbeats are an application choice | keep 10, 8 and 60 ticks as declared conventions; sweep (S3, D3 to D5, and the timeout sweep of H2) |
| Benign network loss and delay | small in good conditions, bursty at roaming (low-quality sources) | benign loss 0 to 5% sweep plus a burst-loss variant |
| Attack window, scope, probability | not searched; no incident statistics | keep 150 ticks, scope 50%; sweep duration and scope (S1 P5); label as design choices |
| Detector false-alarm budget and latency | reported rates use incompatible units | 0.1 per 1,000 robot-ticks as a declared operating point; sweep (S3 D3, D4); cite the CUSUM/EWMA comparison as support for including C2b |
| Recovery-time objective | RTO-referenced index exists (Cho 2025); no value | 300 ticks, with RTO sensitivity |
| Standards | ISO 3691-4 and IEC 62443: catalogue pages only | cite for scope and vocabulary only; the limitations text in `parameter_evidence_table.md` is adopted; no conformity claim |
| Replications | no robotics source; precision-based rules only | choose seeds from a stated target interval half-width (S0 power step) and report it |

Where the literature gives no value, the paper says so, declares the choice as a convention, and shows that the
conclusions survive a sweep. This is the stated justification, not a claim of realism.

### 14.5 Open items from the review (to close before the paper is written)

1. **Source of the warehouse maps.** The review could not establish whether Stern et al. 2019 is the origin of the
   `warehouse-10-20-10-2-x` maps. Check the MovingAI benchmark page and cite the right source in `docs/`.
2. **Yoeli, Stern, Atzmon year** (2019 in the index, 2021 in `docs/literature/related_work_draft.md`): resolve at the
   publisher.
3. **Second-pass search** with the queries in `docs/journal/literature_review/second_pass_queries.md`, using Consensus
   (quota resets 1 December), Google Scholar, IEEE Xplore, Scopus and ACM DL; export every result list this time.
4. **Read in full, in this order:** HoLA Robots, RoboRebound, Kreidl 2025, Dash and Acken 2026, Clark and Zonouz 2019,
   Hammar and Stadler 2023 (full list in `literature_review/reading_list.md`).
5. **Verify** every entry of `references_unverified.md` before citing; many are 2026 preprints or venues the review
   could not assess.
6. **Oracle synonyms:** search "hindsight baseline", "perfect information bound", "upper bound on defence benefit" in
   security, network and MAPF-with-failures literature before keeping the oracle element of the claim in the abstract.

Gate: the novelty wording in 14.1 stays provisional until items 3 and 6 are done. The S0 pre-specification does not
depend on them, because every unsupported parameter is already a declared convention with a sweep.
