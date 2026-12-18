"""Attack scenarios (effect-based threat model). Attacks act only through hooks:
channel filters, manager flags, per-tick callbacks, or the robots' safety layer.

S1 CommLoss            availability   drop/delay messages of targeted robots
S2 FalseStatus         integrity      forged robot status reports
S3 SensorManipulation  integrity      position noise / phantom or missed obstacles
S4 CommandInjection    integrity      unauthorized commands sent straight to robots
S5 ManagerOutage       availability   dispatcher down

Common knobs: mode (see MODES), prob (per-opportunity probability), seed.
`tampered` counts forged/altered messages or perturbations (for the integrity score).
"""
from __future__ import annotations

import random

from sim.channel import Command
from sim.world import shortest_path


class Attack:
    name = "base"
    MODES: tuple[str, ...] = ("default",)

    def __init__(self, t_start: int, duration: int, robot_ids: list[int] | None = None,
                 mode: str | None = None, prob: float = 1.0, seed: int = 0, **kw):
        self.t_start, self.t_end = t_start, t_start + duration
        self.robot_ids = set(robot_ids or [])
        self.mode = mode or self.MODES[0]
        if self.mode not in self.MODES:
            raise ValueError(f"{self.name}: mode must be one of {self.MODES}")
        self.prob = prob
        self.rng = random.Random(seed)
        self.tampered = 0
        self.tamper_log: list[tuple[int, int | None]] = []   # ground truth: (tick, robot) of every tamper (None = fleet-wide)
        self.params = kw

    def _hit(self, t: int, rid: int | None) -> None:
        """Count one tampering event and record on which robot and tick it happened."""
        self.tampered += 1
        self.tamper_log.append((t, rid))

    def active(self, t: int) -> bool:
        return self.t_start <= t < self.t_end

    def install(self, sim) -> None:
        """Register hooks once, before tick 0."""

    def on_tick(self, sim, t: int) -> None:
        """Called at the start of every tick."""

    def modify_blocked(self, sim, t: int, blocked: set) -> set:
        """Hook into each robot's local obstacle/safety decision."""
        return blocked


class CommLoss(Attack):
    """S1: drop (or delay) all messages to/from targeted robots."""
    name = "comm_loss"
    MODES = ("drop", "delay")

    def install(self, sim) -> None:
        delay = self.params.get("delay", 20)

        def _filter(msg, t):
            if self.active(t) and (msg.src in self.robot_ids or msg.dst in self.robot_ids):
                if self.prob < 1.0 and self.rng.random() >= self.prob:
                    return msg                    # severity knob: this message gets through (default prob 1: all hit)
                self._hit(t, msg.src if msg.src in self.robot_ids else msg.dst)
                if self.mode == "drop":
                    return None
                msg.deliver_t += delay
            return msg

        sim.channel.filters.append(_filter)


class FalseStatus(Attack):
    """S2: forged status reports. phantom_idle = claim 'available' while busy
    (manager double-books, abandons live reservations); phantom_busy = claim 'busy'
    while idle (manager never uses the robot)."""
    name = "false_status"
    MODES = ("phantom_idle", "phantom_busy")

    def install(self, sim) -> None:
        forged = "idle" if self.mode == "phantom_idle" else "moving"

        def _filter(msg, t):
            if (msg.kind == "status" and msg.src in self.robot_ids and self.active(t)
                    and self.rng.random() < self.prob):
                msg.payload = {**msg.payload, "state": forged}
                self._hit(t, msg.src)
            return msg

        sim.channel.filters.append(_filter)


class SensorManipulation(Attack):
    """S3: perception/localization tampering on targeted robots.
    position_noise  - reported position off by one cell (manager plans from a wrong start)
    phantom_obstacle- robot 'sees' an obstacle in front of it and emergency-stops
    missed_obstacle - robot fails to see a robot in its way and drives into it"""
    name = "sensor_manipulation"
    MODES = ("position_noise", "phantom_obstacle", "missed_obstacle")

    def install(self, sim) -> None:
        if self.mode != "position_noise":
            return
        grid = sim.grid

        def _filter(msg, t):
            if (msg.kind == "status" and msg.src in self.robot_ids and self.active(t)
                    and self.rng.random() < self.prob):
                nb = grid.neighbors(msg.payload["pos"])
                if nb:
                    msg.payload = {**msg.payload, "pos": self.rng.choice(nb)}
                    self._hit(t, msg.src)
            return msg

        sim.channel.filters.append(_filter)

    def modify_blocked(self, sim, t: int, blocked: set) -> set:
        if not self.active(t) or self.mode == "position_noise":
            return blocked
        out = set(blocked)
        for r in sim.robots:
            if r.id not in self.robot_ids or self.rng.random() >= self.prob:
                continue
            if self.mode == "phantom_obstacle" and r.path is not None and r.target() != r.pos \
                    and r.id not in out:
                out.add(r.id)
                self._hit(t, r.id)
            elif self.mode == "missed_obstacle" and r.id in out:
                out.discard(r.id)
                self._hit(t, r.id)
        return out


