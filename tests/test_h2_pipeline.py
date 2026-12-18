"""WP5 tests: H2 designs, statistics helpers, and the report on synthetic rows (no long simulations)."""
import io
import json
import math
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from experiments import h2_experiments as E
from analysis import h2_report as R


# ------------------------------------------------------------------ synthetic rows
def synth(cond, seed, restore_gap, n=12, attack="actuation_stop", mode="random", cfg_extra=None, ticks=600,
          t0=250, dur=100):
    """A run whose throughput is 1 order per 2 ticks, zero from the attack start until `restore_gap` ticks after
    the attack end, and the reference run delivers throughout."""
    base = [1 if t % 2 == 0 else 0 for t in range(ticks)]
    series = [0 if t0 <= t < t0 + dur + restore_gap else base[t] for t in range(ticks)]
    cfg = {"trigger_mode": {"C1": "generic", "C2": "ids"}[cond]}
    cfg.update(cfg_extra or {})
    cell = dict(n_robots=n, attack=attack, mode=mode, scope=0.5, duration=dur, seed=seed, ticks=ticks, start=t0, cfg=cfg)
    r = dict(cell=cell, id=json.dumps(cell, sort_keys=True), n_robots=n, attack=attack, mode=mode, seed=seed,
             n_ticks=ticks, t_start=t0, duration=dur, series=series, base_series=base, tasks_completed_base=sum(base),
             tp_base=100.0, tp_ratio=sum(series) / sum(base), collisions=0, frozen_at_end=0, recovery_time=None,
             alert_stats={"first_tp_alert_latency": 8, "actions_unnecessary": 1, "alerts": 2,
                          "latency_robot_mean": 8.0, "robots_attacked": 4, "robots_detected": 3},
             base_alert_stats={"alerts": 0})
    return r


class StatsTests(unittest.TestCase):
    def test_sign_test(self):
        self.assertAlmostEqual(R.sign_test_p([1.0] * 10), 2 / 1024)
        self.assertEqual(R.sign_test_p([1, -1, 1, -1]), 1.0)
        self.assertEqual(R.sign_test_p([0, 0, 0]), 1.0)
        self.assertEqual(R.sign_test_p([]), 1.0)

    def test_holm(self):
        self.assertEqual(R.holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])
        self.assertEqual(R.holm([0.5]), [0.5])
        self.assertEqual(R.holm([0.4, 0.9]), [0.8, 0.9])

    def test_bootstrap_ci_is_seeded_and_brackets_the_mean(self):
        xs = [3.0, 5.0, 4.0, 6.0, 2.0, 8.0, 5.0, 4.0]
        a, b = R.bootstrap_ci(xs, 1), R.bootstrap_ci(xs, 1)
        self.assertEqual(a, b)
        m, lo, hi = a
        self.assertAlmostEqual(m, sum(xs) / len(xs))
        self.assertLess(lo, m)
        self.assertGreater(hi, m)
        self.assertEqual(R.bootstrap_ci([4.0] * 5), (4.0, 4.0, 4.0))

    def test_break_even_interpolates_and_reports_no_crossing(self):
        self.assertAlmostEqual(R.break_even([0, 10, 30, 60], [80, 60, 20, -40]), 40.0)
        self.assertIsNone(R.break_even([0, 10, 30], [80, 60, 20]))
        self.assertIsNone(R.break_even([0, 10, 30], [-5, -6, -7]))     # never positive: no crossing is claimed
        est, lo, hi, none = R.break_even_ci([0, 10, 30, 60], [[80 - 2 * x + e for x in (0, 10, 30, 60)] for e in range(-3, 4)])
        self.assertAlmostEqual(est, 40.0, places=0)
        self.assertLessEqual(lo, est)
        self.assertGreaterEqual(hi, est)

    def test_break_even_ci_when_nothing_crosses(self):
        est, lo, hi, none = R.break_even_ci([0, 10, 30], [[50, 40, 30]] * 6)
        self.assertIsNone(est)
        self.assertEqual((lo, hi, none), (None, None, 1.0))


