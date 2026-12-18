"""Detector ablation analysis (stage F): which attack-specific detector of C2 produces its benefit?

  python -m analysis.h2_ablation results/h2/h2_A.jsonl results/h2/h2_F.jsonl [--out docs/h2/h2_ablation.md]

Stage F removes one attack-specific detector (anomaly, deviation or stall) from C2 at a time; the recovery actions are
untouched. The analysis compares each ablated run with the full C2 run and with the C1 run of the same seed and size.

HYPOTHESES (fixed before stage F was run; the readings come from analysis.h2_extra, docs/h2/h2_extra_analyses.md section 4):
  Ha  drop: the benefit of C2 over C1 comes from the `anomaly` detector (tasks still executed after a reconnect), not from
      faster detection, because C1 and C2 first act at the same tick under drop.
  Hb  actuation_stop/random: the benefit comes from the `stall` detector (first action 8 ticks against 60).
  Hc  command_injection/reroute: removing `deviation` changes recovery little, because the attacker re-hijacks robots about
      as fast as C2 aborts them; removing it makes C2 detect less, not recover differently.
Primary outcome: orders lost against the paired no-attack run over the whole run (positive contribution = the detector
helps). Secondary: restore80 and the response-chain columns. The confirmatory family is the six tests
{Ha, Hb, Hc} x {8, 12 robots} on the primary outcome, exact two-sided sign test, Holm-corrected; every other number is
exploratory. A detector's contribution is not additive: it is measured with the other attack-specific detectors present.
"""
from __future__ import annotations

import argparse
import statistics as st
from pathlib import Path

from experiments.h2_experiments import ABLATE, CORE_ATTACKS
from analysis.h2_report import fmt_ci, holm, load, mean_str, restore, sign_test_p

HYPOTHESES = {("comm_loss", "drop"): "anomaly", ("actuation_stop", "random"): "stall",
              ("command_injection", "reroute"): "deviation"}
FIXED = {"trigger_mode", "drop_detectors"}


def lost(r: dict) -> int:
    return sum(r["base_series"]) - sum(r["series"])


def label(r: dict) -> str | None:
    cfg = r["cell"].get("cfg", {})
    if set(cfg) - FIXED:
        return None
    drop = cfg.get("drop_detectors", [])
    if cfg.get("trigger_mode") == "generic" and not drop:
        return "C1"
    if cfg.get("trigger_mode") == "ids":
        return "C2" if not drop else "C2-" + "+".join(sorted(drop))
    return None


def index(rows: list[dict]) -> dict:
    idx = {}
    for r in rows:
        lab = label(r)
        if lab is not None:
            idx[(lab, r["n_robots"], r["attack"], r["mode"], r["seed"])] = r
    return idx


def paired(idx: dict, a: str, b: str, n: int, atk: str, mode: str, f) -> list[float]:
    """f(a-run) - f(b-run) per seed (sorted by seed), over seeds present in both."""
    out = []
    for seed in sorted({k[4] for k in idx}):
        x, y = idx.get((a, n, atk, mode, seed)), idx.get((b, n, atk, mode, seed))
        if x is not None and y is not None:
            out.append(f(x) - f(y))
    return out


def tables(idx: dict) -> list[str]:
    out = []
    # confirmatory family
    fam, rows = [], []
    for (atk, mode), det in HYPOTHESES.items():
        for n in (8, 12):
            c = paired(idx, f"C2-{det}", "C2", n, atk, mode, lost)       # orders lost: ablated minus full (positive = detector helps)
            if c:
                fam.append(sign_test_p(c))
                rows.append((atk, mode, n, det, c))
    adj = holm(fam) if fam else []
    out += ["## 1. Confirmatory family: contribution of the hypothesised detector (orders lost, whole run)", "",
            "Contribution = orders lost with the detector removed minus orders lost with full C2, paired per seed (positive = "
            "the detector helps). Exact two-sided sign test, Holm over the six tests.", "",
            "| hypothesis | attack | robots | detector removed | pairs | contribution (orders) | p | p_Holm |", "|---|---|---|---|---|---|---|---|"]
    hname = {"anomaly": "Ha", "stall": "Hb", "deviation": "Hc"}
    for (atk, mode, n, det, c), p, pa in zip(rows, fam, adj):
        out.append(f"| {hname[det]} | {atk} / {mode} | {n} | {det} | {len(c)} | {fmt_ci(c)} | {p:.3f} | {pa:.3f} |")
    out.append("")
    # full tables, exploratory
    for n in (8, 12):
        out += [f"## 2. All ablations, {n} robots (exploratory)", "",
                "Contribution of the removed detector on orders lost (whole run) and on restore80; and what is left of the C2 "
                "benefit over C1 without it (same sign convention, positive = better than C1). Detection events per run by kind "
                "from the stored events.", "",
                "| attack | removed | pairs | contribution: orders lost | contribution: restore80 | ablated C2 over C1: orders lost | "
                "ablated C2 over C1: restore80 | full C2 over C1: orders lost | first action latency (ticks, runs with one) ablated / full C2 | "
                "unnecessary actions ablated / full |",
                "|" + "---|" * 10]
        for atk, mode in CORE_ATTACKS:
            for det in ABLATE:
                ab = f"C2-{det}"
                if not paired(idx, ab, "C2", n, atk, mode, lost):
                    continue
                cl = paired(idx, ab, "C2", n, atk, mode, lost)
                cr = paired(idx, ab, "C2", n, atk, mode, lambda r: restore(r)[0])
                vs_l = paired(idx, "C1", ab, n, atk, mode, lost)
                vs_r = paired(idx, "C1", ab, n, atk, mode, lambda r: restore(r)[0])
                full_l = paired(idx, "C1", "C2", n, atk, mode, lost)
                ra = [r for k, r in idx.items() if k[:4] == (ab, n, atk, mode)]
                rf = [r for k, r in idx.items() if k[:4] == ("C2", n, atk, mode)]

                def lat(rs):
                    v = [r["alert_stats"]["first_necessary_action_latency"] for r in rs
                         if r["alert_stats"]["first_necessary_action_latency"] is not None]
                    return f"{st.median(v):.0f} ({len(v)}/{len(rs)})" if v else f"n/a (0/{len(rs)})"
                out.append(f"| {atk} / {mode} | {det} | {len(cl)} | {fmt_ci(cl)} | {fmt_ci(cr)} | {fmt_ci(vs_l)} | "
                           f"{fmt_ci(vs_r)} | {fmt_ci(full_l)} | {lat(ra)} / {lat(rf)} | "
                           f"{mean_str([r['alert_stats']['actions_unnecessary'] for r in ra])} / "
                           f"{mean_str([r['alert_stats']['actions_unnecessary'] for r in rf])} |")
        out.append("")
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", default="docs/h2/h2_ablation.md")
    a = ap.parse_args(argv)
    seen, rows = set(), []
    for r in load(a.files):
        if r["id"] not in seen:
            seen.add(r["id"])
            rows.append(r)
    idx = index(rows)
    n_abl = sum(1 for k in idx if k[0].startswith("C2-"))
    lines = ["# H2 detector ablation (stage F)", "",
             f"Generated by `python -m analysis.h2_ablation` from {', '.join(Path(f).name for f in a.files)}: {len(rows)} unique runs, "
             f"{n_abl} of them ablated. The hypotheses and the confirmatory family were fixed before the stage was run "
             "(see the module docstring); the restoration rule is the primary rule of stage A.", ""]
    lines += tables(idx)
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {a.out}: {len(rows)} unique runs, {n_abl} ablated")


if __name__ == "__main__":
    main()
