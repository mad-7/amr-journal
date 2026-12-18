"""Ground-truth labels for alerts and recovery actions, and the H2 counters (WP3).

Ground truth comes from the attacks' tamper logs (`Attack.tamper_log`: tick and robot of every tampering event).
A robot is *under attack at tick t* if it was tampered with in the window [t - window, t]. The window is needed
because the effect of a tamper outlasts the tamper tick (a frozen robot stays frozen until rebooted; a robot stays
offline after its last dropped message) and because alerts can be delayed. A fleet-wide tamper (manager outage,
robot None) puts every robot under attack. `window` is a parameter: report results for more than one value.

Labels
  alert  true positive : the alert is about a robot under attack at the alert tick
         false positive: otherwise. Split further into injected (`fpr`) and natural (the detector's own).
  action necessary     : the robot acted on is under attack at the action tick
         unnecessary   : otherwise (the plan's "actions on robots not under attack")
Robot-level recall counts attacked robots (tampered at least once) that received at least one true-positive alert
no earlier than their first tamper. Alerts lost by `fnr` are counted separately as `missed_*`.

Latency (per attacked robot, after Puccetti and Ceccarelli, ISSRE 2024: latency = detection time - injection time,
averaged over attack sequences, with undetected sequences counted by a detection rate instead of entering the mean):
  latency of robot r = (tick of the first true-positive alert about r at or after r's first tamper) - (first tamper on r)
  `latency_robot_mean` / `latency_robot_median` are over the DETECTED attacked robots only; `robot_recall` is the share
  detected. A robot's first tamper starts its sequence: later tampers of the same robot are not separate sequences.
  `action_latency_robot_mean` is the same for the first necessary recovery action on each robot that got one.
The fleet-level `first_tp_alert_latency` (first true alert after the attack start, any robot) is kept for comparison.
"""
from __future__ import annotations

import statistics as st
from bisect import bisect_left

DEFAULT_WINDOW = 200


class GroundTruth:
    def __init__(self, attacks, window: int = DEFAULT_WINDOW):
        self.window = window
        self.by_robot: dict[int, list[int]] = {}
        self.fleet: list[int] = []
        for a in attacks:
            for t, rid in a.tamper_log:
                (self.fleet if rid is None else self.by_robot.setdefault(rid, [])).append(t)
        for ts in self.by_robot.values():
            ts.sort()
        self.fleet.sort()

    @staticmethod
    def _hit(ts: list[int], lo: int, hi: int) -> bool:
        i = bisect_left(ts, lo)
        return i < len(ts) and ts[i] <= hi

    def under_attack(self, rid: int, t: int) -> bool:
        lo = t - self.window
        return self._hit(self.by_robot.get(rid, []), lo, t) or self._hit(self.fleet, lo, t)

    def first_tamper(self, rid: int) -> int | None:
        ts = self.by_robot.get(rid)
        return ts[0] if ts else None


def alert_stats(sim, t_start: int | None = None, window: int = DEFAULT_WINDOW) -> dict:
    """Counters for one finished `Simulation`. `t_start` (attack start) only anchors the latencies."""
    gt = GroundTruth(sim.attacks, window)
    m = sim.manager
    n_ticks, n = sim.cfg.n_ticks, sim.cfg.n_robots

    tp = fp_nat = fp_inj = 0
    tp_alerts = []
    for a in m.alerts:
        if gt.under_attack(a.robot, a.t):
            tp += 1
            tp_alerts.append(a)
        elif a.injected:
            fp_inj += 1
        else:
            fp_nat += 1
    missed_true = sum(gt.under_attack(a.robot, a.t) for a in m.missed)

    attacked = sorted(gt.by_robot)
    lat, act_lat = {}, {}                      # per attacked robot, from that robot's first tamper
    for r in attacked:
        t0 = gt.first_tamper(r)
        ts = [a.t for a in tp_alerts if a.robot == r and a.t >= t0]
        if ts:
            lat[r] = min(ts) - t0
        ta = [x.t for x in m.actions if x.robot == r and x.t >= t0 and gt.under_attack(r, x.t)]
        if ta:
            act_lat[r] = min(ta) - t0
    detected = sorted(lat)

    act_nec = sum(gt.under_attack(x.robot, x.t) for x in m.actions)
    act_unn = len(m.actions) - act_nec
    act_unn_inj = sum((not gt.under_attack(x.robot, x.t)) and x.injected for x in m.actions)

    out = {
        "window": window,
        "alerts": len(m.alerts), "alerts_tp": tp, "alerts_fp": fp_nat + fp_inj,
        "alerts_fp_injected": fp_inj, "alerts_fp_natural": fp_nat,
        "alerts_missed": len(m.missed), "alerts_missed_true": missed_true,
        "alerts_stale": m.stale_alerts,
        "precision": tp / len(m.alerts) if m.alerts else None,
        "fp_per_1000_robot_ticks": 1000.0 * (fp_nat + fp_inj) / (n * n_ticks),
        "robots_attacked": len(attacked), "robots_detected": len(detected),
        "robot_recall": len(detected) / len(attacked) if attacked else None,
        "actions": len(m.actions), "actions_necessary": act_nec, "actions_unnecessary": act_unn,
        "actions_unnecessary_injected": act_unn_inj,
        "latency_robot_mean": st.mean(lat.values()) if lat else None,
        "latency_robot_median": st.median(lat.values()) if lat else None,
        "robots_acted": len(act_lat),
        "action_latency_robot_mean": st.mean(act_lat.values()) if act_lat else None,
        "first_tp_alert_latency": None, "first_necessary_action_latency": None,
    }
    if t_start is not None:
        ts = [a.t for a in tp_alerts if a.t >= t_start]
        out["first_tp_alert_latency"] = min(ts) - t_start if ts else None
        ta = [x.t for x in m.actions if x.t >= t_start and gt.under_attack(x.robot, x.t)]
        out["first_necessary_action_latency"] = min(ta) - t_start if ta else None
    return out
