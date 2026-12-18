"""Robot: follows a received path; local safety layer blocks conflicting moves."""
from __future__ import annotations

from sim.channel import Command
from sim.world import Cell


class Robot:
    def __init__(self, rid: int, pos: Cell):
        self.id = rid
        self.pos = pos
        self.path: list[Cell] | None = None
        self.idx = 0
        self.task_id: int | None = None
        self.pickup_index = 0
        self.picked = False
        self.last_done: int | None = None
        self.state = "idle"        # idle | moving | waiting | blocked
        self.rejected_cmds = 0     # busy / start cell inconsistent with true position
        self.invalid_cmds = 0      # malformed path caught by the validator
        self.validator = None      # callable(path) -> bool, set by the simulation
        self.was_blocked = False
        self.blocked_streak = 0    # consecutive blocked ticks
        self.max_streak = 0
        self.frozen = False        # actuation attack: motors dead until rebooted by a rescuer
        self.reboot_progress = 0
        self.rescue_target: int | None = None   # victim this robot was sent to reboot

    def receive_cmd(self, cmd: Command) -> None:
        if self.frozen:
            self.rejected_cmds += 1   # the controller is alive but cannot actuate
            return
        if cmd.abort:
            if self.path is not None and cmd.task_id == self.task_id:
                self.path, self.task_id, self.state = None, None, "idle"
                self.blocked_streak = 0
            return
        if self.validator is not None and not self.validator(cmd.path):
            self.invalid_cmds += 1
            return
        is_replan = (cmd.replan and self.path is not None and cmd.task_id == self.task_id)
        if (self.path is not None and not is_replan) or not cmd.path or cmd.path[0] != self.pos:
            self.rejected_cmds += 1   # busy, or command inconsistent with actual position
            return
        self.path, self.idx = list(cmd.path), 0
        self.pickup_index = cmd.pickup_index
        if not is_replan:
            self.task_id, self.picked = cmd.task_id, False
            self.rescue_target = cmd.rescue_for

    def want_move(self) -> bool:
        """Does the controller want to leave the current cell (regardless of dead actuators)?"""
        return self.path is not None and self.idx + 1 < len(self.path) and self.path[self.idx + 1] != self.pos

    def target(self) -> Cell:
        """Cell the robot will physically occupy next tick."""
        if self.frozen or self.path is None or self.idx + 1 >= len(self.path):
            return self.pos
        return self.path[self.idx + 1]

    def commit(self, blocked: bool) -> int | None:
        """Apply this tick's decision. Returns task id if the task finished now."""
        if self.frozen:
            self.state = "stalled" if self.path is not None else "idle"
            return None
        if self.path is None:
            self.state = "idle"
            return None
        self.blocked_streak = self.blocked_streak + 1 if blocked else 0
        self.max_streak = max(self.max_streak, self.blocked_streak)
        if blocked:
            self.state = "blocked"
        else:
            nxt = self.target()
            self.state = "moving" if nxt != self.pos else "waiting"
            if self.idx + 1 < len(self.path):
                self.idx += 1
                self.pos = self.path[self.idx]
        if self.idx >= self.pickup_index:
            self.picked = True
        if self.idx >= len(self.path) - 1:
            done = self.task_id
            self.last_done = done
            self.path, self.task_id = None, None
            return done
        return None

    def status(self, t: int) -> dict:
        return {
            "id": self.id,
            "pos": self.pos,
            "state": "idle" if self.path is None else "moving",
            "last_done": self.last_done,
            "task_id": self.task_id,
            "picked": self.picked,
            "blocked_streak": self.blocked_streak,
            "wants_move": self.want_move(),   # controller intent; a frozen robot still wants to move
            "t": t,
        }


def block_reason(r: Robot, robots: list[Robot], blocked: set[int]) -> str:
    """Why robot r was held back this tick:
    'obstacle' - its target cell is occupied by a robot that stays there (queueing behind a stopped,
                 frozen or waiting robot): an operational delay, not a hazard;
    'conflict' - two robots would have entered the same cell or swapped cells: a near-collision the
                 local safety layer had to prevent."""
    tgt = r.target()
    for o in robots:
        if o is r or o.pos != tgt:
            continue
        if o.target() == r.pos:          # head-on swap: both want each other's cell
            return "conflict"
        if o.id in blocked or o.target() == o.pos:
            return "obstacle"
    return "conflict"


def resolve_blocked(robots: list[Robot], forced: frozenset | set = frozenset()) -> set[int]:
    """Local safety layer: return ids of robots that must NOT move this tick
    (target occupied by a robot that stays, same-target or swap conflicts).
    `forced` = robots that stop for external reasons (e.g. a false emergency stop); they are
    treated as stationary so that followers do not drive into them."""
    tgt = {r.id: (r.pos if r.id in forced else r.target()) for r in robots}
    blocked: set[int] = set()
    while True:
        final = {r.id: (r.pos if (r.id in blocked or tgt[r.id] == r.pos) else tgt[r.id]) for r in robots}
        new: set[int] = set()
        for r in robots:
            if r.id in blocked or tgt[r.id] == r.pos:
                continue
            for o in robots:
                if o is r:
                    continue
                if final[o.id] == tgt[r.id]:
                    o_moving = o.id not in blocked and tgt[o.id] != o.pos
                    if not o_moving or o.id < r.id:
                        new.add(r.id)
                        break
                elif o.pos == tgt[r.id] and final[o.id] == r.pos:   # swap
                    new.update((r.id, o.id))
                    break
        if not new - blocked:
            return blocked
        blocked |= new
