"""WP2 tests: detector controls alert_delay, fnr, fpr. Neutral values (0, 0, 0) must reproduce WP1 behaviour;
the bit-identical check against results/h1/main_v3.jsonl is `python -m experiments.verify_legacy`."""
import math
import unittest

from sim.attacks import ActuationStop, CommandInjection, CommLoss
from sim.config import SimConfig, flow_config
from sim.evaluate import DETECT_KINDS, detection_time
from sim.simulation import Simulation


def run(mode, attack=None, n=8, ticks=900, **kw):
    cfg = flow_config(n_robots=n, n_ticks=ticks, warmup_ticks=0, trigger_mode=mode, **kw)
    sim = Simulation(cfg, [attack] if attack else [])
    return sim, sim.run()


def stop_attack():
    return ActuationStop(300, 150, list(range(8)), mode="random", seed=0, period=20, n_victims=1)


def first(sim, kind):
    ts = [a.t for a in sim.manager.alerts if a.kind == kind and not a.injected]
    return min(ts) if ts else None


class NeutralValueTests(unittest.TestCase):
    def test_defaults_are_neutral(self):
        c = SimConfig()
        self.assertEqual((c.alert_delay, c.fnr, c.fpr), (0, 0.0, 0.0))

    def test_explicit_neutral_values_reproduce_defaults(self):
        for mode in ("legacy", "generic", "ids"):
            a, ra = run(mode, stop_attack(), ticks=700)
            b, rb = run(mode, stop_attack(), ticks=700, alert_delay=0, fnr=0.0, fpr=0.0)
            self.assertEqual(ra, rb, mode)
            self.assertEqual(a.manager.alerts, b.manager.alerts, mode)
            self.assertEqual(a.metrics.completions_per_tick, b.metrics.completions_per_tick, mode)

    def test_neutral_run_has_no_side_counters(self):
        _, r = run("ids", stop_attack(), ticks=700)
        self.assertEqual((r["alerts_missed"], r["alerts_injected"], r["alerts_stale"]), (0, 0, 0))


class AlertDelayTests(unittest.TestCase):
    def test_delay_shifts_the_first_alert_by_exactly_the_delay(self):
        base, _ = run("ids", stop_attack())
        for d in (5, 15):
            late, _ = run("ids", stop_attack(), alert_delay=d)
            self.assertEqual(first(late, "stall"), first(base, "stall") + d)

    def test_delay_postpones_the_first_rescue(self):
        def first_rescue(sim):
            return min(t for t, k, _ in sim.manager.events if k == "rescue")
        base, _ = run("ids", stop_attack())
        late, _ = run("ids", stop_attack(), alert_delay=20)
        self.assertGreaterEqual(first_rescue(late), first_rescue(base) + 20)

    def test_alert_that_resolved_itself_during_the_delay_is_dropped(self):
        atk = CommLoss(200, 150, [0, 1], mode="drop")       # robots 0,1 are offline from ~211 to ~351
        sim, r = run("ids", atk, ticks=500, alert_delay=200)
        self.assertGreater(atk.tampered, 0)
        self.assertGreater(r["alerts_stale"], 0)             # they are back online when the alert is due
        self.assertEqual([a for a in sim.manager.alerts if a.kind == "offline"], [])


