"""Dining Philosophers screen."""
import tkinter as tk

from .base_screen import SimulationScreen
from .drawing import polar, rounded_rect
from .theme import C, FONT_BOLD, FONT_H2, FONT_SMALL, STATE_COLORS, tint
from .widgets import read_number


class DiningPhilosophersScreen(SimulationScreen):
    TITLE = "Dining Philosophers Problem"
    SUBTITLE = "Five philosophers, five forks. Unsafe mode creates a circular wait (deadlock); safe modes prevent it."
    STATS = ("Meals eaten", "Eating now", "Hungry", "Deadlocks", "Starvation events", "Mode")

    def build_config(self):
        s = self.sim
        self.names = list(s.MODES.values())
        self.mode_keys = list(s.MODES.keys())
        self.v_mode = tk.StringVar(value=s.MODES[s.mode])
        self.v_think = tk.DoubleVar(value=0.9)
        self.v_eat = tk.DoubleVar(value=1.0)
        self.v_auto = tk.BooleanVar(value=s.auto_resolve)
        self.add_combo("Strategy", self.v_mode, self.names)
        self.add_spin("Think time (s)", self.v_think, 0.2, 5, 0.2)
        self.add_spin("Eat time (s)", self.v_eat, 0.2, 5, 0.2)
        self.add_check("Auto-recover from deadlock", self.v_auto,
                       command=lambda: setattr(self.sim, "auto_resolve", bool(self.v_auto.get())))
        self.add_button("Resolve deadlock now", lambda: self.sim.resolve_deadlock(), "Danger.TButton")

    def apply_config(self):
        th = read_number(self.v_think, 0.9, float, 0.2, 5)
        ea = read_number(self.v_eat, 1.0, float, 0.2, 5)
        self.sim.configure(mode=self.mode_keys[self.names.index(self.v_mode.get())],
                           think_time=(th * 0.6, th * 1.4), eat_time=(ea * 0.7, ea * 1.3),
                           auto_resolve=bool(self.v_auto.get()))

    def extra_signature(self):
        return (tuple(self.sim.monitor.current_cycle), len(self.sim.monitor.deadlocks))

    hint = "Press Start - in Unsafe mode all five philosophers will grab their left fork and deadlock."

    def draw(self, snap, w, h):
        c, sim = self.canvas, self.sim
        cx, cy = w / 2, h / 2 + 10
        R = max(60, min(w, h) * 0.34)
        pr = max(28, min(46, R * 0.3))
        threads = {t["name"]: t for t in snap["threads"]}
        holders, waiting = snap["holders"], snap["waiting"]
        N = sim.N

        c.create_oval(cx - R * 0.62, cy - R * 0.62, cx + R * 0.62, cy + R * 0.62,
                      fill="#F1E7D6", outline="#D9C7A5", width=3)
        c.create_text(cx, cy, text=sim.MODES[sim.mode], font=FONT_SMALL, fill="#8A7650", width=R)

        ppos = {f"P{i + 1}": polar(cx, cy, R, -90 + 360 * i / N) for i in range(N)}
        fpos = {f"F{i + 1}": polar(cx, cy, R * 0.66, -90 + 360 * (i + 0.5) / N) for i in range(N)}

        # ownership lines (fork -> holder) and waiting lines (philosopher -> fork)
        for fork, (fx, fy) in fpos.items():
            for owner in holders.get(fork, []):
                ox, oy = ppos[owner]
                c.create_line(fx, fy, ox, oy, fill=C["primary"], width=4)
        for name, (res, _w) in waiting.items():
            if res in fpos and name in ppos:
                (px, py), (fx, fy) = ppos[name], fpos[res]
                c.create_line(px, py, fx, fy, fill=C["danger"], width=2, dash=(5, 4), arrow="last",
                              arrowshape=(9, 11, 4))

        deadlocked = set(sim.monitor.current_cycle)
        for fork, (fx, fy) in fpos.items():
            held = bool(holders.get(fork))
            c.create_oval(fx - 13, fy - 13, fx + 13, fy + 13, fill=C["primary"] if held else "#FFFFFF",
                          outline=C["primary"] if held else "#9CA3AF", width=2)
            c.create_text(fx, fy, text=fork, font=FONT_SMALL, fill="white" if held else C["muted"])

        for name, (px, py) in ppos.items():
            t = threads.get(name)
            if not t:
                continue
            col = STATE_COLORS.get(t["state"], C["muted"])
            hot = name in deadlocked
            c.create_oval(px - pr, py - pr, px + pr, py + pr, fill=tint(col, 0.75),
                          outline=C["danger"] if hot else col, width=4 if hot else 2)
            c.create_text(px, py - 10, text=name, font=FONT_BOLD, fill=C["text"])
            c.create_text(px, py + 6, text=t["state"], font=FONT_SMALL, fill=col)
            c.create_text(px, py + 19, text=f"meals: {t['operations']}", font=FONT_SMALL, fill=C["muted"])

        if deadlocked:
            rounded_rect(c, cx - 250, 12, cx + 250, 56, 10, fill="#FEE2E2", outline=C["danger"], width=2)
            c.create_text(cx, 25, text="DEADLOCK - circular wait detected", font=FONT_H2, fill=C["danger"])
            c.create_text(cx, 43, text=" -> ".join(sim.monitor.current_cycle + sim.monitor.current_cycle[:1]),
                          font=FONT_SMALL, fill=C["danger"])
        # legend
        c.create_text(12, h - 12, anchor="sw", font=FONT_SMALL, fill=C["muted"],
                      text="blue line = fork held by philosopher     red dashed = waiting for fork")

    def update_stats(self, snap):
        ts = snap["threads"]
        self.cards.set("Meals eaten", sum(t["operations"] for t in ts))
        self.cards.set("Eating now", sum(1 for t in ts if t["state"] == "Eating"))
        self.cards.set("Hungry", sum(1 for t in ts if t["state"] == "Hungry"))
        self.cards.set("Deadlocks", len(self.sim.monitor.deadlocks))
        self.cards.set("Starvation events", len(self.sim.monitor.starvation_events))
        self.cards.set("Mode", self.sim.MODES[self.sim.mode].split(":")[-1].strip().split(" (")[0])
