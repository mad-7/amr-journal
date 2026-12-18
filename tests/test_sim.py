import unittest

from sim.attacks import CommandInjection, CommLoss, FalseStatus, ManagerOutage, SensorManipulation
from sim.config import DEFAULT_MAP, SimConfig, scen_path
from sim.planner import Planner, Reservations
from sim.resilience import DEFAULT_WEIGHTS, resilience_score
from sim.simulation import Simulation
from sim.world import Grid, load_scen


class WorldTests(unittest.TestCase):
    def test_map_and_scen(self):
        g = Grid.from_map_file(DEFAULT_MAP)
        self.assertEqual((g.width, g.height), (161, 63))
        entries = load_scen(scen_path("even", 1))
        self.assertGreater(len(entries), 400)
        for e in entries[:50]:
            self.assertTrue(g.passable(e.start) and g.passable(e.goal))
            self.assertGreaterEqual(g.dist_to(e.goal)[g.idx(e.start)], 0)


class PlannerTests(unittest.TestCase):
    def test_second_robot_avoids_first(self):
        g = Grid.from_map_file(DEFAULT_MAP)
        e = load_scen(scen_path("even", 1))[0]
        res = Reservations()
        pl = Planner(g, res)
        p1 = pl.plan(e.start, e.goal, 0, "a")
        res.reserve("a", p1, 0)
        p2 = pl.plan(e.goal, e.start, 0, "b")   # head-on against robot a
        self.assertIsNotNone(p2)
        for k in range(min(len(p1), len(p2))):
            self.assertNotEqual(p1[k], p2[k])


class BaselineTests(unittest.TestCase):
    def run_sim(self, n=8, ticks=600, attacks=()):
        cfg = SimConfig(n_robots=n, n_ticks=ticks, warmup_ticks=0)
        return Simulation(cfg, attacks).run()

    def test_baseline_no_collisions_no_blocks(self):
        r = self.run_sim()
        self.assertEqual(r["collisions"], 0)
        self.assertEqual(r["safety_stops"], 0)
        self.assertGreater(r["tasks_completed"], 0)

    def test_deterministic(self):
        self.assertEqual(self.run_sim(4, 300), self.run_sim(4, 300))

    def test_attacks_do_not_crash_and_never_collide(self):
        for atk in (CommLoss(200, 60, [0, 1]), ManagerOutage(200, 60)):
            r = self.run_sim(8, 600, [atk])
            self.assertEqual(r["collisions"], 0)


class IntegrityAttackTests(unittest.TestCase):
    def run_attack(self, cls, mode, **kw):
        cfg = SimConfig(n_robots=8, n_ticks=500, warmup_ticks=0)
        atk = cls(150, 200, [0, 1, 2, 3], mode=mode, **kw)
        return Simulation(cfg, [atk]).run()

    def test_every_mode_runs_and_tampers(self):
        for cls in (FalseStatus, SensorManipulation, CommandInjection):
            for mode in cls.MODES:
                if mode == "missed_obstacle":   # inert while the baseline never blocks; tested below
                    continue
                r = self.run_attack(cls, mode, prob=0.5)
                self.assertGreater(r["tampered"], 0, (cls.name, mode))

    def test_missed_obstacle_removes_blocks(self):
        class R:
            id = 0
        class S:
            robots = [R()]
        atk = SensorManipulation(0, 10, [0], mode="missed_obstacle")
        self.assertEqual(atk.modify_blocked(S, 5, {0}), set())
        self.assertEqual(atk.tampered, 1)
        self.assertEqual(atk.modify_blocked(S, 50, {0}), {0})   # outside attack window

    def test_invalid_commands_are_blocked_by_validator(self):
        r = self.run_attack(CommandInjection, "invalid")
        self.assertGreater(r["invalid_commands_blocked"], 0)
        self.assertEqual(r["rogue_completions"], 0)

    def test_hijack_is_detected_and_aborted(self):
        r = self.run_attack(CommandInjection, "hijack")
        self.assertGreater(r["tampered"], 0)
        self.assertGreater(r["anomalies_detected"], 0)   # manager sees a task it never assigned
        self.assertEqual(r["rogue_completions"], 0)      # ...and aborts it before completion

    def test_duplicate_injection_detected_and_aborted_no_gridlock(self):
        cfg = SimConfig(n_robots=12, n_ticks=1800, warmup_ticks=0)
        atk = CommandInjection(600, 300, list(range(6)), mode="duplicate", period=1)
        r = Simulation(cfg, [atk]).run()
        self.assertGreater(atk.tampered, 5)              # attack really fires (idle windows are short)
        self.assertGreaterEqual(r["anomalies_detected"], 1)
        self.assertEqual(r["blocked_at_end"], 0)
        self.assertEqual(r["collisions"], 0)

    def test_bad_mode_rejected(self):
        with self.assertRaises(ValueError):
            FalseStatus(0, 10, [0], mode="nope")


