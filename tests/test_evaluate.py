import unittest

from sim.attacks import CommandInjection, CommLoss
from sim.config import flow_config
from sim.evaluate import EvalParams, detection_time, evaluate, recovery_time, rolling, run_baseline
from sim.simulation import Simulation


class PureFunctionTests(unittest.TestCase):
    def test_rolling(self):
        self.assertEqual(rolling([1, 1, 1, 1], 2), [1, 2, 2, 2])

    def test_detection_time(self):
        ev = [(5, "requeue", 0), (130, "offline", 1), (150, "anomaly", 2)]
        self.assertEqual(detection_time(ev, 100, 400), 30)       # 'requeue' is not a detection
        self.assertIsNone(detection_time(ev, 200, 400))

    def test_recovery_time(self):
        p = EvalParams(recovery_window=10, recovery_thresh=0.8, sustain=10)
        base = [1] * 300
        self.assertEqual(recovery_time(base, base, 100, 150, p), 0)          # never degraded
        att = [1] * 100 + [0] * 50 + [1] * 150                               # outage 100-150
        r = recovery_time(att, base, 100, 150, p)
        self.assertTrue(0 < r <= 20, r)
        self.assertIsNone(recovery_time([1] * 100 + [0] * 200, base, 100, 150, p))  # never recovers


class FlowModelTests(unittest.TestCase):
    def test_flow_baseline_runs_without_collisions(self):
        r = Simulation(flow_config(n_robots=8, n_ticks=300)).run()
        self.assertEqual(r["collisions"], 0)
        self.assertGreater(r["tasks_completed"], 0)

    def test_congestion_saturates_throughput(self):
        tp = {n: Simulation(flow_config(n_robots=n, n_ticks=800, warmup_ticks=0)).run()["throughput_per_hour"]
              for n in (4, 16)}
        self.assertGreater(tp[16], tp[4])
        self.assertLess(tp[16], 4 * tp[4])        # sub-linear: robots interfere


class EvaluateTests(unittest.TestCase):
    def test_paired_evaluation_fields(self):
        cfg = flow_config(n_robots=8, n_ticks=700, warmup_ticks=0)
        base = run_baseline(cfg)
        r = evaluate(cfg, CommLoss(200, 100, [0, 1, 2, 3]), EvalParams(rto=150), baseline=base)
        self.assertTrue(0 <= r["score"] <= 100)
        self.assertIsNotNone(r["mttd"])                       # watchdog sees the silent robots
        self.assertIn("detect", r["parts"])

    def test_reroute_is_detected_by_route_monitor(self):
        cfg = flow_config(n_robots=12, n_ticks=900, warmup_ticks=0)
        atk = CommandInjection(300, 200, list(range(6)), mode="reroute", period=3)
        res = Simulation(cfg, [atk]).run()
        self.assertGreater(res["deviations_detected"], 0)
        self.assertEqual(res["collisions"], 0)


if __name__ == "__main__":
    unittest.main()
