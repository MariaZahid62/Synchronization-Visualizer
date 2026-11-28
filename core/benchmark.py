"""Performance comparison of synchronization strategies (headless runs).

Each strategy is executed as a *fixed workload* (every thread performs a given
number of operations) on a separate simulation instance, so the metrics are
directly comparable:

    execution time   time until every thread finished the workload
    average wait     mean time threads spent blocked on a resource
    throughput       completed operations per second
    starvation       number of threads that exceeded the waiting threshold

A run that deadlocks never finishes; its execution time is reported as the
timeout and the result is flagged `finished = False`.
"""
from __future__ import annotations

import queue
import threading
import time
from dataclasses import asdict, dataclass
from typing import Callable, Dict, List, Tuple

from .base import BaseSimulation
from .dining_philosophers import DiningPhilosophersSimulation
from .race_condition import RaceConditionSimulation
from .readers_writers import ReadersWritersSimulation


@dataclass
class BenchmarkResult:
    suite: str
    label: str
    execution_time: float
    avg_wait: float
    max_wait: float
    throughput: float
    completed: int
    starvation_events: int
    deadlocks: int
    finished: bool
    notes: str
    timestamp: str

    def to_dict(self) -> dict:
        return asdict(self)


def run_benchmark(sim: BaseSimulation, suite: str, label: str, timeout: float = 25.0) -> BenchmarkResult:
    sim.start()
    started = time.time()
    deadlocked = False
    while time.time() - started < timeout:
        if sim.done_event.wait(0.1):
            break
        if sim.monitor.deadlocks and not getattr(sim, "auto_resolve", False):
            deadlocked = True
            break
    finished = sim.done_event.is_set()
    stats = sim.monitor.stats()           # taken before stop(): includes threads still blocked
    notes = sim.result_notes()
    sim.stop()
    exec_time = stats["elapsed"] if finished else timeout
    return BenchmarkResult(
        suite=suite, label=label, execution_time=round(exec_time, 3),
        avg_wait=round(stats["avg_wait"], 3), max_wait=round(stats["max_wait"], 3),
        throughput=round(stats["completed"] / exec_time, 2) if exec_time > 0 else 0.0,
        completed=stats["completed"], starvation_events=stats["starvation_events"],
        deadlocks=stats["deadlocks"], finished=finished and not deadlocked,
        notes=notes, timestamp=time.strftime("%Y-%m-%d %H:%M:%S"))


# --------------------------------------------------------------------- suites
SPEED = 4.0   # benchmark runs are accelerated; all strategies use the same speed


def _rw(policy: str) -> ReadersWritersSimulation:
    return ReadersWritersSimulation(num_readers=5, num_writers=2, policy=policy,
                                    reader_think=(0.1, 0.3), writer_think=(0.2, 0.5),
                                    read_time=(0.8, 1.2), write_time=(0.6, 0.9),
                                    ops_limit=8, speed=SPEED, starvation_threshold=1.0)


def _dp(mode: str) -> DiningPhilosophersSimulation:
    return DiningPhilosophersSimulation(mode=mode, ops_limit=4, speed=SPEED, starvation_threshold=1.5)


def _race(use_lock: bool) -> RaceConditionSimulation:
    return RaceConditionSimulation(num_threads=4, increments=2000, use_lock=use_lock)


SUITES: Dict[str, List[Tuple[str, Callable[[], BaseSimulation]]]] = {
    "Readers-Writers strategies": [
        ("Reader priority", lambda: _rw("reader")),
        ("Writer priority", lambda: _rw("writer")),
        ("Fair (FIFO)", lambda: _rw("fair")),
    ],
    "Dining Philosophers: safe vs unsafe": [
        ("Unsafe", lambda: _dp("unsafe")),
        ("Ordered (safe)", lambda: _dp("ordered")),
        ("Waiter (safe)", lambda: _dp("waiter")),
    ],
    "Race condition: unsafe vs mutex": [
        ("No lock (unsafe)", lambda: _race(False)),
        ("Mutex (safe)", lambda: _race(True)),
    ],
}


class BenchmarkRunner(threading.Thread):
    """Runs suites in the background; progress is delivered through a Queue."""

    def __init__(self, suite_names: List[str], out: "queue.Queue[tuple]"):
        super().__init__(daemon=True, name="benchmark-runner")
        self.suite_names = suite_names
        self.out = out
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def run(self) -> None:
        for suite in self.suite_names:
            for label, factory in SUITES[suite]:
                if self._cancel.is_set():
                    self.out.put(("done", None))
                    return
                self.out.put(("start", f"{suite}: {label}"))
                self.out.put(("result", run_benchmark(factory(), suite, label)))
        self.out.put(("done", None))