class FalseNegativeTests(unittest.TestCase):
    def test_fnr_one_loses_every_alert_and_nothing_is_rescued(self):
        sim, r = run("ids", stop_attack(), fnr=1.0)
        self.assertGreater(r["alerts_missed"], 0)
        self.assertEqual(sim.manager.alerts, [])
        self.assertEqual((r["rescues"], r["reboots"]), (0, 0))
        self.assertGreater(r["frozen_at_end"], 0)

    def test_missed_alerts_are_not_detections(self):
        sim, _ = run("ids", stop_attack(), fnr=1.0)
        self.assertIsNone(detection_time(sim.manager.events, 300, 900))

    def test_measured_fnr_matches_target(self):
        def go(fnr):
            cfg = SimConfig(n_robots=8, n_ticks=700, warmup_ticks=0, trigger_mode="ids", fnr=fnr)
            sim = Simulation(cfg, [CommandInjection(100, 500, list(range(8)), mode="hijack", period=1)])
            sim.run()
            m = sim.manager
            return len(m.missed), len([a for a in m.alerts if not a.injected]) + m.stale_alerts
        for fnr in (0.3, 0.7):
            missed, passed = go(fnr)
            n = missed + passed
            self.assertGreater(n, 40)
            self.assertLess(abs(missed / n - fnr), 4 * math.sqrt(fnr * (1 - fnr) / n), (fnr, missed, n))


class FalsePositiveTests(unittest.TestCase):
    def test_fpr_zero_injects_nothing(self):
        _, r = run("ids", None, ticks=500)
        self.assertEqual(r["alerts_injected"], 0)

    def test_injection_rate_matches_target(self):
        n, ticks = 8, 2000
        for fpr in (2.0, 10.0):
            sim, r = run("ids", None, n=n, ticks=ticks, fpr=fpr)
            trials, p = n * ticks, fpr / 1000.0
            self.assertLess(abs(r["alerts_injected"] - trials * p),
                            4 * math.sqrt(trials * p * (1 - p)), (fpr, r["alerts_injected"]))

    def test_injected_alerts_trigger_recovery_actions_on_healthy_robots(self):
        _, clean = run("ids", None, ticks=1000)
        sim, noisy = run("ids", None, ticks=1000, fpr=20.0)
        self.assertGreater(noisy["alerts_injected"], 0)
        self.assertGreater(noisy["rescues"] + noisy["requeued_tasks"], clean["rescues"] + clean["requeued_tasks"])
        self.assertGreater(sum(a.injected for a in sim.manager.alerts), 0)

    def test_injected_kinds_follow_the_mode(self):
        sim_g, _ = run("generic", None, ticks=1500, fpr=20.0)
        self.assertEqual({a.kind for a in sim_g.manager.alerts}, {"noprogress"})   # watchdog never injected
        sim_i, _ = run("ids", None, ticks=1500, fpr=20.0)
        self.assertEqual({a.kind for a in sim_i.manager.alerts}, {"anomaly", "deviation", "stall", "noprogress"})

    def test_injected_alerts_are_not_detections(self):
        sim, _ = run("ids", None, ticks=800, fpr=20.0)
        # natural alerts can still occur (the route monitor has a small natural false-alarm rate, and recovery
        # actions can provoke more); what must hold is that injected ones never appear as detections
        real = [a for a in sim.manager.alerts if not a.injected]
        detect_events = [e for e in sim.manager.events if e[1] in DETECT_KINDS]
        self.assertEqual(len(detect_events), len(real))
        self.assertTrue(any(k.startswith("fp_") for _, k, _ in sim.manager.events))

    def test_fpr_does_not_disturb_the_simulation_rng(self):
        # same task stream with and without noise: the no-attack arrivals are identical
        a, _ = run("ids", None, ticks=300)
        b, _ = run("ids", None, ticks=300, fpr=1e-9)           # draws every tick, essentially never fires
        self.assertEqual(a.metrics.completions_per_tick, b.metrics.completions_per_tick)


class CombinedTests(unittest.TestCase):
    def test_all_controls_together_are_deterministic_and_safe(self):
        kw = dict(alert_delay=10, fnr=0.3, fpr=5.0)
        a, ra = run("ids", stop_attack(), ticks=800, **kw)
        b, rb = run("ids", stop_attack(), ticks=800, **kw)
        self.assertEqual(ra, rb)
        self.assertEqual(a.manager.alerts, b.manager.alerts)
        self.assertEqual(ra["collisions"], 0)


if __name__ == "__main__":
    unittest.main()
