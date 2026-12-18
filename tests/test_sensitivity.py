import json
import os
import tempfile
import unittest

from sim.evaluate import EvalParams
from experiments.h1_experiments import _bkey, build_design, cell_id, run_cell
from sim.rescore import has_series, rescore
from experiments.sensitivity import main as sens_main, spearman

SMALL = dict(n_robots=4, scope=0.5, duration=100, seed=0, ticks=500, start=200)


def cell(attack, mode, **kw):
    return dict(SMALL, attack=attack, mode=mode, **kw)


class RescoreTests(unittest.TestCase):
    def test_default_rescore_reproduces_stored_values(self):
        for a, m in (("comm_loss", "drop"), ("false_status", "phantom_idle"), ("actuation_stop", "random"),
                     ("manager_outage", None)):
            r = run_cell(cell(a, m))
            self.assertTrue(has_series(r), (a, m))
            out = rescore(r)
            self.assertAlmostEqual(out["score"], r["score"], places=9, msg=(a, m))
            self.assertEqual(out["recovery_time"], r["recovery_time"], (a, m))
            self.assertEqual(out["mttd"], r["mttd"], (a, m))

    def test_changing_choices_changes_score_monotonically(self):
        r = run_cell(cell("comm_loss", "drop"))
        strict = rescore(r, EvalParams(rto=60))["parts"]["recovery"]
        lenient = rescore(r, EvalParams(rto=600))["parts"]["recovery"]
        self.assertLessEqual(strict, lenient)                 # a longer RTO can only help P_recovery
        w_ops = {"ops": 1.0, "recovery": 0.0, "detect": 0.0, "safety": 0.0, "integrity": 0.0}
        self.assertAlmostEqual(rescore(r, weights=w_ops)["score"], 100 * rescore(r)["parts"]["ops"], places=9)


class FactorDesignTests(unittest.TestCase):
    def test_cfg_override_is_applied_and_gets_its_own_baseline(self):
        base = cell("comm_loss", "drop", cfg={}, factor="default", level=None)
        slow = cell("comm_loss", "drop", cfg={"latency": 3}, factor="latency", level=3)
        self.assertNotEqual(_bkey(base), _bkey(slow))
        self.assertNotEqual(cell_id(base), cell_id(slow))
        r = run_cell(slow)
        self.assertEqual(r["cell"]["cfg"], {"latency": 3})

    def test_sensitivity_design_is_consistent(self):
        d = build_design("sensitivity", None, 0)
        self.assertEqual(len({cell_id(c) for c in d}), len(d))
        defaults = {(c["attack"], c["mode"], c["n_robots"], c["seed"]) for c in d if c["factor"] == "default"}
        for c in d:      # every changed cell has a default counterpart to be paired with
            self.assertIn((c["attack"], c["mode"], c["n_robots"], c["seed"]), defaults)
        main = build_design("main", None, 0)
        self.assertNotIn("cfg", main[0])                      # main-batch ids unchanged by the new field


class SensitivityCliTests(unittest.TestCase):
    def test_spearman(self):
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [40, 30, 20, 10]), -1.0)

    def test_cli_runs_on_stored_rows(self):
        rows = [run_cell(cell(a, m)) for a, m in (("comm_loss", "drop"), ("false_status", "phantom_idle"),
                                                  ("actuation_stop", "random"), ("manager_outage", None))]
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
            path = f.name
        try:
            sens_main([path, "--draws", "20"])               # must not raise
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