class DesignTests(unittest.TestCase):
    def test_stage_sizes(self):
        self.assertEqual(len(E.build("A", 20)), 4 * 2 * 2 * 20)
        self.assertEqual(len(E.build("B", 20)), 2 * 4 * 20)
        self.assertEqual(len(E.build("C", 20)), 2 * 4 * 20)
        self.assertEqual(len(E.build("D", 20)), 2 * 2 * 3 * 20)
        self.assertEqual(len(E.build("T", 20)), 4 * 2 * 3 * 20)
        self.assertEqual(len(E.build("R", 20)), 2 * 2 * 2 * 3 * 20)

    def test_requeue_stage_shares_its_default_cells_with_stages_a_and_d(self):
        r = E.build("R", 20)
        ids_a = {E.cell_id(c) for c in E.build("A", 20)}
        ids_d = {E.cell_id(c) for c in E.build("D", 20)}
        shared = [c for c in r if E.cell_id(c) in ids_a or E.cell_id(c) in ids_d]
        # immediate requeue (the default) at loss 0 is stage A, at loss 0.1 it is stage D: 2 attacks x 2 conditions x 2 losses x 20
        self.assertEqual(len(shared), 2 * 2 * 2 * 20)
        self.assertTrue(all("unstarted_timeout" not in c["cfg"] for c in shared))
        self.assertEqual({c["cfg"]["unstarted_timeout"] for c in r if "unstarted_timeout" in c["cfg"]}, {30, 120})
        self.assertEqual({c["cfg"].get("packet_loss", 0.0) for c in r}, {0.0, 0.1})

    def test_timeout_stage_shares_its_default_cells_with_stage_a(self):
        a = {E.cell_id(c) for c in E.build("A", 20) if c["n_robots"] == 12}
        t = E.build("T", 20)
        shared = [c for c in t if E.cell_id(c) in a]
        self.assertEqual(len(shared), 4 * 2 * 20)                     # the 60-tick cells are stage A's 12-robot cells
        self.assertTrue(all("generic_timeout" not in c["cfg"] for c in shared))
        self.assertEqual({c["cfg"]["generic_timeout"] for c in t if "generic_timeout" in c["cfg"]}, {30, 120})
        # both conditions use the same timeout at each level
        for lv in (30, 120):
            for cond in ("generic", "ids"):
                self.assertTrue(any(c["cfg"].get("generic_timeout") == lv and c["cfg"]["trigger_mode"] == cond for c in t))

    def test_identical_cells_across_stages_are_run_once(self):
        total = sum(len(E.build(s, 20)) for s in "ABCDTR")
        allc = E.build("all", 20)
        self.assertLess(len(allc), total)
        ids = [json.dumps(c, sort_keys=True) for c in allc]
        self.assertEqual(len(ids), len(set(ids)))
        # latency 0 / fpr 0 / loss 0 of C2 at 12 robots are the stage A cells: no zero-valued knob in the cfg
        for c in allc:
            self.assertNotIn(0, [c["cfg"].get(k) for k in ("alert_delay",) if k in c["cfg"]])
            self.assertNotIn(0.0, [c["cfg"].get(k) for k in ("fpr", "packet_loss") if k in c["cfg"]])

    def test_conditions_map_to_trigger_modes_and_share_everything_else(self):
        c1, c2 = E.make_cell(8, "comm_loss", "drop", 3, "C1"), E.make_cell(8, "comm_loss", "drop", 3, "C2")
        self.assertEqual(c1["cfg"], {"trigger_mode": "generic"})
        self.assertEqual(c2["cfg"], {"trigger_mode": "ids"})
        self.assertEqual({k: v for k, v in c1.items() if k != "cfg"}, {k: v for k, v in c2.items() if k != "cfg"})

    def test_only_h2_result_files_can_be_written(self):
        E.check_out("results/h2/h2_A.jsonl")
        for bad in ("results/h1/main_v3.jsonl", "results/h2.json", "docs/h2_A.jsonl.bak", "results/other_h2_A.jsonl"):
            with self.assertRaises(SystemExit):
                E.check_out(bad)

    def test_estimate_and_baselines(self):
        cells = E.build("A", 20)
        self.assertEqual(len(E.baselines_needed(cells)), 2 * 2 * 20)     # sizes x conditions x seeds, shared by attacks
        self.assertGreater(E.estimate_seconds(cells), 0)


