# -*- coding: utf-8 -*-
"""Presets: whole scenes built by code, so the model only picks and fills.

A small model can choose a template and supply a few words. It cannot compose a
scene: where things sit, when they arrive, what moves. These builders own that.
Each returns a raw scene dict in the same shape the planner produces, so the
normaliser and renderer treat it exactly like a model answer.
"""
import os

PALETTE = {
    "dark": {"bg1": "#0b1220", "bg2": "#101a2e", "ink": "#f8fafc",
             "accent": "#7dd3fc", "shape": "#1d4ed8"},
    "light": {"bg1": "#f6f8fc", "bg2": "#e2e8f2", "ink": "#0f172a",
              "accent": "#2563eb", "shape": "#93c5fd"},
    "warm": {"bg1": "#1a1210", "bg2": "#2a1a14", "ink": "#fdf6ec",
             "accent": "#f59e0b", "shape": "#b45309"},
    "bold": {"bg1": "#0f172a", "bg2": "#1e293b", "ink": "#ffffff",
             "accent": "#22d3ee", "shape": "#0e7490"},
}

NAMES = ("flow", "compare", "timeline", "chart", "grid", "title", "race", "progress",
         "lower_third", "counter", "callout", "equalizer", "custom")


def _pal(style):
    return PALETTE.get(str(style or "dark").lower(), PALETTE["dark"])


def _bg(p, kind="radial"):
    return {"kind": kind, "from": p["bg1"], "to": p["bg2"], "angle": 150,
            "glow": 0.6, "grid": "dots", "grid_alpha": 0.07, "vignette": 0.4}


def _cap(text, p, y=0.16, size=42, delay=0.2):
    if not text:
        return []
    return [{"type": "text", "text": str(text)[:60], "x": 0.5, "y": y, "size": size,
             "color": p["ink"], "anim": "fadeIn", "delay": delay, "dur": 0.6}]


def _spread(n, left=0.2, right=0.8):
    if n <= 1:
        return [0.5]
    step = (right - left) / (n - 1)
    return [left + i * step for i in range(n)]


def flow(spec, style):
    """Things moving from one node to the next, with data travelling."""
    p = _pal(style)
    icons = (spec.get("icons") or ["server", "cloud"])[:4]
    labels = (spec.get("labels") or [])[:4]
    xs = _spread(len(icons))
    y = 0.54
    els, t = [], 0.2
    for i, (ic, x) in enumerate(zip(icons, xs)):
        els.append({"type": "icon", "name": ic, "x": x, "y": y, "w": 0.13, "h": 0.13,
                    "color": p["accent"],
                    "keys": [{"t": t, "scale": 0.4, "opacity": 0, "ease": "back"},
                             {"t": t + 0.55, "scale": 1.08, "opacity": 1},
                             {"t": t + 0.9, "scale": 1.0}]})
        if labels[i:i + 1]:
            els.append({"type": "text", "text": labels[i], "x": x, "y": y + 0.15,
                        "size": 30, "color": p["ink"],
                        "keys": [{"t": t + 0.4, "opacity": 0}, {"t": t + 0.8, "opacity": 1}]})
        t += 0.7
    for i in range(len(icons) - 1):
        x1, x2 = xs[i] + 0.09, xs[i + 1] - 0.09
        d = "M%.1f %.1f L%.1f %.1f" % (x1 * 100, y * 100, x2 * 100, y * 100)
        els.append({"type": "arrow", "x1": x1, "y1": y, "x2": x2, "y2": y,
                    "color": p["accent"], "stroke": 4, "delay": t, "dur": 0.9})
        els.append({"type": "dot", "d": d, "color": p["accent"], "size": 16,
                    "delay": t + 0.9, "dur": 1.6})
        t += 0.5
    els += _cap(spec.get("caption"), p)
    dur = max(5.0, min(9.0, t + 2.2))
    return {"duration": dur, "transition": "fade", "bg": _bg(p), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.0}, {"t": dur / 2, "zoom": 1.12, "ease": "inout"},
                       {"t": dur, "zoom": 1.0, "ease": "inout"}],
            "elements": els}


