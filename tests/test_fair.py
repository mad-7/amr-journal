"""Tests for stage H: the stallonly mode, the design and the analysis (docs/h2/h2_fairbaseline_plan.md)."""
import random
import unittest

from sim.alerts import TRIGGER_MODES
from sim.attacks import ATTACKS
from sim.config import flow_config
from experiments.h1_experiments import cell_id
from experiments.h2_experiments import FIRST_H_SEED, GEN_T, STALL_T, build
from analysis.h2_fair import index, label, primary, reading
from sim.simulation import Simulation


def sim(**kw):
    cfg = flow_config(n_robots=8, n_ticks=450, seed=3, **kw)
    atk = ATTACKS["actuation_stop"](100, 150, [0, 1, 2, 3], mode="random", prob=1.0, seed=3, period=20, n_victims=1)
    s = Simulation(cfg, [atk])
    return s, s.run()


class ModeTests(unittest.TestCase):
    def test_definition(self):
        self.assertEqual(TRIGGER_MODES["stallonly"], frozenset({"offline", "noprogress", "stall"}))

    def test_stallonly_equals_c2_without_anomaly_and_deviation(self):
        a, ra = sim(trigger_mode="stallonly")
        b, rb = sim(trigger_mode="ids", drop_detectors=("anomaly", "deviation"))
        self.assertEqual(ra, rb)
        self.assertEqual([(x.t, x.kind, x.robot) for x in a.manager.alerts], [(x.t, x.kind, x.robot) for x in b.manager.alerts])

    def test_shorter_persistence_alerts_earlier(self):
        def first_stall(ticks):
            s, _ = sim(trigger_mode="stallonly", stall_ticks=ticks)
            return min(a.t for a in s.manager.alerts if a.kind == "stall")
        self.assertLess(first_stall(2), first_stall(8))


class DesignTests(unittest.TestCase):
    def test_cells(self):
        cells = build("H", 40)
        self.assertEqual(len(cells), 960)
        self.assertEqual(len({cell_id(c) for c in cells}), 960)
        self.assertEqual({c["seed"] for c in cells}, set(range(FIRST_H_SEED, FIRST_H_SEED + 40)))
        rnd = [c for c in cells if c["attack"] == "actuation_stop"]
        drp = [c for c in cells if c["attack"] == "comm_loss"]
        self.assertEqual(len(rnd), 9 * 2 * 40)
        self.assertEqual(len(drp), 3 * 2 * 40)
        self.assertEqual({c["cfg"].get("stall_ticks", 8) for c in rnd if c["cfg"]["trigger_mode"] == "stallonly"}, set(STALL_T))
        self.assertEqual({c["cfg"]["generic_timeout"] for c in rnd if "generic_timeout" in c["cfg"]}, set(GEN_T))

    def test_not_in_other_stages(self):
        for stage in ("A", "B", "C", "D", "T", "R", "E", "F", "G", "CONF", "all"):
            self.assertFalse(any(c["cfg"].get("trigger_mode") == "stallonly" for c in build(stage, 2)), stage)


def row(lost_value, cfg, n=8, seed=100, atk="actuation_stop", mode="random"):
    return {"cell": {"cfg": cfg}, "n_robots": n, "attack": atk, "mode": mode, "seed": seed,
            "base_series": [lost_value] + [0] * 9, "series": [0] * 10}


class AnalysisTests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(label(row(1, {"trigger_mode": "generic"})), "C1")
        self.assertEqual(label(row(1, {"trigger_mode": "generic", "generic_timeout": 8})), "C1g-8")
        self.assertEqual(label(row(1, {"trigger_mode": "ids"})), "C2")
        self.assertEqual(label(row(1, {"trigger_mode": "stallonly"})), "C1s-8")
        self.assertEqual(label(row(1, {"trigger_mode": "stallonly", "stall_ticks": 2})), "C1s-2")

    def test_primary_and_reading_when_the_stall_rule_matches_c2(self):
        rng = random.Random(0)
        rows = []
        for n in (8, 12):
            for seed in range(100, 140):
                base = rng.randrange(5)
                rows.append(row(base + 4 + rng.randrange(3), {"trigger_mode": "generic"}, n, seed))    # C1 loses 4 to 6 more
                rows.append(row(base, {"trigger_mode": "ids"}, n, seed))
                rows.append(row(base, {"trigger_mode": "stallonly"}, n, seed))
        idx = index(rows)
        text, res = primary(idx)
        self.assertEqual("\n".join(text).count("| confirmed |"), 4)
        self.assertIn("**Reading: reproduces.**", "\n".join(reading(idx, res)))

    def test_reading_when_the_stall_rule_does_not_help(self):
        rng = random.Random(1)
        rows = []
        for n in (8, 12):
            for seed in range(100, 140):
                base = rng.randrange(5)
                lost_c1 = base + 4 + rng.randrange(3)
                rows.append(row(lost_c1, {"trigger_mode": "generic"}, n, seed))
                rows.append(row(base, {"trigger_mode": "ids"}, n, seed))
                rows.append(row(lost_c1, {"trigger_mode": "stallonly"}, n, seed))                    # no benefit
        idx = index(rows)
        text, res = primary(idx)
        self.assertIn("**Reading: not shown to reproduce.**", "\n".join(reading(idx, res)))


if __name__ == "__main__":
    unittest.main()
