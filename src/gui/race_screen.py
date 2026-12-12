"""Race-condition demonstration screen."""
import tkinter as tk
from tkinter import ttk

from .base_screen import SimulationScreen
from .theme import C, FONT_BOLD, FONT_H2, FONT_SMALL, tint
from .widgets import read_number


class RaceConditionScreen(SimulationScreen):
    TITLE = "Race Condition & Mutual Exclusion"
    SUBTITLE = "Threads increment one shared counter. Without a mutex updates are lost; with a mutex the result is exact."
    STATS = ("Expected", "Actual", "Lost updates", "Mode")
    MODES = {"No lock (unsafe)": False, "Mutex (safe)": True}
    hint = "Press Start - run once without the lock and once with the mutex, then compare the results."

    def build_config(self):
        s = self.sim
        self.v_threads = tk.IntVar(value=s.num_threads)
        self.v_incr = tk.IntVar(value=s.increments)
        self.v_mode = tk.StringVar(value="Mutex (safe)" if s.use_lock else "No lock (unsafe)")
        self.add_spin("Threads", self.v_threads, 2, 8)
        self.add_spin("Increments / thread", self.v_incr, 100, 20000, 100)
        self.add_combo("Mode", self.v_mode, list(self.MODES))
        ttk.Label(self.cfg, text="Run history", font=FONT_BOLD).grid(row=self._next(), column=0,
                                                                       columnspan=2, sticky="w", pady=(10, 2))
        self.history = ttk.Treeview(self.cfg, columns=("mode", "exp", "act", "lost"), show="headings",
                                    height=4)
        for key, title, width in (("mode", "Mode", 80), ("exp", "Expected", 62), ("act", "Actual", 55),
                                  ("lost", "Lost", 50)):
            self.history.heading(key, text=title)
            self.history.column(key, width=width, anchor="w")
        self.history.grid(row=self._next(), column=0, columnspan=2, sticky="ew")
        self._recorded = None

    def apply_config(self):
        self.sim.configure(num_threads=read_number(self.v_threads, 4, int, 2, 8),
                           increments=read_number(self.v_incr, 2000, int, 100, 20000),
                           use_lock=self.MODES[self.v_mode.get()])

    def extra_signature(self):
        return (self.sim.counter,)

    def draw(self, snap, w, h):
        c, sim = self.canvas, self.sim
        safe = sim.use_lock
        c.create_text(w / 2, 26, font=FONT_H2, fill=C["success"] if safe else C["danger"],
                      text="MUTEX PROTECTED - one thread in the critical section at a time" if safe
                      else "NO SYNCHRONISATION - read / modify / write sequences interleave")
        c.create_text(w / 2, 62, text=f"counter = {sim.counter}", font=("Segoe UI", 28, "bold"), fill=C["text"])
        lost = sim.lost_updates if sim.status == "Finished" else None
        c.create_text(w / 2, 100, font=FONT_BOLD, fill=C["muted"],
                      text=f"expected final value: {sim.expected}" +
                           (f"      lost updates: {lost}" if lost is not None else ""))
        ts = snap["threads"]
        top = 140
        step = max(26, min(44, (h - top - 20) / max(len(ts), 1)))
        for i, t in enumerate(ts):
            y = top + i * step
            done = t["state"] == "Terminated"
            try:
                frac = 1.0 if done else int(t["detail"].split("/")[0]) / sim.increments
            except (ValueError, IndexError):
                frac = 0.0
            x0, x1 = 120, w - 40
            c.create_text(20, y + 10, text=t["name"], anchor="w", font=FONT_BOLD, fill=C["text"])
            c.create_rectangle(x0, y, x1, y + 20, fill="#EEF1F6", outline=C["border"])
            c.create_rectangle(x0, y, x0 + (x1 - x0) * frac, y + 20, outline="",
                               fill=C["success"] if done else C["primary"])
            c.create_text(x1 + 4, y + 10, text="", font=FONT_SMALL)

    def update_stats(self, snap):
        sim = self.sim
        finished = sim.status == "Finished"
        self.cards.set("Expected", sim.expected)
        self.cards.set("Actual", sim.counter)
        self.cards.set("Lost updates", sim.lost_updates if finished else "...")
        self.cards.set("Mode", "Mutex" if sim.use_lock else "No lock")
        if finished and self._recorded is not sim.monitor:
            self._recorded = sim.monitor
            self.history.insert("", 0, values=("Mutex" if sim.use_lock else "No lock", sim.expected,
                                               sim.counter, sim.lost_updates))