def compare(spec, style):
    """Two sides, shown one after the other, with a divider."""
    p = _pal(style)
    labels = (spec.get("labels") or ["Option A", "Option B"])[:2]
    icons = (spec.get("icons") or ["check", "lock"])[:2]
    els = [
        {"type": "rect", "x": 0.28, "y": 0.56, "w": 0.26, "h": 0.40, "color": p["shape"],
         "keys": [{"t": 0.1, "scale": 0.85, "opacity": 0, "ease": "back"},
                  {"t": 0.7, "scale": 1.0, "opacity": 1}]},
        {"type": "rect", "x": 0.72, "y": 0.56, "w": 0.26, "h": 0.40, "color": p["shape"],
         "keys": [{"t": 0.7, "scale": 0.85, "opacity": 0, "ease": "back"},
                  {"t": 1.3, "scale": 1.0, "opacity": 1}]},
        {"type": "line", "x": 0.5, "y": 0.56, "w": 0.001, "color": p["accent"],
         "delay": 0.4, "dur": 0.8},
        {"type": "icon", "name": icons[0], "x": 0.28, "y": 0.44, "w": 0.10, "h": 0.10,
         "color": p["ink"], "keys": [{"t": 0.5, "opacity": 0, "scale": 0.6, "ease": "back"},
                                     {"t": 1.0, "opacity": 1, "scale": 1.0}]},
        {"type": "icon", "name": icons[1] if len(icons) > 1 else "bolt", "x": 0.72, "y": 0.44,
         "w": 0.10, "h": 0.10, "color": p["ink"],
         "keys": [{"t": 1.1, "opacity": 0, "scale": 0.6, "ease": "back"},
                  {"t": 1.6, "opacity": 1, "scale": 1.0}]},
        {"type": "text", "text": labels[0], "x": 0.28, "y": 0.68, "size": 34,
         "color": p["ink"], "keys": [{"t": 0.8, "opacity": 0}, {"t": 1.2, "opacity": 1}]},
        {"type": "text", "text": labels[1] if len(labels) > 1 else "Option B",
         "x": 0.72, "y": 0.68, "size": 34, "color": p["ink"],
         "keys": [{"t": 1.4, "opacity": 0}, {"t": 1.8, "opacity": 1}]},
    ]
    els += _cap(spec.get("caption"), p)
    return {"duration": 6.0, "transition": "fade", "bg": _bg(p, "gradient"), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.0}, {"t": 6, "zoom": 1.1, "ease": "inout"}],
            "elements": els}


def timeline(spec, style):
    """A line with milestones appearing along it."""
    p = _pal(style)
    labels = (spec.get("labels") or ["Start", "Middle", "Done"])[:4]
    xs = _spread(len(labels), 0.2, 0.8)
    y = 0.55
    els = [{"type": "arrow", "x1": 0.12, "y1": y, "x2": 0.88, "y2": y,
            "color": p["accent"], "stroke": 4, "delay": 0.1, "dur": 1.2}]
    t = 1.0
    for i, (x, lab) in enumerate(zip(xs, labels)):
        els.append({"type": "circle", "x": x, "y": y, "w": 0.035, "h": 0.06,
                    "color": p["accent"],
                    "keys": [{"t": t, "scale": 0, "opacity": 0, "ease": "back"},
                             {"t": t + 0.45, "scale": 1.0, "opacity": 1}]})
        els.append({"type": "text", "text": lab, "x": x, "y": y + 0.14, "size": 28,
                    "color": p["ink"],
                    "keys": [{"t": t + 0.25, "opacity": 0}, {"t": t + 0.7, "opacity": 1}]})
        t += 0.8
    els += _cap(spec.get("caption"), p, y=0.2)
    dur = max(5.5, min(9.0, t + 1.6))
    return {"duration": dur, "transition": "fade", "bg": _bg(p), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.0}, {"t": dur, "zoom": 1.08, "ease": "inout"}],
            "elements": els}


