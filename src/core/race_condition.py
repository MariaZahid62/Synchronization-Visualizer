"""Race-condition demonstration: several threads increment one shared counter.

Without a lock  `counter = counter + 1`  is a read-modify-write sequence that
different threads interleave, so increments are lost.  With a mutex the
critical section is executed by one thread at a time and no update is lost.
"""
from __future__ import annotations

import time

from .base import BaseSimulation
from .constants import Level, ThreadState
from .primitives import TrackedLock


class RaceConditionSimulation(BaseSimulation):
    NAME = "Race Condition"
    DESCRIPTION = "Shared counter incremented by several threads with and without mutual exclusion."
    CONFIG_KEYS = ("num_threads", "increments", "use_lock")

    def __init__(self, num_threads: int = 4, increments: int = 2000, use_lock: bool = False, **kw):
        self.num_threads = num_threads
        self.increments = increments
        self.use_lock = use_lock
        super().__init__(**kw)

    def setup(self) -> None:
        self.counter = 0
        self._mutex = TrackedLock("counter-mutex", self.monitor, self.stop_event)

    def launch(self) -> None:
        for i in range(1, self.num_threads + 1):
            self.spawn(f"Thread-{i}", "Worker", self._worker, f"Thread-{i}")

    @property
    def expected(self) -> int:
        return self.num_threads * self.increments

    @property
    def lost_updates(self) -> int:
        return self.expected - self.counter

    def _increment(self) -> None:
        tmp = self.counter          # 1. read
        time.sleep(0)               # (context switch opportunity - makes the race visible)
        self.counter = tmp + 1      # 2. write back

    def _worker(self, name: str) -> None:
        m = self.monitor
        mode = "with mutex" if self.use_lock else "NO lock"
        m.log(name, f"starting {self.increments} increments ({mode})", Level.SYNC)
        for i in range(1, self.increments + 1):
            paced = i % 100 == 0
            if paced:
                if not self.checkpoint():
                    return
                m.set_state(name, ThreadState.RUNNING, f"{i}/{self.increments}")
            if self.use_lock:
                # tracked mutex: waiting time and starvation are measured
                if not self._mutex.acquire(name, mark_waiting=False):
                    return
                try:
                    self._increment()
                    if paced:
                        time.sleep(0.02 / self.speed)     # speed slider applies
                finally:
                    self._mutex.release(name)
            else:
                self._increment()
                if paced:
                    time.sleep(0.02 / self.speed)
        m.complete(name, self.increments)
        m.log(name, "finished", Level.SYNC)

    def result_notes(self) -> str:
        return (f"{'mutex' if self.use_lock else 'no lock'}: expected {self.expected}, "
                f"got {self.counter}, lost {self.lost_updates}")
