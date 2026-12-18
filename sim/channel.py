"""Message bus between robots and fleet manager. All attacks on the
communication layer are installed as filters on this bus."""
from __future__ import annotations

import hashlib
import heapq
from dataclasses import dataclass
from typing import Any, Callable

MANAGER = "manager"


@dataclass
class Command:
    task_id: int
    path: list            # path[k] = cell at start of tick (receive_tick + k)
    pickup_index: int
    replan: bool = False  # True = replaces the path of the task the robot is already executing
    abort: bool = False   # True = robot drops the task it is executing (no completion)
    rescue_for: int | None = None  # robot id this command's carrier is sent to reboot (contact)


@dataclass
class Message:
    src: Any
    dst: Any
    kind: str             # 'status' | 'cmd'
    payload: Any
    t_sent: int
    deliver_t: int


Filter = Callable[[Message, int], "Message | None"]  # return None to drop


class Channel:
    def __init__(self, latency: int = 1, loss: float = 0.0, seed: int = 0):
        self.latency = latency
        self.filters: list[Filter] = []
        self._heap: list = []
        self._seq = 0
        self.sent = 0
        self.dropped = 0
        self.loss, self.seed = loss, seed     # benign packet loss (not an attack), see _lost()
        self.lost = 0
        self._same: dict = {}                 # messages with the same (tick, src, dst, kind) seen so far
        self._same_t = -1

    def _lost(self, msg: Message, t: int) -> bool:
        """Benign random loss. The fate of a message is a hash of (seed, tick, src, dst, kind, index of the message
        among identical ones in that tick), so the same message is lost in the no-attack run and in the attack run
        (common random numbers: paired runs share their noise as far as their traffic is the same)."""
        if t != self._same_t:
            self._same, self._same_t = {}, t
        key = (msg.src, msg.dst, msg.kind)
        k = self._same[key] = self._same.get(key, -1) + 1
        h = hashlib.blake2b(f"{self.seed}|{t}|{msg.src}|{msg.dst}|{msg.kind}|{k}".encode(), digest_size=8).digest()
        return int.from_bytes(h, "big") / 2.0**64 < self.loss

    def send(self, src, dst, kind: str, payload, t: int) -> None:
        self.sent += 1
        msg: Message | None = Message(src, dst, kind, payload, t, t + self.latency)
        for f in self.filters:
            msg = f(msg, t)
            if msg is None:
                self.dropped += 1
                return
        if self.loss > 0.0 and src != "attacker" and self._lost(msg, t):   # an attacker's own link is not fleet noise
            self.lost += 1
            return
        self._seq += 1
        heapq.heappush(self._heap, (msg.deliver_t, self._seq, msg))

    def deliver(self, t: int) -> dict:
        """Pop all messages due at tick t, grouped by destination."""
        out: dict = {}
        while self._heap and self._heap[0][0] <= t:
            _, _, msg = heapq.heappop(self._heap)
            out.setdefault(msg.dst, []).append(msg)
        return out
