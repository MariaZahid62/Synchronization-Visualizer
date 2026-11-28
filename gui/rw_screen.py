"""Readers-Writers screen."""
import tkinter as tk

from .base_screen import SimulationScreen
from .drawing import arrow, node, rounded_rect
from .theme import C, FONT_BOLD, FONT_H2, FONT_SMALL, STATE_COLORS, tint
from .widgets import read_number


class ReadersWritersScreen(SimulationScreen):
    TITLE = "Readers-Writers Problem"
    SUBTITLE = "Many readers may share the database, a writer needs exclusive access. Change the policy live to see starvation."
    STATS = ("Reads", "Writes", "Readers inside", "Waiting", "Starvation events", "Policy")

    def build_config(self):
        s = self.sim
        self.names = list(s.POLICIES.values())
        self.policy_keys = list(s.POLICIES.keys())
        self.v_readers = tk.IntVar(value=s.num_readers)
        self.v_writers = tk.IntVar(value=s.num_writers)
        self.v_read = tk.DoubleVar(value=1.1)
        self.v_write = tk.DoubleVar(value=1.0)
        self.v_policy = tk.StringVar(value=s.POLICIES[s.policy])
        self.v_auto = tk.BooleanVar(value=s.auto_fair)
        self.add_spin("Readers", self.v_readers, 1, 8)
        self.add_spin("Writers", self.v_writers, 1, 6)
        self.add_spin("Read time (s)", self.v_read, 0.2, 5, 0.2)
        self.add_spin("Write time (s)", self.v_write, 0.2, 5, 0.2)
        self.add_combo("Policy (live)", self.v_policy, self.names, live=True, command=self._policy_changed)
        self.add_check("Auto-switch to fair policy\non starvation", self.v_auto,
                       command=lambda: setattr(self.sim, "auto_fair", bool(self.v_auto.get())))

    def _policy_changed(self):
        key = self.policy_keys[self.names.index(self.v_policy.get())]
        if self.sim.status in ("Running", "Paused"):
            self.sim.set_policy(key)
        else:
            self.sim.policy = key

    def apply_config(self):
        rt = read_number(self.v_read, 1.1, float, 0.2, 5)
        wt = read_number(self.v_write, 1.0, float, 0.2, 5)
        self.sim.configure(num_readers=read_number(self.v_readers, 4, int, 1, 8),
                           num_writers=read_number(self.v_writers, 2, int, 1, 6),
                           read_time=(rt * 0.7, rt * 1.3), write_time=(wt * 0.8, wt * 1.2),
                           auto_fair=bool(self.v_auto.get()))
        self._policy_changed()

    def draw(self, snap, w, h):
        c = self.canvas
        sh = snap["shared"]
        active, writer = sh.get("readers", []), sh.get("writer")
        queue = sh.get("queue", [])
        db = sh.get("database", {"version": 0, "value": 0})
        readers = [t for t in snap["threads"] if t["role"] == "Reader"]
        writers = [t for t in snap["threads"] if t["role"] == "Writer"]
        nw, cx, cy = 140, w / 2, (h - 30) / 2 + 20
        lx, rx = 20 + nw / 2, w - 20 - nw / 2
        c.create_text(lx, 22, text="READERS", font=FONT_BOLD, fill=C["muted"])
        c.create_text(rx, 22, text="WRITERS", font=FONT_BOLD, fill=C["muted"])
        c.create_text(cx, 22, text=f"Policy: {sh.get('policy', '')}", font=FONT_H2, fill=C["primary"])

        box = C["danger"] if writer else (C["success"] if active else C["muted"])
        bw, bh = 220, 170
        rounded_rect(c, cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2, 14,
                     fill=tint(box, 0.85), outline=box, width=3)
        c.create_text(cx, cy - 55, text="SHARED DATABASE", font=FONT_H2, fill=C["text"])
        c.create_text(cx, cy - 25, text=f"version {db['version']}   value {db['value']}", font=FONT_BOLD, fill=C["text"])
        c.create_text(cx, cy + 5, text=f"readers inside: {len(active)}", fill=C["success"] if active else C["muted"])
        c.create_text(cx, cy + 28, text=f"writer inside: {writer or '-'}", fill=C["danger"] if writer else C["muted"])
        c.create_text(cx, cy + 58, text="EXCLUSIVE WRITE" if writer else ("SHARED READ" if active else "idle"),
                      font=FONT_SMALL, fill=box)

        def column(items, x, db_x, inside, colour, outgoing):
            n = max(len(items), 1)
            step = (h - 90) / n
            nh = min(52, step - 10)
            for i, t in enumerate(items):
                y = 40 + step * i + step / 2
                if t["name"] in inside:
                    kw = dict(color=colour, width=3)
                elif t["waiting_for"]:
                    kw = dict(color=C["warning"], width=2, dash=(4, 3))
                else:
                    kw = dict(color="#C5CBD6", width=1)
                if outgoing:
                    arrow(c, x + nw / 2, y, db_x, cy + (y - cy) * 0.25, **kw)
                else:
                    arrow(c, x - nw / 2, y, db_x, cy + (y - cy) * 0.25, **kw)
                node(c, x, y, nw, nh, t["name"], t["detail"] or t["state"],
                     STATE_COLORS.get(t["state"], C["muted"]), t["starving"])

        column(readers, lx, cx - bw / 2, active, C["success"], True)
        column(writers, rx, cx + bw / 2, [writer] if writer else [], C["danger"], False)
        q = "  ->  ".join(f"{n} ({k})" for n, k in queue) or "empty"
        c.create_text(cx, h - 18, text=f"Waiting queue: {q}", font=FONT_BOLD, fill=C["warning"] if queue else C["muted"])

    def update_stats(self, snap):
        sh = snap["shared"]
        threads = snap["threads"]
        self.cards.set("Reads", sum(t["operations"] for t in threads if t["role"] == "Reader"))
        self.cards.set("Writes", sum(t["operations"] for t in threads if t["role"] == "Writer"))
        self.cards.set("Readers inside", len(sh.get("readers", [])))
        self.cards.set("Waiting", len(sh.get("queue", [])))
        self.cards.set("Starvation events", len(self.sim.monitor.starvation_events))
        self.cards.set("Policy", sh.get("policy", self.sim.POLICIES[self.sim.policy]))
