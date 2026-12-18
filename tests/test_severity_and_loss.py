"""WP4 tests: attack severity knobs (S1 drop probability, S2 probability, S4 period, S6 period) and benign packet loss.
Defaults must equal the previous behaviour; `python -m experiments.verify_legacy` checks that against results/h1/main_v3.jsonl."""
import math
import unittest
from types import SimpleNamespace

from sim.attacks import ActuationStop, CommandInjection, CommLoss, FalseStatus
from sim.channel import MANAGER, Channel
from sim.config import SimConfig, flow_config
from sim.simulation import Simulation


def binom_ok(k, n, p):
    return abs(k - n * p) < 4 * math.sqrt(n * p * (1 - p))


def installed(attack):
    sim = SimpleNamespace(channel=Channel(1))
    attack.install(sim)
    return sim.channel


class AttackSeverityTests(unittest.TestCase):
    def test_comm_loss_default_drops_every_message_of_a_targeted_robot(self):
        ch = installed(CommLoss(0, 1000, [0], mode="drop"))
        for t in range(200):
            ch.send(0, MANAGER, "status", {}, t)
            ch.send(5, MANAGER, "status", {}, t)       # robot 5 is not targeted
        self.assertEqual(ch.dropped, 200)

    def test_comm_loss_probability_matches_target(self):
        for p in (0.2, 0.6):
            atk = CommLoss(0, 10**6, [0], mode="drop", prob=p, seed=3)
            ch = installed(atk)
            n = 4000
            for t in range(n):
                ch.send(0, MANAGER, "status", {}, t)
            self.assertTrue(binom_ok(ch.dropped, n, p), (p, ch.dropped))
            self.assertEqual(atk.tampered, ch.dropped)
            self.assertEqual(len(atk.tamper_log), atk.tampered)

    def test_false_status_probability_matches_target(self):
        for p in (0.1, 0.5):
            atk = FalseStatus(0, 10**6, [0], mode="phantom_busy", prob=p, seed=1)
            ch = installed(atk)
            n = 4000
            for t in range(n):
                ch.send(0, MANAGER, "status", {"state": "idle", "id": 0}, t)
            self.assertTrue(binom_ok(atk.tampered, n, p), (p, atk.tampered))

    def test_motion_termination_period_sets_the_number_of_victims(self):
        counts = {}
        for period in (10, 20, 40):
            atk = ActuationStop(300, 150, list(range(8)), mode="random", seed=0, period=period, n_victims=1)
            Simulation(flow_config(n_robots=8, n_ticks=500, warmup_ticks=0), [atk]).run()
            counts[period] = atk.tampered
        self.assertGreater(counts[10], counts[20])
        self.assertGreater(counts[20], counts[40])
        self.assertLessEqual(counts[10], math.ceil(150 / 10))      # at most one victim per period

    def test_command_injection_period(self):
        counts = {}
        for period in (1, 10):
            atk = CommandInjection(150, 300, [0, 1, 2, 3], mode="hijack", period=period)
            Simulation(SimConfig(n_robots=8, n_ticks=500, warmup_ticks=0), [atk]).run()
            counts[period] = atk.tampered
        self.assertGreater(counts[1], counts[10])

    def test_run_cell_defaults_unchanged_and_overrides_applied(self):
        from experiments.h1_experiments import cell_id, run_cell
        cell = dict(n_robots=8, attack="actuation_stop", mode="random", scope=0.5, duration=150, seed=0,
                    ticks=800, start=300)
        default = run_cell(cell)
        self.assertNotIn("atk", default["cell"])
        self.assertEqual(default["id"], cell_id(cell))             # ids of old cells are untouched (resumable files)
        faster = run_cell(dict(cell, atk={"period": 10}))
        self.assertGreater(faster["tampered"], default["tampered"])


