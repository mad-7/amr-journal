"""WP3 tests: tamper logs (ground truth), alert/action labels and counters (sim/labels.py)."""
import unittest
from types import SimpleNamespace

from sim.alerts import Action, Alert
from sim.attacks import ActuationStop, CommandInjection, CommLoss, FalseStatus, ManagerOutage, SensorManipulation
from sim.config import SimConfig, flow_config
from sim.labels import GroundTruth, alert_stats
from sim.simulation import Simulation


def fake_attack(log):
    return SimpleNamespace(tamper_log=log)


class GroundTruthTests(unittest.TestCase):
    def test_window_boundaries(self):
        gt = GroundTruth([fake_attack([(100, 3)])], window=50)
        self.assertFalse(gt.under_attack(3, 99))          # before the tamper
        self.assertTrue(gt.under_attack(3, 100))
        self.assertTrue(gt.under_attack(3, 150))          # exactly window ticks later
        self.assertFalse(gt.under_attack(3, 151))
        self.assertFalse(gt.under_attack(4, 120))         # other robot

    def test_fleet_wide_tamper_covers_every_robot(self):
        gt = GroundTruth([fake_attack([(10, None)])], window=5)
        self.assertTrue(gt.under_attack(0, 12) and gt.under_attack(7, 15))
        self.assertFalse(gt.under_attack(0, 16))

    def test_several_attacks_are_merged(self):
        gt = GroundTruth([fake_attack([(10, 1)]), fake_attack([(300, 1)])], window=20)
        self.assertTrue(gt.under_attack(1, 15) and gt.under_attack(1, 310))
        self.assertFalse(gt.under_attack(1, 100))


class HandBuiltScenarioTests(unittest.TestCase):
    """Counters checked against numbers worked out by hand."""

    def make(self):
        # robots 0,1 attacked from tick 100; robot 2 never. window 50.
        attack = fake_attack([(100, 0), (101, 0), (100, 1)])
        alerts = [Alert(110, "stall", 0),               # TP
                  Alert(120, "stall", 1),               # TP
                  Alert(130, "deviation", 2),           # FP natural
                  Alert(140, "anomaly", 2, True),       # FP injected
                  Alert(400, "noprogress", 0)]          # FP natural (window over)
        missed = [Alert(105, "stall", 1), Alert(90, "stall", 2)]    # first would have been true, second not
        actions = [Action(110, "stall", 0), Action(130, "deviation", 2), Action(140, "anomaly", 2, True)]
        manager = SimpleNamespace(alerts=alerts, missed=missed, actions=actions, stale_alerts=1)
        sim = SimpleNamespace(attacks=[attack], manager=manager, cfg=SimpleNamespace(n_ticks=1000, n_robots=4))
        return alert_stats(sim, t_start=100, window=50)

    def test_alert_counts(self):
        s = self.make()
        self.assertEqual((s["alerts"], s["alerts_tp"], s["alerts_fp"]), (5, 2, 3))
        self.assertEqual((s["alerts_fp_injected"], s["alerts_fp_natural"]), (1, 2))
        self.assertEqual(s["precision"], 2 / 5)
        self.assertEqual((s["alerts_missed"], s["alerts_missed_true"], s["alerts_stale"]), (2, 1, 1))
        self.assertAlmostEqual(s["fp_per_1000_robot_ticks"], 1000 * 3 / (4 * 1000))

    def test_robot_level_recall_and_latency(self):
        s = self.make()
        self.assertEqual((s["robots_attacked"], s["robots_detected"], s["robot_recall"]), (2, 2, 1.0))
        self.assertEqual(s["first_tp_alert_latency"], 10)
        self.assertEqual(s["first_necessary_action_latency"], 10)
        # per attacked robot: robot 0 alerted at 110 (first tamper 100) -> 10; robot 1 at 120 (first tamper 100) -> 20
        self.assertEqual((s["latency_robot_mean"], s["latency_robot_median"]), (15, 15))
        self.assertEqual((s["robots_acted"], s["action_latency_robot_mean"]), (1, 10))   # only robot 0 got a necessary action

    def test_action_counts(self):
        s = self.make()
        self.assertEqual((s["actions"], s["actions_necessary"], s["actions_unnecessary"]), (3, 1, 2))
        self.assertEqual(s["actions_unnecessary_injected"], 1)

    def test_undetected_robot_lowers_recall(self):
        attack = fake_attack([(100, 0), (100, 1)])
        manager = SimpleNamespace(alerts=[Alert(110, "stall", 0)], missed=[], actions=[], stale_alerts=0)
        sim = SimpleNamespace(attacks=[attack], manager=manager, cfg=SimpleNamespace(n_ticks=500, n_robots=4))
        s = alert_stats(sim, 100, 50)
        self.assertEqual((s["robots_attacked"], s["robots_detected"], s["robot_recall"]), (2, 1, 0.5))

    def test_alert_before_first_tamper_does_not_detect(self):
        attack = fake_attack([(100, 0)])
        manager = SimpleNamespace(alerts=[Alert(90, "stall", 0)], missed=[], actions=[], stale_alerts=0)
        sim = SimpleNamespace(attacks=[attack], manager=manager, cfg=SimpleNamespace(n_ticks=500, n_robots=4))
        s = alert_stats(sim, 100, 50)
        self.assertEqual((s["alerts_tp"], s["robots_detected"]), (0, 0))      # not under attack yet at tick 90

    def test_no_alerts_gives_none_not_zero_division(self):
        manager = SimpleNamespace(alerts=[], missed=[], actions=[], stale_alerts=0)
        sim = SimpleNamespace(attacks=[], manager=manager, cfg=SimpleNamespace(n_ticks=100, n_robots=2))
        s = alert_stats(sim, None)
        self.assertIsNone(s["precision"])
        self.assertIsNone(s["robot_recall"])


