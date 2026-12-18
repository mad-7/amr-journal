"""Paired evaluation: same config/seed with and without the attack -> detection time,
recovery time and the normalized resilience score (see docs/h1/research_plan.md, section 5)."""
from __future__ import annotations

from dataclasses import dataclass

from sim.config import SimConfig
from sim.labels import alert_stats
from sim.resilience import (DEFAULT_WEIGHTS, normalized_resilience_index, p_detect, p_integrity,
                         p_recovery, resilience_score)
from sim.simulation import Simulation

DETECT_KINDS = {"offline", "anomaly", "deviation", "stall", "noprogress", "cusum", "intent"}   # noprogress: generic detector, not raised in legacy mode


@dataclass
class EvalParams:
    rto: int = 300                 # recovery-time objective (ticks)
    detect_target: int = 30        # acceptable time to detect (ticks)
    safety_budget: float = 10.0    # tolerated extra safety events per 100 tasks before p_safety hits 0
    recovery_window: int = 100     # trailing window for "throughput has recovered"
    recovery_thresh: float = 0.8   # fraction of baseline throughput counted as recovered
    sustain: int = 60              # ticks the recovered state must persist


def run_baseline(cfg: SimConfig) -> dict:
    sim = Simulation(cfg, [])
    summary = sim.run()
    return {"summary": summary, "completions": sim.metrics.completions_per_tick, "alert_stats": alert_stats(sim)}


def rolling(series: list[float], w: int) -> list[float]:
    out, acc = [], 0.0
    for i, v in enumerate(series):
        acc += v
        if i >= w:
            acc -= series[i - w]
        out.append(acc)
    return out


def detection_time(events, t_start: int, t_limit: int) -> int | None:
    ts = [t for t, kind, _ in events if kind in DETECT_KINDS and t_start <= t <= t_limit]
    return min(ts) - t_start if ts else None


def recovery_time(att: list[int], base: list[int], t_start: int, t_end: int, p: EvalParams) -> int | None:
    """Ticks after the attack ends until trailing throughput is >= thresh*baseline for
    `sustain` ticks. 0 if throughput never degraded; None if it never recovered."""
    ra, rb = rolling(att, p.recovery_window), rolling(base, p.recovery_window)
    n = len(att)
    ok = [rb[t] == 0 or ra[t] >= p.recovery_thresh * rb[t] for t in range(n)]
    warm = p.recovery_window                  # ignore the start-up transient of the rolling window
    if all(ok[max(t_start, warm):]):
        return 0
    for t in range(max(t_end, t_start), n - p.sustain + 1):
        if all(ok[t:t + p.sustain]):
            return t - t_end
    return None


def _safety_per_100(summary: dict) -> float:
    """Hazard-type events per 100 completed tasks: near-collisions, emergency stops and collisions.
    Queueing behind a stationary robot ('obstruction_blocks') is a delay and is NOT counted here."""
    return 100.0 * summary["safety_events"] / max(1, summary["tasks_completed"])


def evaluate(cfg: SimConfig, attack, params: EvalParams = EvalParams(), baseline: dict | None = None) -> dict:
    base = baseline or run_baseline(cfg)
    sim = Simulation(cfg, [attack])
    res = sim.run()
    att_series, base_series = sim.metrics.completions_per_tick, base["completions"]
    bsum = base["summary"]
    n = cfg.n_ticks
    t0, t1 = attack.t_start, attack.t_end
    win_end = min(n, t1 + 2 * params.rto)

    nri = normalized_resilience_index(att_series, base_series, t0, win_end - t0)
    rec = recovery_time(att_series, base_series, t0, t1, params)
    mttd = detection_time(sim.manager.events, t0, win_end)
    detectable = attack.name != "manager_outage" and attack.tampered > 0
    d_safe = max(0.0, _safety_per_100(res) - _safety_per_100(bsum))
    bad = res["wrong_deliveries"] + res["duplicate_completions"] + res["rogue_completions"]

    parts = {
        "ops": min(1.0, nri),
        "recovery": p_recovery(params.rto, rec),
        "detect": p_detect(params.detect_target, mttd) if detectable else None,
        "safety": max(0.0, 1.0 - d_safe / params.safety_budget),
        "integrity": p_integrity(bad, res["tasks_completed"] + res["wrong_deliveries"]),
    }
    weights = dict(DEFAULT_WEIGHTS)
    if parts["detect"] is None:               # nothing to detect (outage / inert attack): renormalize
        weights.pop("detect")
        z = sum(weights.values())
        weights = {k: v / z for k, v in weights.items()}
        parts.pop("detect")
    veto = res["collisions"] > bsum["collisions"]
    score = resilience_score(parts, weights, safety_veto=veto)

    return {
        "attack": attack.name, "mode": attack.mode, "n_robots": cfg.n_robots, "seed": cfg.seed,
        "t_start": t0, "duration": t1 - t0, "tampered": attack.tampered,
        "score": score, "parts": parts, "safety_veto": veto,
        "nri": nri, "mttd": mttd, "recovery_time": rec,
        "tp_attack": res["throughput_per_hour"], "tp_base": bsum["throughput_per_hour"],
        "tp_ratio": res["throughput_per_hour"] / bsum["throughput_per_hour"] if bsum["throughput_per_hour"] else None,
        "safety_stops": res["safety_stops"], "collisions": res["collisions"],
        "obstruction_blocks": res["obstruction_blocks"], "near_collisions": res["near_collisions"],
        "emergency_stops": res["emergency_stops"], "safety_events": res["safety_events"],
        "safety_events_base": bsum["safety_events"],
        "wrong_deliveries": res["wrong_deliveries"], "duplicates": res["duplicate_completions"],
        "requeued": res["requeued_tasks"], "replans": res["replans"], "yields": res["yields"],
        "stalls": res["stalls_detected"], "rescues": res["rescues"], "reboots": res["reboots"],
        "frozen_at_end": res["frozen_at_end"],
        # raw material to re-score offline (weights, RTO, recovery rule, detection target) without re-simulating
        "n_ticks": n, "tasks_completed": res["tasks_completed"], "tasks_completed_base": bsum["tasks_completed"],
        "bad_events": bad,
        "series": list(att_series), "base_series": list(base_series),
        "detect_events": [(t, kind) for t, kind, _ in sim.manager.events if kind in DETECT_KINDS],
        "max_blocked_streak": res["max_blocked_streak"], "blocked_at_end": res["blocked_at_end"],
        # H2 (WP3): ground-truth-labelled alert and action counters; absent from rows written before WP3
        "alert_stats": alert_stats(sim, t0),
        # the paired no-attack run of the same configuration: its alerts and actions are all false (clean-run noise)
        "base_alert_stats": base.get("alert_stats"),
    }
