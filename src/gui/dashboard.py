"""Main dashboard: project introduction, navigation to every module, live status."""
import tkinter as tk
from tkinter import ttk

from .theme import C, FONT_BOLD, FONT_H2, FONT_TITLE, STATUS_COLORS

CARDS = [
    ("pc", "Producer-Consumer", "Bounded buffer shared by producer and consumer threads.\n"
           "Uses empty/full semaphores and a mutex.", "Semaphore - Mutex - Bounded buffer"),
    ("rw", "Readers-Writers", "Concurrent readers, exclusive writers. Reader-priority, writer-priority\n"
           "and fair policies with starvation detection.", "Condition variable - Starvation - Fairness"),
    ("dp", "Dining Philosophers", "Five philosophers and five forks. Shows deadlock, wait-for graph\n"
           "detection, recovery and two safe strategies.", "Deadlock - Circular wait - Prevention"),
    ("race", "Race Condition", "Shared counter updated with and without a mutex to show lost\n"
           "updates and mutual exclusion.", "Critical section - Mutual exclusion"),
]


class DashboardScreen(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.columnconfigure(0, weight=1)

        head = ttk.Frame(self)
        head.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 6))
        ttk.Label(head, text="Synchronization Visualizer", font=FONT_TITLE).pack(anchor="w")
        ttk.Label(head, style="Muted.TLabel", wraplength=900, justify="left",
                  text="An interactive multithreaded Operating Systems simulation. Real Python threads, locks, "
                       "semaphores and condition variables demonstrate how shared resources are managed - and "
                       "what goes wrong when they are not: race conditions, deadlock and starvation.").pack(anchor="w", pady=(4, 0))

        self.summary = StatSummary(self)
        self.summary.grid(row=1, column=0, sticky="ew", padx=20, pady=10)

        grid = ttk.Frame(self)
        grid.grid(row=2, column=0, sticky="ew", padx=20)
        grid.columnconfigure((0, 1), weight=1, uniform="card")
        self.cards = {}
        for i, (key, title, desc, tags) in enumerate(CARDS):
            card = tk.Frame(grid, bg=C["surface"], highlightbackground=C["border"], highlightthickness=1)
            card.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            top = tk.Frame(card, bg=C["surface"])
            top.pack(fill="x", padx=16, pady=(14, 2))
            tk.Label(top, text=title, font=FONT_H2, bg=C["surface"], fg=C["text"]).pack(side="left")
            badge = tk.Label(top, text="IDLE", font=("Segoe UI", 8, "bold"), fg="white",
                             bg=STATUS_COLORS["Idle"], padx=8, pady=2)
            badge.pack(side="right")
            tk.Label(card, text=desc, bg=C["surface"], fg=C["muted"], justify="left",
                     anchor="w").pack(fill="x", padx=16)
            tk.Label(card, text=tags, bg=C["surface"], fg=C["primary"], font=("Segoe UI", 8, "bold"),
                     anchor="w").pack(fill="x", padx=16, pady=(6, 0))
            bottom = tk.Frame(card, bg=C["surface"])
            bottom.pack(fill="x", padx=16, pady=12)
            info = tk.Label(bottom, text="", bg=C["surface"], fg=C["text"], font=FONT_BOLD)
            info.pack(side="left")
            ttk.Button(bottom, text="Open simulation", style="Primary.TButton",
                       command=lambda k=key: app.show(k)).pack(side="right")
            self.cards[key] = (badge, info)

        quick = ttk.Frame(self)
        quick.grid(row=3, column=0, sticky="w", padx=26, pady=14)
        ttk.Button(quick, text="Monitoring dashboard", command=lambda: app.show("monitor")).pack(side="left", padx=(0, 8))
        ttk.Button(quick, text="Performance & reports", command=lambda: app.show("perf")).pack(side="left", padx=(0, 8))
        ttk.Button(quick, text="Stop all", style="Danger.TButton", command=app.stop_all).pack(side="left", padx=(24, 8))
        ttk.Button(quick, text="Reset all", command=app.reset_all).pack(side="left")

    def refresh(self):
        total_dead = total_starve = running = 0
        for key, (badge, info) in self.cards.items():
            sim = self.app.sims[key]
            badge.configure(text=sim.status.upper(), bg=STATUS_COLORS.get(sim.status, C["muted"]))
            st = sim.monitor
            info.configure(text=f"{st.completed} operations completed")
            total_dead += len(st.deadlocks)
            total_starve += len(st.starvation_events)
            running += sim.status in ("Running", "Paused")
        self.summary.set(running, total_dead, total_starve, len(self.app.results))


class StatSummary(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        from .widgets import StatCards
        self.cards = StatCards(self, ("Simulations running", "Deadlocks detected",
                                      "Starvation warnings", "Benchmark results"))
        self.cards.pack(fill="x")

    def set(self, running, deadlocks, starvation, results):
        self.cards.set("Simulations running", running)
        self.cards.set("Deadlocks detected", deadlocks)
        self.cards.set("Starvation warnings", starvation)
        self.cards.set("Benchmark results", results)
