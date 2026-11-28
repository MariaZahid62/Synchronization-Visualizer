"""Main application window: sidebar navigation, screen stack, status bar and
the 100 ms refresh loop that pulls snapshots from the simulations."""
import time
import tkinter as tk
import traceback
from tkinter import ttk

from core.dining_philosophers import DiningPhilosophersSimulation
from core.producer_consumer import ProducerConsumerSimulation
from core.race_condition import RaceConditionSimulation
from core.readers_writers import ReadersWritersSimulation

from .dashboard import DashboardScreen
from .dp_screen import DiningPhilosophersScreen
from .monitor_screen import MonitorScreen
from .pc_screen import ProducerConsumerScreen
from .performance_screen import PerformanceScreen
from .race_screen import RaceConditionScreen
from .rw_screen import ReadersWritersScreen
from .theme import C, FONT_BOLD, apply_theme

NAV = [("dashboard", "Dashboard"), ("pc", "Producer-Consumer"), ("rw", "Readers-Writers"),
       ("dp", "Dining Philosophers"), ("race", "Race Condition"), ("monitor", "Monitoring"),
       ("perf", "Performance & Reports")]
REFRESH_MS = 100


class SyncVisualizerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Synchronization Visualizer - Operating Systems Project")
        self.geometry("1380x880")
        self.minsize(1180, 760)
        apply_theme(self)

        self.sims = {"pc": ProducerConsumerSimulation(), "rw": ReadersWritersSimulation(),
                     "dp": DiningPhilosophersSimulation(), "race": RaceConditionSimulation()}
        self.results = []                 # benchmark results (shared with reports)
        self.alert_history = []           # deadlock / starvation alerts from all simulations
        self._last_alert = None

        self._build_sidebar()
        content = ttk.Frame(self)
        content.grid(row=0, column=1, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        self.screens = {
            "dashboard": DashboardScreen(content, self),
            "pc": ProducerConsumerScreen(content, self, self.sims["pc"]),
            "rw": ReadersWritersScreen(content, self, self.sims["rw"]),
            "dp": DiningPhilosophersScreen(content, self, self.sims["dp"]),
            "race": RaceConditionScreen(content, self, self.sims["race"]),
            "monitor": MonitorScreen(content, self),
            "perf": PerformanceScreen(content, self),
        }
        for screen in self.screens.values():
            screen.grid(row=0, column=0, sticky="nsew")

        self._build_statusbar()
        self.current = "dashboard"
        self.show("dashboard")
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(REFRESH_MS, self._tick)

    # ----------------------------------------------------------------- chrome
    def _build_sidebar(self):
        bar = tk.Frame(self, bg=C["sidebar"], width=230)
        bar.grid(row=0, column=0, rowspan=2, sticky="ns")
        bar.grid_propagate(False)
        tk.Label(bar, text="SYNC VISUALIZER", font=("Segoe UI", 14, "bold"), fg="white",
                 bg=C["sidebar"]).pack(anchor="w", padx=20, pady=(26, 0))
        tk.Label(bar, text="OS Synchronization Lab", font=("Segoe UI", 9), fg="#93A4BF",
                 bg=C["sidebar"]).pack(anchor="w", padx=20, pady=(0, 24))
        self.nav_buttons = {}
        for key, text in NAV:
            btn = tk.Label(bar, text="   " + text, anchor="w", font=FONT_BOLD, fg="#D6DEEB",
                           bg=C["sidebar"], padx=10, pady=11, cursor="hand2")
            btn.pack(fill="x")
            btn.bind("<Button-1>", lambda e, k=key: self.show(k))
            btn.bind("<Enter>", lambda e, b=btn, k=key: b.configure(
                bg=C["sidebar_active"] if k == self.current else C["sidebar_hover"]))
            btn.bind("<Leave>", lambda e, b=btn, k=key: b.configure(
                bg=C["sidebar_active"] if k == self.current else C["sidebar"]))
            self.nav_buttons[key] = btn
        tk.Label(bar, text="Operating Systems (CSC 320)\nBahria University, Islamabad", justify="left",
                 font=("Segoe UI", 8), fg="#7F8FA9", bg=C["sidebar"]).pack(side="bottom", anchor="w",
                                                                         padx=20, pady=18)

    def _build_statusbar(self):
        bar = tk.Frame(self, bg="#E7EBF2")
        bar.grid(row=1, column=1, sticky="ew")
        self.alert_label = tk.Label(bar, text="No alerts", anchor="w", bg="#E7EBF2", fg=C["muted"],
                                    font=("Segoe UI", 9), padx=12, pady=4)
        self.alert_label.pack(side="left")
        self.running_label = tk.Label(bar, text="", bg="#E7EBF2", fg=C["muted"], font=("Segoe UI", 9), padx=12)
        self.running_label.pack(side="right")

    # ---------------------------------------------------------------- navigation
    def show(self, key):
        self.current = key
        self.screens[key].tkraise()
        for k, btn in self.nav_buttons.items():
            btn.configure(bg=C["sidebar_active"] if k == key else C["sidebar"],
                          fg="white" if k == key else "#D6DEEB")
        self.screens[key].refresh()

    def stop_all(self):
        for sim in self.sims.values():
            sim.stop()

    def reset_all(self):
        for sim in self.sims.values():
            sim.reset()
        self.alert_history.clear()
        self._last_alert = None

    # ---------------------------------------------------------------- main loop
    def _drain_alerts(self):
        for sim in self.sims.values():
            while True:
                try:
                    kind, message = sim.monitor.alerts.get_nowait()
                except Exception:
                    break
                entry = {"time": time.strftime("%H:%M:%S"), "sim": sim.NAME, "kind": kind, "message": message}
                self.alert_history.append(entry)
                self._last_alert = (time.time(), entry)

    def _tick(self):
        try:
            self._drain_alerts()
            self.screens[self.current].refresh()
            if self._last_alert and time.time() - self._last_alert[0] < 12:
                e = self._last_alert[1]
                self.alert_label.configure(text=f"[{e['sim']}] {e['message']}", fg=C["danger"],
                                           font=("Segoe UI", 9, "bold"))
            else:
                self.alert_label.configure(text="No active alerts" if not self.alert_history else
                                           f"{len(self.alert_history)} alert(s) recorded - see Monitoring",
                                           fg=C["muted"], font=("Segoe UI", 9))
            n = sum(s.status in ("Running", "Paused") for s in self.sims.values())
            self.running_label.configure(text=f"{n} simulation(s) active")
        except Exception:                      # never let a drawing bug kill the refresh loop
            traceback.print_exc()
        finally:
            self.after(REFRESH_MS, self._tick)

    def _on_close(self):
        self.stop_all()
        self.destroy()


def run():
    SyncVisualizerApp().mainloop()