def chart(spec, style):
    """Bars growing from a baseline."""
    p = _pal(style)
    vals = spec.get("values") or [0.35, 0.6, 0.45, 0.85, 0.7]
    try:
        vals = [max(0.05, min(1.0, float(v))) for v in vals][:7]
    except (TypeError, ValueError):
        vals = [0.35, 0.6, 0.45, 0.85, 0.7]
    labels = (spec.get("labels") or [])[:len(vals)]
    els = [{"type": "line", "x": 0.5, "y": 0.80, "w": 0.62, "color": p["accent"],
            "delay": 0.1, "dur": 0.9},
           {"type": "bars", "x": 0.5, "y": 0.55, "w": 0.62, "h": 0.46,
            "items": vals, "color": p["accent"], "delay": 0.7, "dur": 1.8}]
    if labels:
        xs = _spread(len(vals), 0.22, 0.78)
        for x, lab in zip(xs, labels):
            els.append({"type": "text", "text": lab, "x": x, "y": 0.87, "size": 26,
                        "color": p["ink"],
                        "keys": [{"t": 1.4, "opacity": 0}, {"t": 1.9, "opacity": 1}]})
    els += _cap(spec.get("caption"), p, y=0.18)
    return {"duration": 6.0, "transition": "fade", "bg": _bg(p, "gradient"), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.0}, {"t": 3, "zoom": 1.1, "ease": "inout"},
                       {"t": 6, "zoom": 1.0, "ease": "inout"}],
            "elements": els}


def grid(spec, style):
    """A grid of icons appearing one after another."""
    p = _pal(style)
    icons = (spec.get("icons") or ["cloud", "database", "lock", "gear", "chart", "globe"])[:6]
    cols = 3 if len(icons) > 2 else len(icons)
    rows = (len(icons) + cols - 1) // cols
    xs = _spread(cols, 0.3, 0.7)
    ys = _spread(rows, 0.42, 0.62) if rows > 1 else [0.52]
    els, t = [], 0.2
    for i, ic in enumerate(icons):
        x = xs[i % cols]
        y = ys[i // cols]
        els.append({"type": "icon", "name": ic, "x": x, "y": y, "w": 0.09, "h": 0.09,
                    "color": p["accent"],
                    "keys": [{"t": t, "scale": 0.3, "opacity": 0, "ease": "back"},
                             {"t": t + 0.5, "scale": 1.06, "opacity": 1},
                             {"t": t + 0.8, "scale": 1.0}]})
        t += 0.45
    els += _cap(spec.get("caption"), p, y=0.18)
    dur = max(5.0, min(9.0, t + 1.8))
    return {"duration": dur, "transition": "fade", "bg": _bg(p), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.06}, {"t": dur, "zoom": 1.0, "ease": "inout"}],
            "elements": els}


def title(spec, style):
    """A big word revealed with a rule and a slow push-in."""
    p = _pal(style)
    word = str(spec.get("caption") or spec.get("text") or "TITLE")[:28]
    sub = str(spec.get("subtitle") or "")[:44]
    els = [
        {"type": "text", "text": word, "x": 0.5, "y": 0.46, "size": 92,
         "color": p["ink"],
         "keys": [{"t": 0.1, "opacity": 0, "scale": 0.9, "ease": "back"},
                  {"t": 0.8, "opacity": 1, "scale": 1.0}]},
        {"type": "line", "x": 0.5, "y": 0.60, "w": 0.30, "color": p["accent"],
         "delay": 0.7, "dur": 0.9},
    ]
    if sub:
        els.append({"type": "text", "text": sub, "x": 0.5, "y": 0.70, "size": 34,
                    "color": p["ink"],
                    "keys": [{"t": 1.2, "opacity": 0}, {"t": 1.7, "opacity": 1}]})
    return {"duration": 5.0, "transition": "fade", "bg": _bg(p, "radial"), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.0}, {"t": 5, "zoom": 1.14, "ease": "inout"}],
            "elements": els}



