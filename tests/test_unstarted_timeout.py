"""Tests for cfg.unstarted_timeout: delay of the base protocol's requeue of tasks whose command never started."""
import unittest

from sim.config import SimConfig, flow_config
from sim.simulation import Simulation


def run(**kw):
    kw.setdefault("n_ticks", 1200)
    cfg = flow_config(n_robots=8, seed=0, warmup_ticks=0, **kw)
    return Simulation(cfg).run()


class UnstartedTimeoutTests(unittest.TestCase):
    def test_default_is_the_original_immediate_requeue(self):
        self.assertIsNone(SimConfig().unstarted_timeout)
        # a timeout below the channel latency is clamped to it, i.e. the original behaviour
        self.assertEqual(run(n_ticks=500, packet_loss=0.1), run(n_ticks=500, packet_loss=0.1, unstarted_timeout=0))
        self.assertEqual(run(n_ticks=500, packet_loss=0.1), run(n_ticks=500, packet_loss=0.1, unstarted_timeout=1))

    def test_no_effect_when_no_command_is_lost(self):
        base = run()
        slow = run(unstarted_timeout=120)
        self.assertEqual(base, slow)                       # in a clean run no command ever fails to start

    def test_delaying_the_requeue_hurts_when_commands_are_lost(self):
        base = run(packet_loss=0.1)
        slow = run(packet_loss=0.1, unstarted_timeout=120)
        self.assertLess(slow["tasks_completed"], base["tasks_completed"])
        self.assertLess(slow["requeued_tasks"], base["requeued_tasks"])        # fewer, later requeues
        self.assertEqual(base["collisions"], 0)
        self.assertEqual(slow["collisions"], 0)


if __name__ == "__main__":
    unittest.main()
