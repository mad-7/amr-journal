"""Tests for drop_detectors (stage F, detector ablation) and analysis.h2_ablation."""
import unittest

from sim.attacks import ATTACKS
from sim.config import flow_config
from experiments.h1_experiments import cell_id, run_cell
from analysis.h2_ablation import label, main as ablation_main, tables, index
from experiments.h2_experiments import ABLATE, build, make_cell
from sim.simulation import Simulation


def run(**kw):
    cfg = flow_config(n_robots=8, n_ticks=500, seed=2, **kw)
    atk = ATTACKS["comm_loss"](100, 100, [0, 1, 2, 3], mode="drop", prob=1.0, seed=2)
    sim = Simulation(cfg, [atk])
    return sim, sim.run()


class DropDetectorsTests(unittest.TestCase):
    def test_default_removes_nothing(self):
        self.assertEqual(run(trigger_mode="ids")[1], run(trigger_mode="ids", drop_detectors=())[1])

    def test_removing_all_attack_specific_detectors_gives_generic_mode(self):
        a = run(trigger_mode="ids", drop_detectors=("anomaly", "deviation", "stall"))
        b = run(trigger_mode="generic")
        self.assertEqual(a[1], b[1])
        self.assertEqual([(x.t, x.kind, x.robot) for x in a[0].manager.alerts],
                         [(x.t, x.kind, x.robot) for x in b[0].manager.alerts])

    def test_a_removed_detector_never_raises(self):
        sim, _ = run(trigger_mode="ids", drop_detectors=("anomaly",))
        self.assertNotIn("anomaly", {a.kind for a in sim.manager.alerts})
        self.assertNotIn("anomaly", sim.manager.detectors)

    def test_only_attack_specific_kinds_can_be_dropped(self):
        for bad in ("offline", "noprogress", "nonsense"):
            with self.assertRaises(ValueError):
                Simulation(flow_config(n_robots=4, n_ticks=10, trigger_mode="ids", drop_detectors=(bad,)))


class StageFTests(unittest.TestCase):
    def test_design(self):
        cells = build("F", 20)
        self.assertEqual(len(cells), 2 * 4 * len(ABLATE) * 20)
        self.assertTrue(all(c["cfg"]["trigger_mode"] == "ids" and len(c["cfg"]["drop_detectors"]) == 1 for c in cells))
        self.assertEqual(len({cell_id(c) for c in cells}), len(cells))

    def test_not_in_other_stages(self):
        for stage in ("A", "B", "C", "D", "T", "R", "E", "all"):
            self.assertFalse(any("drop_detectors" in c["cfg"] for c in build(stage, 2)), stage)

    def test_neutral_value_is_left_out_of_the_cell(self):
        self.assertEqual(make_cell(8, "comm_loss", "drop", 0, "C2"), make_cell(8, "comm_loss", "drop", 0, "C2", drop_detectors=[]))


class AnalysisTests(unittest.TestCase):
    def test_labels_and_end_to_end_on_small_real_rows(self):
        cells = [make_cell(8, "comm_loss", "drop", s, c, ticks=500, start=100, duration=100, **kw)
                 for s in (0, 1, 2) for c, kw in (("C1", {}), ("C2", {}), ("C2", {"drop_detectors": ["anomaly"]}))]
        rows = [run_cell(c) for c in cells]
        self.assertEqual(sorted({label(r) for r in rows}), ["C1", "C2", "C2-anomaly"])
        idx = index(rows)
        text = "\n".join(tables(idx))
        self.assertIn("comm_loss / drop", text)
        self.assertIn("anomaly", text)


if __name__ == "__main__":
    unittest.main()
