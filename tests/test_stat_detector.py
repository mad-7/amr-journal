"""Tests for the statistical detector of trigger_mode "stat" (C2b, H2 plan WP6) and stage E."""
import unittest

from sim.alerts import TRIGGER_MODES
from sim.attacks import ATTACKS
from sim.config import flow_config
from experiments.h2_experiments import build
from sim.simulation import Simulation
from experiments.stat_detector import BUDGET, fit, replay


class ReplayTests(unittest.TestCase):
    def test_no_alert_when_progress_is_normal(self):
        log = [(0, t, 1) for t in range(500)]
        self.assertEqual(replay(log, mu=0.9, k=0.45, h=5), 0)

    def test_alert_when_the_robot_makes_no_progress(self):
        log = [(0, t, 0) for t in range(100)]
        # increment per tick is mu - k = 0.45, so s exceeds h = 5 after 12 ticks, then restarts from 0
        self.assertEqual(replay(log, mu=0.9, k=0.45, h=5), 8)

    def test_moving_away_is_detected_faster(self):
        log = [(0, t, -1) for t in range(10)]
        self.assertGreaterEqual(replay(log, mu=0.9, k=0.45, h=5), 1)    # 1.45 per tick: 4 ticks

    def test_marker_starts_a_new_episode(self):
        log = [(0, t, 0) for t in range(10)] + [(0, 10, None)] + [(0, t, 0) for t in range(11, 21)]
        self.assertEqual(replay(log, mu=0.9, k=0.45, h=5), 0)          # 10 ticks at 0.45 = 4.5 < 5, twice

    def test_robots_are_independent(self):
        log = [(r, t, 0) for t in range(8) for r in range(3)]
        self.assertEqual(replay(log, mu=0.9, k=0.45, h=5), 0)          # 8 * 0.45 = 3.6 each, not 10.8 pooled


class FitTests(unittest.TestCase):
    def test_fit_meets_the_clean_budget_and_uses_no_labels(self):
        # three clean-looking runs: mostly progress 1, short waits of 0
        log = []
        for rid in range(4):
            log.append((rid, 0, None))
            for t in range(1, 1500):
                log.append((rid, t, 0 if t % 25 < 3 else 1))
        train = [{"n": 8, "seed": 0, "log": log, "robot_ticks": 8 * 1500, "generic_alerts": 0}]
        p = fit(train)
        self.assertAlmostEqual(p["k"], p["mu"] / 2)
        alerts = replay(log, p["mu"], p["k"], p["h"])
        self.assertLessEqual(1000.0 * alerts / train[0]["robot_ticks"], BUDGET)


class ModeTests(unittest.TestCase):
    def test_mode_definition(self):
        self.assertEqual(TRIGGER_MODES["stat"], frozenset({"offline", "noprogress", "cusum"}))
        for mode in ("legacy", "generic", "ids"):
            self.assertNotIn("cusum", TRIGGER_MODES[mode])

    def test_recording_changes_no_behaviour(self):
        a = Simulation(flow_config(n_robots=8, n_ticks=500, seed=3, trigger_mode="generic")).run()
        b = Simulation(flow_config(n_robots=8, n_ticks=500, seed=3, trigger_mode="generic", cusum_record=True)).run()
        self.assertEqual(a, b)

    def test_clean_run_is_safe(self):
        r = Simulation(flow_config(n_robots=8, n_ticks=800, seed=5, trigger_mode="stat")).run()
        self.assertEqual(r["collisions"], 0)

    def test_it_raises_cusum_alerts_under_attack_and_no_rule_based_ones(self):
        cfg = flow_config(n_robots=8, n_ticks=800, seed=0, trigger_mode="stat")
        atk = ATTACKS["command_injection"](200, 150, [0, 1, 2, 3], mode="reroute", prob=1.0, seed=0, period=1)
        sim = Simulation(cfg, [atk])
        r = sim.run()
        kinds = {a.kind for a in sim.manager.alerts}
        self.assertIn("cusum", kinds)
        self.assertFalse(kinds & {"anomaly", "deviation", "stall"})
        self.assertEqual(r["collisions"], 0)


class StageETests(unittest.TestCase):
    def test_design(self):
        cells = build("E", 20)
        self.assertEqual(len(cells), 80)
        self.assertTrue(all(c["cfg"]["trigger_mode"] == "stat" for c in cells))
        self.assertEqual({(c["attack"], c["mode"]) for c in cells},
                         {("command_injection", "reroute"), ("actuation_stop", "random")})

    def test_other_stages_do_not_contain_c2b(self):
        for stage in ("A", "B", "C", "D", "T", "R"):
            self.assertFalse(any(c["cfg"].get("trigger_mode") == "stat" for c in build(stage, 2)), stage)


if __name__ == "__main__":
    unittest.main()
