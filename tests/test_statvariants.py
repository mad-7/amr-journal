"""Tests for stage G: the stall-signal CUSUM (C2s), the recovery-action option and the analysis (docs/h2/h2_statvariants_plan.md)."""
import random
import unittest

from sim.alerts import TRIGGER_MODES
from sim.attacks import ATTACKS
from sim.config import flow_config
from experiments.h2_experiments import ACTIONS, FIRST_G_SEED, build
from analysis.h2_statvar import label, primary, index
from sim.simulation import Simulation
from experiments.stat_detector import replay_intent


def sim(**kw):
    cfg = flow_config(n_robots=8, n_ticks=450, seed=3, **kw)
    atk = ATTACKS["actuation_stop"](100, 150, [0, 1, 2, 3], mode="random", prob=1.0, seed=3, period=20, n_victims=1)
    s = Simulation(cfg, [atk])
    return s, s.run()


class ReplayIntentTests(unittest.TestCase):
    def test_no_alert_without_stall_ticks(self):
        self.assertEqual(replay_intent([(0, t, 0) for t in range(200)], 0.5, 10), 0)

    def test_constant_stall_signal_alerts_at_the_expected_rate(self):
        # +0.5 per tick: s exceeds 10 after 21 ticks, then restarts
        self.assertEqual(replay_intent([(0, t, 1) for t in range(63)], 0.5, 10), 3)

    def test_marker_and_robot_independence(self):
        log = [(0, t, 1) for t in range(15)] + [(0, 15, None)] + [(0, t, 1) for t in range(16, 31)]
        self.assertEqual(replay_intent(log, 0.5, 10), 0)               # two stretches of 15 ticks: 7.5 each
        self.assertEqual(replay_intent([(r, t, 1) for t in range(15) for r in range(3)], 0.5, 10), 0)


class ModeTests(unittest.TestCase):
    def test_definition(self):
        self.assertEqual(TRIGGER_MODES["stati"], frozenset({"offline", "noprogress", "intent"}))
        self.assertEqual(TRIGGER_MODES["stat"], frozenset({"offline", "noprogress", "cusum"}))

    def test_invalid_action_is_refused(self):
        with self.assertRaises(ValueError):
            Simulation(flow_config(n_robots=4, n_ticks=10, trigger_mode="stati", cusum_action="nonsense"))

    def test_default_action_is_requeue(self):
        self.assertEqual(sim(trigger_mode="stat")[1], sim(trigger_mode="stat", cusum_action="requeue")[1])

    def test_intent_alerts_under_the_random_stop_and_no_rule_based_alerts(self):
        s, r = sim(trigger_mode="stati", cusum_action="both", intent_h=4.0)
        kinds = {a.kind for a in s.manager.alerts}
        self.assertIn("intent", kinds)
        self.assertFalse(kinds & {"anomaly", "deviation", "stall", "cusum"})
        self.assertEqual(r["collisions"], 0)
        self.assertIn("intent", {a.kind for a in s.manager.actions})     # the alert was acted on


class StageGTests(unittest.TestCase):
    def test_design(self):
        cells = build("G", 40)
        self.assertEqual(len(cells), 8 * 2 * 2 * 40)
        self.assertEqual({c["seed"] for c in cells}, set(range(FIRST_G_SEED, FIRST_G_SEED + 40)))
        self.assertGreaterEqual(FIRST_G_SEED, 60)
        modes = {(c["cfg"]["trigger_mode"], c["cfg"].get("cusum_action", "requeue")) for c in cells}
        self.assertEqual(modes, {("generic", "requeue"), ("ids", "requeue")}
                         | {(m, a) for m in ("stat", "stati") for a in ACTIONS})

    def test_not_part_of_other_stages(self):
        for stage in ("A", "B", "C", "D", "T", "R", "E", "F", "CONF", "all"):
            self.assertFalse(any(c["cfg"].get("trigger_mode") == "stati" for c in build(stage, 2)), stage)


def row(lost_value: int, trigger: str, action: str, n=8, atk="actuation_stop", mode="random", seed=60) -> dict:
    cfg = {"trigger_mode": trigger}
    if action != "requeue":
        cfg["cusum_action"] = action
    return {"cell": {"cfg": cfg}, "n_robots": n, "attack": atk, "mode": mode, "seed": seed,
            "base_series": [lost_value] + [0] * 9, "series": [0] * 10}


class AnalysisTests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(label(row(1, "generic", "requeue")), "C1")
        self.assertEqual(label(row(1, "ids", "requeue")), "C2")
        self.assertEqual(label(row(1, "stat", "both")), "C2b-both")
        self.assertEqual(label(row(1, "stati", "rescue")), "C2s-rescue")

    def test_primary_family_has_eight_tests_and_uses_c1_minus_variant(self):
        rng = random.Random(0)
        rows = []
        for n in (8, 12):
            for atk, mode in (("actuation_stop", "random"), ("command_injection", "reroute")):
                for seed in range(60, 100):
                    base = rng.randrange(5)
                    rows.append(row(base + 3 + rng.randrange(3), "generic", "requeue", n, atk, mode, seed))
                    for trig in ("stat", "stati"):
                        rows.append(row(base, trig, "both", n, atk, mode, seed))
        text = "\n".join(primary(index(rows)))
        self.assertEqual(text.count("| confirmed |"), 8)
        self.assertNotIn("not confirmed", text)


if __name__ == "__main__":
    unittest.main()
