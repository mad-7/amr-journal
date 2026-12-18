# H2 study plan: when does attack-specific detection improve fleet resilience?

Status: plan, not started. Written 2026-11-23 for a new working session. Source of the hypothesis: slides 12-15 of
`AMR_Scientific_Research_Discussion_H1_H2.pptx` (discussion draft, 5 Nov 2026). H1 (roadmap criticality x utilization)
is out of scope here; it is the planned second study and the later integration in a journal paper.

## 1. Question and hypotheses

**Question.** Under which attack and operating conditions does attack-specific detection give a measurable
operational benefit over generic failure detection, when both use exactly the same recovery actions?

The key distinction from the deck: detecting an attack is not the same as restoring service.

| ID | Hypothesis (to be tested, no result presupposed) |
|---|---|
| H2a | For attacks a heartbeat watchdog cannot see (silent integrity attacks, S2 "busy", S4 reroute, S6 motion termination), IDS-assisted handling (C2) restores service faster than generic handling (C1). For watchdog-visible attacks (S1) it does not. |
| H2b | The benefit of C2 shrinks as detection latency grows. A break-even latency, if one exists, is estimated from the data. |
| H2c | The benefit of C2 shrinks as the false-positive rate grows, because false alarms trigger unnecessary recovery actions. A break-even FPR, if one exists, is estimated. Do not assume 5% or any threshold. |
| H2d | Benign disturbances (packet loss, congestion) raise false alarms and reduce the benefit (attack type x benign noise interaction). |

Null or negative results are acceptable and publishable. They would say recovery capability matters more than the
detector, which our current data already hint at (see section 2).

## 2. What exists already (do not rebuild)

Repository root `AMR-project` (GitHub: mad-7/AMR-project), Python 3.10, standard library only for `sim/`.
Read `README.md` and `sim/README.md` first.

- Simulator, paired no-attack baselines, six attack scenarios (12 variants), metrics, resilience score, tests (35 pass, about 6 minutes).
- Results of the first study: `results/h1/main_v3.jsonl` (300 paired runs), `results/h1/sensitivity_v2.jsonl`. **Do not modify or overwrite them.**
  Summary: `docs/h1/results_summary.md`. Paper: `papers/aina2027/main.tex`.
- Hints for H2 in the existing data: the watchdog timeout had no measurable effect; switching off replanning or rescue cost
  about 26 to 28 score points; S6 is detected in about 9 ticks yet 32 of 50 runs end with a frozen robot; two silent
  variants (S2 "busy", S3 false stops) are mostly undetected with small throughput loss; pre-attack false-alarm rates
  were 0 for the watchdog, task-mismatch and stall detectors and 0.2 per 1,000 ticks for the route monitor
  (script logic in the conversation; recompute from `detect_events` before `t_start`).
- **Important structure fact:** detection and recovery are fused. In `sim/fleet_manager.py`, `_on_status` and `_watchdog`
  detect an event and immediately act (abort, requeue, rescue, replan). C1 and C2 cannot be compared fairly until
  detection is separated from recovery. That separation is the first work package.

## 3. Conditions (fair comparison: same recovery, different trigger)

| Condition | Detection / trigger | Recovery actions |
|---|---|---|
| C0 | no attack | the full set below (reference run, same fleet size and seed) |
| C1 generic | heartbeat watchdog plus a generic no-progress timeout (conservative, fixed) | R |
| C2 IDS-assisted | C1 triggers plus attack-specific alerts (stall, task-mismatch, route deviation) | the same R |

Recovery set R, identical in C1 and C2: abort and requeue a task, replan a blocked robot, rescue by contact, re-adopt a
task after reconnect. Only the trigger differs. C1 can still rescue, but only after the generic timeout fires.

Optional second IDS, to answer the co-design criticism of the first paper (the rule-based monitors were written
together with the attacks): **C2b**, a statistical detector not tuned to any attack, for example a per-robot CUSUM on
task-progress or status-interval residuals, fitted on baseline runs of seeds disjoint from the test seeds.

## 4. Work packages (code)

| WP | Work | Acceptance criterion |
|---|---|---|
| WP1 | Separate detection from recovery. A detector module emits alerts (kind, robot, tick); a recovery layer acts on alerts. Config `trigger_mode`: `legacy` (current behaviour), `generic`, `ids`. | In `legacy` mode the 4 cells re-simulated bit-identically to `main_v3.jsonl` (including stored series). All 35 existing tests pass. |
| WP2 | Detector controls: `alert_delay` (ticks between detection and trigger), `fnr` (missed alerts, thinning) and `fpr` (false alerts per 1,000 robot-ticks, injected on random robots, seeded). | Unit tests: zero delay, FPR 0 and FNR 0 reproduce WP1 behaviour; injected rates match the target within sampling error. |
| WP3 | Ground-truth labels for alerts (from attack tamper logs per robot and tick) and counters: alerts, true and false positives, missed, **unnecessary recovery actions** (actions on robots not under attack). | Counters consistent on a hand-built test scenario. |
| WP4 | Attack severity knobs for the chosen attacks (S6 victim period, S2 probability, S4 period, S1 drop probability) and a benign packet-loss option applied to all conditions including C0. | Defaults equal current values. |
| WP5 | Experiment presets and an analysis script (paired differences, CIs, figures). | One command from result files to tables and figures, with the integrity checks `analysis.report` has. |
| WP6 (optional) | C2b statistical detector with train and test seeds disjoint. | No access to attack labels at train time. |

