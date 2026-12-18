"""Tests for the censored latency summary of analysis.h2_extra."""
import unittest

from analysis.h2_extra import censored_latency


def stats(att, det, mean_det, acted=None, mean_act=None, cap=350):
    return {"robots_attacked": att, "robots_detected": det, "latency_robot_mean": mean_det,
            "robots_acted": det if acted is None else acted,
            "action_latency_robot_mean": mean_det if mean_act is None else mean_act, "_cap": cap}


class CensoredLatencyTests(unittest.TestCase):
    def test_all_detected_is_the_plain_mean(self):
        self.assertEqual(censored_latency(stats(4, 4, 12.5)), 12.5)

    def test_undetected_robots_are_counted_at_the_cap(self):
        # 2 of 4 detected at a mean of 100: (2 * 100 + 2 * 350) / 4
        self.assertEqual(censored_latency(stats(4, 2, 100.0)), 225.0)

    def test_nothing_detected_gives_the_cap(self):
        self.assertEqual(censored_latency(stats(5, 0, None)), 350.0)

    def test_no_attacked_robot_gives_none(self):
        self.assertIsNone(censored_latency(stats(0, 0, None)))

    def test_action_latency_uses_the_robots_acted_on(self):
        s = stats(4, 4, 10.0, acted=2, mean_act=40.0)
        self.assertEqual(censored_latency(s, "act"), (2 * 40.0 + 2 * 350) / 4)


if __name__ == "__main__":
    unittest.main()
