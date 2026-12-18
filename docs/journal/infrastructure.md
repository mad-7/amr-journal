# Infrastructure for the journal study

Status: plan, nothing built. Written 2026-11-26. Companion to `docs/journal/journal_plan.md` and the pre-specifications
`prespec_S0` to `prespec_S3`. The goal: every number in the paper can be traced to a frozen protocol, a code commit and
a checksummed result file, with one command per product. Windows is the working platform, so no `make` is assumed:
commands are `python -m tools.<name>`.

## 1. Scope decisions that the infrastructure serves

- **Central claim:** the value of any detector is bounded by an oracle, and the bound holds across layouts.
- **Core paper:** impact study (H1 extended), oracle bound, rule-based and statistical detectors (C2, C2b), on three
  layouts (L1 anchor, L2 wider aisles, L3 large map), fleet sizes matched by robot density.
- **Conditional parts:** the RL detector (C2c) enters the paper only if the S2 gate is passed and a pilot shows it can beat
  the CUSUM detector; otherwise it becomes a second paper. The fourth map (L4) enters only if the S0 speed check shows
  its runs are affordable.

| ID | Map | Size | Free cells | Aisle width | Role |
|---|---|---|---|---|---|
| L1 | `warehouse-10-20-10-2-1` | 161 x 63 | 5,699 | 1 | anchor, used in H1 and H2 |
| L2 | `warehouse-10-20-10-2-2` | 170 x 84 | 9,776 | 2 | aisle-width factor, same shelf pattern |
| L3 | `warehouse-20-40-10-2-1` | 321 x 123 | 22,599 | 1 | scale factor |
| L4 | `warehouse-20-40-10-2-2` | 340 x 164 | 38,756 | 2 | scale x width; optional |

All four maps and their scenario sets were checked on 2026-11-26: single connected component, every scenario endpoint on
a free cell, headers match the maps. The even scenario sets contain start-equals-goal pairs (13, 14, 19 and 3 on the
four new sets), which matters if a task model uses them.

## 2. Repository additions

```
configs/
  layouts/        one JSON per map: map file, task region, stations, depot, parking bays, free-cell count
  stages/         one file per stage (J1, J2, J3, ...): cells, seeds, conditions, outcome definitions
tools/            thin command-line tools (see section 5)
rl/               learned detector (separate package; imports sim; may use numpy and PyTorch)
results/
  journal/        stage result files, append-only, one file per stage and layout
  MANIFEST.json   path, size, SHA-256, producing command, code commit, schema version for every result file
papers/journal/   LaTeX source; generated macros and tables in papers/journal/generated/
.github/workflows/ci.yml   fast tests and the bit-identical regression cells
pyproject.toml    Python version, package list, pinned analysis dependencies
```

`sim/` stays standard-library only. `rl/` is separate so that a heavy dependency never reaches the simulator.

## 3. Software components

### 3.1 Layouts as data (`configs/layouts/*.json`)
The flow task model today hard-codes a region (`x<100, y<33`) and 6 stations tuned to L1. For each layout the JSON holds:
`map`, `region` (x0, y0, x1, y1), `stations` (cells), `depot` (cells), `parking` (cells), `n_free_in_region`, and the
source of each choice (rule or hand-picked, with reason). A validator loads the file and checks that every station,
depot and parking cell is free and connected to the storage area, that the region is connected, and that the free-cell
count matches. A layout cannot be used by any stage until it has passed the baseline check in `prespec_S0` (criterion 5).

**Density rule.** Fleet sizes on L2 to L4 are chosen at equal density: `n = round(d * free_cells_in_region / 1000)` with
`d` the robots per 1,000 free region cells of L1 at 8 and 12 robots. The rule and the resulting sizes are written into
`prespec_S0` section 3 before any stage runs.

### 3.2 Cell identity and result rows
A cell ID is a hash of the full configuration (layout, task model, size, attack and its knobs, trigger mode and its
parameters, seed, tick count). Every result row stores: cell ID, schema version, code commit, config hash, outputs. A
row is never edited; a re-run with a changed config gets a different cell ID. The manifest records, for each result
file, a SHA-256 and the command that produced it.

### 3.3 Shared baselines
The paired no-attack run depends only on layout, task model, size, seed and trigger mode, not on the attack. Compute it
once per such key and cache it (a baseline file per stage), instead of once per attack run. The cache key is the
config hash of the baseline. Legacy mode must still reproduce stored rows bit for bit. If today's runner recomputes the
baseline for each attack run, this change roughly halves compute; check this in S0 before relying on it.

### 3.4 Pre-specification enforcement
A pre-specification is frozen by a git tag (`prespec-S1`, ...). The analysis tool for a confirmatory stage
(`python -m tools.analyse S1`) refuses to run unless the tag exists, the tagged pre-specification file equals the working
copy, and the result files match the manifest. Deviations are listed in a `deviations` section of the stage report,
never silently applied.

### 3.5 Tests
- **Fast set** (target under 5 minutes): unit tests plus the golden regression cells (the 8 H1 cells of `experiments.verify_legacy`
  and at least 4 H2 cells per trigger mode, which must match stored rows bit for bit, and the same on each new layout once frozen). Run on every push.
- **Slow set** (the existing suite; it took 2,729 s for 178 tests on 2026-11-26): run before a stage and before release.
  Mark tests with a `slow` marker; the fast set excludes them.
