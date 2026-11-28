"""Readers-Writers with a Condition variable and three selectable policies.

reader : readers never wait for other readers  -> writers can starve
writer : readers yield to any waiting writer   -> readers can starve
fair   : strict FIFO ticket order (readers may share)  -> starvation free
"""
from __future__ import annotations

import threading
from collections import OrderedDict

from .base import BaseSimulation
from .constants import Level, ThreadState

RESOURCE = "database"


class ReadersWritersSimulation(BaseSimulation):
    NAME = "Readers-Writers"
    DESCRIPTION = "Many readers or one writer may use a shared database; policy decides who waits."
    POLICIES = {"reader": "Reader priority", "writer": "Writer priority", "fair": "Fair (FIFO)"}
    CONFIG_KEYS = ("num_readers", "num_writers", "policy", "auto_fair",
                   "read_time", "write_time", "reader_think", "writer_think")

    def __init__(self, num_readers: int = 4, num_writers: int = 2, policy: str = "reader",
                 auto_fair: bool = False, read_time=(0.8, 1.4), write_time=(0.8, 1.2),
                 reader_think=(0.2, 0.6), writer_think=(0.8, 1.6), **kw):
        self.num_readers = num_readers
        self.num_writers = num_writers
        self.policy = policy
        self.auto_fair = auto_fair
        self.read_time = read_time
        self.write_time = write_time
        self.reader_think = reader_think
        self.writer_think = writer_think
        self.violations = 0
        super().__init__(**kw)

    # ----------------------------------------------------------------- setup
    def setup(self) -> None:
        self.cond = threading.Condition()
        self.active_readers: set = set()
        self.active_writer: str | None = None
        self.waiting: "OrderedDict[str, str]" = OrderedDict()      # name -> 'reader'|'writer'
        self.database = {"version": 0, "value": 0}
        self.violations = 0
        self._publish()

    def launch(self) -> None:
        for i in range(1, self.num_readers + 1):
            self.spawn(f"Reader-{i}", "Reader", self._reader, f"Reader-{i}")
        for i in range(1, self.num_writers + 1):
            self.spawn(f"Writer-{i}", "Writer", self._writer, f"Writer-{i}")

    # ------------------------------------------------------ policy handling
    def set_policy(self, policy: str) -> None:
        """May be called while the simulation runs."""
        if policy not in self.POLICIES:
            return
        with self.cond:
            self.policy = policy
            self.monitor.log("system", f"Policy changed to: {self.POLICIES[policy]}", Level.INFO)
            self.cond.notify_all()

    def _can_enter(self, name: str, kind: str) -> bool:
        if self.active_writer is not None:
            return False
        if kind == "reader":
            if self.policy == "reader":
                return True
            if self.policy == "writer":
                return "writer" not in self.waiting.values()
            for n, k in self.waiting.items():                       # fair: no writer ahead of me
                if n == name:
                    return True
                if k == "writer":
                    return False
            return True
        # writer
        if self.active_readers:
            return False
        if self.policy == "reader":
            return "reader" not in self.waiting.values()
        if self.policy == "writer":
            return True
        return next(iter(self.waiting)) == name                       # fair: head of queue

    def _publish(self) -> None:
        m = self.monitor
        m.set_shared("readers", sorted(self.active_readers))
        m.set_shared("writer", self.active_writer)
        m.set_shared("queue", list(self.waiting.items()))
        m.set_shared("policy", self.POLICIES[self.policy])
        m.set_shared("database", dict(self.database))

    def _enter(self, name: str, kind: str) -> bool:
        m = self.monitor
        with self.cond:
            self.waiting[name] = kind
            m.wait_for(name, RESOURCE, detail=f"waiting to {kind[:-2] if kind == 'reader' else 'write'}")
            self._publish()
            while not self._can_enter(name, kind):
                if self.stop_event.is_set():
                    self.waiting.pop(name, None)
                    m.cancel_wait(name)
                    return False
                self.cond.wait(0.1)
            del self.waiting[name]
            if kind == "reader":
                if self.active_writer is not None:
                    self.violations += 1
                self.active_readers.add(name)
            else:
                if self.active_writer is not None or self.active_readers:
                    self.violations += 1
                self.active_writer = name
            m.acquired(name, RESOURCE)
            self._publish()
        return True

    def _exit(self, name: str, kind: str) -> None:
        with self.cond:
            if kind == "reader":
                self.active_readers.discard(name)
            else:
                self.active_writer = None
            self.monitor.released(name, RESOURCE)
            self._publish()
            self.cond.notify_all()

    # --------------------------------------------------------------- workers
    def _reader(self, name: str) -> None:
        m = self.monitor
        done = 0
        while self.checkpoint():
            if self.ops_limit and done >= self.ops_limit:
                break
            m.set_state(name, ThreadState.THINKING, "idle")
            if not self.sleep(self.rand(*self.reader_think)):
                break
            if not self._enter(name, "reader"):
                break
            version = self.database["version"]
            m.set_state(name, ThreadState.CRITICAL, f"reading version {version}")
            m.log(name, f"started reading  (v{version}, {len(self.active_readers)} reader(s) active)", Level.SYNC)
            ok = self.sleep(self.rand(*self.read_time))
            self._exit(name, "reader")
            m.log(name, "finished reading", Level.SYNC)
            if not ok:
                break
            done += 1
            m.complete(name)

    def _writer(self, name: str) -> None:
        m = self.monitor
        done = 0
        while self.checkpoint():
            if self.ops_limit and done >= self.ops_limit:
                break
            m.set_state(name, ThreadState.THINKING, "preparing data")
            if not self.sleep(self.rand(*self.writer_think)):
                break
            if not self._enter(name, "writer"):
                break
            m.set_state(name, ThreadState.CRITICAL, "writing database")
            m.log(name, "started writing  (exclusive access)", Level.SYNC)
            ok = self.sleep(self.rand(*self.write_time))
            self.database["version"] += 1
            self.database["value"] = self.rng.randint(100, 999)
            self._exit(name, "writer")
            m.log(name, f"finished writing -> v{self.database['version']}", Level.SYNC)
            if not ok:
                break
            done += 1
            m.complete(name)

    # ------------------------------------------------------ starvation hook
    def on_starvation(self, names) -> None:
        """Fairness mechanism: when someone starves, switch to the FIFO policy."""
        if self.auto_fair and self.policy != "fair":
            self.monitor.incr("fairness_switches")
            self.monitor.log("fairness", f"Starvation of {', '.join(names)} -> enabling fair FIFO policy",
                             Level.ALERT)
            self.set_policy("fair")

    def result_notes(self) -> str:
        return f"policy: {self.POLICIES[self.policy]}; exclusion violations: {self.violations}"
