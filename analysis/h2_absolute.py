"""Absolute orders, relative effect sizes and a Holm sensitivity for the confirmatory run (stored rows only, no new simulation).

  python -m analysis.h2_absolute results/h2/h2_CONF.jsonl [--g results/h2/h2_G.jsonl] [--out docs/h2/h2_absolute.md]

Added after an independent review of the paper draft. Everything here is descriptive or a sensitivity analysis of results that
were pre-specified in docs/h2/h2_confirmatory_plan.md; it changes no verdict.

1. Orders completed over the whole run (ticks 0 to 1,499) in the attacked run and in the paired no-attack reference run of the
   same configuration, and the orders lost, for C1 and C2.
2. The confirmatory effect of family 1 (C2 against C1) in orders, as a share of C1's reference orders and as a share of C1's
   orders lost. The interval ends are scaled by the same constants.
3. Holm correction over all eight confirmatory tests as one family (the plan used two families of four), next to the plan's
   adjusted p-values.
4. With --g: C2 against C1 on the stage G seeds (60 to 99), a second replication that was not pre-specified as one (exploratory).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from analysis.h2_conf import FAMILY1, FAMILY2, family, flip_p, verdict
from analysis.h2_report import fmt_ci, bootstrap_ci, holm, load
from analysis.h2_ablation import index, lost, paired

SIZES = (8, 12)
ATTACKS = [("comm_loss", "drop"), ("false_status", "phantom_busy"), ("command_injection", "reroute"),
           ("actuation_stop", "random")]


def completed(r: dict) -> int:
    return sum(r["series"])


def reference(r: dict) -> int:
    return sum(r["base_series"])


def mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else float("nan")


def runs(idx: dict, lab: str, n: int, atk: str, mode: str) -> list:
    return [r for k, r in idx.items() if k[:4] == (lab, n, atk, mode)]


def absolute_table(idx: dict) -> list[str]:
    out = ["## 1. Orders completed and lost per run (whole run)", "",
           "Mean over the runs of each cell. Reference = orders completed in the paired no-attack run of the same configuration "
           "(its own detector set), so it differs slightly between C1 and C2. Lost = reference minus attacked (mean of the per-run "
           "difference). Relative = lost as a percentage of the reference.", "",
           "| attack | robots | cond | runs | reference orders | attacked-run orders | orders lost | relative loss |", "|---|---|---|---|---|---|---|---|"]
    for atk, mode in ATTACKS:
        for n in SIZES:
            for lab in ("C1", "C2"):
                rs = runs(idx, lab, n, atk, mode)
                if not rs:
                    continue
                ref, att, ls = mean([reference(r) for r in rs]), mean([completed(r) for r in rs]), mean([lost(r) for r in rs])
                out.append(f"| {atk} / {mode} | {n} | {lab} | {len(rs)} | {ref:.1f} | {att:.1f} | {ls:.1f} | {100 * ls / ref:.1f}% |")
    return out + [""]


def relative_table(idx: dict) -> list[str]:
    out = ["## 2. Family 1 effects as shares of the reference orders and of the orders lost under C1", "",
           "Effect = orders lost under C1 minus under C2 (positive = C2 better), paired per seed. 'Of reference' divides the effect and "
           "the ends of its 95% bootstrap interval by the mean reference orders of C1 in the cell; 'of C1's loss' divides by C1's mean "
           "orders lost.", "",
           "| attack | robots | effect, orders | C1 reference orders | C1 orders lost | effect, % of reference | effect, % of C1's loss |", "|---|---|---|---|---|---|---|"]
    for atk, mode in FAMILY1:
        for n in SIZES:
            d = paired(idx, "C1", "C2", n, atk, mode, lost)
            rs = runs(idx, "C1", n, atk, mode)
            ref, ls = mean([reference(r) for r in rs]), mean([lost(r) for r in rs])
            m, lo, hi = bootstrap_ci(d)
            out.append(f"| {atk} / {mode} | {n} | {fmt_ci(d)} | {ref:.1f} | {ls:.1f} | "
                       f"{100 * m / ref:+.2f}% [{100 * lo / ref:+.2f}%, {100 * hi / ref:+.2f}%] | "
                       f"{100 * m / ls:+.0f}% [{100 * lo / ls:+.0f}%, {100 * hi / ls:+.0f}%] |")
    return out + [""]


def holm_table(idx: dict) -> list[str]:
    rows = []
    for fam_name, items in (("claim 1, C2 against C1", FAMILY1), ("claim 2, matched detector removed", FAMILY2)):
        for r in family(idx, items, None):
            it, n, d, p, p_fam, _pil = r
            name = f"{it[0]} / {it[1]}" + (f", {it[2]} removed" if len(it) == 3 else "")
            rows.append((fam_name, name, n, d, p, p_fam))
    adj = holm([r[4] for r in rows])
    out = ["## 3. Holm over all eight confirmatory tests as one family (sensitivity)", "",
           "The plan used two families of four (Holm within each). This table applies Holm to the same eight p-values as one family. "
           "The verdicts of the plan are unchanged; this shows how many would survive the stricter correction.", "",
           "| family in the plan | comparison | robots | effect [95% CI] | p | p_Holm, plan (family of 4) | p_Holm, one family of 8 | verdict in the plan | verdict, one family |",
           "|---|---|---|---|---|---|---|---|---|"]
    n_plan = n_one = 0
    for (fam, name, n, d, p, p4), p8 in zip(rows, adj):
        v4, v8 = verdict(mean(d), p4), verdict(mean(d), p8)
        n_plan += v4 == "confirmed"
        n_one += v8 == "confirmed"
        out.append(f"| {fam} | {name} | {n} | {fmt_ci(d)} | {p:.4f} | {p4:.4f} | {p8:.4f} | {v4} | {v8} |")
    out += ["", f"Confirmed in the plan: {n_plan} of 8. Confirmed with one family of eight: {n_one} of 8.", ""]
    return out


def stage_g_table(idx: dict) -> list[str]:
    out = ["## 4. C2 against C1 on the stage G seeds (second replication, not pre-specified as one; exploratory)", "",
           "Orders lost under C1 minus under C2, paired per seed, 40 pairs per row; sign-flip randomization test, unadjusted.", "",
           "| attack | robots | pairs | effect [95% CI] | p |", "|---|---|---|---|---|"]
    for atk, mode in (("actuation_stop", "random"), ("command_injection", "reroute")):
        for n in SIZES:
            d = paired(idx, "C1", "C2", n, atk, mode, lost)
            if d:
                out.append(f"| {atk} / {mode} | {n} | {len(d)} | {fmt_ci(d)} | {flip_p(d):.4f} |")
    return out + [""]


def attacked_table(idx: dict) -> list[str]:
    out = ["## 5. Absolute attacked-run orders for the confirmatory comparisons", "",
           "Added after an independent review: the orders completed under attack, as a difference that does not depend on the reference run. "
           "Claim 1: attacked-run orders under C2 minus under C1 (positive = C2 completes more). Claim 2: attacked-run orders under full C2 minus under "
           "C2 without the matched detector (positive = the detector helps). The effect on orders lost (first column) differs from this only by "
           "the difference of the reference runs.", "",
           "| comparison | robots | effect on orders lost [95% CI] | difference of attacked-run orders [95% CI] | difference of reference orders (mean) |",
           "|---|---|---|---|---|"]
    for fam_name, items in (("claim 1, C2 against C1", FAMILY1), ("claim 2, matched detector removed", FAMILY2)):
        for it in items:
            for n in SIZES:
                atk, mode = it[0], it[1]
                a, b = ("C2", "C1") if len(it) == 2 else ("C2", f"C2-{it[2]}")
                name = f"{atk} / {mode}" + (f", {it[2]} removed" if len(it) == 3 else "")
                lo = paired(idx, b, a, n, atk, mode, lost)                              # orders lost under b minus under a
                ab = paired(idx, a, b, n, atk, mode, completed)                         # attacked-run orders under a minus under b
                rf = paired(idx, a, b, n, atk, mode, reference)
                if lo:
                    out.append(f"| {fam_name}: {name} | {n} | {fmt_ci(lo)} | {fmt_ci(ab)} | {mean(rf):+.2f} |")
    return out + [""]


def mde_table(idx: dict) -> list[str]:
    out = ["## 6. Precision and detectable effect (C2 against C1 on orders lost, all four attacks)", "",
           "Per comparison: the number of pairs, the standard deviation of the paired differences, the standard error, the upper end of the 95% bootstrap "
           "interval of the effect (benefits larger than this are excluded at that confidence), and an approximate minimum detectable effect at 80% power "
           "and two-sided alpha 0.05 (2.8 standard errors, normal approximation; not a pre-specified margin). Orders per run and as a share of the C1 reference orders.", "",
           "| attack | robots | pairs | sd of differences | standard error | upper end of 95% interval | minimum detectable effect | as % of reference orders |",
           "|---|---|---|---|---|---|---|---|"]
    for atk, mode in ATTACKS:
        for n in SIZES:
            d = paired(idx, "C1", "C2", n, atk, mode, lost)
            if len(d) < 3:
                continue
            m = mean(d)
            sd = (sum((x - m) ** 2 for x in d) / (len(d) - 1)) ** 0.5
            se = sd / len(d) ** 0.5
            _, _, hi = bootstrap_ci(d)
            ref = mean([reference(r) for r in runs(idx, "C1", n, atk, mode)])
            out.append(f"| {atk} / {mode} | {n} | {len(d)} | {sd:.2f} | {se:.2f} | {hi:+.1f} | {2.8 * se:.1f} | {100 * 2.8 * se / ref:.1f}% |")
    return out + [""]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("conf")
    ap.add_argument("--g", default=None)
    ap.add_argument("--out", default="docs/h2/h2_absolute.md")
    a = ap.parse_args(argv)
    idx = index(load([a.conf]))
    lines = ["# H2 absolute orders, relative effects and Holm sensitivity (confirmatory run)", "",
             f"Generated by `python -m analysis.h2_absolute` from {Path(a.conf).name}"
             + (f" and {Path(a.g).name}" if a.g else "") + ". Stored rows only; descriptive and sensitivity analyses of pre-specified results.", ""]
    lines += absolute_table(idx) + relative_table(idx) + holm_table(idx)
    if a.g:
        from analysis.h2_statvar import index as g_index
        lines += stage_g_table(g_index(load([a.g])))
    lines += attacked_table(idx) + mde_table(idx)
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