def race(spec, style):
    """Two or more things running to a finish line, winner gets a badge."""
    p = _pal(style)
    icons = [i for i in (spec.get("icons") or []) if i][:3]
    names = [str(x)[:18] for x in (spec.get("labels") or [])][:3]
    n = max(2, len(icons) if icons else len(names))
    n = min(3, n)
    names = (names + ["Runner %d" % (i + 1) for i in range(n)])[:n]
    icons = (icons + [""] * n)[:n]
    finish = 0.80
    lanes = [0.40 + 0.16 * i for i in range(n)]
    els = [{"type": "rect", "x": finish, "y": 0.52, "w": 0.006, "h": 0.62,
            "color": p["accent"],
            "keys": [{"t": 0.1, "scale": 1, "opacity": 0}, {"t": 0.8, "opacity": 1}]}]
    els.append({"type": "text", "text": "FINISH", "x": finish, "y": 0.16, "size": 24,
                "color": p["accent"],
                "keys": [{"t": 0.6, "opacity": 0}, {"t": 1.0, "opacity": 1}]})
    # winner arrives first, the rest trail behind
    for i, y in enumerate(lanes):
        winner = (i == 0)
        end = finish - 0.02 if winner else finish - 0.10 - 0.04 * i
        t0 = 0.5 + 0.12 * i
        arrive = 2.6 + 0.45 * i
        icon = icons[i] if i < len(icons) else ""
        if icon:
            els.append({"type": "icon", "name": icon, "x": 0.15, "y": y, "w": 0.075, "h": 0.075,
                        "color": p["accent"] if winner else p["ink"],
                        "keys": [{"t": t0, "x": 0.15, "opacity": 0, "ease": "out"},
                                 {"t": t0 + 0.3, "x": 0.17, "opacity": 1},
                                 {"t": arrive, "x": end, "ease": "out"},
                                 {"t": arrive + 0.5, "x": end + 0.01, "ease": "inout"}]})
        else:
            els.append({"type": "rect", "x": 0.15, "y": y, "w": 0.075, "h": 0.055,
                        "color": p["accent"] if winner else p["shape"],
                        "keys": [{"t": t0, "x": 0.15, "opacity": 0, "ease": "out"},
                                 {"t": t0 + 0.3, "x": 0.17, "opacity": 1},
                                 {"t": arrive, "x": end, "ease": "out"},
                                 {"t": arrive + 0.5, "x": end + 0.01, "ease": "inout"}]})
        els.append({"type": "text", "text": names[i], "x": 0.15, "y": y - 0.10, "size": 32,
                    "color": p["ink"], "align": "left",
                    "keys": [{"t": t0, "opacity": 0}, {"t": t0 + 0.4, "opacity": 1}]})
    # the winner takes number one
    wy = lanes[0]
    els.append({"type": "circle", "x": finish + 0.07, "y": wy, "w": 0.07, "h": 0.12,
                "color": p["accent"],
                "keys": [{"t": 3.1, "scale": 0, "opacity": 0, "ease": "back"},
                         {"t": 3.6, "scale": 1.15, "opacity": 1},
                         {"t": 3.9, "scale": 1.0}]})
    els.append({"type": "text", "text": "1", "x": finish + 0.07, "y": wy, "size": 40,
                "color": p["bg1"],
                "keys": [{"t": 3.35, "opacity": 0, "scale": 0.4, "ease": "back"},
                         {"t": 3.8, "opacity": 1, "scale": 1.0}]})
    els += _cap(spec.get("caption"), p, y=0.10)
    return {"duration": 6.0, "transition": "fade", "bg": _bg(p), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.0, "x": 0.45},
                       {"t": 3.6, "zoom": 1.10, "x": 0.55, "ease": "inout"},
                       {"t": 6, "zoom": 1.0, "x": 0.5, "ease": "inout"}],
            "elements": els}


