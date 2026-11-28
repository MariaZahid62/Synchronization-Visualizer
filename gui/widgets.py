"""Reusable widgets: control bar, stat cards, thread table, log view, form helpers."""
import tkinter as tk
from tkinter import ttk

from .theme import (C, FONT_BOLD, FONT_MONO, FONT_SMALL, STATE_COLORS, STATUS_COLORS, tint)


class StatCards(ttk.Frame):
    """A row of small 'label / value' cards."""

    def __init__(self, parent, labels):
        super().__init__(parent)
        self._vars = {}
        for i, label in enumerate(labels):
            self.columnconfigure(i, weight=1, uniform="stat")
            card = tk.Frame(self, bg=C["surface"], highlightbackground=C["border"], highlightthickness=1)
            card.grid(row=0, column=i, sticky="nsew", padx=4)
            tk.Label(card, text=label.upper(), font=("Segoe UI", 8, "bold"), fg=C["muted"],
                     bg=C["surface"]).pack(anchor="w", padx=10, pady=(6, 0))
            var = tk.StringVar(value="-")
            tk.Label(card, textvariable=var, font=("Segoe UI", 15, "bold"), fg=C["text"],
                     bg=C["surface"]).pack(anchor="w", padx=10, pady=(0, 6))
            self._vars[label] = var

    def set(self, label, value):
        if label in self._vars:
            self._vars[label].set(str(value))


class ThreadTable(ttk.Frame):
    COLUMNS = (("name", "Thread", 110), ("role", "Role", 85), ("state", "State", 120),
               ("detail", "Activity", 170), ("waiting", "Waiting for", 90),
               ("holding", "Holding", 100), ("ops", "Ops", 45), ("time", "In state", 65))

    def __init__(self, parent, height=8):
        super().__init__(parent)
        self.tree = ttk.Treeview(self, columns=[c[0] for c in self.COLUMNS], show="headings",
                                 height=height, selectmode="none")
        for key, title, width in self.COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="w", stretch=key in ("detail",))
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        for state, color in STATE_COLORS.items():
            self.tree.tag_configure(state, background=tint(color, 0.88))
        self.tree.tag_configure("starving", background="#FECACA", foreground="#991B1B")
        self._names = []

    def update_snapshot(self, snap):
        threads = snap["threads"]
        names = [t["name"] for t in threads]
        if names != self._names:
            self.tree.delete(*self.tree.get_children())
            for n in names:
                self.tree.insert("", "end", iid=n, values=())
            self._names = names
        for t in threads:
            tag = "starving" if t["starving"] else t["state"]
            state = t["state"] + ("  (STARVING)" if t["starving"] else "")
            self.tree.item(t["name"], tags=(tag,), values=(
                t["name"], t["role"], state, t["detail"], t["waiting_for"] or "-",
                ", ".join(t["holding"]) or "-", t["operations"], f"{t['in_state']:.1f}s"))


class LogView(ttk.Frame):
    MAX_LINES = 2000

    def __init__(self, parent, height=8):
        super().__init__(parent)
        self.text = tk.Text(self, height=height, wrap="none", state="disabled", font=FONT_MONO,
                            bg=C["log_bg"], fg=C["log_fg"], relief="flat", padx=8, pady=6)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        self.text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        for tag, color in (("INFO", "#CBD5E1"), ("SYNC", "#7DD3FC"), ("WARN", "#FCD34D"),
                           ("ALERT", "#F87171")):
            self.text.tag_configure(tag, foreground=color)
        self.text.tag_configure("ALERT", font=("Consolas", 9, "bold"))
        self._monitor = None
        self._index = 0

    def update_monitor(self, monitor):
        if monitor is not self._monitor:                  # simulation was reset
            self._monitor, self._index = monitor, 0
            self.text.configure(state="normal")
            self.text.delete("1.0", "end")
            self.text.configure(state="disabled")
        new = monitor.events_since(self._index)
        if not new:
            return
        self._index += len(new)
        at_bottom = self.text.yview()[1] >= 0.98
        self.text.configure(state="normal")
        for ev in new:
            self.text.insert("end", f"[{ev.timestamp:7.2f}s] {ev.source}: {ev.message}\n", ev.level)
        lines = int(self.text.index("end-1c").split(".")[0])
        if lines > self.MAX_LINES:
            self.text.delete("1.0", f"{lines - self.MAX_LINES}.0")
        self.text.configure(state="disabled")
        if at_bottom:
            self.text.see("end")


class ControlBar(ttk.Frame):
    """Start / Pause-Resume / Stop / Reset buttons, speed slider and status badge."""

    def __init__(self, parent, screen):
        super().__init__(parent)
        self.screen = screen
        self.start_btn = ttk.Button(self, text="Start", style="Success.TButton", command=screen.on_start)
        self.pause_btn = ttk.Button(self, text="Pause", command=screen.on_pause)
        self.stop_btn = ttk.Button(self, text="Stop", style="Danger.TButton", command=screen.on_stop)
        self.reset_btn = ttk.Button(self, text="Reset", command=screen.on_reset)
        for i, b in enumerate((self.start_btn, self.pause_btn, self.stop_btn, self.reset_btn)):
            b.grid(row=0, column=i, padx=(0, 6))
        ttk.Label(self, text="Speed").grid(row=0, column=4, padx=(18, 6))
        self.speed_var = tk.DoubleVar(value=1.0)
        ttk.Scale(self, from_=0.25, to=5.0, variable=self.speed_var, length=160,
                  command=self._speed_changed).grid(row=0, column=5)
        self.speed_label = ttk.Label(self, text="1.0x", width=5)
        self.speed_label.grid(row=0, column=6, padx=(6, 0))
        self.badge = tk.Label(self, text="Idle", font=FONT_BOLD, fg="white", bg=STATUS_COLORS["Idle"],
                              padx=12, pady=3)
        self.badge.grid(row=0, column=7, padx=(20, 0))

    def _speed_changed(self, _value=None):
        v = round(self.speed_var.get(), 2)
        self.speed_label.configure(text=f"{v:.2f}x")
        self.screen.sim.set_speed(v)

    def refresh(self, sim):
        status = sim.status
        running, paused = status == "Running", status == "Paused"
        self.start_btn.configure(state="disabled" if (running or paused) else "normal")
        self.pause_btn.configure(text="Resume" if paused else "Pause",
                                 state="normal" if (running or paused) else "disabled")
        self.stop_btn.configure(state="normal" if (running or paused) else "disabled")
        self.badge.configure(text=status.upper(), bg=STATUS_COLORS.get(status, C["muted"]))


# ------------------------------------------------------------------ form helpers
def form_spin(parent, row, label, var, low, high, step=1, width=7):
    ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3, padx=(0, 8))
    spin = ttk.Spinbox(parent, from_=low, to=high, increment=step, textvariable=var, width=width)
    spin.grid(row=row, column=1, sticky="e", pady=3)
    return spin


def form_combo(parent, row, label, var, values, width=22):
    ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3, padx=(0, 8))
    combo = ttk.Combobox(parent, textvariable=var, values=values, state="readonly", width=width)
    combo.grid(row=row, column=1, sticky="e", pady=3)
    return combo


def read_number(var, default, cast=float, low=None, high=None):
    """Read a Tk variable that may contain garbage typed by the user."""
    try:
        value = cast(var.get())
    except (ValueError, tk.TclError):
        value = default
    if low is not None:
        value = max(low, value)
    if high is not None:
        value = min(high, value)
    return value
