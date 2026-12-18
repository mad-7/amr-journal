from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_BENCH = ROOT / "data" / "benchmark"
DEFAULT_MAP = _BENCH / "map" / "warehouse-10-20-10-2-1.map" / "warehouse-10-20-10-2-1.map"
SCEN_DIR = _BENCH / "scenarios"


def scen_path(kind: str = "even", index: int = 1) -> Path:
    """Path of benchmark scenario file, kind in {'even','random'}, index 1..25."""
    name = f"warehouse-10-20-10-2-1.map-scen-{kind}"
    return SCEN_DIR / name / f"scen-{kind}" / f"warehouse-10-20-10-2-1-{kind}-{index}.scen"


FLOW_REGION = (0, 0, 100, 33)   # depot + 6 shelf blocks x 11 aisles of the benchmark warehouse


def flow_config(**kw) -> "SimConfig":
    """Congestion-capable configuration (pick -> packing-station flow in a sub-region)."""
    kw.setdefault("task_model", "flow")
    kw.setdefault("region", FLOW_REGION)
    return SimConfig(**kw)


@dataclass
class SimConfig:
    map_path: Path = DEFAULT_MAP
    scen_path: Path = scen_path("even", 1)
    n_robots: int = 8
    n_ticks: int = 1800            # simulated duration
    tick_seconds: float = 1.0      # one tick = one cell move
    seed: int = 0
    latency: int = 1               # baseline channel latency (ticks)
    backlog: int | None = None     # closed-loop pending-task target (default: n_robots)
    arrival_rate: float | None = None  # tasks/tick (Poisson); overrides backlog
    service_ticks: int = 1         # load/unload wait at pickup
    watchdog_timeout: int = 10     # ticks without status -> robot marked offline
    max_plans_per_tick: int = 4    # planning budget of the fleet manager
    stall_ticks: int = 8           # reported "wants to move" but position unchanged this long -> stall
    reboot_ticks: int = 2          # a rescuer must stay adjacent this many ticks to hard-reboot a victim
    rescue_timeout: int = 60       # give up on a rescue after this many ticks
    rescue_on_stall: bool = True   # recovery mode for actuation attacks (False = no rescue)
    replan_on_block: bool = True   # recovery: manager replans robots stuck >= block_patience ticks
    block_patience: int = 5
    # which detectors may trigger recovery: "legacy" (first study, default), "generic" (watchdog + no-progress
    # timeout), "ids" (generic + attack-specific alerts). See sim/alerts.py.
    trigger_mode: str = "legacy"
    generic_timeout: int = 60      # no-progress timeout of the generic detector (ticks); unused in legacy mode
    # detector ablation (stage F): kinds removed from the active detectors of trigger_mode, from "anomaly", "deviation",
    # "stall", "cusum". The recovery actions are untouched. () = none removed (every other stage).
    drop_detectors: tuple = ()
    # statistical detector of trigger_mode "stat" (C2b): per-robot one-sided CUSUM on the progress x (cells closer to
    # the goal of the assigned task per tick): s = max(0, s + (cusum_mu - x) - cusum_k), alert when s > cusum_h.
    # Defaults = the fit of `python -m experiments.stat_detector` (results/h2/h2_cusum_fit.jsonl): clean runs of training seeds
    # 1000-1009 at 8 and 12 robots; the fit never sees an attack or an attack label. k = mu / 2; h is the smallest
    # threshold with at most 0.1 clean-run alerts per 1,000 robot-ticks.
    cusum_mu: float = 0.9177
    cusum_k: float = 0.4589
    cusum_h: float = 31.0
    cusum_record: bool = False     # log (robot, tick, progress) for fitting; changes no behaviour
    # stage G: CUSUM on the stall signal z (1 when a robot expected to move wants to move, is not blocked and did not change
    # position, else 0) of trigger_mode "stati": s = max(0, s + z - intent_k), alert when s > intent_h. intent_h is fitted like
    # cusum_h (python -m experiments.stat_detector). Fit (results/h2/h2_cusum_fit.jsonl, training seeds 1000-1009, check 1010-1019): h = 0.5,
    # the lowest value of the grid; no clean run had two consecutive stall ticks, so the budget was met at once and s > 0.5 means
    # two consecutive stall ticks (see the addendum of docs/h2/h2_statvariants_plan.md).
    intent_k: float = 0.5
    intent_h: float = 0.5
    # recovery action of an alert of the statistical detectors: "requeue" (abort and requeue the task, the C2b of stage E),
    # "rescue" (rescue by contact, as for stall and no-progress alerts) or "both" (requeue, then rescue). Stage G.
    cusum_action: str = "requeue"
    # base-protocol bookkeeping: a task whose command never started (robot reports idle) is requeued after this many
    # ticks. None = immediately once the command could have arrived (the original behaviour). Larger values turn it into
    # a slow generic detector; it is not an alert and not part of trigger_mode.
    unstarted_timeout: int | None = None
    packet_loss: float = 0.0       # benign random loss of each message robot<->manager (all runs incl. no-attack)
    # detector controls (WP2), applied to every alert of the active detectors; the defaults change nothing
    alert_delay: int = 0           # ticks between detection and the recovery trigger
    fnr: float = 0.0               # probability that a raised alert is lost (per alert)
    fpr: float = 0.0               # false alerts per 1,000 robot-ticks, injected on random robots (seeded)
    warmup_ticks: int = 100    # excluded from steady-state metrics
    # task model: "scen" = benchmark start/goal pairs over the whole map;
    # "flow" = pick in storage aisles, deliver to a few packing stations (creates congestion)
    task_model: str = "scen"
    region: tuple | None = None    # (x0, y0, x1, y1) exclusive upper bound; cells outside are blocked
    n_stations: int = 6
