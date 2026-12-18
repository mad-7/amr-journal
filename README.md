# Attack impact and detection value in warehouse AMR fleets (journal study)

In a warehouse fleet of autonomous mobile robots under cyberattack, how much of the damage comes from *what the attack
does*, how much from *what the fleet fails to notice*, and how much from *what the fleet can do once it notices*?

**Status:** plan and pre-specifications only; no journal run has been made. Start with `docs/journal/journal_plan.md`
and `docs/journal/infrastructure.md`.

The simulator and analysis code come from two earlier studies (attack impact, H1; value of attack-specific detection,
H2). Their results are **pilot evidence** used to choose the design: every number in the journal paper is to come from
a new run of one pre-specified protocol.

## Layout

| Folder | Contents |
|---|---|
| `sim/` | simulator library (standard library only) |
| `experiments/`, `analysis/` | runners and analyses of the pilot studies, the base for the journal runners |
| `tests/` | unit and pipeline tests |
| `data/benchmark/` | four MovingAI warehouse maps and their scenario files |
| `results/` | pilot run rows; see `results/README.md` |
| `docs/journal/` | plan, infrastructure, pre-specifications S0 to S3, literature review |
| `docs/h1/`, `docs/h2/`, `docs/literature/` | pilot plans and results, earlier related work |

## Quick start

Python 3.10 or newer. The simulator needs no third-party packages; figures need `pip install -r requirements-analysis.txt`.

```powershell
python -m experiments.verify_legacy results/h1/main_v3.jsonl
python -m unittest discover -s tests -t .
```

The tests can take a long time.

## References

The benchmark map is from MovingAI (Stern et al., 2019).

## License

No license has been chosen yet. Until one is added, all rights are reserved by the authors.