class PerRobotLatencyTests(unittest.TestCase):
    """Latency per attacked robot, from that robot's first tamper (after Puccetti and Ceccarelli, ISSRE 2024)."""

    @staticmethod
    def stats(log, alerts, actions=(), window=50, t_start=100):
        manager = SimpleNamespace(alerts=list(alerts), missed=[], actions=list(actions), stale_alerts=0)
        sim = SimpleNamespace(attacks=[fake_attack(log)], manager=manager, cfg=SimpleNamespace(n_ticks=1000, n_robots=4))
        return alert_stats(sim, t_start, window)

    def test_differs_from_the_fleet_level_latency_when_robots_are_attacked_at_different_times(self):
        s = self.stats([(100, 0), (300, 1)], [Alert(110, "stall", 0), Alert(340, "stall", 1)])
        self.assertEqual(s["first_tp_alert_latency"], 10)               # fleet level: first alert after the attack start
        self.assertEqual(s["latency_robot_mean"], (10 + 40) / 2)        # per robot: 10 and 40 ticks
        self.assertEqual(s["latency_robot_median"], 25)

    def test_undetected_robots_do_not_enter_the_mean_but_lower_the_recall(self):
        s = self.stats([(100, 0), (100, 1), (100, 2)], [Alert(110, "stall", 0)])
        self.assertEqual(s["latency_robot_mean"], 10)
        self.assertEqual((s["robots_attacked"], s["robots_detected"]), (3, 1))
        self.assertAlmostEqual(s["robot_recall"], 1 / 3)

    def test_no_detection_gives_none(self):
        s = self.stats([(100, 0)], [])
        self.assertIsNone(s["latency_robot_mean"])
        self.assertIsNone(s["latency_robot_median"])
        self.assertIsNone(s["action_latency_robot_mean"])

    def test_alerts_on_unattacked_robots_and_late_alerts_are_not_detections(self):
        s = self.stats([(100, 0)], [Alert(110, "stall", 3), Alert(400, "stall", 0)])    # wrong robot; outside the window
        self.assertIsNone(s["latency_robot_mean"])

    def test_the_first_tamper_starts_the_sequence(self):
        # robot 0 is tampered at 100 and again at 500; the only alert is at 510. Documented behaviour: latency is
        # measured from the FIRST tamper (410), later tampers are not separate sequences.
        s = self.stats([(100, 0), (500, 0)], [Alert(510, "stall", 0)])
        self.assertEqual(s["latency_robot_mean"], 410)

    def test_fleet_wide_attack_has_no_per_robot_latency(self):
        s = self.stats([(100, None), (101, None)], [Alert(110, "stall", 0)])
        self.assertEqual(s["robots_attacked"], 0)
        self.assertIsNone(s["latency_robot_mean"])                      # nothing to attribute to a single robot
        self.assertEqual(s["alerts_tp"], 1)                             # the alert still counts as a true positive

    def test_action_latency_per_robot(self):
        s = self.stats([(100, 0), (150, 1)], [Alert(110, "stall", 0), Alert(160, "stall", 1)],
                       actions=[Action(130, "stall", 0), Action(200, "stall", 1)])
        self.assertEqual(s["action_latency_robot_mean"], (30 + 50) / 2)
        self.assertEqual(s["robots_acted"], 2)


class TamperLogTests(unittest.TestCase):
    def test_every_attack_logs_exactly_what_it_counts(self):
        cases = [CommLoss(150, 100, [0, 1, 2], mode="drop"), CommLoss(150, 100, [0, 1], mode="delay"),
                 FalseStatus(150, 100, [0, 1, 2], mode="phantom_busy"),
                 SensorManipulation(150, 100, [0, 1, 2], mode="position_noise", prob=0.3),
                 SensorManipulation(150, 100, [0, 1, 2], mode="phantom_obstacle", prob=0.3),
                 CommandInjection(150, 150, [0, 1, 2, 3], mode="hijack"),
                 ManagerOutage(150, 100)]
        for atk in cases:
            Simulation(SimConfig(n_robots=8, n_ticks=450, warmup_ticks=0), [atk]).run()
            self.assertEqual(len(atk.tamper_log), atk.tampered, (atk.name, atk.mode))
            self.assertGreater(atk.tampered, 0, (atk.name, atk.mode))
            robots = {r for _, r in atk.tamper_log}
            if atk.name == "manager_outage":
                self.assertEqual(robots, {None})
            else:
                self.assertLessEqual(robots, atk.robot_ids, (atk.name, atk.mode))
            self.assertTrue(all(atk.t_start <= t < atk.t_end for t, _ in atk.tamper_log), (atk.name, atk.mode))


