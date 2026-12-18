# Results

Raw run rows, one JSON object per line. Files are never edited by hand; every one comes from a named command and
config, and runs are deterministic from `(config, seed)`.

| Folder | Contents | Tracked in git |
|---|---|---|
| `h1/` | Current H1 (AINA) results: `main_v3.jsonl` (300 paired runs), `sensitivity_v2.jsonl` (216), `baseline_blocking.jsonl`, `check_v3.jsonl` (48-cell smoke test). | yes |
| `h2/` | H2 stages A to H, the confirmatory run `h2_CONF.jsonl`, and the CUSUM fit `h2_cusum_fit.jsonl`. About 60 MB. Stage definitions: `experiments/h2_experiments.py` and `docs/h2/`. | **no (local only)** |
| `scratch/` | Throw-away output of quick tests. | no |

The H2 rows exist only on the machine that produced them. Before relying on them, put a copy somewhere durable (for
example a release asset or an archive such as Zenodo) and record its checksum here.

Seeds already used (do not reuse for new test cells): H1 main 0-4; H2 pilot 0-19; H2 confirmatory 20-59; H2 stage G
60-99; stage H 100-139; detector fit and check 1000-1019. Seeds reserved for the journal study are in
`docs/journal/journal_plan.md`.
