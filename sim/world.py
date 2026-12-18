"""Grid world: MovingAI .map / .scen parsing and BFS distance maps."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path

Cell = tuple[int, int]
PASSABLE = ".GS"  # MovingAI passable terrain symbols


class Grid:
    def __init__(self, width: int, height: int, free: list[bool]):
        assert len(free) == width * height
        self.width, self.height, self.free = width, height, free
        self._nbrs: dict[Cell, list[Cell]] = {}
        self._dist: dict[Cell, list[int]] = {}

    @classmethod
    def from_map_file(cls, path, region=None) -> "Grid":
        lines = Path(path).read_text().splitlines()
        i = lines.index("map")
        header = dict(l.split(None, 1) for l in lines[:i] if l.strip() and " " in l)
        w, h = int(header["width"]), int(header["height"])
        free: list[bool] = []
        for row in lines[i + 1 : i + 1 + h]:
            free.extend(ch in PASSABLE for ch in row[:w].ljust(w, "@"))
        if region is not None:               # keep original coordinates, block everything outside
            x0, y0, x1, y1 = region
            for y in range(h):
                for x in range(w):
                    if not (x0 <= x < x1 and y0 <= y < y1):
                        free[y * w + x] = False
        return cls(w, h, free)

    def free_cells(self) -> list[Cell]:
        return [(x, y) for y in range(self.height) for x in range(self.width) if self.free[y * self.width + x]]

    def idx(self, c: Cell) -> int:
        return c[1] * self.width + c[0]

    def passable(self, c: Cell) -> bool:
        x, y = c
        return 0 <= x < self.width and 0 <= y < self.height and self.free[self.idx(c)]

    def neighbors(self, c: Cell) -> list[Cell]:
        """4-connected passable neighbours (cached)."""
        n = self._nbrs.get(c)
        if n is None:
            x, y = c
            n = [p for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if self.passable(p)]
            self._nbrs[c] = n
        return n

    def dist_to(self, goal: Cell) -> list[int]:
        """BFS distance from every cell to `goal` (-1 if unreachable), cached."""
        d = self._dist.get(goal)
        if d is None:
            d = [-1] * (self.width * self.height)
            d[self.idx(goal)] = 0
            q = deque([goal])
            while q:
                c = q.popleft()
                dc = d[self.idx(c)]
                for n in self.neighbors(c):
                    k = self.idx(n)
                    if d[k] < 0:
                        d[k] = dc + 1
                        q.append(n)
            if len(self._dist) > 256:
                self._dist.pop(next(iter(self._dist)))
            self._dist[goal] = d
        return d


def shortest_path(grid: Grid, start: Cell, goal: Cell) -> list[Cell] | None:
    """Unreserved shortest path (what an attacker without fleet knowledge would send)."""
    d = grid.dist_to(goal)
    if d[grid.idx(start)] < 0:
        return None
    path, c = [start], start
    while c != goal:
        c = min(grid.neighbors(c), key=lambda n: d[grid.idx(n)] if d[grid.idx(n)] >= 0 else 10**9)
        path.append(c)
    return path


@dataclass(frozen=True)
class ScenEntry:
    start: Cell
    goal: Cell
    optimal: float


def load_scen(path) -> list[ScenEntry]:
    out = []
    for line in Path(path).read_text().splitlines():
        f = line.split("\t")
        if len(f) < 9 or f[0] == "version":
            continue
        s, g = (int(f[4]), int(f[5])), (int(f[6]), int(f[7]))
        if s != g:
            out.append(ScenEntry(s, g, float(f[8])))
    return out
