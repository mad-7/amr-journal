"""Central fleet manager: keeps a *belief* about robots from status messages,
allocates tasks (nearest idle), plans conflict-free paths, runs a heartbeat watchdog."""
from __future__ import annotations

import heapq
import random
from collections import deque
from dataclasses import dataclass

from sim.alerts import TRIGGER_MODES, Action, Alert
from sim.channel import MANAGER, Channel, Command
from sim.config import SimConfig
from sim.planner import Planner, Reservations
from sim.tasks import Task
from sim.world import Cell


@dataclass
class Belief:
    pos: Cell
    state: str = "idle"
    last_seen: int = 0
    last_t: int = -1            # send-time of newest accepted status
    online: bool = True
    assigned: int | None = None
    assigned_t: int = 0
    task_id: int | None = None  # task the robot reports executing
    picked: bool = False
    blocked_streak: int = 0
    next_replan: int = 0
    next_abort: int = 0
    route: set | None = None   # cells of the issued plan (deviation monitor)
    last_pos: Cell | None = None   # stall detector: last distinct reported position
    pos_since: int = 0
    stall_flagged: bool = False
    rescue_by: int | None = None   # robot currently sent to reboot this one
    next_rescue: int = 0
    abort_until: int = -1      # statuses sent before this tick predate our abort command
    np_pos: Cell | None = None     # generic no-progress detector: position being watched and since when
    np_since: int = 0
    np_flagged: bool = False
    stall_ack: bool = False    # the stall alert reached the recovery layer (it may be delayed or missed)
    np_ack: bool = False
    cs_key: tuple | None = None    # statistical detector: (task, picked) the progress is measured against
    cs_d: int = 0                  # distance to that goal at the previous status
    cs_s: float = 0.0              # CUSUM statistic
    cs_flagged: bool = False       # a cusum alert was raised and no progress has been seen since
    ci_pos: object = None          # stall-signal CUSUM (intent): position at the previous status
    ci_s: float = 0.0              # its statistic