def run(mode, attack=None, n=8, ticks=900, **kw):
    cfg = flow_config(n_robots=n, n_ticks=ticks, warmup_ticks=0, trigger_mode=mode, **kw)
    sim = Simulation(cfg, [attack] if attack else [])
    sim.run()
    return sim


def stop_attack():
    return ActuationStop(300, 150, list(range(8)), mode="random", seed=0, period=20, n_victims=1)


class IntegrationTests(unittest.TestCase):
    def test_counters_are_internally_consistent(self):
        sim = run("ids", stop_attack(), fpr=5.0, alert_delay=5, fnr=0.2)
        s = alert_stats(sim, 300)
        self.assertEqual(s["alerts"], s["alerts_tp"] + s["alerts_fp"])
        self.assertEqual(s["alerts_fp"], s["alerts_fp_injected"] + s["alerts_fp_natural"])
        self.assertEqual(s["actions"], s["actions_necessary"] + s["actions_unnecessary"])
        self.assertLessEqual(s["alerts_missed_true"], s["alerts_missed"])
        self.assertLessEqual(s["robots_detected"], s["robots_attacked"])
        self.assertLessEqual(s["alerts_fp_injected"], sim.manager.false_alerts)

    def test_no_attack_means_every_alert_and_action_is_false(self):
        sim = run("ids", None, ticks=1000, fpr=20.0)
        s = alert_stats(sim, None)
        self.assertGreater(s["alerts"], 0)
        self.assertEqual(s["alerts_tp"], 0)
        self.assertEqual(s["actions_necessary"], 0)
        self.assertEqual(s["actions_unnecessary"], s["actions"])
        self.assertEqual(s["alerts_fp_injected"], sim.manager.false_alerts)
        self.assertGreater(s["actions_unnecessary_injected"], 0)
        self.assertIsNone(s["robot_recall"])

    def test_motion_termination_is_detected_and_acted_on_correctly(self):
        sim = run("ids", stop_attack())
        s = alert_stats(sim, 300)
        self.assertGreater(s["alerts_tp"], 0)
        self.assertGreater(s["robot_recall"], 0)
        self.assertGreater(s["actions_necessary"], 0)
        self.assertLessEqual(s["first_tp_alert_latency"], 20)         # stall detector: about 8 ticks

    def test_generic_trigger_is_slower_than_attack_specific_trigger(self):
        ids = alert_stats(run("ids", stop_attack()), 300)
        gen = alert_stats(run("generic", stop_attack()), 300)
        self.assertGreater(gen["first_tp_alert_latency"], ids["first_tp_alert_latency"])
        self.assertGreaterEqual(gen["first_tp_alert_latency"], 60)    # generic_timeout
        # per attacked robot the generic trigger is also slower, and every detected robot has a non-negative latency
        self.assertGreater(gen["latency_robot_mean"], ids["latency_robot_mean"])
        # not bounded below by the timeout: the no-progress timer counts from the robot's last position change, so a
        # robot that was already waiting when it froze alerts sooner. It cannot be later than the timeout plus latency.
        self.assertLessEqual(gen["latency_robot_mean"], 60 + 5)
        self.assertGreaterEqual(ids["latency_robot_mean"], 0)
        self.assertLessEqual(ids["robots_detected"], ids["robots_attacked"])

    def test_smaller_window_cannot_add_true_positives(self):
        sim = run("ids", stop_attack())
        wide, narrow = alert_stats(sim, 300, 300), alert_stats(sim, 300, 20)
        self.assertGreaterEqual(wide["alerts_tp"], narrow["alerts_tp"])
        self.assertEqual(wide["alerts"], narrow["alerts"])

    def test_evaluate_row_carries_the_stats_and_json_roundtrips(self):
        import json

        from sim.evaluate import evaluate, run_baseline
        cfg = flow_config(n_robots=8, n_ticks=700, warmup_ticks=0)
        row = evaluate(cfg, ActuationStop(300, 150, list(range(4)), mode="random", seed=0, period=20, n_victims=1),
                       baseline=run_baseline(cfg))
        self.assertIn("alert_stats", row)
        self.assertEqual(json.loads(json.dumps(row["alert_stats"])), row["alert_stats"])


if __name__ == "__main__":
    unittest.main()