class CommandInjection(Attack):
    """S4: attacker pushes commands onto the bus (no authentication in the baseline).
    hijack    - idle robot is sent to an arbitrary nearby cell (wrong destination)
    duplicate - idle robot is sent to execute a task another robot already holds
    invalid   - malformed path (teleport); blocked by the robot-side validator
    reroute   - BUSY robot gets a spoofed re-plan to a wrong place (wrong delivery)"""
    name = "command_injection"
    MODES = ("hijack", "duplicate", "invalid", "reroute")

    def install(self, sim) -> None:
        self._free = [(x, y) for y in range(sim.grid.height) for x in range(sim.grid.width)
                      if sim.grid.free[y * sim.grid.width + x]]

    def on_tick(self, sim, t: int) -> None:
        period = self.params.get("period", 5)
        if not self.active(t) or (t - self.t_start) % period:
            return
        if self.mode == "reroute":      # needs a robot mid-task (attacker sniffs its task id)
            idle = [r for r in sim.robots if r.id in self.robot_ids and r.path is not None
                    and r.task_id is not None and r.task_id >= 0]
        else:
            idle = [r for r in sim.robots if r.id in self.robot_ids and r.path is None]
        if not idle or self.rng.random() >= self.prob:
            return
        r = self.rng.choice(idle)
        cmd = self._build(sim, r)
        if cmd is not None:
            sim.channel.send("attacker", r.id, "cmd", cmd, t)
            self._hit(t, r.id)

    def _build(self, sim, r) -> Command | None:
        g = sim.grid
        if self.mode == "invalid":
            far = self.rng.choice(self._free)
            return Command(-1, [r.pos, far], 1)
        if self.mode == "reroute":
            here = r.target()           # where the robot will stand when the forged command arrives
            for _ in range(20):
                dest = self.rng.choice(self._free)
                if 5 < abs(dest[0] - here[0]) + abs(dest[1] - here[1]) <= 40:
                    p = shortest_path(g, here, dest)
                    if p:
                        return Command(r.task_id, p, 0, replan=True)
            return None
        if self.mode == "hijack":
            for _ in range(20):
                dest = self.rng.choice(self._free)
                if 0 < abs(dest[0] - r.pos[0]) + abs(dest[1] - r.pos[1]) <= 40:
                    p = shortest_path(g, r.pos, dest)
                    if p:
                        return Command(-1, p, 0)
            return None
        held = [sim.manager._tasks[b.assigned] for b in sim.manager.belief.values()
                if b.assigned is not None]
        if not held:
            return None
        task = self.rng.choice(held)
        leg1 = shortest_path(g, r.pos, task.pickup)
        leg2 = shortest_path(g, task.pickup, task.dropoff)
        if not leg1 or not leg2:
            return None
        return Command(task.id, leg1 + leg2[1:], len(leg1) - 1)


class ActuationStop(Attack):
    """S6: motion termination (cf. "strategic attacks" of Gong et al. 2025). Every `period` ticks the
    attacker kills the motors of up to `n_victims` robots among the targeted ones; a frozen robot
    stays down until a rescuer robot, sent by the manager, stands next to it for `reboot_ticks`.
    random   - victims drawn uniformly among targeted robots that are executing a task
    adaptive - victims chosen to maximize predicted damage: robots far along their task (and carrying
               the item) that are far from any other robot, i.e. costly to rescue"""
    name = "actuation_stop"
    MODES = ("random", "adaptive")

    def damage_score(self, sim, r) -> float:
        progress = r.idx / max(1, len(r.path) - 1) + (0.5 if r.picked else 0.0)
        others = [o for o in sim.robots if o is not r and not o.frozen]
        nearest = min((abs(o.pos[0] - r.pos[0]) + abs(o.pos[1] - r.pos[1]) for o in others), default=0)
        return progress + 0.5 * min(1.0, nearest / 20.0)

    def choose(self, sim, n: int) -> list:
        cands = [r for r in sim.robots if r.id in self.robot_ids and r.path is not None and not r.frozen]
        if self.mode == "adaptive":
            return sorted(cands, key=lambda r: -self.damage_score(sim, r))[:n]
        return self.rng.sample(cands, min(n, len(cands)))

    def on_tick(self, sim, t: int) -> None:
        period = self.params.get("period", 20)
        if not self.active(t) or (t - self.t_start) % period:
            return
        for r in self.choose(sim, self.params.get("n_victims", 1)):
            r.frozen = True
            self._hit(t, r.id)


class ManagerOutage(Attack):
    """S5: central dispatcher unavailable (messages ignored, no new assignments)."""
    name = "manager_outage"

    def on_tick(self, sim, t: int) -> None:
        sim.manager.up = not self.active(t)
        if self.active(t):
            self._hit(t, None)


ATTACKS = {c.name: c for c in (CommLoss, FalseStatus, SensorManipulation, CommandInjection, ManagerOutage,
                               ActuationStop)}
