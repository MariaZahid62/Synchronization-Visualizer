"""Instrumented synchronization primitives.

TrackedLock and TrackedSemaphore wrap Python's threading primitives and report
every wait / acquire / release to the Monitor.  They never block forever: they
poll with a short timeout so that a Stop request (or a deadlock-recovery
"abort") can always interrupt a waiting thread.
"""
from __future__ import annotations

import threading
from typing import Callable, Optional

from .monitor import Monitor

POLL = 0.1  # seconds between stop/abort checks while blocked


class TrackedLock:
    """Mutex with owner tracking (used for mutexes and for the forks)."""

    def __init__(self, name: str, monitor: Monitor, stop_event: threading.Event):
        self.name = name
        self._monitor = monitor
        self._stop = stop_event
        self._lock = threading.Lock()

    def acquire(self, owner: str, abort: Optional[Callable[[], bool]] = None,
                mark_waiting: bool = True) -> bool:
        m = self._monitor
        m.wait_for(owner, self.name, mark=mark_waiting)
        while True:
            if self._stop.is_set() or (abort is not None and abort()):
                m.cancel_wait(owner)
                return False
            if self._lock.acquire(timeout=POLL):
                m.acquired(owner, self.name)
                return True

    def release(self, owner: str) -> None:
        self._monitor.released(owner, self.name)
        self._lock.release()


class TrackedSemaphore:
    """Counting semaphore whose value is visible to the GUI."""

    def __init__(self, name: str, value: int, monitor: Monitor,
                 stop_event: threading.Event, capacity: Optional[int] = None):
        self.name = name
        self.value = value
        self.capacity = capacity if capacity is not None else value
        self._monitor = monitor
        self._stop = stop_event
        self._cond = threading.Condition()
        monitor.set_semaphore(name, value, self.capacity)

    def acquire(self, owner: str, abort: Optional[Callable[[], bool]] = None,
                mark_waiting: bool = True) -> bool:          # P() / wait()
        m = self._monitor
        m.wait_for(owner, self.name, mark=mark_waiting)
        with self._cond:
            while self.value <= 0:
                if self._stop.is_set() or (abort is not None and abort()):
                    m.cancel_wait(owner)
                    return False
                self._cond.wait(POLL)
            self.value -= 1
            m.set_semaphore(self.name, self.value, self.capacity)
        m.stop_waiting(owner)
        return True

    def release(self) -> None:                               # V() / signal()
        with self._cond:
            self.value += 1
            self._monitor.set_semaphore(self.name, self.value, self.capacity)
            self._cond.notify()
