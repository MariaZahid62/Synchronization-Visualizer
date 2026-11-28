"""Monitoring layer: thread states, resource ownership, logs, statistics,
deadlock detection and starvation detection.

Every simulation owns exactly one Monitor.  All public methods are thread-safe
because worker threads, the watchdog thread and the GUI all touch it.
"""
from __future__ import annotations

import queue
import threading
import time
from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .constants import Level, ThreadState
from .deadlock import build_wait_for_graph, find_cycle


@dataclass
class LogEvent:
    index: int
    timestamp: float      # seconds since the monitor was created
    source: str
    message: str
    level: str


@dataclass
class ThreadInfo:
    name: str
    role: str
    state: str = ThreadState.NEW
    detail: str = ""
    since: float = 0.0
    operations: int = 0


class Monitor:
    def __init__(self, sim_name: str, starvation_threshold: float = 5.0):
        self.sim_name = sim_name
        self.starvation_threshold = starvation_threshold
        self._lock = threading.RLock()
        self.created = time.time()
        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None

        self.threads: Dict[str, ThreadInfo] = {}
        self.holders: Dict[str, set] = {}                  # resource -> owners
        self.waiting: Dict[str, tuple] = {}                # thread -> (resource, since)
        self.semaphores: Dict[str, tuple] = {}             # name -> (value, capacity)
        self.shared: Dict[str, Any] = {}                   # free-form data for the GUI
        self.counters: Counter = Counter()

        self.events: List[LogEvent] = []
        self.alerts: "queue.Queue[tuple]" = queue.Queue()  # (kind, message) -> GUI

        self.wait_times: List[float] = []
        self.completed = 0
        self.starvation_events: List[dict] = []
        self.deadlocks: List[dict] = []
        self.current_cycle: List[str] = []
        self._starved: set = set()
        self._pending_cycle = None

    # ------------------------------------------------------------ lifecycle
    def mark_start(self) -> None:
        self.start_time = time.time()

    def mark_end(self) -> None:
        if self.end_time is None:
            self.end_time = time.time()

    # -------------------------------------------------------------- logging
    def log(self, source: str, message: str, level: str = Level.INFO) -> None:
        with self._lock:
            self.events.append(
                LogEvent(len(self.events), time.time() - self.created, source, message, level))

    def events_since(self, index: int) -> List[LogEvent]:
        with self._lock:
            return self.events[index:]

    # -------------------------------------------------------------- threads
    def register_thread(self, name: str, role: str) -> None:
        with self._lock:
            self.threads[name] = ThreadInfo(name, role, since=time.time())

    def set_state(self, name: str, state: str, detail: str = "") -> None:
        with self._lock:
            info = self.threads.get(name)
            if info is None:
                return
            if info.state != state:
                info.since = time.time()
            info.state = state
            info.detail = detail

    def complete(self, name: str, n: int = 1) -> None:
        with self._lock:
            self.completed += n
            if name in self.threads:
                self.threads[name].operations += n

    # ------------------------------------------------ resources and waiting
    def wait_for(self, name: str, resource: str, mark: bool = True, detail: str = "") -> None:
        with self._lock:
            self.waiting[name] = (resource, time.time())
            if mark:
                self.set_state(name, ThreadState.WAITING, detail or f"waiting for {resource}")

    def _finish_wait(self, name: str, record: bool) -> None:
        entry = self.waiting.pop(name, None)
        if entry and record:
            self.wait_times.append(time.time() - entry[1])
        self._starved.discard(name)

    def stop_waiting(self, name: str) -> None:
        """Wait ended normally -> the waiting time is recorded for statistics."""
        with self._lock:
            self._finish_wait(name, True)

    def cancel_wait(self, name: str) -> None:
        """Wait aborted (simulation stopped / preempted) -> not recorded."""
        with self._lock:
            self._finish_wait(name, False)

    def acquired(self, name: str, resource: str) -> None:
        with self._lock:
            self._finish_wait(name, True)
            self.holders.setdefault(resource, set()).add(name)

    def released(self, name: str, resource: str) -> None:
        with self._lock:
            self.holders.get(resource, set()).discard(name)

    def set_semaphore(self, name: str, value: int, capacity: int) -> None:
        with self._lock:
            self.semaphores[name] = (value, capacity)

    def set_shared(self, key: str, value: Any) -> None:
        with self._lock:
            self.shared[key] = value

    def incr(self, key: str, n: int = 1) -> None:
        with self._lock:
            self.counters[key] += n

    # ------------------------------------------------ starvation detection
    def check_starvation(self) -> List[str]:
        """Return threads that have just crossed the waiting-time threshold."""
        newly: List[str] = []
        with self._lock:
            now = time.time()
            for name, (resource, since) in list(self.waiting.items()):
                waited = now - since
                if waited >= self.starvation_threshold and name not in self._starved:
                    self._starved.add(name)
                    self.starvation_events.append(
                        {"thread": name, "resource": resource, "waited": round(waited, 2),
                         "time": round(now - self.created, 2)})
                    msg = (f"STARVATION warning: {name} has waited {waited:.1f}s for "
                           f"'{resource}' (threshold {self.starvation_threshold:.1f}s)")
                    self.log(name, msg, Level.ALERT)
                    self.alerts.put(("Starvation", msg))
                    newly.append(name)
        return newly

    # --------------------------------------------------- deadlock detection
    def wait_for_edges(self) -> List[tuple]:
        """Edges (waiter, holder, resource) of the current wait-for graph."""
        with self._lock:
            graph, labels = build_wait_for_graph(self.holders, self.waiting)
            return [(a, b, labels[(a, b)]) for a, targets in graph.items() for b in targets]

    def detect_deadlock(self) -> Optional[dict]:
        """Build the wait-for graph and look for a cycle.

        A cycle must be seen on two consecutive checks before it is reported,
        which filters out transient states while a lock is being handed over.
        """
        with self._lock:
            graph, labels = build_wait_for_graph(self.holders, self.waiting)
            cycle = find_cycle(graph)
            if not cycle:
                self._pending_cycle = None
                self.current_cycle = []
                return None
            key = frozenset(cycle)
            if key == frozenset(self.current_cycle):
                return None                              # already reported
            if self._pending_cycle != key:
                self._pending_cycle = key                # first sighting
                return None
            self._pending_cycle = None
            self.current_cycle = list(cycle)
            resources = [labels[(cycle[i], cycle[(i + 1) % len(cycle)])]
                         for i in range(len(cycle))]
            record = {"time": round(time.time() - self.created, 2),
                      "threads": list(cycle), "resources": resources}
            self.deadlocks.append(record)
            chain = " -> ".join(f"{t} (waits {r})" for t, r in zip(cycle, resources))
            msg = f"DEADLOCK detected: {chain} -> {cycle[0]}"
            self.log("detector", msg, Level.ALERT)
            self.alerts.put(("Deadlock", msg))
            return record

    # ------------------------------------------------------------- reading
    def snapshot(self) -> Dict[str, Any]:
        """A consistent copy of everything the GUI needs to draw one frame."""
        with self._lock:
            now = time.time()
            threads = []
            for info in self.threads.values():
                wait = self.waiting.get(info.name)
                waited = (now - wait[1]) if wait else 0.0
                threads.append({
                    "name": info.name, "role": info.role, "state": info.state,
                    "detail": info.detail, "operations": info.operations,
                    "waiting_for": wait[0] if wait else "", "waited": waited,
                    "holding": sorted(r for r, h in self.holders.items() if info.name in h),
                    "in_state": now - info.since,
                    "starving": bool(wait) and waited >= self.starvation_threshold,
                })
            return {
                "threads": threads,
                "holders": {r: sorted(h) for r, h in self.holders.items() if h},
                "waiting": {t: (r, now - s) for t, (r, s) in self.waiting.items()},
                "semaphores": dict(self.semaphores),
                "counters": dict(self.counters),
                "shared": dict(self.shared),
            }

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            now = time.time()
            end = self.end_time or now
            start = self.start_time or end
            elapsed = max(end - start, 0.0)
            samples = self.wait_times + [now - s for (_r, s) in self.waiting.values()]
            return {
                "simulation": self.sim_name,
                "elapsed": elapsed,
                "completed": self.completed,
                "throughput": (self.completed / elapsed) if elapsed > 0 else 0.0,
                "avg_wait": (sum(samples) / len(samples)) if samples else 0.0,
                "max_wait": max(samples) if samples else 0.0,
                "starvation_events": len(self.starvation_events),
                "deadlocks": len(self.deadlocks),
                "counters": dict(self.counters),
            }
