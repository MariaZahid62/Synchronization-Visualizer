"""Race-condition demonstration: several threads increment one shared counter.

Without a lock  `counter = counter + 1`  is a read-modify-write sequence that
different threads interleave, so increments are lost.  With a mutex the
critical section is executed by one thread at a time and no update is lost.
"""
from __future__ import annotations

import threading
import time

from .base import BaseSimulation
from .constants import Level, ThreadState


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
        self._mutex = threading.Lock()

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
            if i % 100 == 0:
                if not self.checkpoint():
                    return
                m.set_state(name, ThreadState.RUNNING, f"{i}/{self.increments}")
            if self.use_lock:
                with self._mutex:
                    self._increment()
            else:
                self._increment()
        m.complete(name, self.increments)
        m.log(name, "finished", Level.SYNC)

    def result_notes(self) -> str:
        return (f"{'mutex' if self.use_lock else 'no lock'}: expected {self.expected}, "
                f"got {self.counter}, lost {self.lost_updates}")