class FleetManager:
    def __init__(self, planner: Planner, res: Reservations, channel: Channel,
                 start_positions: dict[int, Cell], cfg: SimConfig,
                 stations: set | None = None, bays: list | None = None):
        self.planner, self.res, self.channel, self.cfg = planner, res, channel, cfg
        if cfg.trigger_mode not in TRIGGER_MODES:
            raise ValueError(f"trigger_mode must be one of {sorted(TRIGGER_MODES)}, got {cfg.trigger_mode!r}")
        self._unstarted_after = cfg.latency if cfg.unstarted_timeout is None else max(cfg.latency, cfg.unstarted_timeout)
        if cfg.cusum_action not in ("requeue", "rescue", "both"):
            raise ValueError(f"cusum_action must be requeue, rescue or both, got {cfg.cusum_action!r}")
        dropped = frozenset(cfg.drop_detectors)
        if not dropped <= {"anomaly", "deviation", "stall", "cusum"}:
            raise ValueError(f"drop_detectors may only name anomaly, deviation, stall, cusum; got {sorted(dropped)}")
        self.detectors = TRIGGER_MODES[cfg.trigger_mode] - dropped   # detectors whose alerts reach the recovery layer
        self.alerts: list[Alert] = []                      # every alert that reached recovery
        self.noprogress = 0
        self.cusums = 0
        self.ci_log: list = []                            # (robot, tick, stall signal z) when cfg.cusum_record
        self.cs_log: list = []                            # (robot, tick, progress) when cfg.cusum_record
        self.actions: list[Action] = []                    # alert-triggered recovery actions actually taken
        self.missed: list[Alert] = []                      # alerts lost by the detector (false negatives, `fnr`)
        self.false_alerts = 0                              # injected false alerts delivered (`fpr`)
        self.stale_alerts = 0                              # delayed alerts whose condition was gone at delivery
        self._queue: list = []                             # delayed alerts: (due, seq, kind, robot, task_id, injected)
        self._seq = 0
        self._rng_fn = random.Random(cfg.seed * 1000003 + 1)   # own streams: they never touch the simulation rng
        self._rng_fp = random.Random(cfg.seed * 1000003 + 2)
        self.stations, self.bays = stations or set(), bays or []   # idle robots must not sit on stations
        self.parkings = 0
        self.belief = {rid: Belief(pos) for rid, pos in start_positions.items()}
        self.pending: deque[Task] = deque()
        self._tasks: dict[int, Task] = {}
        self.up = True                       # False = manager outage (attack hook)
        self.events: list[tuple[int, str, object]] = []   # detection log for MTTD/MTTR
        self.requeued = 0
        self.replans = 0
        self.yields = 0
        self.anomalies = 0
        self.adopted = 0
        self.deviations = 0
        self.stalls = 0
        self.move_aborts = 0
        self.rescues = 0
        self.rescue: dict[int, tuple[int, int]] = {}   # rescuer -> (victim, deadline)
        self.rescue_phase: dict[int, str] = {}         # rescuer -> 'abort' | 'go'
        self.plan_failures = 0
        for rid, pos in start_positions.items():
            res.hold(rid, pos, 0)

    # ------------------------------------------------------------------ step
    def step(self, t: int, inbox: list, new_tasks: list[Task]) -> None:
        self.pending.extend(new_tasks)
        if not self.up:
            return                            # inbox is lost while the manager is down
        self._deliver_due(t)
        self._inject_false_alerts(t)
        for msg in inbox:
            if msg.kind == "status":
                self._on_status(msg.payload, t)
        self._watchdog(t)
        for rescuer, (_victim, deadline) in list(self.rescue.items()):
            if t > deadline:
                self._end_rescue(rescuer)
        self._unblock(t)
        self._assign(t)

    def _on_status(self, p: dict, t: int) -> None:
        b = self.belief[p["id"]]
        if p["t"] < b.last_t:
            return                            # stale / out-of-order message
        b.last_t, b.last_seen = p["t"], t
        b.pos, b.state = p["pos"], p["state"]
        b.task_id, b.picked, b.blocked_streak = p.get("task_id"), p.get("picked", False), p.get("blocked_streak", 0)
        if not b.online:
            b.online = True
            self.events.append((t, "online", p["id"]))
        # stall detector: controller wants to move, nothing blocks it, but the position does not change
        trying = bool(p.get("wants_move")) and p["blocked_streak"] == 0 and p["state"] == "moving"
        if p["pos"] != b.last_pos:
            if b.rescue_by is not None:           # the victim moves again -> the reboot worked
                self._end_rescue(b.rescue_by)
            b.last_pos, b.pos_since, b.stall_flagged, b.stall_ack = p["pos"], t, False, False
        elif not trying:
            b.pos_since = t                       # idle, waiting in its plan or blocked: not a stall
        elif (trying and t - b.pos_since >= self.cfg.stall_ticks and "stall" in self.detectors):
            if not b.stall_flagged:
                b.stall_flagged = True
                self._raise(t, "stall", p["id"])
            if b.stall_ack:
                self._recover_stalled(p["id"], t)
        if "noprogress" in self.detectors:
            self._noprogress(p, b, t)
        if "cusum" in self.detectors or "intent" in self.detectors or self.cfg.cusum_record:
            self._cusum(p, b, t)
        if p["t"] < b.abort_until:
            return                                # status predates our abort command: ignore task fields
        if self.rescue_phase.get(p["id"]) == "abort" and p["state"] == "idle":
            victim = self.rescue[p["id"]][0]      # rescuer has dropped its task and stands still
            self.rescue_phase[p["id"]] = "go"
            if not self._send_rescue(p["id"], victim, t):
                self._end_rescue(p["id"])
            return
        tid = p["task_id"]
        if tid is not None and tid != b.assigned:
            task = self._tasks.get(tid)
            if b.assigned is None and task is not None and task in self.pending:
                # reconnect after comm loss: robot still executes a task we had requeued -> adopt it
                self.pending.remove(task)
                b.assigned, b.assigned_t, b.route = tid, t, None
                self.adopted += 1
            elif "anomaly" not in self.detectors:
                pass                              # no task-mismatch detector in this mode: nothing triggers recovery
            elif t >= b.next_abort:
                # robot executes something the manager did not assign (injected/duplicate/stale)
                b.next_abort = t + 2 * self.cfg.latency + 1
                if self._raise(t, "anomaly", p["id"], tid):
                    return                        # (a missed alert falls through, as if there were no detector)
            else:
                return
        elif (tid is not None and tid == b.assigned and b.route is not None
              and p["pos"] not in b.route and t >= b.next_abort and "deviation" in self.detectors):
            # robot left its planned route (spoofed reroute, drift): abort and re-issue the task
            b.next_abort = t + 2 * self.cfg.latency + 1
            if self._raise(t, "deviation", p["id"], tid):
                return
        if b.assigned is not None:
            if p["last_done"] == b.assigned:
                b.assigned = None
            elif p["state"] == "idle" and p["t"] >= b.assigned_t + self._unstarted_after:
                self._requeue(p["id"], t, abandon=True)   # command never started

    def _watchdog(self, t: int) -> None:
        for rid, b in self.belief.items():
            if b.online and t - b.last_seen > self.cfg.watchdog_timeout:
                b.online = False
                self._raise(t, "offline", rid)

    # -------------------------------------------------------------- detection
    # Detectors raise alerts; the recovery layer (methods below and the actions further down) acts on them.
    # `trigger_mode` selects the active detectors (sim/alerts.py). In legacy mode the call order is exactly that
    # of the original fused code, so results are bit-identical.
    def _raise(self, t: int, kind: str, rid: int, tid: int | None = None) -> bool:
        """Detector output. The alert may be missed (`fnr`, returns False) or delayed (`alert_delay`); otherwise it
        reaches the recovery layer now. `tid` is the task id the alert is about (anomaly, deviation)."""
        cfg = self.cfg
        if cfg.fnr > 0 and self._rng_fn.random() < cfg.fnr:
            self.missed.append(Alert(t, kind, rid))
            return False
        if cfg.alert_delay > 0:
            self._seq += 1
            heapq.heappush(self._queue, (t + cfg.alert_delay, self._seq, kind, rid, tid, False))
        else:
            self._deliver(t, kind, rid, tid, False)
        return True

    def _deliver_due(self, t: int) -> None:
        while self._queue and self._queue[0][0] <= t:
            _due, _seq, kind, rid, tid, injected = heapq.heappop(self._queue)
            if not injected and not self._still_true(kind, rid, tid):
                self.stale_alerts += 1            # the situation resolved itself during the delay: no action
                continue
            self._deliver(t, kind, rid, tid, injected)

    def _still_true(self, kind: str, rid: int, tid: int | None) -> bool:
        b = self.belief[rid]
        if kind == "offline":
            return not b.online
        if kind == "anomaly":
            return b.task_id == tid and tid != b.assigned
        if kind == "deviation":
            return b.assigned == tid and b.task_id == tid and b.route is not None and b.pos not in b.route
        if kind in ("cusum", "intent"):
            return b.cs_flagged
        return b.stall_flagged if kind == "stall" else b.np_flagged

    def _deliver(self, t: int, kind: str, rid: int, tid: int | None, injected: bool) -> None:
        """The alert reaches the recovery layer: log it, then act."""
        self.alerts.append(Alert(t, kind, rid, injected))
        if injected:
            self.false_alerts += 1
            self.events.append((t, "fp_" + kind, rid))    # not a DETECT_KIND: injected alerts never count as detections
        else:
            self.events.append((t, kind, rid))
            if kind == "anomaly":
                self.anomalies += 1
            elif kind == "deviation":
                self.deviations += 1
            elif kind == "stall":
                self.stalls += 1
                self.belief[rid].stall_ack = True
            elif kind == "noprogress":
                self.noprogress += 1
                self.belief[rid].np_ack = True
            elif kind in ("cusum", "intent"):
                self.cusums += 1
        self._act(kind, rid, t, tid, injected)

    def _act(self, kind: str, rid: int, t: int, tid: int | None, injected: bool = False) -> None:
        """Recovery layer: one action per alert kind. The same for real and injected alerts, whatever the mode.
        Every action that is really taken is logged in `self.actions` (WP3: counted as necessary or not later)."""
        b = self.belief[rid]
        if kind == "offline":
            if b.assigned is not None:
                self._requeue(rid, t, abandon=False)
                self.actions.append(Action(t, kind, rid, injected))
        elif kind == "anomaly":                   # robot executes a task we did not assign: abort it
            if tid is not None:
                self._send_abort(rid, tid, t)
                self.res.release(rid)
                self.res.hold(rid, b.pos, t)
                self.actions.append(Action(t, kind, rid, injected))
        elif kind in ("cusum", "intent") and self.cfg.cusum_action != "requeue":
            if self.cfg.cusum_action == "both" and tid is not None and b.assigned is not None:
                self._send_abort(rid, tid, t)         # statistical alert, generic escalation: requeue the task ...
                self._requeue(rid, t, abandon=True)
                self.actions.append(Action(t, kind, rid, injected))
            self._recover_stalled(rid, t, kind, injected)   # ... and rescue by contact
        elif kind in ("deviation", "cusum", "intent"):   # robot left its route / makes no progress: abort and re-issue the task
            if tid is not None and b.assigned is not None:
                self._send_abort(rid, tid, t)
                self._requeue(rid, t, abandon=True)
                self.actions.append(Action(t, kind, rid, injected))
        else:                                     # stall / noprogress: rescue by contact
            self._recover_stalled(rid, t, kind, injected)

    def _inject_false_alerts(self, t: int) -> None:
        """Detector noise: each robot raises a false alert with probability fpr/1000 per tick, of a kind drawn
        from the active detectors (the watchdog excluded). It triggers the same recovery action as a real alert."""
        p = self.cfg.fpr / 1000.0
        if p <= 0:
            return
        kinds = sorted(self.detectors - {"offline"})
        for rid, b in self.belief.items():
            if self._rng_fp.random() < p:
                kind = self._rng_fp.choice(kinds)
                tid = b.task_id if kind == "anomaly" else b.assigned if kind == "deviation" else None
                if self.cfg.alert_delay > 0:
                    self._seq += 1
                    heapq.heappush(self._queue, (t + self.cfg.alert_delay, self._seq, kind, rid, tid, True))
                else:
                    self._deliver(t, kind, rid, tid, True)

    def _noprogress(self, p: dict, b: Belief, t: int) -> None:
        """Generic detector, no attack knowledge: a robot the manager expects to move (it has a task or reports
        'moving') whose reported position has not changed for `generic_timeout` ticks."""
        expected = b.assigned is not None or p["state"] == "moving"
        if p["pos"] != b.np_pos:
            b.np_pos, b.np_since, b.np_flagged, b.np_ack = p["pos"], t, False, False
        elif not expected:
            b.np_since = t
        elif t - b.np_since >= self.cfg.generic_timeout:
            if not b.np_flagged:
                b.np_flagged = True
                self._raise(t, "noprogress", p["id"])
            if b.np_ack:
                self._recover_stalled(p["id"], t, "noprogress")

    def _cusum(self, p: dict, b: Belief, t: int) -> None:
        """Statistical detector (C2b). It knows no attack: it measures the progress of a robot the manager expects to
        move (assigned task, reported moving) toward the goal of that task (pickup, then dropoff), and runs a
        one-sided CUSUM on it. Anything that stops the robot or sends it elsewhere makes the progress fall short of
        the clean-run mean. The parameters come from clean training runs (experiments/stat_detector.py)."""
        if b.assigned is None or p["state"] != "moving" or b.rescue_by is not None:
            b.cs_key = None                   # not expected to move: nothing to measure, keep the statistic
            b.ci_pos = None
            return
        task = self._tasks.get(b.assigned)
        if task is None:
            return
        goal = task.dropoff if b.picked else task.pickup
        g = self.planner.grid
        d = g.dist_to(goal)[g.idx(p["pos"])]
        key = (b.assigned, b.picked)
        if d < 0:
            b.cs_key = None
            return
        prev_key, prev_d = b.cs_key, b.cs_d
        b.cs_key, b.cs_d = key, d
        if prev_key is None or prev_key[0] != key[0]:
            b.cs_s, b.cs_flagged, b.ci_s = 0.0, False, 0.0   # a new task starts a new episode
            if self.cfg.cusum_record:
                self.cs_log.append((p["id"], t, None))
                self.ci_log.append((p["id"], t, None))
        prev_pos, b.ci_pos = b.ci_pos, p["pos"]
        if prev_key != key:
            return                            # first status of this leg: no previous distance to compare with
        x = max(-2, min(2, prev_d - d))
        z = 1 if (p.get("wants_move") and p.get("blocked_streak", 0) == 0 and prev_pos is not None
                  and p["pos"] == prev_pos) else 0
        if self.cfg.cusum_record:
            self.cs_log.append((p["id"], t, x))
            self.ci_log.append((p["id"], t, z))
        if "cusum" not in self.detectors and "intent" not in self.detectors:
            return
        if x > 0:
            b.cs_flagged = False
        cfg = self.cfg
        if "cusum" in self.detectors:
            b.cs_s = max(0.0, b.cs_s + (cfg.cusum_mu - x) - cfg.cusum_k)
            if b.cs_s > cfg.cusum_h:
                b.cs_s, b.cs_flagged = 0.0, True
                self._raise(t, "cusum", p["id"], b.task_id)
        if "intent" in self.detectors:        # same CUSUM form on the stall signal (the signal the rule-based stall detector uses)
            b.ci_s = max(0.0, b.ci_s + z - cfg.intent_k)
            if b.ci_s > cfg.intent_h:
                b.ci_s, b.cs_flagged = 0.0, True
                self._raise(t, "intent", p["id"], b.task_id)

    def _recover_stalled(self, rid: int, t: int, kind: str = "stall", injected: bool = False) -> None:
        """Recovery action for a stall or no-progress alert: rescue by contact (rate limited)."""
        b = self.belief[rid]
        if self.cfg.rescue_on_stall and b.rescue_by is None and t >= b.next_rescue:
            b.next_rescue = t + 3
            if self._dispatch_rescue(rid, t):
                self.actions.append(Action(t, kind, rid, injected))   # the robot acted on is the victim

    def _dist(self, a: Cell, goal: Cell) -> int:
        g = self.planner.grid
        d = g.dist_to(goal)[g.idx(a)]
        return d if d >= 0 else 10**9

    def _send_abort(self, rid: int, tid, t: int) -> None:
        """Abort a robot's current task; statuses sent before the abort lands are stale."""
        self.belief[rid].abort_until = t + self.cfg.latency
        self.channel.send(MANAGER, rid, "cmd", Command(tid, [], 0, abort=True), t)

    def _end_rescue(self, rescuer: int) -> None:
        victim, _ = self.rescue.pop(rescuer, (None, 0))
        self.rescue_phase.pop(rescuer, None)
        if victim is not None:
            self.belief[victim].rescue_by = None

    def _adjacent_cells(self, vid: int, rid: int) -> list:
        g = self.planner.grid
        others = {o.pos for r2, o in self.belief.items() if r2 != rid}
        return [c for c in g.neighbors(self.belief[vid].pos) if c not in others]

    def _send_rescue(self, rid: int, vid: int, t: int) -> bool:
        """Plan and send the rescuer to a free cell next to the victim (exact position known)."""
        cfg, b = self.cfg, self.belief[rid]
        adj = [c for c in self._adjacent_cells(vid, rid) if self._dist(b.pos, c) < 10**8]
        if not adj:
            return False
        cell = min(adj, key=lambda c: self._dist(b.pos, c))
        self.res.release(rid)
        path = [b.pos] if b.pos == cell else self.planner.plan(b.pos, cell, t + cfg.latency, rid)
        if path is None:
            self.res.hold(rid, b.pos, t)
            return False
        self.channel.send(MANAGER, rid, "cmd", Command(None, path, 0, rescue_for=vid), t)
        self.res.reserve(rid, [b.pos] * cfg.latency + path, t)
        b.assigned, b.route, b.state = None, None, "moving"
        return True

    def _dispatch_rescue(self, vid: int, t: int) -> bool:
        """Pick the cheapest robot to reboot a stalled victim by standing next to it. An idle rescuer
        goes at once; a busy one first aborts its task (requeued) and is sent when it reports idle,
        because a moving robot's last reported position is stale."""
        best = None
        for rid, b in self.belief.items():
            if rid == vid or not b.online or rid in self.rescue or b.stall_flagged or b.np_flagged:
                continue
            ds = [self._dist(b.pos, c) for c in self._adjacent_cells(vid, rid)]
            if not ds or min(ds) >= 10**8:
                continue
            cost = min(ds) + (0 if b.assigned is None else 15)
            if best is None or cost < best[0]:
                best = (cost, rid)
        if best is None:
            return False
        rid = best[1]
        b = self.belief[rid]
        self.rescue[rid] = (vid, t + self.cfg.rescue_timeout)
        if b.assigned is None:
            self.rescue_phase[rid] = "go"
            if not self._send_rescue(rid, vid, t):
                self._end_rescue(rid)
                return False
        else:
            task = self._tasks[b.assigned]
            if b.picked:                      # item on board: re-pick wherever the rescuer stops
                task = Task(task.id, b.pos, task.dropoff, task.created)
                self._tasks[task.id] = task
            self.pending.appendleft(task)
            self.requeued += 1
            self._send_abort(rid, b.assigned, t)
            self.res.release(rid)
            self.res.hold(rid, b.pos, t)
            b.assigned, b.route = None, None
            self.rescue_phase[rid] = "abort"
        self.belief[vid].rescue_by = rid
        self.rescues += 1
        self.events.append((t, "rescue", rid))
        return True

    def _requeue(self, rid: int, t: int, abandon: bool) -> None:
        b = self.belief[rid]
        task = self._tasks.get(b.assigned)
        if task is not None:
            self.pending.appendleft(task)
        b.assigned = None
        self.requeued += 1
        self.events.append((t, "requeue", rid))
        if abandon:
            self.res.release(rid)
            self.res.hold(rid, b.pos, t)

    # ------------------------------------------------------------- assignment
    def _assign(self, t: int) -> None:
        idle = [r for r, b in self.belief.items() if b.online and b.state == "idle" and b.assigned is None
                and r not in self.rescue]       # rescuers wait next to their victim
        plans = 0
        for task in list(self.pending):
            if not idle or plans >= self.cfg.max_plans_per_tick:
                break
            rid = min(idle, key=lambda r: _manhattan(self.belief[r].pos, task.pickup))
            cmd = self._plan_task(rid, task, t)
            plans += 1
            self.pending.remove(task)
            if cmd is None:
                self.plan_failures += 1
                self.pending.append(task)     # retry later, don't block the queue head
                continue
            idle.remove(rid)
            b = self.belief[rid]
            b.assigned, b.assigned_t, b.route = task.id, t, set(cmd.path)
            self._tasks[task.id] = task
            self.channel.send(MANAGER, rid, "cmd", cmd, t)
        self._park(t, idle)

    def _park(self, t: int, idle: list[int]) -> None:
        """Idle robots left on a packing station move to a free bay so they stop
        blocking the stations (a parked robot is a permanent obstacle for the planner)."""
        if not self.stations or not self.bays:
            return
        for rid in idle:
            b = self.belief[rid]
            if b.pos not in self.stations:
                continue
            cands = [c for c in self.bays[:: max(1, len(self.bays) // 40)]
                     if c not in self.res.holds]
            if not cands:
                continue
            bay = min(cands, key=lambda c: _manhattan(b.pos, c))
            ts = t + self.cfg.latency
            self.res.release(rid)
            path = self.planner.plan(b.pos, bay, ts, rid)
            if path is None:
                self.res.hold(rid, b.pos, t)
                continue
            self.res.reserve(rid, [b.pos] * self.cfg.latency + path, t)
            b.state = "moving"
            self.channel.send(MANAGER, rid, "cmd", Command(None, path, 0), t)
            self.parkings += 1

    def _plan_task(self, rid: int, task: Task, t: int, picked: bool = False) -> Command | None:
        """Plan pickup+dropoff (or only dropoff if already picked) and reserve it."""
        cfg, res = self.cfg, self.res
        pos = self.belief[rid].pos
        ts = t + cfg.latency                 # robot starts executing at tick ts
        if res.held_by_other(task.dropoff, rid) or (not picked and res.held_by_other(task.pickup, rid)):
            return None                      # a parked robot sits on the goal: don't waste a search
        res.release(rid)
        if picked:
            path = self.planner.plan(pos, task.dropoff, ts, rid)
            if path is not None:
                self._reserve(rid, [pos] * cfg.latency + path, t)
                return Command(task.id, path, 0)
        else:
            leg1 = self.planner.plan(pos, task.pickup, ts, rid)
            if leg1 is not None:
                leg1 = leg1 + [task.pickup] * cfg.service_ticks
                res.reserve(rid, [pos] * cfg.latency + leg1, t)
                leg2 = self.planner.plan(task.pickup, task.dropoff, ts + len(leg1) - 1, rid)
                if leg2 is not None:
                    res.release(rid)
                    path = leg1 + leg2[1:]
                    self._reserve(rid, [pos] * cfg.latency + path, t)
                    return Command(task.id, path, len(leg1) - 1)
        res.release(rid)
        res.hold(rid, pos, t)
        return None

    DWELL = 3   # ticks a station stays reserved after a delivery (no open-ended hold there)

    def _reserve(self, rid: int, cells: list, t: int) -> None:
        end = cells[-1]
        if end in self.stations:
            self.res.reserve(rid, cells + [end] * self.DWELL, t, hold=False)
        else:
            self.res.reserve(rid, cells, t)

    # --------------------------------------------------------------- recovery
    def _unblock(self, t: int) -> None:
        """Replan robots reported stuck: drop their stale reservations, park them as
        obstacles, then re-plan one by one (longest-stuck first)."""
        cfg = self.cfg
        if not cfg.replan_on_block:
            return
        # Repositioning robots (parking, yield, rescue approach) hold no task, so they cannot be replanned like
        # task robots. Two of them meeting head-on, or queueing behind each other in the depot, used to stay
        # blocked forever and could gridlock the whole depot at high fleet density. Abort the move instead: the
        # robot becomes idle where it stands and is reassigned normally.
        for rid, b in self.belief.items():
            if (b.online and b.assigned is None and b.task_id is None and b.state == "moving"
                    and b.blocked_streak >= cfg.block_patience and t >= b.next_replan):
                b.next_replan = t + cfg.block_patience
                if rid in self.rescue:
                    self._end_rescue(rid)
                self._send_abort(rid, None, t)
                self.res.release(rid)
                self.res.hold(rid, b.pos, t)
                b.state = "idle"
                self.move_aborts += 1
                self.events.append((t, "move_abort", rid))
        stuck = [r for r, b in self.belief.items()
                 if b.online and b.assigned is not None and b.task_id == b.assigned
                 and b.blocked_streak >= cfg.block_patience and t >= b.next_replan]
        if not stuck:
            return
        stuck.sort(key=lambda r: -self.belief[r].blocked_streak)
        for rid in stuck:
            self.res.release(rid)
            self.res.hold(rid, self.belief[rid].pos, t)
        for rid in stuck:
            b = self.belief[rid]
            b.next_replan = t + cfg.block_patience
            cmd = self._plan_task(rid, self._tasks[b.assigned], t, picked=b.picked)
            if cmd is not None:
                cmd.replan = True
                b.route = set(cmd.path)
                self.channel.send(MANAGER, rid, "cmd", cmd, t)
                self.replans += 1
                self.events.append((t, "replan", rid))
            elif self._yield(rid, t):
                self.yields += 1
                self.events.append((t, "yield", rid))

    def _yield(self, rid: int, t: int) -> bool:
        """Head-on deadlock breaker: abort the stuck robot's task, send it to the nearest
        free junction cell, and requeue the task (carried items are re-picked where it stops)."""
        from collections import deque as _dq
        g, b = self.planner.grid, self.belief[rid]
        occupied = {o.pos for r, o in self.belief.items() if r != rid}
        seen, q, target = {b.pos}, _dq([(b.pos, 0)]), None
        while q and len(seen) < 3000:
            c, d = q.popleft()
            if d >= 2 and len(g.neighbors(c)) >= 3 and c not in self.stations:
                target = c
                break
            for n in g.neighbors(c):
                if n not in seen and n not in occupied and not self.res.held_by_other(n, rid):
                    seen.add(n)
                    q.append((n, d + 1))
        if target is None:
            return False
        ts = t + self.cfg.latency
        self.res.release(rid)
        path = self.planner.plan(b.pos, target, ts, rid)
        if path is None:
            self.res.hold(rid, b.pos, t)
            return False
        task = self._tasks[b.assigned]
        if b.picked:                         # item already on board: new pickup = where it stops
            task = Task(task.id, target, task.dropoff, task.created)
            self._tasks[task.id] = task
        self.pending.appendleft(task)
        self._send_abort(rid, b.assigned, t)
        self.channel.send(MANAGER, rid, "cmd", Command(None, path, 0), t)
        self._reserve(rid, [b.pos] * self.cfg.latency + path, t)
        b.assigned, b.route, b.state = None, None, "moving"
        return True


def _manhattan(a: Cell, b: Cell) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])
