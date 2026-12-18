"""Simulation loop. Tick order: attacks -> deliver msgs -> manager -> robots move
-> robots report -> metrics."""
from __future__ import annotations

import random

from sim.channel import MANAGER, Channel
from sim.config import SimConfig
from sim.fleet_manager import FleetManager
from sim.metrics import Metrics
from sim.planner import Planner, Reservations
from sim.robot import Robot, block_reason, resolve_blocked
from sim.tasks import TaskStream
from sim.world import Grid, ScenEntry, load_scen


class Simulation:
    def __init__(self, cfg: SimConfig, attacks=()):
        self.cfg = cfg
        self.rng = random.Random(cfg.seed)
        self.grid = Grid.from_map_file(cfg.map_path, cfg.region)
        n = cfg.n_robots
        if cfg.task_model == "flow":
            starts, entries = self._flow_setup(n)
        else:
            entries = load_scen(cfg.scen_path)
            # robots start on distinct benchmark cells taken from the END of the scenario file
            starts, tail = [], entries[::-1]
            for e in tail:
                for c in (e.start, e.goal):
                    if c not in starts and len(starts) < n:
                        starts.append(c)
            assert len(starts) == n, "scenario file too small for requested fleet"
            entries = entries[: max(1, len(entries) - (len(tail) // 2 + 1))]
        self.robots = [Robot(i, c) for i, c in enumerate(starts)]
        self.stream = TaskStream(entries,
                                 backlog=cfg.backlog if cfg.backlog is not None else n,
                                 rate=cfg.arrival_rate, rng=self.rng)
        self.tasks_all: dict[int, object] = {}

        self.channel = Channel(cfg.latency, cfg.packet_loss, cfg.seed)
        res = Reservations()
        self.manager = FleetManager(Planner(self.grid, res), res, self.channel,
                                    {r.id: r.pos for r in self.robots}, cfg,
                                    stations=getattr(self, "_stations", None),
                                    bays=getattr(self, "_bays", None))
        self.metrics = Metrics(n)
        for r in self.robots:
            r.validator = self._valid_path
        self.attacks = list(attacks)
        for a in self.attacks:
            a.install(self)
        self.t = 0
        self.reboots = 0

    def _flow_setup(self, n: int):
        """Pick in storage aisles (x>=27), deliver to packing stations on the left wall;
        robots start spread over the open depot area."""
        g, rng = self.grid, self.rng
        free = g.free_cells()
        stations = [(1, y) for y in range(1, g.height, 6) if g.passable((1, y))][: self.cfg.n_stations]
        storage = [c for c in free if c[0] >= 27]
        depot = [c for c in free if 3 <= c[0] <= 22 and c not in stations]
        starts = rng.sample(depot, n)
        self._stations, self._bays = set(stations), depot
        entries = [ScenEntry(rng.choice(storage), rng.choice(stations), 0.0) for _ in range(6000)]
        return starts, entries

    def _valid_path(self, path) -> bool:
        """Robot-side sanity check: every step stays or moves to a passable 4-neighbour."""
        if not path or not self.grid.passable(path[0]):
            return False
        return all(b == a or (self.grid.passable(b) and abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1)
                   for a, b in zip(path, path[1:]))

    # ------------------------------------------------------------------ loop
    def step(self) -> None:
        t = self.t
        for a in self.attacks:
            a.on_tick(self, t)
        inbox = self.channel.deliver(t)
        for r in self.robots:
            for msg in inbox.get(r.id, []):
                if msg.kind == "cmd":
                    r.receive_cmd(msg.payload)

        new = self.stream.release(t, len(self.manager.pending))
        for task in new:
            self.metrics.task_created(task.id, t)
            self.tasks_all[task.id] = task
        self.manager.step(t, inbox.get(MANAGER, []), new)

        base_blocked = resolve_blocked(self.robots)
        blocked = base_blocked
        for a in self.attacks:
            blocked = a.modify_blocked(self, t, blocked)
        estops = blocked - base_blocked           # false stops injected by a perception attack
        if estops:                                # followers must react to the forced stop (no rear-end hits)
            removed = base_blocked - blocked      # blocks an attack suppressed on purpose (missed obstacle)
            blocked = (resolve_blocked(self.robots, forced=estops) | estops) - removed
        before = [r.pos for r in self.robots]
        done, new_blocks = [], 0
        by_reason = {"obstacle": 0, "conflict": 0, "estop": 0}
        for r in self.robots:
            is_blocked = r.path is not None and r.id in blocked
            if is_blocked and not r.was_blocked:
                new_blocks += 1
                by_reason["estop" if r.id in estops else block_reason(r, self.robots, blocked)] += 1
            r.was_blocked = is_blocked
            tid = r.commit(is_blocked)
            if tid is not None:
                task = self.tasks_all.get(tid)
                if task is not None and r.pos != task.dropoff:
                    self.metrics.wrong_deliveries += 1      # reported done, but not at the dropoff
                else:
                    done.append(tid)
        for v in self.robots:                 # hard reboot of frozen robots by an adjacent rescuer
            if v.frozen:
                helper = any(o.rescue_target == v.id and not o.frozen
                             and abs(o.pos[0] - v.pos[0]) + abs(o.pos[1] - v.pos[1]) == 1 for o in self.robots)
                v.reboot_progress = v.reboot_progress + 1 if helper else 0
                if v.reboot_progress >= self.cfg.reboot_ticks:
                    v.frozen, v.reboot_progress = False, 0
                    self.reboots += 1
                    for o in self.robots:
                        if o.rescue_target == v.id:
                            o.rescue_target = None
        for r in self.robots:
            self.channel.send(r.id, MANAGER, "status", r.status(t), t)

        self.metrics.tick(t, [r.state for r in self.robots], new_blocks,
                          any(r.pos != b for r, b in zip(self.robots, before)), done,
                          [r.pos for r in self.robots], new_by_reason=by_reason)
        self.t += 1

    def run(self) -> dict:
        for _ in range(self.cfg.n_ticks):
            self.step()
        out = self.metrics.summary(self.cfg.n_ticks, self.cfg.tick_seconds, self.cfg.warmup_ticks)
        out.update(
            n_robots=self.cfg.n_robots,
            requeued_tasks=self.manager.requeued,
            replans=self.manager.replans,
            stalls_detected=self.manager.stalls,
            move_aborts=self.manager.move_aborts,
            rescues=self.manager.rescues,
            reboots=self.reboots,
            frozen_at_end=sum(r.frozen for r in self.robots),
            yields=self.manager.yields,
            anomalies_detected=self.manager.anomalies,
            deviations_detected=self.manager.deviations,
            adopted_tasks=self.manager.adopted,
            max_blocked_streak=max(r.max_streak for r in self.robots),
            blocked_at_end=sum(r.state == "blocked" for r in self.robots),
            rejected_commands=sum(r.rejected_cmds for r in self.robots),
            invalid_commands_blocked=sum(r.invalid_cmds for r in self.robots),
            tampered=sum(a.tampered for a in self.attacks),
            plan_failures=self.manager.plan_failures,
            messages_sent=self.channel.sent,
            messages_dropped=self.channel.dropped,
            messages_lost=self.channel.lost,
            alerts_missed=len(self.manager.missed),
            alerts_injected=self.manager.false_alerts,
            alerts_stale=self.manager.stale_alerts,
            detections=len([e for e in self.manager.events if e[1] == "offline"]),
        )
        return out
