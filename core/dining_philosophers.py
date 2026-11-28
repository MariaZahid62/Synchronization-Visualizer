"""Dining Philosophers: five philosophers, five forks (TrackedLocks).

Modes
-----
unsafe  every philosopher takes the LEFT fork first, then the right one.
        -> circular wait  -> deadlock (a hold-and-wait window is deliberately
           added between the two pick-ups so the deadlock is easy to see).
ordered forks are always taken in a fixed global order (lowest number first),
        which breaks the circular-wait condition.
waiter  a semaphore lets at most N-1 philosophers sit down, so at least one
        philosopher can always obtain both forks.
"""
from __future__ import annotations

from .base import BaseSimulation
from .constants import Level, ThreadState
from .primitives import TrackedLock, TrackedSemaphore


class DiningPhilosophersSimulation(BaseSimulation):
    NAME = "Dining Philosophers"
    DESCRIPTION = "Five philosophers compete for five forks; unsafe mode deadlocks, safe modes do not."
    N = 5
    MODES = {"unsafe": "Unsafe (circular wait)",
             "ordered": "Safe: resource ordering",
             "waiter": "Safe: waiter (max 4 seated)"}
    CONFIG_KEYS = ("mode", "think_time", "eat_time", "pickup_delay", "auto_resolve")

    def __init__(self, mode: str = "unsafe", think_time=(0.5, 1.2), eat_time=(0.7, 1.2),
                 pickup_delay: float = 0.4, auto_resolve: bool = False, **kw):
        self.mode = mode
        self.think_time = think_time
        self.eat_time = eat_time
        self.pickup_delay = pickup_delay
        self.auto_resolve = auto_resolve
        super().__init__(**kw)

    # ----------------------------------------------------------------- setup
    def setup(self) -> None:
        m, stop = self.monitor, self.stop_event
        self.forks = [TrackedLock(f"F{i + 1}", m, stop) for i in range(self.N)]
        self.waiter = TrackedSemaphore("waiter", self.N - 1, m, stop) if self.mode == "waiter" else None
        self._victims: set = set()
        m.set_shared("mode", self.MODES[self.mode])

    def launch(self) -> None:
        for i in range(self.N):
            self.spawn(f"P{i + 1}", "Philosopher", self._philosopher, i)

    # --------------------------------------------------------------- workers
    def _philosopher(self, i: int) -> None:
        m = self.monitor
        name = f"P{i + 1}"
        left, right = self.forks[i], self.forks[(i + 1) % self.N]
        first, second = left, right                      # unsafe: always left then right
        if self.mode == "ordered" and (i + 1) % self.N < i:
            first, second = right, left                  # lowest-numbered fork first
        meals = 0
        m.set_state(name, ThreadState.THINKING, "thinking")
        if not self.sleep(self.rand(0, 0.3)):            # everybody gets hungry almost at once
            return
        while self.checkpoint():
            if self.ops_limit and meals >= self.ops_limit:
                break
            if self._dine(name, first, second):
                meals += 1
            m.set_state(name, ThreadState.THINKING, "thinking")
            if not self.sleep(self.rand(*self.think_time)):
                break

    def _dine(self, name: str, first: TrackedLock, second: TrackedLock) -> bool:
        """One hungry -> eating cycle.  Returns True if the meal was eaten."""
        m = self.monitor
        held: list = []
        seated = False
        try:
            m.set_state(name, ThreadState.HUNGRY, "hungry")
            m.log(name, "is hungry", Level.SYNC)
            if self.waiter is not None:
                if not self.waiter.acquire(name, mark_waiting=False):
                    return False
                seated = True
            if not first.acquire(name, mark_waiting=False):
                return False
            held.append(first)
            m.log(name, f"picked up {first.name}", Level.SYNC)
            if not self.sleep(self.pickup_delay):        # hold-and-wait window
                return False
            if not second.acquire(name, abort=lambda: name in self._victims, mark_waiting=False):
                if not self.stop_event.is_set():
                    self._victims.discard(name)
                    m.log(name, f"preempted: puts down {first.name} to break the deadlock", Level.ALERT)
                return False
            held.append(second)
            m.set_state(name, ThreadState.EATING, f"eating with {first.name} + {second.name}")
            m.log(name, f"picked up {second.name} -> EATING", Level.SYNC)
            if not self.sleep(self.rand(*self.eat_time)):
                return False
            m.complete(name)
            return True
        finally:
            for fork in reversed(held):
                fork.release(name)
            if seated:
                self.waiter.release()
            if held and not self.stop_event.is_set():
                m.log(name, "put down forks", Level.SYNC)

    # ---------------------------------------------------- deadlock recovery
    def resolve_deadlock(self, cycle=None):
        """Preempt one philosopher of the cycle so the others can continue."""
        cycle = cycle or list(self.monitor.current_cycle)
        if not cycle:
            return None
        victim = cycle[0]
        self._victims.add(victim)
        self.monitor.log("recovery", f"Deadlock recovery: forcing {victim} to release its fork", Level.ALERT)
        return victim

    def on_deadlock(self, record: dict) -> None:
        if self.auto_resolve:
            self.resolve_deadlock(record["threads"])

    def result_notes(self) -> str:
        n = len(self.monitor.deadlocks) if self.monitor else 0
        return f"mode: {self.MODES[self.mode]}; deadlocks detected: {n}"