def progress(spec, style):
    """A bar or ring filling up to a value."""
    p = _pal(style)
    pct = spec.get("value", 0.72)
    try:
        pct = max(0.05, min(1.0, float(pct)))
    except (TypeError, ValueError):
        pct = 0.72
    els = [
        {"type": "rect", "x": 0.5, "y": 0.55, "w": 0.56, "h": 0.06, "color": p["shape"],
         "keys": [{"t": 0.1, "opacity": 0, "scale": 1}, {"t": 0.6, "opacity": 1}]},
        {"type": "rect", "x": 0.5 - 0.28 + 0.28 * pct, "y": 0.55, "w": 0.56 * pct, "h": 0.06,
         "color": p["accent"],
         "keys": [{"t": 0.6, "opacity": 1, "x": 0.22, "ease": "inout"},
                  {"t": 2.4, "x": 0.5 - 0.28 + 0.28 * pct}]},
        {"type": "text", "text": "%d%%" % round(pct * 100), "x": 0.5, "y": 0.40, "size": 56,
         "color": p["ink"],
         "keys": [{"t": 1.0, "opacity": 0, "scale": 0.9},
                  {"t": 2.2, "opacity": 1, "scale": 1.0, "ease": "back"}]},
    ]
    els += _cap(spec.get("caption"), p, y=0.22)
    return {"duration": 5.0, "transition": "fade", "bg": _bg(p, "gradient"), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.0}, {"t": 5, "zoom": 1.08, "ease": "inout"}],
            "elements": els}



def lower_third(spec, style):
    """Name and role sliding in at the bottom left."""
    p = _pal(style)
    name = str((spec.get("labels") or ["Mohamed Abdelsamea"])[0])[:26]
    role = str((spec.get("labels") or ["", "Founder"])[1] if len(spec.get("labels") or []) > 1
               else spec.get("subtitle") or "Founder")[:34]
    els = [
        {"type": "rect", "x": 0.31, "y": 0.80, "w": 0.44, "h": 0.15, "color": p["shape"],
         "keys": [{"t": 0.1, "x": 0.10, "opacity": 0, "ease": "out"},
                  {"t": 0.8, "x": 0.31, "opacity": 1, "ease": "out"}]},
        {"type": "rect", "x": 0.105, "y": 0.80, "w": 0.008, "h": 0.15, "color": p["accent"],
         "keys": [{"t": 0.5, "opacity": 0, "scale": 1}, {"t": 1.0, "opacity": 1}]},
        {"type": "text", "text": name, "x": 0.13, "y": 0.765, "size": 38, "color": p["ink"],
         "align": "left",
         "keys": [{"t": 0.7, "opacity": 0, "x": 0.10}, {"t": 1.2, "opacity": 1, "x": 0.13}]},
        {"type": "text", "text": role, "x": 0.13, "y": 0.845, "size": 24, "color": p["accent"],
         "align": "left",
         "keys": [{"t": 1.0, "opacity": 0}, {"t": 1.5, "opacity": 1}]},
    ]
    return {"duration": 6.0, "transition": "fade", "bg": _bg(p, "gradient"), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.04}, {"t": 6, "zoom": 1.0, "ease": "inout"}],
            "elements": els}


