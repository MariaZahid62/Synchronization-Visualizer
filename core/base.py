"""BaseSimulation: lifecycle (start / pause / resume / stop / reset), speed
control, worker-thread management and the watchdog that runs the deadlock and
starvation detectors.  Concrete simulations only implement setup() and launch().
"""
from __future__ import annotations

import random
import threading
import time
from typing import Any, Callable, Dict, List

from .constants import Level, SimStatus, ThreadState
from .monitor import Monitor


class BaseSimulation:
    NAME = "Simulation"
    DESCRIPTION = ""
    CONFIG_KEYS: tuple = ()          # attribute names exported by get_config()

    def __init__(self, seed: int = 42, ops_limit: int | None = None,
                 speed: float = 1.0, starvation_threshold: float = 5.0):
        self.seed = seed
        self.ops_limit = ops_limit                 # None = run until stopped
        self.speed = speed
        self.starvation_threshold = starvation_threshold
        self.stop_event = threading.Event()
        self._run_event = threading.Event()        # set = running, clear = paused
        self.done_event = threading.Event()        # set when all workers finished
        self._active = 0
        self._active_lock = threading.Lock()
        self._workers: List[threading.Thread] = []
        self._watchdog: threading.Thread | None = None
        self.status = SimStatus.IDLE
        self.monitor: Monitor = None  # type: ignore[assignment]
        self.rng = random.Random(seed)
        self._prepare()

    # ------------------------------------------------ hooks for subclasses
    def setup(self) -> None:
        """Create the shared data and synchronization primitives."""

    def launch(self) -> None:
        """Create worker threads with self.spawn(...)."""

    def on_deadlock(self, record: dict) -> None:
        """Called by the watchdog when a deadlock has been confirmed."""

    def on_starvation(self, names: List[str]) -> None:
        """Called by the watchdog when threads exceed the waiting threshold."""

    def result_notes(self) -> str:
        return ""

    # -------------------------------------------------------- configuration
    def configure(self, **params: Any) -> None:
        for key, value in params.items():
            if hasattr(self, key):
                setattr(self, key, value)

    def get_config(self) -> Dict[str, Any]:
        cfg = {k: getattr(self, k) for k in self.CONFIG_KEYS}
        cfg.update(ops_limit=self.ops_limit, speed=self.speed,
                   starvation_threshold=self.starvation_threshold, seed=self.seed)
        return cfg

    def set_speed(self, value: float) -> None:
        self.speed = max(0.1, min(float(value), 10.0))

    # ------------------------------------------------------------ lifecycle
    def _prepare(self) -> None:
        """(Re)build all state so that the simulation is ready to start."""
        self.rng = random.Random(self.seed)
        self.stop_event.clear()
        self._run_event.set()
        self.done_event.clear()
        self._workers = []
        self._watchdog = None
        self._active = 0
        self.monitor = Monitor(self.NAME, self.starvation_threshold)
        self.status = SimStatus.IDLE
        self.setup()

    def start(self) -> None:
        if self.status == SimStatus.PAUSED:
            self.resume()
            return
        if self.status == SimStatus.RUNNING:
            return
        self._prepare()                     # fresh run with the current configuration
        self.launch()
        self.monitor.mark_start()
        self.monitor.log("system", f"{self.NAME} simulation started", Level.INFO)
        self.status = SimStatus.RUNNING
        for t in self._workers:
            t.start()
        self._watchdog = threading.Thread(target=self._watchdog_main, daemon=True,
                                          name=f"{self.NAME}-watchdog")
        self._watchdog.start()

    def pause(self) -> None:
        if self.status == SimStatus.RUNNING:
            self._run_event.clear()
            self.status = SimStatus.PAUSED
            self.monitor.log("system", "Simulation paused", Level.INFO)

    def resume(self) -> None:
        if self.status == SimStatus.PAUSED:
            self._run_event.set()
            self.status = SimStatus.RUNNING
            self.monitor.log("system", "Simulation resumed", Level.INFO)

    def stop(self) -> None:
        if self.status in (SimStatus.IDLE, SimStatus.STOPPED, SimStatus.FINISHED):
            return
        self.stop_event.set()
        self._run_event.set()               # wake any paused thread
        for t in self._workers:
            t.join(timeout=3)
        if self._watchdog:
            self._watchdog.join(timeout=1)
        self.monitor.mark_end()
        self.status = SimStatus.STOPPED
        self.monitor.log("system", "Simulation stopped", Level.INFO)

    def reset(self) -> None:
        self.stop()
        self._prepare()

    # -------------------------------------------------------- worker helpers
    def spawn(self, name: str, role: str, target: Callable, *args: Any) -> None:
        self.monitor.register_thread(name, role)
        thread = threading.Thread(target=self._worker_main, args=(name, target, args),
                                  name=name, daemon=True)
        self._workers.append(thread)
        with self._active_lock:
            self._active += 1

    def _worker_main(self, name: str, target: Callable, args: tuple) -> None:
        try:
            target(*args)
        except Exception as exc:            # keep the GUI alive whatever happens
            self.monitor.log(name, f"thread crashed: {exc!r}", Level.ALERT)
        finally:
            self.monitor.set_state(name, ThreadState.TERMINATED, "finished")
            self._worker_finished()

    def _worker_finished(self) -> None:
        with self._active_lock:
            self._active -= 1
            last = self._active == 0
        if last and not self.stop_event.is_set():
            self.monitor.mark_end()
            self.monitor.log("system", "All threads completed", Level.INFO)
            self.status = SimStatus.FINISHED
            self.done_event.set()

    def checkpoint(self) -> bool:
        """Block while paused.  Returns False if the simulation was stopped."""
        while not self._run_event.wait(0.05):
            if self.stop_event.is_set():
                return False
        return not self.stop_event.is_set()

    def sleep(self, seconds: float) -> bool:
        """Pause- and speed-aware sleep.  Returns False if stopped meanwhile."""
        remaining = seconds
        while remaining > 0:
            if not self.checkpoint():
                return False
            step = min(0.05, remaining / self.speed)
            time.sleep(step)
            remaining -= step * self.speed
        return not self.stop_event.is_set()

    def rand(self, low: float, high: float) -> float:
        return self.rng.uniform(low, high)

    # --------------------------------------------------------------- watchdog
    def _watchdog_main(self) -> None:
        while not self.stop_event.is_set() and not self.done_event.is_set():
            time.sleep(0.25)
            if not self._run_event.is_set():
                continue                                    # paused
            starving = self.monitor.check_starvation()
            if starving:
                self.on_starvation(starving)
            record = self.monitor.detect_deadlock()
            if record:
                self.on_deadlock(record)

    # ---------------------------------------------------------------- results
    def stats(self) -> Dict[str, Any]:
        s = self.monitor.stats()
        s["status"] = self.status
        s["notes"] = self.result_notes()
        return s
