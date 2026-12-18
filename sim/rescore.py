"""Offline re-scoring of a stored result row with different scoring choices (weights, RTO, recovery rule,
detection target, safety budget) - no simulation needed. Requires rows that contain the stored series
(`series`, `base_series`, `detect_events`, ...), i.e. produced after those fields were added to evaluate.py.

With default parameters the re-computed score equals the stored one (checked in the tests)."""
from __future__ import annotations

from sim.evaluate import EvalParams, detection_time, recovery_time
from sim.resilience import (DEFAULT_WEIGHTS, normalized_resilience_index, p_detect, p_integrity, p_recovery,
                         resilience_score)


def has_series(r: dict) -> bool:
    return all(k in r for k in ("series", "base_series", "detect_events", "bad_events", "n_ticks"))


def rescore(r: dict, params: EvalParams | None = None, weights: dict | None = None,
            veto_cap: float = 60.0) -> dict:
    """Return {'score', 'parts', 'recovery_time', 'mttd'} for row `r` under the given scoring choices."""
    params = params or EvalParams()
    weights = dict(weights or DEFAULT_WEIGHTS)
    att, base = r["series"], r["base_series"]
    t0 = r["t_start"]
    t1 = t0 + r["duration"]
    win_end = min(r["n_ticks"], t1 + 2 * params.rto)
    nri = normalized_resilience_index(att, base, t0, win_end - t0)
    rec = recovery_time(att, base, t0, t1, params)
    mttd = detection_time([(t, k, None) for t, k in r["detect_events"]], t0, win_end)

    def per100(events: float, tasks: float) -> float:
        return 100.0 * events / max(1, tasks)

    d_safe = max(0.0, per100(r["safety_events"], r["tasks_completed"])
                 - per100(r["safety_events_base"], r["tasks_completed_base"]))
    parts = {
        "ops": min(1.0, nri),
        "recovery": p_recovery(params.rto, rec),
        "detect": p_detect(params.detect_target, mttd) if "detect" in r["parts"] else None,
        "safety": max(0.0, 1.0 - d_safe / params.safety_budget),
        "integrity": p_integrity(r["bad_events"], r["tasks_completed"] + r["wrong_deliveries"]),
    }
    if parts["detect"] is None:                     # nothing to detect: drop the component, renormalise
        weights.pop("detect", None)
        z = sum(weights.values())
        weights = {k: v / z for k, v in weights.items()}
        parts.pop("detect")
    score = resilience_score(parts, weights, safety_veto=r["safety_veto"], veto_cap=veto_cap)
    return {"score": score, "parts": parts, "recovery_time": rec, "mttd": mttd}