def counter(spec, style):
    """A big number counting up, with a ring filling behind it."""
    p = _pal(style)
    val = spec.get("value", 0.82)
    try:
        val = max(0.02, min(1.0, float(val)))
    except (TypeError, ValueError):
        val = 0.82
    els = [
        {"type": "ring", "x": 0.5, "y": 0.52, "w": 0.26, "h": 0.46, "color": p["accent"],
         "value": val, "stroke": 5, "delay": 0.2, "dur": 2.4},
        {"type": "counter", "from": 0, "to": round(val * 100), "suffix": "%",
         "x": 0.5, "y": 0.52, "size": 84, "color": p["ink"], "delay": 0.2, "dur": 2.4},
    ]
    els += _cap(spec.get("caption"), p, y=0.20)
    return {"duration": 5.5, "transition": "fade", "bg": _bg(p), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.06}, {"t": 5.5, "zoom": 1.0, "ease": "inout"}],
            "elements": els}


def callout(spec, style):
    """A ring closing in on a point, with a label beside it."""
    p = _pal(style)
    label = str((spec.get("labels") or ["Look here"])[0])[:26]
    els = [
        {"type": "particles", "x": 0.5, "y": 0.5, "color": p["accent"], "count": 26},
        {"type": "circle", "x": 0.42, "y": 0.52, "w": 0.16, "h": 0.28, "color": p["accent"],
         "keys": [{"t": 0.3, "scale": 2.6, "opacity": 0, "ease": "out"},
                  {"t": 1.2, "scale": 1.0, "opacity": 1, "ease": "back"},
                  {"t": 2.4, "scale": 1.08, "ease": "inout"},
                  {"t": 4.2, "scale": 1.0, "ease": "inout"}]},
        {"type": "text", "text": label, "x": 0.66, "y": 0.52, "size": 40, "color": p["ink"],
         "align": "left",
         "keys": [{"t": 1.1, "opacity": 0, "x": 0.60}, {"t": 1.7, "opacity": 1, "x": 0.66}]},
        {"type": "line", "x": 0.58, "y": 0.52, "w": 0.10, "color": p["accent"],
         "delay": 1.3, "dur": 0.6},
    ]
    els += _cap(spec.get("caption"), p, y=0.18)
    return {"duration": 5.5, "transition": "fade", "bg": _bg(p), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.0}, {"t": 2.0, "zoom": 1.14, "ease": "inout"},
                       {"t": 5.5, "zoom": 1.05, "ease": "inout"}],
            "elements": els}


def equalizer(spec, style):
    """A row of bars pulsing like audio, plus a caption."""
    p = _pal(style)
    n = 11
    xs = _spread(n, 0.22, 0.78)
    els = []
    for i, x in enumerate(xs):
        base = 0.12 + 0.10 * ((i * 7) % 5) / 4.0
        mid = 0.30 + 0.34 * ((i * 3) % 4) / 3.0
        keys = [{"t": 0.2 + i * 0.04, "scale": 1, "opacity": 0, "ease": "out"},
                {"t": 0.6 + i * 0.04, "opacity": 1}]
        t = 0.8
        for k in range(4):
            keys.append({"t": t, "y": 0.72 - (mid if k % 2 == 0 else base), "ease": "inout"})
            t += 0.55
        els.append({"type": "rect", "x": x, "y": 0.72 - base / 2, "w": 0.022, "h": base,
                    "color": p["accent"] if i % 3 else p["ink"], "keys": keys})
    els += _cap(spec.get("caption"), p, y=0.18)
    return {"duration": 6.0, "transition": "fade", "bg": _bg(p), "layout": "fixed",
            "camera": [{"t": 0, "zoom": 1.0}, {"t": 6, "zoom": 1.06, "ease": "inout"}],
            "elements": els}


BUILDERS = {"flow": flow, "compare": compare, "timeline": timeline,
            "chart": chart, "grid": grid, "title": title,
            "race": race, "progress": progress, "lower_third": lower_third,
            "counter": counter, "callout": callout, "equalizer": equalizer}


def build(name, spec=None, style=None):
    """Return a raw scene for a preset, or None when the name is unknown."""
    fn = BUILDERS.get(str(name or "").lower())
    if not fn:
        return None
    return fn(spec or {}, style)