Keep the existing conventions: seeded and deterministic, paired runs, never exclude data, write scripts with the Write
tool (shell heredocs with quotes and backslashes mangled in the last sessions), no third-party packages in `sim/`.

## 5. Experiment design

Fleet sizes 8 and 12 only. 16 to 20 robots are timing-sensitive and slow (single run on this laptop: 8 robots 6 s,
12 robots 21 s, 16 robots 132 s). Attack window as before: starts tick 400, lasts 150, 1,500 ticks per run.
Seeds: 20 per cell in the pilot, increase to 30 to 40 for the confirmatory run after the pilot shows the effect size.

| Stage | Content | Runs (approx.) |
|---|---|---|
| A core | 4 attacks (S1 drop as watchdog-visible control, S2 "busy", S4 reroute, S6 random) x 2 sizes x {C1, C2} x 20 seeds, plus C0 and clean C1/C2 runs | 220 per size |
| B latency | 2 attacks x latency {0, 10, 30, 60} x 20 seeds, C2 only, 12 robots | 160 |
| C false positives | 2 attacks x FPR {0, 1, 5, 20 per 1,000 robot-ticks} x 20 seeds, plus clean runs | 240 |
| D benign noise | 2 attacks x packet loss {0, low, medium} x {C1, C2} x 20 seeds | 160 |
| E independent IDS | C2b on the 2 silent attacks, test seeds only | about 80 |

Estimated total compute: about 5 to 6 core-hours at these fleet sizes (from the measured times), so under an hour on a
7-worker machine. Re-measure after WP1 before committing to the numbers.

## 6. Metrics

- Detection: latency (ticks from attack start to the first true alert), precision, recall, FPR, FNR, sequence detection
  rate if used. Alerts are labelled with the ground-truth logs from WP3.
- Response chain (deck slide 13): time to first recovery action, restoration time (80% of baseline for 60 ticks as in the
  first paper, plus 90% and a stable 100-tick window as sensitivity), unnecessary recovery actions.
- Operations: throughput retained (whole-run), orders in the last 400 ticks (lasting damage), runs ending with a frozen
  or blocked robot. These three were the metrics the first paper's recovery rule hid. Report them.
- The resilience score is **not** a primary outcome (it was demoted to a diagnostic).

## 7. Analysis plan (fix before running the confirmatory stage)

- Primary estimand: paired difference C1 minus C2 per seed in restoration time and in orders in the last 400 ticks,
  per attack and fleet size, with 95% CIs (bootstrap or Student t, stated), no pooling across fleet sizes without a
  per-size table.
- Latency and FPR sweeps: report the difference as a function of the parameter and interpolate a break-even point with a
  CI. If the difference never crosses zero, say so.
- Treat not-recovered runs as censored: report counts and use a rank or survival-style comparison alongside means.
- Multiple comparisons: state the family of tests and correct or label secondary results as exploratory.
- Report negative and null results as they are. No post-hoc selection of attacks.

## 8. Risks

1. **Co-design.** Rule-based monitors tuned to our own attacks make C2 look good by construction. Mitigation: C2b, and a
   held-out attack variant the detector was not designed for.
2. **Refactor breaks the first paper's results.** Mitigation: WP1 acceptance test (bit-identical in `legacy` mode).
3. **Fairness of C1.** A generic timeout set too slowly or too fast decides the outcome. Mitigation: sweep the generic
   timeout and report the result for each setting.
4. **Injected false positives are not realistic.** State it as a model of alert noise, not of a real IDS.
5. **Ground-truth labelling errors** (alert attributed to the wrong robot or window). Mitigation: hand-built test case and a window parameter.
6. **Scope creep.** Do not add roadmap criticality (H1) or new attack classes in this study.

## 9. Related work to read and cite (names from the deck; verify against the full text)

Puccetti and Ceccarelli 2026 (detection latency of network intrusion detectors), Peddi and Bezzo 2023 (monitoring and
recovery), Guo et al. 2018 (RoboADS), Clark and Zonouz 2017 (cyber-physical resilience), Matos et al. 2021 (AGV
coordination under communication failures), Basan et al. 2024 (attack intensity), Gong et al. 2025 and Papanikolaou et al.
2024 (already in `docs/`). None of these except Basan, Gong and Papanikolaou is in `papers/aina2027/refs.bib`. Do not claim
novelty before reading them.

## 10. Done means

WP1 to WP5 merged with tests green and `main_v3.jsonl` untouched; stages A to D run with at least 20 seeds and an
integrity report; the analysis script reproduces every table and figure from the result files; a short results summary
in `docs/` states which hypotheses were supported, not supported or inconclusive, with the numbers.

## Starter prompt for the new session

> Read `README.md`, `sim/README.md` and `docs/h2/h2_study_plan.md` in this repository. Start with WP1: separate detection
> from recovery in `sim/fleet_manager.py` behind a `trigger_mode` config (`legacy` default), prove that `legacy` mode
> reproduces four stored cells of `results/h1/main_v3.jsonl` bit-identically, and keep all tests green. Do not modify
> anything in `results/` or `papers/`. Report back before starting WP2.
