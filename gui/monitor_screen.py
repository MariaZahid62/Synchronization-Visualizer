"""Monitoring dashboard: thread states, resource allocation, semaphores,
wait-for graph, alerts and event history for any simulation."""
import tkinter as tk
from tkinter import ttk

from .drawing import draw_wait_for_graph
from .theme import C, FONT_TITLE
from .widgets import LogView, StatCards, ThreadTable


class MonitorScreen(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        self.rowconfigure(4, weight=1)

        head = ttk.Frame(self)
        head.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 2))
        ttk.Label(head, text="Monitoring Dashboard", font=FONT_TITLE).pack(anchor="w")
        ttk.Label(head, style="Muted.TLabel",
                  text="Thread states, resource ownership, semaphore values, wait-for graph, alerts and history.").pack(anchor="w")

        pick = ttk.Frame(self)
        pick.grid(row=1, column=0, sticky="w", padx=16, pady=8)
        ttk.Label(pick, text="Simulation:").pack(side="left", padx=(0, 8))
        self.names = {s.NAME: k for k, s in app.sims.items()}
        self.choice = tk.StringVar(value=next(iter(self.names)))
        combo = ttk.Combobox(pick, textvariable=self.choice, values=list(self.names), state="readonly", width=26)
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda e: self._reset_views())

        self.cards = StatCards(self, ("Status", "Threads", "Waiting", "Completed ops", "Deadlocks", "Starvation"))
        self.cards.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 8))

        top = ttk.Frame(self)
        top.grid(row=3, column=0, sticky="nsew", padx=16)
        top.columnconfigure(0, weight=3, uniform="t")
        top.columnconfigure(1, weight=2, uniform="t")
        top.rowconfigure(0, weight=1)
        tf = ttk.LabelFrame(top, text="Thread execution states", padding=4)
        tf.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.threads = ThreadTable(tf, height=8)
        self.threads.pack(fill="both", expand=True)

        right = ttk.Frame(top)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure((0, 1), weight=1)
        right.columnconfigure(0, weight=1)
        rf = ttk.LabelFrame(right, text="Resource allocation", padding=4)
        rf.grid(row=0, column=0, sticky="nsew", pady=(0, 6))
        self.res = ttk.Treeview(rf, columns=("res", "held", "wait"), show="headings", height=4)
        for k, t, w in (("res", "Resource", 90), ("held", "Held by", 120), ("wait", "Waiting threads", 140)):
            self.res.heading(k, text=t)
            self.res.column(k, width=w, anchor="w")
        self.res.pack(fill="both", expand=True)
        sf = ttk.LabelFrame(right, text="Semaphore values", padding=4)
        sf.grid(row=1, column=0, sticky="nsew")
        self.sem = ttk.Treeview(sf, columns=("name", "value", "cap"), show="headings", height=3)
        for k, t, w in (("name", "Semaphore", 100), ("value", "Value", 70), ("cap", "Capacity", 70)):
            self.sem.heading(k, text=t)
            self.sem.column(k, width=w, anchor="w")
        self.sem.pack(fill="both", expand=True)

        nb = ttk.Notebook(self)
        nb.grid(row=4, column=0, sticky="nsew", padx=16, pady=10)
        self.graph = tk.Canvas(nb, bg=C["canvas"], highlightthickness=0)
        nb.add(self.graph, text="Wait-for graph")
        alerts = ttk.Frame(nb)
        nb.add(alerts, text="Deadlock & starvation alerts")
        self.alerts = ttk.Treeview(alerts, columns=("time", "sim", "kind", "msg"), show="headings", height=6)
        for k, t, w in (("time", "Time", 70), ("sim", "Simulation", 130), ("kind", "Type", 90), ("msg", "Message", 700)):
            self.alerts.heading(k, text=t)
            self.alerts.column(k, width=w, anchor="w")
        self.alerts.tag_configure("Deadlock", background="#FEE2E2")
        self.alerts.tag_configure("Starvation", background="#FEF3C7")
        self.alerts.pack(fill="both", expand=True)
        self.log = LogView(nb, height=6)
        nb.add(self.log, text="Execution history")
        self._sigs = {}
        self._alert_count = 0

    def _reset_views(self):
        self._sigs.clear()

    def _sim(self):
        return self.app.sims[self.names[self.choice.get()]]

    def refresh(self):
        sim = self._sim()
        mon = sim.monitor
        snap = mon.snapshot()
        self.threads.update_snapshot(snap)
        self.log.update_monitor(mon)
        waiting_names = [t for t in snap["waiting"]]
        self.cards.set("Status", sim.status)
        self.cards.set("Threads", len(snap["threads"]))
        self.cards.set("Waiting", len(waiting_names))
        self.cards.set("Completed ops", mon.completed)
        self.cards.set("Deadlocks", len(mon.deadlocks))
        self.cards.set("Starvation", len(mon.starvation_events))

        rows = []
        for r in sorted(set(snap["holders"]) | {r for r, _ in snap["waiting"].values()}):
            waiters = sorted(t for t, (res, _) in snap["waiting"].items() if res == r)
            rows.append((r, ", ".join(snap["holders"].get(r, [])) or "free", ", ".join(waiters) or "-"))
        self._fill(self.res, "res", rows)
        self._fill(self.sem, "sem", [(n, v, c) for n, (v, c) in sorted(snap["semaphores"].items())])

        edges, cycle = mon.wait_for_edges(), list(mon.current_cycle)
        w, h = self.graph.winfo_width(), self.graph.winfo_height()
        sig = (tuple(edges), tuple(cycle), w, h)
        if self._sigs.get("graph") != sig:
            self._sigs["graph"] = sig
            self.graph.delete("all")
            draw_wait_for_graph(self.graph, edges, cycle, w, h)

        history = self.app.alert_history
        if len(history) != self._alert_count:
            self._alert_count = len(history)
            self.alerts.delete(*self.alerts.get_children())
            for a in reversed(history):
                self.alerts.insert("", "end", values=(a["time"], a["sim"], a["kind"], a["message"]),
                                   tags=(a["kind"],))

    def _fill(self, tree, key, rows):
        if self._sigs.get(key) == rows:
            return
        self._sigs[key] = rows
        tree.delete(*tree.get_children())
        for r in rows:
            tree.insert("", "end", values=r)
