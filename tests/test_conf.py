"""Tests for the confirmatory run (docs/h2/h2_confirmatory_plan.md): design and analysis."""
import random
import unittest

from analysis.h2_conf import FAMILY1, FAMILY2, family, flip_p, verdict
from experiments.h2_experiments import FIRST_CONF_SEED, build


def row(lost_value: int) -> dict:
    return {"base_series": [lost_value] + [0] * 9, "series": [0] * 10}


class DesignTests(unittest.TestCase):
    def test_cells_and_seeds(self):
        cells = build("CONF", 40)
        self.assertEqual(len(cells), 800)
        self.assertEqual({c["seed"] for c in cells}, set(range(FIRST_CONF_SEED, FIRST_CONF_SEED + 40)))
        self.assertGreaterEqual(FIRST_CONF_SEED, 20)               # disjoint from the pilot seeds 0..19
        abl = [c for c in cells if c["cfg"].get("drop_detectors")]
        self.assertEqual(len(abl), 160)
        self.assertEqual({(c["attack"], tuple(c["cfg"]["drop_detectors"])) for c in abl},
                         {("comm_loss", ("anomaly",)), ("actuation_stop", ("stall",))})

    def test_not_part_of_other_stages(self):
        for stage in ("A", "B", "C", "D", "T", "R", "E", "F", "all"):
            self.assertFalse(any(c["seed"] >= FIRST_CONF_SEED for c in build(stage, 20)), stage)


class StatTests(unittest.TestCase):
    def test_flip_p_null_and_effect(self):
        rng = random.Random(1)
        null = [rng.gauss(0, 1) for _ in range(40)]
        self.assertGreater(flip_p(null, flips=5000), 0.05)
        self.assertLess(flip_p([x + 1.0 for x in null], flips=5000), 0.001)
        self.assertEqual(flip_p([0, 0, 0]), 1.0)
        self.assertEqual(flip_p([]), 1.0)

    def test_flip_p_is_deterministic(self):
        d = [1.0, 2.0, -0.5, 3.0, 0.2]
        self.assertEqual(flip_p(d, flips=2000), flip_p(d, flips=2000))

    def test_verdict_needs_significance_and_positive_sign(self):
        self.assertEqual(verdict(2.0, 0.01), "confirmed")
        self.assertEqual(verdict(2.0, 0.2), "not confirmed")
        self.assertEqual(verdict(-2.0, 0.001), "not confirmed")


class FamilyTests(unittest.TestCase):
    def test_family_one_uses_c1_minus_c2_and_holm(self):
        idx = {}
        rng = random.Random(0)
        for n in (8, 12):
            for atk, mode in FAMILY1:
                for seed in range(20, 60):
                    base = rng.randrange(5)
                    idx[("C2", n, atk, mode, seed)] = row(base)
                    idx[("C1", n, atk, mode, seed)] = row(base + 3 + rng.randrange(3))      # C1 loses 3 to 5 more orders
        rows = family(idx, FAMILY1, None)
        self.assertEqual(len(rows), 4)
        for it, n, d, p, pa, pil in rows:
            self.assertEqual(len(d), 40)
            self.assertGreater(sum(d) / 40, 2.9)
            self.assertLess(pa, 0.05)
            self.assertGreaterEqual(pa, p)
            self.assertEqual(verdict(sum(d) / 40, pa), "confirmed")

    def test_family_two_uses_ablated_minus_full(self):
        idx = {}
        for n in (8, 12):
            for atk, mode, det in FAMILY2:
                for seed in range(20, 60):
                    idx[("C2", n, atk, mode, seed)] = row(1)
                    idx[(f"C2-{det}", n, atk, mode, seed)] = row(1 + seed % 3)
        rows = family(idx, FAMILY2, None)
        self.assertTrue(all(sum(r[2]) / 40 > 0 for r in rows))


if __name__ == "__main__":
    unittest.main()
