"""Performance comparison charts, benchmark table and report export."""
import queue
import textwrap
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from core import reports
from core.benchmark import SUITES, BenchmarkRunner

from .theme import C, FONT_BOLD, FONT_TITLE

try:                                           # Matplotlib is optional at import time
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    HAVE_MPL = True
except Exception:                              # pragma: no cover
    HAVE_MPL = False

BAR_COLORS = ["#2F6FED", "#16A34A", "#F59E0B", "#7C3AED", "#DC2626"]
METRICS = [("execution_time", "Execution time (s)"), ("avg_wait", "Average waiting time (s)"),
           ("throughput", "Throughput (operations / s)"), ("starvation_events", "Starvation events")]


class PerformanceScreen(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.q: "queue.Queue[tuple]" = queue.Queue()
        self.runner = None
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=3)
        self.rowconfigure(3, weight=2)

        head = ttk.Frame(self)
        head.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 2))
        ttk.Label(head, text="Performance & Reports", font=FONT_TITLE).pack(anchor="w")
        ttk.Label(head, style="Muted.TLabel",
                  text="Run fixed workloads under different synchronization strategies, compare them and export the results.").pack(anchor="w")

        bar = ttk.Frame(self)
        bar.grid(row=1, column=0, sticky="ew", padx=16, pady=8)
        ttk.Label(bar, text="Comparison:").pack(side="left", padx=(0, 8))
        self.suite = tk.StringVar(value=next(iter(SUITES)))
        combo = ttk.Combobox(bar, textvariable=self.suite, values=list(SUITES), state="readonly", width=36)
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda e: self._draw_chart())
        self.run_btn = ttk.Button(bar, text="Run comparison", style="Primary.TButton", command=self._run_selected)
        self.run_btn.pack(side="left", padx=(12, 6))
        self.all_btn = ttk.Button(bar, text="Run all comparisons", command=self._run_all)
        self.all_btn.pack(side="left", padx=6)
        ttk.Button(bar, text="Clear results", command=self._clear).pack(side="left", padx=6)
        self.status = ttk.Label(bar, text="Ready", style="Muted.TLabel")
        self.status.pack(side="left", padx=14)
        self.progress = ttk.Progressbar(bar, mode="indeterminate", length=120)
        self.progress.pack(side="left")

        chart = ttk.LabelFrame(self, text="Graphical comparison", padding=4)
        chart.grid(row=2, column=0, sticky="nsew", padx=16)
        if HAVE_MPL:
            self.fig = Figure(figsize=(9, 4), dpi=100, facecolor=C["bg"])
            self.mpl = FigureCanvasTkAgg(self.fig, master=chart)
            self.mpl.get_tk_widget().pack(fill="both", expand=True)
        else:
            ttk.Label(chart, text="Matplotlib is not installed.\nRun:  pip install matplotlib",
                      font=FONT_BOLD).pack(expand=True)

        low = ttk.Frame(self)
        low.grid(row=3, column=0, sticky="nsew", padx=16, pady=10)
        low.columnconfigure(0, weight=1)
        low.rowconfigure(0, weight=1)
        cols = ("suite", "label", "exec", "avg", "max", "thr", "ops", "starve", "dead", "done", "notes")
        heads = (("suite", "Comparison", 170), ("label", "Strategy", 120), ("exec", "Exec time (s)", 85),
                 ("avg", "Avg wait (s)", 80), ("max", "Max wait (s)", 80), ("thr", "Ops/s", 70),
                 ("ops", "Ops", 50), ("starve", "Starvation", 70), ("dead", "Deadlocks", 70),
                 ("done", "Finished", 65), ("notes", "Notes", 300))
        self.table = ttk.Treeview(low, columns=cols, show="headings", height=6)
        for key, title, width in heads:
            self.table.heading(key, text=title)
            self.table.column(key, width=width, anchor="w", stretch=key == "notes")
        self.table.tag_configure("bad", background="#FEE2E2")
        self.table.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(low, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=sb.set)
        sb.grid(row=0, column=1, sticky="ns")

        exp = ttk.LabelFrame(low, text="Export reports (CSV / JSON)", padding=8)
        exp.grid(row=0, column=2, sticky="ns", padx=(10, 0))
        for text, cmd in (("Performance statistics...", self._export_stats),
                          ("Execution logs...", self._export_logs),
                          ("Simulation configurations...", self._export_cfg),
                          ("Full report (JSON)...", self._export_full)):
            ttk.Button(exp, text=text, command=cmd).pack(fill="x", pady=3)
        self._draw_chart()

    # ------------------------------------------------------------------- running
    def _start(self, suites):
        if self.runner and self.runner.is_alive():
            return
        self.run_btn.configure(state="disabled")
        self.all_btn.configure(state="disabled")
        self.progress.start(12)
        self.runner = BenchmarkRunner(suites, self.q)
        self.runner.start()

    def _run_selected(self):
        self._start([self.suite.get()])

    def _run_all(self):
        self._start(list(SUITES))

    def _clear(self):
        self.app.results.clear()
        self.table.delete(*self.table.get_children())
        self._draw_chart()

    def refresh(self):
        changed = False
        while True:
            try:
                kind, payload = self.q.get_nowait()
            except queue.Empty:
                break
            if kind == "start":
                self.status.configure(text=f"Running: {payload} ...")
            elif kind == "result":
                self.app.results.append(payload)
                self._add_row(payload)
                self.suite.set(payload.suite)
                changed = True
            elif kind == "done":
                self.progress.stop()
                self.status.configure(text="Finished")
                self.run_btn.configure(state="normal")
                self.all_btn.configure(state="normal")
        if changed:
            self._draw_chart()

    def _add_row(self, r):
        self.table.insert("", "end", tags=() if r.finished else ("bad",), values=(
            r.suite, r.label, r.execution_time, r.avg_wait, r.max_wait, r.throughput, r.completed,
            r.starvation_events, r.deadlocks, "yes" if r.finished else "NO", r.notes))
        self.table.yview_moveto(1)

    # --------------------------------------------------------------------- charts
    def _draw_chart(self):
        if not HAVE_MPL:
            return
        fig = self.fig
        fig.clear()
        latest = {}
        for r in self.app.results:
            if r.suite == self.suite.get():
                latest[r.label] = r
        data = list(latest.values())
        if not data:
            fig.text(0.5, 0.5, "Press 'Run comparison' to measure the strategies and draw the charts.",
                     ha="center", va="center", color=C["muted"])
            self.mpl.draw_idle()
            return
        labels = [textwrap.fill(r.label, 12) for r in data]
        colors = BAR_COLORS[:len(data)]
        for i, (key, title) in enumerate(METRICS):
            ax = fig.add_subplot(2, 2, i + 1)
            values = [getattr(r, key) for r in data]
            bars = ax.bar(labels, values, color=colors)
            for bar, r, v in zip(bars, data, values):
                if not r.finished and key in ("execution_time", "throughput"):
                    bar.set_hatch("//")
                ax.annotate(f"{v:g}", (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                            ha="center", va="bottom", fontsize=8)
            ax.set_title(title, fontsize=9, fontweight="bold")
            ax.tick_params(labelsize=8)
            ax.margins(y=0.2)
            ax.set_ylim(bottom=0, top=max(max(values) * 1.2, 1))
            ax.set_facecolor(C["canvas"])
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
        if any(not r.finished for r in data):
            fig.text(0.99, 0.01, "hatched = did not finish (deadlock): execution time shown is the timeout",
                     ha="right", fontsize=7, color=C["danger"])
        fig.tight_layout()
        self.mpl.draw_idle()

    # -------------------------------------------------------------------- exports
    def _sims(self):
        return list(self.app.sims.values())

    def _ask(self, title, name, json_only=False):
        types = [("JSON", "*.json")] if json_only else [("CSV", "*.csv"), ("JSON", "*.json")]
        return filedialog.asksaveasfilename(title=title, initialfile=name, filetypes=types,
                                            defaultextension=".json" if json_only else ".csv")

    def _export(self, title, name, func, json_only=False):
        path = self._ask(title, name, json_only)
        if not path:
            return
        try:
            func(path)
            messagebox.showinfo("Export complete", f"Saved:\n{path}")
        except OSError as exc:
            messagebox.showerror("Export failed", str(exc))

    def _export_stats(self):
        self._export("Export performance statistics", "performance_statistics",
                     lambda p: reports.export_statistics(self._sims(), self.app.results, p))

    def _export_logs(self):
        self._export("Export execution logs", "execution_logs",
                     lambda p: reports.export_logs(self._sims(), p))

    def _export_cfg(self):
        self._export("Save simulation configurations", "simulation_configuration",
                     lambda p: reports.export_configuration(self._sims(), p))

    def _export_full(self):
        self._export("Export full report", "synchronization_report",
                     lambda p: reports.export_full_report(self._sims(), self.app.results, p), json_only=True)
