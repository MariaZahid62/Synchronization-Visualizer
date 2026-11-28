"""Producer-Consumer screen."""
import tkinter as tk

from .base_screen import SimulationScreen
from .drawing import arrow, node, rounded_rect
from .theme import C, FONT_BOLD, FONT_SMALL, STATE_COLORS, tint
from .widgets import read_number


class ProducerConsumerScreen(SimulationScreen):
    TITLE = "Producer-Consumer Problem"
    SUBTITLE = "Bounded buffer shared by producers and consumers - semaphores count slots, a mutex guards the buffer."
    STATS = ("Produced", "Consumed", "Buffer fill", "empty (free)", "full (items)", "Mutex")

    def build_config(self):
        s = self.sim
        self.v_prod = tk.IntVar(value=s.num_producers)
        self.v_cons = tk.IntVar(value=s.num_consumers)
        self.v_cap = tk.IntVar(value=s.capacity)
        self.v_ptime = tk.DoubleVar(value=1.0)
        self.v_ctime = tk.DoubleVar(value=1.3)
        self.add_spin("Producers", self.v_prod, 1, 8)
        self.add_spin("Consumers", self.v_cons, 1, 8)
        self.add_spin("Buffer capacity", self.v_cap, 1, 12)
        self.add_spin("Produce time (s)", self.v_ptime, 0.2, 5, 0.2)
        self.add_spin("Consume time (s)", self.v_ctime, 0.2, 5, 0.2)

    def apply_config(self):
        pt = read_number(self.v_ptime, 1.0, float, 0.2, 5)
        ct = read_number(self.v_ctime, 1.3, float, 0.2, 5)
        self.sim.configure(num_producers=read_number(self.v_prod, 3, int, 1, 8),
                           num_consumers=read_number(self.v_cons, 2, int, 1, 8),
                           capacity=read_number(self.v_cap, 5, int, 1, 12),
                           produce_time=(pt * 0.6, pt * 1.4), consume_time=(ct * 0.6, ct * 1.4))

    def extra_signature(self):
        return tuple(self.sim.buffer)

    # ------------------------------------------------------------------ drawing
    def draw(self, snap, w, h):
        c, sim = self.canvas, self.sim
        prods = [t for t in snap["threads"] if t["role"] == "Producer"]
        cons = [t for t in snap["threads"] if t["role"] == "Consumer"]
        buf = list(sim.buffer)
        cap = sim.capacity
        nw = 140
        lx, rx = 20 + nw / 2, w - 20 - nw / 2
        cy = (h - 40) / 2 + 20
        sw = max(24, min(70, (rx - lx - nw - 140) / cap))
        total = sw * cap
        bx0 = (w - total) / 2

        c.create_text(lx, 22, text="PRODUCERS", font=FONT_BOLD, fill=C["muted"])
        c.create_text(rx, 22, text="CONSUMERS", font=FONT_BOLD, fill=C["muted"])
        c.create_text(w / 2, cy - sw / 2 - 28, text="BOUNDED BUFFER  (FIFO)", font=FONT_BOLD, fill=C["muted"])

        def column(items, x, buffer_x, producers):
            n = max(len(items), 1)
            top, avail = 40, h - 60
            step = avail / n
            nh = min(54, step - 10)
            for i, t in enumerate(items):
                y = top + step * i + step / 2
                col = STATE_COLORS.get(t["state"], C["muted"])
                critical, waiting = t["state"] == "Critical Section", t["state"] == "Waiting"
                line = col if (critical or waiting) else "#B8C0CC"
                style = dict(color=line, width=3 if critical else 2, dash=(4, 3) if waiting else None)
                if producers:                       # producer -> buffer
                    arrow(c, x + nw / 2, y, buffer_x, cy, **style)
                else:                               # buffer -> consumer
                    arrow(c, buffer_x, cy, x - nw / 2, y, **style)
                node(c, x, y, nw, nh, t["name"], t["detail"] or t["state"], col, t["starving"])

        column(prods, lx, bx0 - 10, True)
        column(cons, rx, bx0 + total + 10, False)

        # buffer slots: items enter on the left and leave on the right (index 0 = oldest)
        for k in range(cap):
            x = bx0 + (cap - 1 - k) * sw
            filled = k < len(buf)
            rounded_rect(c, x + 3, cy - sw / 2 + 3, x + sw - 3, cy + sw / 2 - 3, 8,
                         fill=tint(C["primary"], 0.55) if filled else "#FFFFFF",
                         outline=C["primary"] if filled else C["border"], width=2)
            if filled:
                c.create_text(x + sw / 2, cy, text=f"#{buf[k]}", font=FONT_BOLD, fill=C["text"])
        c.create_text(bx0, cy + sw / 2 + 14, text="IN", font=FONT_SMALL, fill=C["muted"], anchor="w")
        c.create_text(bx0 + total, cy + sw / 2 + 14, text="OUT", font=FONT_SMALL, fill=C["muted"], anchor="e")

        empty = snap["semaphores"].get("empty", (cap, cap))[0]
        full = snap["semaphores"].get("full", (0, cap))[0]
        holder = ", ".join(snap["holders"].get("mutex", [])) or "free"
        text = f"empty = {empty}     full = {full}     mutex: {holder}"
        c.create_text(w / 2, cy + sw / 2 + 48, text=text, font=FONT_BOLD,
                      fill=C["danger"] if holder != "free" else C["text"])

    def update_stats(self, snap):
        cnt, sem = snap["counters"], snap["semaphores"]
        self.cards.set("Produced", cnt.get("produced", 0))
        self.cards.set("Consumed", cnt.get("consumed", 0))
        self.cards.set("Buffer fill", f"{len(self.sim.buffer)}/{self.sim.capacity}")
        self.cards.set("empty (free)", sem.get("empty", ("-",))[0])
        self.cards.set("full (items)", sem.get("full", ("-",))[0])
        self.cards.set("Mutex", ", ".join(snap["holders"].get("mutex", [])) or "free")
