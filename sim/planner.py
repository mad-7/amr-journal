"""Space-time A* with a shared reservation table (prioritized planning)."""
from __future__ import annotations

import heapq
import itertools

from sim.world import Cell, Grid


class Reservations:
    """Vertex/edge reservations plus open-ended 'holds' for parked robots."""

    def __init__(self):
        self.vertex: dict[tuple[int, Cell], object] = {}
        self.edge: dict[tuple[int, Cell, Cell], object] = {}
        self.holds: dict[Cell, tuple[int, object]] = {}   # cell -> (from_tick, owner)
        self.last: dict[Cell, int] = {}                    # last reserved tick per cell
        self._keys: dict[object, tuple[list, list]] = {}
        self._hold_of: dict[object, Cell] = {}

    def hold(self, owner, cell: Cell, t: int) -> None:
        self.holds[cell] = (t, owner)
        self._hold_of[owner] = cell

    def release(self, owner) -> None:
        vk, ek = self._keys.pop(owner, ([], []))
        for k in vk:
            if self.vertex.get(k) == owner:
                del self.vertex[k]
        for k in ek:
            if self.edge.get(k) == owner:
                del self.edge[k]
        c = self._hold_of.pop(owner, None)
        if c is not None and self.holds.get(c, (0, None))[1] == owner:
            del self.holds[c]

    def reserve(self, owner, cells: list[Cell], t0: int, hold: bool = True) -> None:
        """cells[k] is the owner's cell at tick t0+k; last cell becomes an open-ended hold
        unless hold=False (then the caller must make sure the robot leaves)."""
        vk, ek = self._keys.setdefault(owner, ([], []))
        for k, c in enumerate(cells):
            T = t0 + k
            self.vertex[(T, c)] = owner
            vk.append((T, c))
            if self.last.get(c, -1) < T:
                self.last[c] = T
            if k and cells[k - 1] != c:
                self.edge[(T - 1, cells[k - 1], c)] = owner
                ek.append((T - 1, cells[k - 1], c))
        if hold:
            self.hold(owner, cells[-1], t0 + len(cells) - 1)

    def blocked_vertex(self, owner, T: int, c: Cell) -> bool:
        o = self.vertex.get((T, c))
        if o is not None and o != owner:
            return True
        h = self.holds.get(c)
        return h is not None and h[1] != owner and T >= h[0]

    def blocked_edge(self, owner, T: int, a: Cell, b: Cell) -> bool:
        """Moving a->b during [T, T+1] conflicts with someone moving b->a."""
        o = self.edge.get((T, b, a))
        return o is not None and o != owner

    def held_by_other(self, cell: Cell, owner) -> bool:
        h = self.holds.get(cell)
        return h is not None and h[1] != owner


class Planner:
    def __init__(self, grid: Grid, res: Reservations, max_expansions: int = 40_000):
        self.grid, self.res, self.max_expansions = grid, res, max_expansions

    def plan(self, start: Cell, goal: Cell, t_start: int, owner) -> list[Cell] | None:
        """Return cells [c0..cn] with c0=start at tick t_start, cn=goal; None if no plan."""
        g, res = self.grid, self.res
        h = g.dist_to(goal)
        hs = h[g.idx(start)]
        if hs < 0 or res.held_by_other(goal, owner):
            return None
        max_t = 2 * hs + 100
        goal_free_after = res.last.get(goal, -1)
        tie = itertools.count()
        open_: list = [(t_start + hs, hs, next(tie), t_start, start)]
        parent: dict = {(t_start, start): None}
        expansions = 0
        while open_:
            _, _, _, t, cell = heapq.heappop(open_)
            if cell == goal and t > goal_free_after:
                path = []
                key = (t, cell)
                while key is not None:
                    path.append(key[1])
                    key = parent[key]
                path.reverse()
                return path
            expansions += 1
            if expansions > self.max_expansions:
                return None
            if t - t_start >= max_t:
                continue
            nt = t + 1
            for nc in (*g.neighbors(cell), cell):
                key = (nt, nc)
                if key in parent or res.blocked_vertex(owner, nt, nc):
                    continue
                if nc != cell and res.blocked_edge(owner, t, cell, nc):
                    continue
                parent[key] = (t, cell)
                hn = h[g.idx(nc)]
                heapq.heappush(open_, (nt + hn, hn, next(tie), nt, nc))
        return None