class ActuationStopTests(unittest.TestCase):
    def run_stop(self, mode, rescue=True, ticks=900):
        from sim.attacks import ActuationStop
        from sim.config import flow_config
        atk = ActuationStop(300, 150, list(range(8)), mode=mode, seed=0, period=20, n_victims=1)
        cfg = flow_config(n_robots=8, n_ticks=ticks, warmup_ticks=0, rescue_on_stall=rescue)
        return atk, Simulation(cfg, [atk]).run()

    def test_without_rescue_victims_stay_frozen(self):
        atk, r = self.run_stop("random", rescue=False)
        self.assertGreater(atk.tampered, 0)
        self.assertEqual(r["reboots"], 0)
        self.assertEqual(r["frozen_at_end"], atk.tampered)
        self.assertGreater(r["stalls_detected"], 0)          # detected even if nobody rescues

    def test_rescue_reboots_victims_without_collisions(self):
        atk, r = self.run_stop("random", rescue=True)
        self.assertGreater(r["reboots"], 0)
        self.assertLess(r["frozen_at_end"], atk.tampered)
        self.assertEqual(r["collisions"], 0)

    def test_no_false_stalls_in_baseline(self):
        r = Simulation(__import__("sim.config", fromlist=["flow_config"]).flow_config(n_robots=12, n_ticks=500)).run()
        self.assertEqual(r["stalls_detected"], 0)

    def test_adaptive_prefers_advanced_isolated_robots(self):
        from sim.attacks import ActuationStop

        class R:
            def __init__(s, i, pos, idx, n, picked):
                s.id, s.pos, s.idx, s.path, s.picked, s.frozen = i, pos, idx, [0] * n, picked, False

        far_done = R(0, (0, 0), 90, 100, True)       # nearly finished, carrying the item, isolated
        crowded_new = R(1, (50, 50), 5, 100, False)
        buddy = R(2, (51, 50), 5, 100, False)

        class S:
            robots = [far_done, crowded_new, buddy]

        atk = ActuationStop(0, 10, [0, 1, 2], mode="adaptive")
        self.assertEqual(atk.choose(S, 1)[0].id, 0)


class DepotGridlockRegressionTests(unittest.TestCase):
    def test_no_permanent_gridlock_at_high_density(self):
        """20 robots, seed 4 used to gridlock in the depot from about tick 100: repositioning robots (parking,
        yield, rescue approach) hold no task, were never replanned, and head-on pairs stayed blocked for
        1000+ ticks. They now abort the blocked move, so no robot stays blocked for long."""
        from sim.config import flow_config
        sim = Simulation(flow_config(n_robots=20, n_ticks=600, seed=4, warmup_ticks=0))
        r = sim.run()
        self.assertLess(r["max_blocked_streak"], 150)
        self.assertLessEqual(r["blocked_at_end"], 5)
        self.assertGreater(r["move_aborts"], 0)               # the recovery path is actually exercised


class SafetyClassificationTests(unittest.TestCase):
    def _robot(self, rid, pos, target=None):
        from sim.robot import Robot
        r = Robot(rid, pos)
        if target is not None:
            r.path, r.idx = [pos, target], 0
        return r

    def test_queueing_behind_stationary_robot_is_obstruction(self):
        from sim.robot import block_reason, resolve_blocked
        a = self._robot(0, (5, 5), (6, 5))
        b = self._robot(1, (6, 5))                       # idle, stays
        blocked = resolve_blocked([a, b])
        self.assertIn(0, blocked)
        self.assertEqual(block_reason(a, [a, b], blocked), "obstacle")

    def test_frozen_robot_is_an_obstruction_not_a_hazard(self):
        from sim.robot import block_reason, resolve_blocked
        a = self._robot(0, (5, 5), (6, 5))
        b = self._robot(1, (6, 5), (7, 5))
        b.frozen = True                                  # wants to move, cannot
        blocked = resolve_blocked([a, b])
        self.assertEqual(block_reason(a, [a, b], blocked), "obstacle")

    def test_two_robots_entering_same_cell_is_near_collision(self):
        from sim.robot import block_reason, resolve_blocked
        a = self._robot(0, (4, 5), (5, 5))
        b = self._robot(1, (6, 5), (5, 5))
        blocked = resolve_blocked([a, b])
        victim = a if 0 in blocked else b
        self.assertEqual(block_reason(victim, [a, b], blocked), "conflict")

    def test_swap_is_near_collision(self):
        from sim.robot import block_reason, resolve_blocked
        a = self._robot(0, (5, 5), (6, 5))
        b = self._robot(1, (6, 5), (5, 5))
        blocked = resolve_blocked([a, b])
        self.assertEqual(block_reason(a, [a, b], blocked), "conflict")

    def test_frozen_fleet_gives_no_hazard_events(self):
        from sim.attacks import ActuationStop
        from sim.config import flow_config
        atk = ActuationStop(200, 100, list(range(8)), mode="random", seed=0, period=20, n_victims=1)
        r = Simulation(flow_config(n_robots=8, n_ticks=600, warmup_ticks=0, rescue_on_stall=False), [atk]).run()
        self.assertGreater(r["obstruction_blocks"], 0)       # robots queue behind frozen ones
        self.assertEqual(r["safety_stops"], r["obstruction_blocks"] + r["near_collisions"] + r["emergency_stops"])
        self.assertEqual(r["collisions"], 0)


class ResilienceTests(unittest.TestCase):
    def test_score_bounds(self):
        best = {k: 1.0 for k in DEFAULT_WEIGHTS}
        self.assertAlmostEqual(resilience_score(best), 100.0)
        self.assertEqual(resilience_score(best, safety_veto=True), 60.0)


if __name__ == "__main__":
    unittest.main()
