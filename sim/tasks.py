"""Order stream built from benchmark start/goal pairs (pickup -> dropoff)."""
from __future__ import annotations

import random
from dataclasses import dataclass

from sim.world import Cell, ScenEntry


@dataclass
class Task:
    id: int
    pickup: Cell
    dropoff: Cell
    created: int


class TaskStream:
    """Releases tasks either closed-loop (keep `backlog` pending) or Poisson-open-loop."""

    def __init__(self, entries: list[ScenEntry], backlog: int | None, rate: float | None, rng: random.Random):
        self.entries, self.backlog, self.rate, self.rng = entries, backlog, rate, rng
        self.next = 0

    def exhausted(self) -> bool:
        return self.next >= len(self.entries)

    def _make(self, t: int) -> Task | None:
        if self.exhausted():
            return None
        e = self.entries[self.next]
        task = Task(self.next, e.start, e.goal, t)
        self.next += 1
        return task

    def release(self, t: int, pending: int) -> list[Task]:
        out: list[Task] = []
        if self.rate is not None:
            # Poisson arrivals approximated per tick (rate < 1 task/tick)
            n = 0
            p = self.rate
            while p > 0 and self.rng.random() < min(p, 1.0):
                n += 1
                p -= 1.0
            want = n
        else:
            want = max(0, (self.backlog or 0) - pending)
        for _ in range(want):
            task = self._make(t)
            if task is None:
                break
            out.append(task)
        return out