- **Leakage test** for `rl/`: the observation builder cannot read the tamper log, attack name, mode or victim list; a test
  inspects the builder and runs it on an attacked and an unattacked run with the label fields removed.

### 3.6 Environment
`pyproject.toml` with the Python version (3.10 or newer), the package metadata, and pinned analysis dependencies in
`requirements-analysis.txt`. The RL dependencies are listed separately in `rl/requirements.txt` with exact versions.
The seed table of `journal_plan.md` section 7 is the single source for seed ranges; a test checks that no stage config
uses a seed range already used by an earlier study.

### 3.7 Data durability
- Archive `results/h2/` (about 60 MB, local only today) and `results/h1/` as one release asset or an archive such as
  Zenodo, with a checksum list in `results/README.md`. Do this first, before any new work.
- After each confirmatory stage, publish its result files the same way and add them to `MANIFEST.json`.

## 4. Paper infrastructure

- **No hand-typed numbers.** `python -m tools.paper_numbers` reads the stage report tables and writes
  `papers/journal/generated/numbers.tex` (macros such as `\ResLossSixRandom`) and `generated/tables/*.tex`. The paper
  text uses only these macros and tables. A CI step fails if a numeric literal in a results sentence is not a macro
  (a list of allowed constants, such as seed counts and tick counts, is kept in `papers/journal/allowed_numbers.txt`).
- **Claims register** (`papers/journal/claims.md`, one row per claim): claim text, macro or table, stage, result file,
  file hash, pre-specification section, status (confirmed, not confirmed, exploratory). `python -m tools.check_claims`
  fails if a claim has no evidence, if its result file hash no longer matches the manifest, or if an exploratory result
  is worded as confirmed. This replaces the manual `CLAIMS_CHECK.md` and `numcheck.py` practice of the earlier papers.
- **Figures.** `python -m tools.figures` rebuilds every figure from the result files and embeds the data hash in the
  figure metadata. Colour rules follow `analysis/plots.py`.
- **Description standard.** The simulator section follows the ODD protocol (Overview, Design concepts, Details), the
  usual structure for agent-based simulation papers. The existing limitations list maps onto its assumptions.
- **Reporting.** Pre-registered nulls stay in the paper. Exploratory results are labelled as exploratory in text, table
  captions and the claims register. A data and code availability statement points to the archived files and the tagged
  commit.
- **Overlap.** `papers/journal/OVERLAP_NOTE.md`, in the style of `papers/icicdc/OVERLAP_NOTE.md`, listing what is new
  against the AINA paper and the ICICDC paper.
- **Venue.** To be chosen after the S2 gate. Check scope, page limit and the overlap policy for extended conference
  papers before choosing; none of these was verified.

## 5. Tools (`tools/`)

| Command | Does |
|---|---|
| `python -m tools.layouts validate` | validate every layout JSON; print free-cell counts and the density-matched fleet sizes |
| `python -m tools.stage run S1 --workers 7` | run a stage from its config; resumable; writes rows and updates the manifest |
| `python -m tools.stage check S1` | integrity checks (missing or unexpected cells, NaN, collisions, collapsed baselines, bit-identical shared cells) |
| `python -m tools.analyse S1` | frozen-tag check, then tables and the stage report |
| `python -m tools.paper_numbers` | macros and tables for the paper |
| `python -m tools.check_claims` | claims register against manifest |
| `python -m tools.figures` | all figures |
| `python -m tools.archive` | write or verify the checksum manifest for a release |

The existing `experiments/` and `analysis/` modules stay and are called by these tools; the tools add orchestration, not
new science.

## 6. Work order and acceptance

| Step | Work | Done when |
|---|---|---|
| 0 | Archive H1 and H2 result files; add `pyproject.toml`, fast and slow test split, CI | archive checksums in `results/README.md`; fast set passes in CI |
| 1 | Layout JSONs and validator; density rule; shared-baseline cache; cell hashes and manifest | S0 acceptance criteria 1 to 7 met on L1, L2, L3 (and L4 if affordable); `docs/journal_speed.md` written |
| 2 | Stage configs J1 to J3, pre-specifications frozen and tagged | tags `prespec-S1`, `prespec-S2`, `prespec-S3` exist |
| 3 | Run S1, S2; gate review | stage reports; gate decision written in `prespec_S2_oracle.md` |
| 4 | Run S3; if the gate passes, build `rl/` and pilot | stage report; RL go/no-go written down |
| 5 | Paper tooling: macros, claims register, figures; write while runs finish | `tools.check_claims` passes on the draft |
| 6 | Internal review, venue choice, submission package | availability statement, archive, tagged commit |

## 7. Risks to the infrastructure

| Risk | Mitigation |
|---|---|
| Shared baselines change results | golden cells must still match bit for bit; shared-baseline rows compared to per-run baselines on a sample |
| Large maps too slow | speed gate in step 1; fall back to headline variants on L3, drop L4 |
| Station placement on a new layout biases the results | write the rule for placement in the layout JSON; report the layout choice as a design factor, not a fixed fact |
| Tooling grows larger than the science | keep tools thin; no tool without a use in a stage or in the paper |
| Archive is forgotten | step 0 and an `archive` check in the stage tool |
