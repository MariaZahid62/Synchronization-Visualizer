"""Colour palette, fonts and ttk styling shared by every screen."""
import tkinter as tk
from tkinter import ttk

C = {
    "bg": "#F3F5F9", "surface": "#FFFFFF", "canvas": "#FAFBFD", "border": "#D8DDE6",
    "sidebar": "#1B2638", "sidebar_hover": "#27364D", "sidebar_active": "#2F6FED",
    "text": "#1F2937", "muted": "#6B7280", "primary": "#2F6FED", "primary_dark": "#1E55C4",
    "success": "#16A34A", "warning": "#F59E0B", "danger": "#DC2626", "purple": "#7C3AED",
    "log_bg": "#0F172A", "log_fg": "#CBD5E1",
}

STATE_COLORS = {
    "New": "#9CA3AF", "Thinking": "#3B82F6", "Hungry": "#F59E0B", "Eating": "#16A34A",
    "Running": "#3B82F6", "Waiting": "#F59E0B", "Critical Section": "#7C3AED",
    "Terminated": "#6B7280",
}
STATUS_COLORS = {"Idle": "#6B7280", "Running": "#16A34A", "Paused": "#F59E0B",
                 "Stopped": "#DC2626", "Finished": "#2F6FED"}

FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_TITLE = ("Segoe UI", 20, "bold")
FONT_H2 = ("Segoe UI", 12, "bold")
FONT_SMALL = ("Segoe UI", 8)
FONT_MONO = ("Consolas", 9)


def tint(color: str, amount: float = 0.85) -> str:
    """Blend a #RRGGBB colour with white (amount=1 -> white)."""
    color = color.lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    r, g, b = (int(v + (255 - v) * amount) for v in (r, g, b))
    return f"#{r:02X}{g:02X}{b:02X}"


def apply_theme(root: tk.Tk) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")
    root.configure(bg=C["bg"])
    style.configure(".", background=C["bg"], foreground=C["text"], font=FONT)
    style.configure("TFrame", background=C["bg"])
    style.configure("Card.TFrame", background=C["surface"])
    style.configure("TLabel", background=C["bg"], foreground=C["text"])
    style.configure("Muted.TLabel", foreground=C["muted"])
    style.configure("TLabelframe", background=C["bg"], bordercolor=C["border"])
    style.configure("TLabelframe.Label", background=C["bg"], foreground=C["text"], font=FONT_BOLD)
    style.configure("TCheckbutton", background=C["bg"])
    style.configure("TButton", padding=(12, 6), font=FONT_BOLD, background=C["surface"],
                    bordercolor=C["border"])
    style.map("TButton", background=[("active", "#E8EDF6"), ("disabled", "#EEF0F4")],
              foreground=[("disabled", "#A0A7B4")])
    for name, base, hover in (("Primary", C["primary"], C["primary_dark"]),
                              ("Danger", C["danger"], "#B91C1C"),
                              ("Success", C["success"], "#15803D")):
        style.configure(f"{name}.TButton", background=base, foreground="white", bordercolor=base)
        style.map(f"{name}.TButton", background=[("active", hover), ("disabled", "#B8BFCC")],
                  foreground=[("disabled", "#F3F4F6")])
    style.configure("Treeview", background=C["surface"], fieldbackground=C["surface"],
                    rowheight=24, bordercolor=C["border"], font=FONT)
    style.configure("Treeview.Heading", background="#E9EDF4", font=FONT_BOLD, relief="flat")
    style.map("Treeview", background=[("selected", "#DCE7FD")], foreground=[("selected", C["text"])])
    style.configure("TNotebook", background=C["bg"], bordercolor=C["border"])
    style.configure("TNotebook.Tab", padding=(14, 6), font=FONT_BOLD)
    style.configure("Horizontal.TProgressbar", troughcolor="#E5E7EB", background=C["primary"])