class ReportTests(unittest.TestCase):
    def rows(self, gap1=120, gap2=40, seeds=8):
        out = []
        for s in range(seeds):
            out += [synth("C1", s, gap1 + s % 3), synth("C2", s, gap2 + s % 3)]
        return out

    def test_benefit_has_the_right_sign(self):
        idx = {R.key(r): r for r in self.rows()}
        c1, c2 = ("C1", 12, "actuation_stop", "random") + R.NEUTRAL_K, ("C2", 12, "actuation_stop", "random") + R.NEUTRAL_K
        b = R.pairs(idx, c2, c1, "restore80")
        self.assertEqual(len(b), 8)
        self.assertTrue(all(x > 0 for x in b))                      # C2 restores faster: positive benefit
        self.assertTrue(all(x > 0 for x in R.pairs(idx, c2, c1, "last400")))
        rev = R.pairs(idx, c1, c2, "restore80")
        self.assertTrue(all(x < 0 for x in rev))

    def test_latency_cell_reports_mean_and_detected_share(self):
        rs = [synth("C1", s, 40) for s in range(3)]                  # each: mean latency 8, 3 of 4 robots detected
        self.assertEqual(R.lat_cell(rs), "8.0 (75%)")
        rs[0]["alert_stats"] = dict(rs[0]["alert_stats"], latency_robot_mean=None, robots_detected=0)
        self.assertEqual(R.lat_cell(rs), "8.0 (50%)")                # undetected robots only lower the share
        self.assertEqual(R.lat_cell([]), "n/a (n/a)")
        old = synth("C1", 0, 40)
        old["alert_stats"] = {"first_tp_alert_latency": 8, "actions_unnecessary": 0, "alerts": 0}   # row from before this metric
        self.assertEqual(R.lat_cell([old]), "n/a (n/a)")

    def test_censored_runs_are_counted_at_the_longest_wait(self):
        r = synth("C1", 0, 10**6)                                    # never restores
        v, cens = R.restore(r)
        self.assertTrue(cens)
        self.assertEqual(v, r["n_ticks"] - (r["t_start"] + r["duration"]))

    def test_stage_a_table_and_holm(self):
        idx = {R.key(r): r for r in self.rows()}
        lines, a_rows = R.stage_a(idx)
        text = "\n".join(lines)
        self.assertEqual(len(a_rows), 1)
        self.assertIn("actuation_stop", text)
        self.assertIn("p_Holm", text)

    def test_end_to_end_report_on_synthetic_files(self):
        rows = self.rows()
        rows += [synth("C2", s, 40 + 2 * d, cfg_extra={"alert_delay": d}) for s in range(8) for d in (10, 30, 60)]
        rows += [synth("C2", s, 40, cfg_extra={"fpr": f}) for s in range(8) for f in (1.0, 5.0, 20.0)]
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "h2_synth.jsonl"
            f.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                R.main([str(f), "--outdir", td, "--prefix", "t", "--no-figures"])
            md = (Path(td) / "t_results_tables.md").read_text(encoding="utf-8")
        self.assertIn("Stage A", md)
        self.assertIn("Stage B: alert latency", md)
        self.assertIn("Break-even", md)
        self.assertIn("DONE", buf.getvalue())
        self.assertNotIn("PROBLEM", buf.getvalue())

    def test_stage_t_table_and_figure_on_synthetic_rows(self):
        rows = self.rows(gap1=40, gap2=20)            # gaps small enough that runs restore (no censoring)
        for t, g1, g2 in ((30, 25, 20), (120, 100, 22)):
            for s in range(8):
                rows += [synth("C1", s, g1 + s % 3, cfg_extra={"generic_timeout": t}),
                         synth("C2", s, g2 + s % 3, cfg_extra={"generic_timeout": t})]
        idx = {R.key(r): r for r in rows}
        lines = "\n".join(R.stage_t(idx))
        self.assertIn("Stage T", lines)
        self.assertIn("| 30 |", lines)
        self.assertIn("| 60 |", lines)
        self.assertIn("| 120 |", lines)
        # C1 slower at 120 than at the default: its own change is negative (positive = faster)
        c1_120 = ("C1", 12, "actuation_stop", "random", 0, 0.0, 0.0, 120, None)
        ref = ("C1", 12, "actuation_stop", "random") + R.NEUTRAL_K
        self.assertTrue(all(x < 0 for x in R.pairs(idx, c1_120, ref, "restore80")))
        c1_30 = ("C1", 12, "actuation_stop", "random", 0, 0.0, 0.0, 30, None)
        self.assertTrue(all(x > 0 for x in R.pairs(idx, c1_30, ref, "restore80")))     # shorter timeout: C1 faster
        self.assertEqual(len(R.pairs(idx, c1_30, ref, "restore80")), 8)
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "h2_synth.jsonl"
            f.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                R.main([str(f), "--outdir", td, "--prefix", "t"])
            names = {p.name for p in (Path(td) / "figures").glob("*.png")}
            md = (Path(td) / "t_results_tables.md").read_text(encoding="utf-8")
        self.assertIn("t_sweep_timeout.png", names)
        self.assertIn("Stage T", md)
        self.assertIn("Stage A", md)                                   # timeout rows do not leak into stage A
        self.assertEqual(md.count("| actuation_stop | random | 12 |"), 1)

    def test_stage_r_table_on_synthetic_rows(self):
        rows = []
        for loss in (0.0, 0.1):
            for u, g1, g2 in ((None, 30, 20), (30, 60, 22), (120, 90, 24)):
                for s in range(8):
                    ex = {k: v for k, v in (("packet_loss", loss), ("unstarted_timeout", u)) if v}
                    c1, c2 = synth("C1", s, g1 + s % 3, cfg_extra=ex), synth("C2", s, g2 + s % 3, cfg_extra=ex)
                    for r in (c1, c2):
                        r["requeued"] = 5
                        r["tp_base"] = 100.0 - (0 if u is None else (10 if u == 30 else 25)) * (loss > 0)
                    rows += [c1, c2]
        idx = {R.key(r): r for r in rows}
        text = "\n".join(R.stage_r(idx))
        self.assertIn("Stage R", text)
        self.assertEqual(text.count("| immediate |"), 2)               # one row per loss level
        self.assertIn("| 0.1 | 120 |", text)
        # at loss 0.1 a delayed requeue makes C1 slower and its clean throughput lower: negative 'vs default'
        c1_30 = ("C1", 12, "actuation_stop", "random", 0, 0.0, 0.1, 60, 30)
        ref = ("C1", 12, "actuation_stop", "random", 0, 0.0, 0.1, 60, None)
        self.assertTrue(all(x < 0 for x in R.pairs(idx, c1_30, ref, "tp_base")))
        self.assertTrue(all(x < 0 for x in R.pairs(idx, c1_30, ref, "last400")))
        # stage A does not pick up the loss or unstarted rows
        lines, a_rows = R.stage_a(idx)
        self.assertEqual(len(a_rows), 1)

    def test_integrity_flags_duplicates_short_series_and_missing_coverage(self):
        rows = self.rows(seeds=2)
        bad = rows + [rows[0]]                                        # duplicate id
        bad[1] = dict(bad[1], series=bad[1]["series"][:-5])           # short series
        buf = io.StringIO()
        with redirect_stdout(buf):
            ok = R.check_integrity(bad, "smoke", 2)
        self.assertFalse(ok)
        out = buf.getvalue()
        self.assertIn("duplicate ids", out)
        self.assertIn("missing", out)

    def test_collapsed_baseline_is_flagged_not_dropped(self):
        rows = self.rows(seeds=5)
        rows[0] = dict(rows[0], tp_base=10.0)
        with redirect_stdout(io.StringIO()):
            flagged = R.baseline_health(rows)
        self.assertEqual(len(flagged), 1)
        self.assertEqual(len(rows), 10)                               # nothing removed

    def test_inconsistent_paired_baselines_are_reported(self):
        rows = self.rows(seeds=2)
        rows[2] = dict(rows[2], base_series=[0] * rows[2]["n_ticks"], tasks_completed_base=0)
        # rows[2] and rows[0] share a configuration only when cond matches: rows[0],rows[2] are both C1 seed 0/1
        a, b = synth("C1", 0, 100), synth("C1", 0, 100, attack="comm_loss", mode="drop")
        b = dict(b, base_series=[0] * b["n_ticks"], tasks_completed_base=0)
        buf = io.StringIO()
        with redirect_stdout(buf):
            ok = R.check_integrity([a, b], None, 0)
        self.assertFalse(ok)
        self.assertIn("inconsistent", buf.getvalue())

    def test_figures_run_on_synthetic_rows(self):
        rows = self.rows()
        rows += [synth("C2", s, 40 + 2 * d, cfg_extra={"alert_delay": d}) for s in range(8) for d in (10, 30, 60)]
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "h2_synth.jsonl"
            f.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                R.main([str(f), "--outdir", td, "--prefix", "t"])
            names = {p.name for p in (Path(td) / "figures").glob("*.png")}
        self.assertIn("t_stageA_benefit.png", names)
        self.assertIn("t_sweep_latency.png", names)
        self.assertTrue(all(math.isfinite(x) for x in [1.0]))


if __name__ == "__main__":
    unittest.main()
