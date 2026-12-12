"""SimulationScreen: the common layout of the four simulation screens.

    +---------------------------------------------------------------+
    |  title / subtitle                                              |
    |  [Start][Pause][Stop][Reset]  Speed ----o----   (status)       |
    |  [stat card][stat card][stat card] ...                         |
    |  +-- configuration --+  +------------- visualisation -------+ |
    |  +-- thread table -----------------+  +------ event log ----+ |
    +---------------------------------------------------------------+

Subclasses implement build_config(), apply_config(), draw() and update_stats().
"""
import tkinter as tk
from tkinter import ttk

from .theme import C, FONT_BOLD, FONT_TITLE
from .widgets import ControlBar, LogView, StatCards, ThreadTable, form_combo, form_spin, read_number


class SimulationScreen(ttk.Frame):
    TITLE = ""
    SUBTITLE = ""
    STATS: tuple = ()

    def __init__(self, parent, app, sim):
        super().__init__(parent)
        self.app, self.sim = app, sim
        self._config_widgets = []          # (widget, state-when-enabled)
        self._config_enabled = True
        self._last_sig = None
        self._row = 0
        self._build()

    # ----------------------------------------------------------------- layout
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=3)
        self.rowconfigure(4, weight=2)

        head = ttk.Frame(self)
        head.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 2))
        ttk.Label(head, text=self.TITLE, font=FONT_TITLE).pack(anchor="w")
        ttk.Label(head, text=self.SUBTITLE, style="Muted.TLabel").pack(anchor="w")

        self.controls = ControlBar(self, self)
        self.controls.grid(row=1, column=0, sticky="w", padx=16, pady=8)
        self.controls.speed_var.set(self.sim.speed)

        self.cards = StatCards(self, self.STATS)
        self.cards.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 8))

        main = ttk.Frame(self)
        main.grid(row=3, column=0, sticky="nsew", padx=16)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(0, weight=1)
        self.cfg = ttk.LabelFrame(main, text="Configuration", padding=10)
        self.cfg.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        self.build_config()
        self.threshold_var = tk.DoubleVar(value=self.sim.starvation_threshold)
        form_spin(self.cfg, self._next(), "Starvation limit (s)", self.threshold_var, 1, 60, 1)
        self.canvas = tk.Canvas(main, bg=C["canvas"], highlightthickness=1,
                                highlightbackground=C["border"])
        self.canvas.grid(row=0, column=1, sticky="nsew")
        self.canvas.bind("<Configure>", lambda e: setattr(self, "_last_sig", None))

        bottom = ttk.Frame(self)
        bottom.grid(row=4, column=0, sticky="nsew", padx=16, pady=10)
        bottom.columnconfigure(0, weight=3, uniform="b")
        bottom.columnconfigure(1, weight=2, uniform="b")
        bottom.rowconfigure(0, weight=1)
        tf = ttk.LabelFrame(bottom, text="Live thread monitor", padding=4)
        tf.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.threads = ThreadTable(tf, height=6)
        self.threads.pack(fill="both", expand=True)
        lf = ttk.LabelFrame(bottom, text="Execution log", padding=4)
        lf.grid(row=0, column=1, sticky="nsew")
        self.log = LogView(lf, height=6)
        self.log.pack(fill="both", expand=True)

    # -------------------------------------------------- configuration helpers
    def _next(self):
        self._row += 1
        return self._row

    def add_spin(self, label, var, low, high, step=1):
        w = form_spin(self.cfg, self._next(), label, var, low, high, step)
        self._config_widgets.append((w, "normal"))
        return w

    def add_combo(self, label, var, values, live=False, command=None):
        w = form_combo(self.cfg, self._next(), label, var, values)
        if command:
            w.bind("<<ComboboxSelected>>", lambda e: command())
        if not live:
            self._config_widgets.append((w, "readonly"))
        return w

    def add_check(self, text, var, command=None):
        w = ttk.Checkbutton(self.cfg, text=text, variable=var, command=command)
        w.grid(row=self._next(), column=0, columnspan=2, sticky="w", pady=3)
        return w

    def add_button(self, text, command, style="TButton"):
        w = ttk.Button(self.cfg, text=text, command=command, style=style)
        w.grid(row=self._next(), column=0, columnspan=2, sticky="ew", pady=(8, 2))
        return w

    def _set_config_enabled(self, enabled):
        if enabled == self._config_enabled:
            return
        self._config_enabled = enabled
        for widget, normal_state in self._config_widgets:
            widget.configure(state=normal_state if enabled else "disabled")

    # ------------------------------------------------------------- subclass API
    def build_config(self):
        """Create the configuration widgets (use self.add_spin / add_combo ...)."""

    def apply_config(self):
        """Copy widget values into the simulation before it starts."""

    def draw(self, snap, w, h):
        """Draw the visualisation for one snapshot."""

    def update_stats(self, snap):
        """Fill the stat cards."""

    def extra_signature(self):
        return ()

    hint = "Press Start to begin the simulation."

    # ----------------------------------------------------------- button actions
    def on_start(self):
        if self.sim.status != "Paused":
            self.apply_config()
        self._last_sig = None
        self.sim.start()

    def on_pause(self):
        if self.sim.status == "Paused":
            self.sim.resume()
        else:
            self.sim.pause()

    def on_stop(self):
        self.sim.stop()

    def on_reset(self):
        self.sim.reset()
        self._last_sig = None

    # ------------------------------------------------------------------ refresh
    def refresh(self):
        sim = self.sim
        sim.starvation_threshold = read_number(self.threshold_var, 5.0, float, 1, 60)
        sim.monitor.starvation_threshold = sim.starvation_threshold
        snap = sim.monitor.snapshot()
        self.controls.refresh(sim)
        self._set_config_enabled(sim.status not in ("Running", "Paused"))
        self.threads.update_snapshot(snap)
        self.log.update_monitor(sim.monitor)
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        sig = (tuple((t["name"], t["state"], t["detail"], t["starving"], t["operations"],
                      t["waiting_for"]) for t in snap["threads"]),
               repr(sorted(snap["holders"].items())), repr(sorted(snap["semaphores"].items())),
               repr(sorted(snap["shared"].items())), self.extra_signature(), w, h)
        if sig != self._last_sig:
            self._last_sig = sig
            self.canvas.delete("all")
            if snap["threads"]:
                self.draw(snap, w, h)
            else:
                self.canvas.create_text(w / 2, h / 2, text=self.hint, font=FONT_BOLD, fill=C["muted"])
        self.update_stats(snap)