class PacketLossTests(unittest.TestCase):
    def test_default_is_no_loss(self):
        self.assertEqual(SimConfig().packet_loss, 0.0)
        ch = Channel(1)
        for t in range(100):
            ch.send(0, MANAGER, "status", {}, t)
        self.assertEqual((ch.lost, ch.sent), (0, 100))

    def test_loss_rate_matches_target_and_is_seeded(self):
        for p in (0.05, 0.3):
            ch = Channel(1, loss=p, seed=7)
            n = 6000
            for t in range(n):
                ch.send(0, MANAGER, "status", {}, t)
            self.assertTrue(binom_ok(ch.lost, n, p), (p, ch.lost))
            again = Channel(1, loss=p, seed=7)
            for t in range(n):
                again.send(0, MANAGER, "status", {}, t)
            self.assertEqual(ch.lost, again.lost)
            other = Channel(1, loss=p, seed=8)
            for t in range(n):
                other.send(0, MANAGER, "status", {}, t)
            self.assertNotEqual(ch.lost, other.lost)

    def test_same_message_has_the_same_fate_in_paired_runs(self):
        """Common random numbers: extra traffic in one run does not change the fate of the shared messages."""
        a, b = Channel(1, loss=0.3, seed=2), Channel(1, loss=0.3, seed=2)
        fate_a, fate_b = [], []
        for t in range(500):
            before = a.lost
            a.send(0, MANAGER, "status", {}, t)
            fate_a.append(a.lost - before)
            b.send(9, MANAGER, "status", {}, t)               # traffic only the second run has
            before = b.lost
            b.send(0, MANAGER, "status", {}, t)
            fate_b.append(b.lost - before)
        self.assertEqual(fate_a, fate_b)

    def test_identical_messages_in_one_tick_are_independent(self):
        ch = Channel(1, loss=0.5, seed=4)
        for t in range(2000):
            for _ in range(3):
                ch.send(0, MANAGER, "cmd", {}, t)
        self.assertTrue(binom_ok(ch.lost, 6000, 0.5))

    def test_attacker_link_is_not_fleet_noise(self):
        ch = Channel(1, loss=0.9, seed=1)
        for t in range(200):
            ch.send("attacker", 0, "cmd", {}, t)
        self.assertEqual(ch.lost, 0)

    def test_loss_is_applied_after_attack_filters(self):
        atk = CommLoss(0, 10**6, [0], mode="drop")
        sim = SimpleNamespace(channel=Channel(1, loss=0.5, seed=1))
        atk.install(sim)
        for t in range(300):
            sim.channel.send(0, MANAGER, "status", {}, t)
        self.assertEqual((sim.channel.dropped, sim.channel.lost), (300, 0))   # attack takes it first

    def test_fleet_runs_under_loss_and_baseline_shares_it(self):
        for p in (0.05, 0.3):
            sim = Simulation(flow_config(n_robots=8, n_ticks=800, warmup_ticks=0, packet_loss=p))
            r = sim.run()
            self.assertTrue(binom_ok(r["messages_lost"], r["messages_sent"], p) or
                            abs(r["messages_lost"] / r["messages_sent"] - p) < 0.02, (p, r["messages_lost"]))
            self.assertEqual(r["collisions"], 0)
            self.assertGreater(r["tasks_completed"], 0)

    def test_loss_cell_override_reaches_the_baseline(self):
        from experiments.h1_experiments import _bkey
        a = dict(n_robots=8, seed=0, ticks=100, cfg={})
        b = dict(a, cfg={"packet_loss": 0.1})
        self.assertNotEqual(_bkey(a), _bkey(b))                # baselines are cached per configuration

    def test_zero_loss_reproduces_default_run(self):
        a = Simulation(flow_config(n_robots=8, n_ticks=400, warmup_ticks=0))
        b = Simulation(flow_config(n_robots=8, n_ticks=400, warmup_ticks=0, packet_loss=0.0))
        self.assertEqual(a.run(), b.run())


if __name__ == "__main__":
    unittest.main()
