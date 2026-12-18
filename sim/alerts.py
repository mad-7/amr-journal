"""Alerts and trigger modes: the interface between detectors and the recovery layer.

Detectors (in `FleetManager`) look at robot status messages and raise an `Alert` (tick, kind, robot).
The recovery layer acts on an alert (abort, requeue, rescue, replan). `trigger_mode` decides which detectors
are active, i.e. which alerts can trigger recovery. The recovery actions themselves do not depend on the mode.

kind         detector                                                         generic-ness
offline      heartbeat watchdog: no status for `watchdog_timeout` ticks       generic
noprogress   robot expected to move, reported position unchanged for           generic
             `generic_timeout` ticks (any cause, no attack knowledge)
anomaly      task mismatch: robot executes a task the manager did not assign  attack-specific
deviation    reported position is off the issued route                        attack-specific
stall        controller wants to move, nothing blocks it, position unchanged   attack-specific
             for `stall_ticks` ticks (motion-termination signature)
cusum        one-sided CUSUM on the progress toward the goal of the assigned   statistical (C2b)
             task, fitted on clean runs only (experiments/stat_detector.py)
intent       one-sided CUSUM on 'the controller wants to move, nothing blocks    statistical (C2s,
             it, the position does not change' (the signal of `stall`),          stage G)
             fitted on clean runs only
"""
from __future__ import annotations

from typing import NamedTuple


class Alert(NamedTuple):
    t: int
    kind: str
    robot: int
    injected: bool = False     # a false alert injected by `fpr` (never a real detection)


class Action(NamedTuple):
    """An alert-triggered recovery action that was really taken (requeue, abort, abort+requeue, rescue).
    `robot` is the robot acted on (for a rescue: the victim); `kind` is the alert kind that triggered it."""
    t: int
    kind: str
    robot: int
    injected: bool = False


# legacy: the detectors of the first study (all four, fused with recovery in the original code; no generic timeout)
# generic (C1): watchdog + generic no-progress timeout
# ids (C2): generic detectors plus the attack-specific ones
TRIGGER_MODES = {
    "legacy": frozenset({"offline", "anomaly", "deviation", "stall"}),
    "generic": frozenset({"offline", "noprogress"}),
    "ids": frozenset({"offline", "noprogress", "anomaly", "deviation", "stall"}),
    # stat (C2b, WP6): generic detectors plus a statistical detector that knows no attack (fitted on clean runs)
    "stat": frozenset({"offline", "noprogress", "cusum"}),
    # stati (C2s, stage G): a CUSUM on the signal the rule-based stall detector uses, with the same fitting rule
    "stati": frozenset({"offline", "noprogress", "intent"}),
    # stallonly (C1s, stage H): the generic detectors plus the stall detector, without the attack-specific `anomaly` and `deviation`.
    # The persistence of the stall detector is cfg.stall_ticks.
    "stallonly": frozenset({"offline", "noprogress", "stall"}),
}
