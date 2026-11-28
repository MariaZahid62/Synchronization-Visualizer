"""Small canvas-drawing helpers used by the visualisations."""
import math

from .theme import C, FONT_BOLD, FONT_SMALL, tint


def rounded_rect(canvas, x1, y1, x2, y2, r=10, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)


def arrow(canvas, x1, y1, x2, y2, color, width=2, dash=None):
    return canvas.create_line(x1, y1, x2, y2, fill=color, width=width, dash=dash,
                              arrow="last", arrowshape=(10, 12, 4))


def node(canvas, cx, cy, w, h, title, subtitle, color, alert=False):
    """Rounded status box centred on (cx, cy)."""
    outline = C["danger"] if alert else color
    rounded_rect(canvas, cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, 10,
                 fill=tint(color, 0.82), outline=outline, width=3 if alert else 2)
    canvas.create_text(cx, cy - 8, text=title, font=FONT_BOLD, fill=C["text"])
    canvas.create_text(cx, cy + 10, text=subtitle[:22], font=FONT_SMALL,
                       fill=C["danger"] if alert else color)


def polar(cx, cy, radius, degrees):
    a = math.radians(degrees)
    return cx + radius * math.cos(a), cy + radius * math.sin(a)


def draw_wait_for_graph(canvas, edges, cycle, w, h):
    """Draw the wait-for graph: nodes on a circle, arrows = 'waits for'."""
    if not edges:
        canvas.create_text(w / 2, h / 2, text="Wait-for graph is empty - no thread is waiting\n"
                           "for a resource that another thread holds.",
                           font=FONT_BOLD, fill=C["muted"], justify="center")
        return
    names = sorted({n for a, b, _ in edges for n in (a, b)})
    cx, cy = w / 2, h / 2
    radius = max(40, min(w, h) / 2 - 45)
    pos = {n: polar(cx, cy, radius, -90 + 360 * i / len(names)) for i, n in enumerate(names)}
    in_cycle = set(cycle or [])
    for a, b, res in edges:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        d = math.hypot(x2 - x1, y2 - y1) or 1
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        hot = a in in_cycle and b in in_cycle
        arrow(canvas, x1 + ux * 22, y1 + uy * 22, x2 - ux * 24, y2 - uy * 24,
              C["danger"] if hot else C["muted"], 3 if hot else 2)
        canvas.create_text((x1 + x2) / 2 + uy * 12, (y1 + y2) / 2 - ux * 12, text=res,
                           font=FONT_SMALL, fill=C["danger"] if hot else C["muted"])
    for n, (x, y) in pos.items():
        col = C["danger"] if n in in_cycle else C["primary"]
        canvas.create_oval(x - 22, y - 22, x + 22, y + 22, fill=tint(col, 0.8), outline=col, width=2)
        canvas.create_text(x, y, text=n, font=FONT_SMALL, fill=C["text"])
