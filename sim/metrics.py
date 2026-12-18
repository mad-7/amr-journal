"""Ground-truth metrics collected by the simulator (not by the fleet manager)."""
from __future__ import annotations

import math


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    return s[min(len(s) - 1, math.ceil(q * len(s)) - 1)]


class Metrics:
    DEADLOCK_TICKS = 30

    def __init__(self, n_robots: int):
        self.n_robots = n_robots
        self.state_ticks = {"idle": 0, "moving": 0, "waiting": 0, "blocked": 0, "stalled": 0}
        self.created: dict[int, int] = {}
        self.completed: dict[int, int] = {}
        self.completions_per_tick: list[int] = []   # throughput time series (for AUC index)
        self.blocked_per_tick: list[int] = []       # robots blocked per tick (safety proxy)
        self.safety_stops = 0                        # ALL transitions into 'blocked' (kept for compatibility)
        # by cause: obstacle = queueing behind a stationary robot (delay, not a hazard);
        # conflict = near-collision prevented by the safety layer; estop = false emergency stop (attack)
        self.block_events = {"obstacle": 0, "conflict": 0, "estop": 0}
        self.duplicate_completions = 0
        self.collisions = 0
        self.rogue_completions = 0
        self.wrong_deliveries = 0
        self.deadlock_tick: int | None = None
        self._stuck = 0

    def task_created(self, task_id: int, t: int) -> None:
        self.created[task_id] = t

    def tick(self, t: int, states: list[str], new_blocks: int, moved_any: bool, done_ids: list[int],
             positions: list, new_by_reason: dict | None = None) -> None:
        for s in states:
            self.state_ticks[s] += 1
        self.safety_stops += new_blocks
        for k, v in (new_by_reason or {}).items():
            self.block_events[k] += v
        n_blocked = states.count("blocked")
        self.blocked_per_tick.append(n_blocked)
        if len(set(positions)) < len(positions):
            self.collisions += 1
        fresh = 0
        for tid in done_ids:
            if tid < 0:                       # attacker-injected "task": not a real order
                self.rogue_completions += 1
            elif tid in self.completed:
                self.duplicate_completions += 1
            else:
                self.completed[tid] = t
                fresh += 1
        self.completions_per_tick.append(fresh)
        # crude deadlock detector: blocked robots exist and nobody moves for N ticks
        if n_blocked and not moved_any and not fresh:
            self._stuck += 1
            if self._stuck >= self.DEADLOCK_TICKS and self.deadlock_tick is None:
                self.deadlock_tick = t - self._stuck + 1
        else:
            self._stuck = 0

    def summary(self, n_ticks: int, tick_seconds: float, warmup: int) -> dict:
        done = [(tid, self.created[tid], t) for tid, t in self.completed.items() if t >= warmup]
        cycle = [(d - c) * tick_seconds for _, c, d in done]
        hours = max(1e-9, (n_ticks - warmup) * tick_seconds / 3600.0)
        robot_ticks = max(1, sum(self.state_ticks.values()))
        active = robot_ticks - self.state_ticks["idle"]
        return {
            "tasks_created": len(self.created),
            "tasks_completed": len(self.completed),
            "throughput_per_hour": len(done) / hours,
            "cycle_time_mean_s": sum(cycle) / len(cycle) if cycle else None,
            "cycle_time_p95_s": percentile(cycle, 0.95),
            "completion_rate": len(self.completed) / max(1, len(self.created)),
            "robot_utilization": active / robot_ticks,
            "robot_idle_share": self.state_ticks["idle"] / robot_ticks,
            "robot_waiting_share": self.state_ticks["waiting"] / robot_ticks,
            "robot_blocked_share": self.state_ticks["blocked"] / robot_ticks,
            "robot_stalled_share": self.state_ticks["stalled"] / robot_ticks,
            "safety_stops": self.safety_stops,          # all blocked events (alias: blocked_events)
            "obstruction_blocks": self.block_events["obstacle"],
            "near_collisions": self.block_events["conflict"],
            "emergency_stops": self.block_events["estop"],
            "safety_events": (self.block_events["conflict"] + self.block_events["estop"]
                              + self.collisions),
            "collisions": self.collisions,
            "duplicate_completions": self.duplicate_completions,
            "rogue_completions": self.rogue_completions,
            "wrong_deliveries": self.wrong_deliveries,
            "deadlock_tick": self.deadlock_tick,
        }
