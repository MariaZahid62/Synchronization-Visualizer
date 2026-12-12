"""Producer-Consumer (bounded buffer) with two counting semaphores and a mutex.

    empty = Semaphore(capacity)   # free slots
    full  = Semaphore(0)          # filled slots
    mutex = Lock()                # protects the buffer itself
"""
from __future__ import annotations

import itertools
import threading

from .base import BaseSimulation
from .constants import Level, ThreadState
from .primitives import TrackedLock, TrackedSemaphore


class ProducerConsumerSimulation(BaseSimulation):
    NAME = "Producer-Consumer"
    DESCRIPTION = "Producers and consumers share a bounded buffer protected by semaphores and a mutex."
    CONFIG_KEYS = ("num_producers", "num_consumers", "capacity", "produce_time", "consume_time")

    def __init__(self, num_producers: int = 3, num_consumers: int = 2, capacity: int = 5,
                 produce_time=(0.6, 1.4), consume_time=(0.9, 1.7), **kw):
        self.num_producers = num_producers
        self.num_consumers = num_consumers
        self.capacity = capacity
        self.produce_time = produce_time
        self.consume_time = consume_time
        self.max_fill = 0
        super().__init__(**kw)

    # ----------------------------------------------------------------- setup
    def setup(self) -> None:
        m, stop = self.monitor, self.stop_event
        self.buffer: list = []
        self.max_fill = 0
        self.empty = TrackedSemaphore("empty", self.capacity, m, stop)   # free slots
        self.full = TrackedSemaphore("full", 0, m, stop, capacity=self.capacity)
        self.mutex = TrackedLock("mutex", m, stop)
        self._items = itertools.count(1)
        self._claim_lock = threading.Lock()
        self._claimed = 0
        self.total_items = (self.ops_limit * self.num_producers) if self.ops_limit else None

    def launch(self) -> None:
        for i in range(1, self.num_producers + 1):
            self.spawn(f"Producer-{i}", "Producer", self._producer, f"Producer-{i}")
        for i in range(1, self.num_consumers + 1):
            self.spawn(f"Consumer-{i}", "Consumer", self._consumer, f"Consumer-{i}")

    # --------------------------------------------------------------- workers
    def _producer(self, name: str) -> None:
        m = self.monitor
        produced = 0
        while self.checkpoint():
            if self.ops_limit and produced >= self.ops_limit:
                break
            m.set_state(name, ThreadState.RUNNING, "producing an item")
            if not self.sleep(self.rand(*self.produce_time)):
                break
            if not self.empty.acquire(name):                    # wait(empty)
                break
            if not self.mutex.acquire(name):                    # lock(mutex)
                break
            m.set_state(name, ThreadState.CRITICAL, "inserting into buffer")
            item = next(self._items)
            self.buffer.append(item)
            self.max_fill = max(self.max_fill, len(self.buffer))
            m.incr("produced")
            m.log(name, f"produced item #{item}  (buffer {len(self.buffer)}/{self.capacity})", Level.SYNC)
            self.sleep(0.15)
            self.mutex.release(name)                            # unlock(mutex)
            self.full.release()                                 # signal(full)
            produced += 1
            m.complete(name)

    def _consumer(self, name: str) -> None:
        m = self.monitor
        while self.checkpoint():
            if self.total_items is not None:                    # finite run: claim a ticket
                with self._claim_lock:
                    if self._claimed >= self.total_items:
                        break
                    self._claimed += 1
            m.set_state(name, ThreadState.WAITING, "waiting for an item")
            if not self.full.acquire(name):                     # wait(full)
                break
            if not self.mutex.acquire(name):                    # lock(mutex)
                break
            m.set_state(name, ThreadState.CRITICAL, "removing from buffer")
            item = self.buffer.pop(0)
            m.incr("consumed")
            m.log(name, f"consumed item #{item}  (buffer {len(self.buffer)}/{self.capacity})", Level.SYNC)
            self.sleep(0.15)
            self.mutex.release(name)                            # unlock(mutex)
            self.empty.release()                                # signal(empty)
            m.set_state(name, ThreadState.RUNNING, f"consuming item #{item}")
            if not self.sleep(self.rand(*self.consume_time)):
                break
            m.complete(name)

    def result_notes(self) -> str:
        return f"peak buffer fill {self.max_fill}/{self.capacity}"
