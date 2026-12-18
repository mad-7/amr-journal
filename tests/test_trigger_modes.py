"""WP1 tests: detectors emit alerts, the recovery layer acts on them, `trigger_mode` selects the detectors.
The bit-identical check of legacy mode against results/h1/main_v3.jsonl is `python -m experiments.verify_legacy`."""
import unittest

from sim.alerts import TRIGGER_MODES
from sim.attacks import ActuationStop, CommandInjection, CommLoss
from sim.config import SimConfig, flow_config
from sim.simulation import Simulation


def run(mode, attack=None, n=8, ticks=900, **kw):
    cfg = flow_config(n_robots=n, n_ticks=ticks, warmup_ticks=0, trigger_mode=mode, **kw)
    sim = Simulation(cfg, [attack] if attack else [])
    res = sim.run()
    return sim, res


def first(sim, kind):
    ts = [a.t for a in sim.manager.alerts if a.kind == kind]
    return min(ts) if ts else None


def stop_attack():
    return ActuationStop(300, 150, list(range(8)), mode="random", seed=0, period=20, n_victims=1)


class ConfigTests(unittest.TestCase):
    def test_default_is_legacy(self):
        self.assertEqual(SimConfig().trigger_mode, "legacy")

    def test_unknown_mode_rejected(self):
        with self.assertRaises(ValueError):
            Simulation(flow_config(n_robots=4, n_ticks=10, trigger_mode="nope"))

    def test_mode_tables(self):
        self.assertNotIn("noprogress", TRIGGER_MODES["legacy"])
        self.assertEqual(TRIGGER_MODES["generic"], {"offline", "noprogress"})
        self.assertEqual(TRIGGER_MODES["ids"], TRIGGER_MODES["generic"] | {"anomaly", "deviation", "stall"})


class AlertGatingTests(unittest.TestCase):
    def test_alerts_only_from_active_detectors(self):
        for mode in TRIGGER_MODES:
            sim, _ = run(mode, stop_attack())
            kinds = {a.kind for a in sim.manager.alerts}
            self.assertLessEqual(kinds, TRIGGER_MODES[mode], mode)

    def test_generic_mode_has_no_task_mismatch_alert_or_abort(self):
        def go(mode):    # scenario task model, as in IntegrityAttackTests (hijack needs idle windows)
            cfg = SimConfig(n_robots=8, n_ticks=500, warmup_ticks=0, trigger_mode=mode)
            return Simulation(cfg, [CommandInjection(150, 200, [0, 1, 2, 3], mode="hijack")]).run()
        legacy, generic, ids = go("legacy"), go("generic"), go("ids")
        self.assertGreater(legacy["anomalies_detected"], 0)
        self.assertEqual(generic["anomalies_detected"], 0)     # detector off: no alert, no abort
        self.assertGreater(ids["anomalies_detected"], 0)

    def test_watchdog_is_active_in_every_mode(self):
        for mode in TRIGGER_MODES:
            sim, res = run(mode, CommLoss(200, 100, [0, 1], mode="drop"), ticks=500)
            self.assertGreater(res["detections"], 0, mode)
            self.assertEqual(res["tampered"] > 0, True)

    def test_modes_are_deterministic(self):
        for mode in ("generic", "ids"):
            a, ra = run(mode, stop_attack(), ticks=700)
            b, rb = run(mode, stop_attack(), ticks=700)
            self.assertEqual(ra, rb)
            self.assertEqual(a.manager.alerts, b.manager.alerts)


class NoProgressDetectorTests(unittest.TestCase):
    def test_no_false_alarms_in_baseline(self):
        for mode in ("generic", "ids"):
            sim, res = run(mode, None, n=12, ticks=600)
            self.assertEqual(sim.manager.noprogress, 0, mode)
            self.assertEqual(res["stalls_detected"], 0, mode)

    def test_generic_detects_and_rescues_frozen_robots_after_the_timeout(self):
        atk = stop_attack()
        sim, res = run("generic", atk)
        self.assertGreater(atk.tampered, 0)
        self.assertEqual(res["stalls_detected"], 0)            # attack-specific detector off
        self.assertGreater(sim.manager.noprogress, 0)
        self.assertGreater(res["rescues"], 0)                  # same recovery action, generic trigger
        self.assertGreater(res["reboots"], 0)
        self.assertEqual(res["collisions"], 0)

    def test_generic_trigger_is_later_than_attack_specific_trigger(self):
        sim_ids, _ = run("ids", stop_attack())
        sim_gen, _ = run("generic", stop_attack())
        self.assertLess(first(sim_ids, "stall"), first(sim_ids, "noprogress"))
        self.assertGreater(first(sim_gen, "noprogress"), first(sim_ids, "stall"))

    def test_timeout_parameter_moves_the_alert(self):
        fast, _ = run("generic", stop_attack(), generic_timeout=20)
        slow, _ = run("generic", stop_attack(), generic_timeout=100)
        self.assertLess(first(fast, "noprogress"), first(slow, "noprogress"))

    def test_without_rescue_generic_alert_alone_does_not_reboot(self):
        sim, res = run("generic", stop_attack(), rescue_on_stall=False)
        self.assertGreater(sim.manager.noprogress, 0)
        self.assertEqual(res["reboots"], 0)


if __name__ == "__main__":
    unittest.main()
