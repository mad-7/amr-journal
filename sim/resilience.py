"""Normalized resilience components, weighted score, and AUC-based index.
All components are in [0, 1], 1 = best. Weights are policy choices (see docs plan)."""
from __future__ import annotations

DEFAULT_WEIGHTS = {"ops": 0.35, "recovery": 0.25, "detect": 0.20, "safety": 0.15, "integrity": 0.05}


def p_ops(attack_tp: float, baseline_tp: float) -> float:
    return min(1.0, attack_tp / baseline_tp) if baseline_tp > 0 else 0.0


def p_recovery(rto: float, actual: float | None) -> float:
    if actual is None:       # never recovered inside the window
        return 0.0
    return 1.0 if actual <= 0 else min(1.0, rto / actual)


def p_detect(target: float, mttd: float | None) -> float:
    if mttd is None:         # never detected
        return 0.0
    return 1.0 if mttd <= 0 else min(1.0, target / mttd)


def p_safety(baseline_events: float, attack_events: float) -> float:
    if baseline_events > 0:
        return max(0.0, 1.0 - (attack_events - baseline_events) / baseline_events)
    return 1.0 if attack_events <= 0 else 0.0


def p_integrity(bad: float, total: float) -> float:
    return 1.0 - bad / total if total > 0 else 1.0


def resilience_score(parts: dict[str, float], weights: dict[str, float] = DEFAULT_WEIGHTS,
                     safety_veto: bool = False, veto_cap: float = 60.0) -> float:
    score = 100.0 * sum(weights[k] * parts[k] for k in weights)
    return min(score, veto_cap) if safety_veto else score


def normalized_resilience_index(attack_series: list[float], baseline_series: list[float],
                                t_d: int, window: int) -> float:
    """Sum(attack perf) / sum(baseline perf) over [t_d, t_d+window)."""
    a = sum(attack_series[t_d:t_d + window])
    b = sum(baseline_series[t_d:t_d + window])
    return a / b if b > 0 else 0.0
