# -*- coding: utf-8 -*-
"""The scene description the model is allowed to write.

A video is a list of scenes; a scene is a background plus a list of elements.
Everything is in fractions of the frame (0..1), so the same description renders
at any resolution.
"""
import copy
import re

DEFAULT = {
    "title": "Untitled",
    "width": 1280,
    "height": 720,
    "fps": 30,
    "scenes": [],
}

ELEMENT_DEFAULTS = {
    "type": "text",
    "text": "",
    "items": [],
    "x": 0.5,
    "y": 0.5,
    "size": 56,
    "color": "#ffffff",
    "w": 0.6,
    "h": 0.2,
    "weight": "bold",
    "align": "center",
    "anim": "fadeUp",
    "delay": 0.0,
    "dur": 0.7,
    "exit": "",
    "exit_at": -1.0,
    "motion": "",
    "motion_amp": 0.02,
    "d": "",
    "stroke": 4,
    "size": 56,
    "travel": 0.0,
    "keys": [],
    "name": "",
    "from": 0.0,
    "to": 100.0,
    "suffix": "",
    "value": 0.7,
    "count": 22,
    "shape": "circle",
    "shape_to": "square",
    "effect": "",
    "rotate": 0.0,
}

BG_KINDS = ("solid", "gradient", "radial", "none")
BG_GRIDS = ("none", "dots", "lines")

SCENE_DEFAULTS = {
    "duration": 4.0,
    "background": "#0b0d12",
    "bg": {},
    "layout": "auto",
    "transition": "cut",
    "camera": [],
    "elements": [],
}

ANIMS = ("fadeUp", "fadeIn", "scaleIn", "slideRight", "slideLeft", "wipeUp", "none")
EASES = ("linear", "in", "out", "inout", "back")
MORPH_SHAPES = ("circle", "square", "triangle", "star", "hexagon", "diamond")
TEXT_EFFECTS = ("typewriter", "words", "sweep")
EXITS = ("fadeOut", "slideOutUp", "slideOutLeft", "scaleOut", "wipeOut")
MOTIONS = ("float", "pulse", "spin", "drift", "orbit", "breathe")
TRANSITIONS = ("cut", "fade", "wipeLeft", "zoom")
TYPES = ("text", "bullets", "rect", "circle", "line", "path", "arrow", "dot", "bars",
         "icon", "counter", "ring", "particles", "morph")
ICONS = ("cloud", "database", "server", "user", "lock", "check", "chart", "bolt", "globe",
         "mail", "search", "play", "code", "gear", "wifi", "phone", "car", "flag",
         "card", "dollar", "cart", "clock", "star", "box", "bug", "square", "circle",
         "arrowup", "heart")


def _num(v, lo, hi, fallback):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return fallback
    return max(lo, min(hi, f))


_TR_ROT = ("fade", "wipeLeft", "zoom", "cut")


def _motionize(scenes):
    """Guarantee motion graphics: every scene moves, transitions vary."""
    if not scenes:
        return
    if len({s["transition"] for s in scenes}) == 1 and scenes[0]["transition"] == "cut":
        for i, s in enumerate(scenes):
            s["transition"] = _TR_ROT[i % len(_TR_ROT)]
    for i, sc in enumerate(scenes):
        els = sc["elements"]
        if not els:
            continue
        shapes = [e for e in els if e["type"] in ("circle", "line", "rect")]
        drawing = any(e["type"] in ("path", "arrow", "dot", "bars", "icon", "counter", "ring", "particles", "morph") for e in els)
        keyed = any(e.get("keys") for e in els)
        if not drawing and not keyed and not any(e["motion"] for e in els):
            targets = shapes[:2] or [e for e in els if e["type"] == "text"][:1]
            for j, e in enumerate(targets):
                if e["type"] in ("circle", "rect"):
                    e["motion"] = ("breathe", "drift", "float", "pulse")[(i + j) % 4]
                elif e["type"] == "line":
                    e["motion"] = "drift"
                else:
                    e["motion"] = "float"
                e["motion_amp"] = max(e["motion_amp"], 0.03)
        if not keyed and not any(e["exit"] for e in els):
            for j, e in enumerate(shapes[:2]):
                e["exit"] = ("fadeOut", "scaleOut", "slideOutUp", "slideOutLeft")[(i + j) % 4]
                e["exit_at"] = max(1.0, sc["duration"] - 0.8 - 0.4 * j)


def _lum(hexcolor):
    h = hexcolor.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except (ValueError, IndexError):
        return 0.0
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(a, b):
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _legible(scenes):
    """Text must be readable on the background it sits on, and drawn above shapes."""
    for sc in scenes:
        bg = sc["background"]
        light_bg = _lum(bg) > 0.5
        accent = "#c7d2fe" if light_bg else "#1e3a8a"
        for e in sc["elements"]:
            if e["type"] in ("circle", "rect", "line"):
                e["color"] = accent
            elif e["type"] in ("path", "arrow", "dot", "bars", "icon", "counter", "ring", "particles", "morph") and _contrast(e["color"], bg) < 2.5:
                e["color"] = "#1d4ed8" if light_bg else "#7dd3fc"
        for e in sc["elements"]:
            if e["type"] in ("text", "bullets") and _contrast(e["color"], bg) < 3.0:
                e["color"] = "#0f172a" if light_bg else "#f8fafc"
        # shapes first, words on top
        sc["elements"].sort(key=lambda e: 0 if e["type"] in ("rect", "circle", "line") else 1)


# Proven compositions. The model writes words; the frame gets composed here so
# text never sits in a corner with the rest of the frame empty.
_TPL = (
    # (text ys, shape anchor)
    ((0.44, 0.60), (0.84, 0.22)),
    ((0.42, 0.58), (0.16, 0.80)),
    ((0.52, 0.68), (0.80, 0.24)),
    ((0.38, 0.54), (0.50, 0.86)),
)


def _layout(scenes):
    for i, sc in enumerate(scenes):
        els = sc["elements"]
        if not els or sc.get("layout") == "fixed":
            continue
        texts = [e for e in els if e["type"] in ("text", "bullets")]
        shapes = [e for e in els if e["type"] in ("circle", "rect", "line")]
        graphics = [e for e in els if e["type"] in ("path", "arrow", "dot", "bars", "icon", "counter", "ring", "particles", "morph")]
        ys, (sx, sy) = _TPL[i % len(_TPL)]
        zoom = max([c.get("zoom", 1.0) for c in sc.get("camera") or []] or [1.0])
        safe_top = 0.10 if zoom <= 1.12 else 0.20
        for j, e in enumerate(texts):
            e["align"] = "center"
            e["x"] = 0.5
            if graphics:
                e["y"] = safe_top + 0.11 * j
                e["size"] = min(e["size"], 40)
            else:
                e["y"] = ys[j] if j < len(ys) else min(0.9, ys[-1] + 0.13 * (j - len(ys) + 1))
            if e["type"] == "bullets":
                e["align"] = "left"
                e["x"] = 0.5
            if j == 0:
                e["size"] = min(e["size"], 84)
            else:
                e["size"] = min(e["size"], 44)
        for g in graphics:
            g["x"] = _num(g["x"], 0.12, 0.88, 0.5)
            g["y"] = _num(g["y"], 0.12, 0.88, 0.5)
        for k, sh in enumerate(shapes):
            if graphics:
                sh["x"] = _num(sh["x"], 0.05, 0.95, 0.5)
                sh["y"] = _num(sh["y"], 0.05, 0.95, 0.5)
                continue
            if sh["type"] == "line":
                first = texts[0] if texts else None
                sh["x"] = 0.5
                sh["y"] = (first["y"] + 0.085) if first else sy
                sh["w"] = min(sh["w"], 0.26)
                sh["h"] = 0.004
            else:
                sh["x"] = sx
                sh["y"] = sy if k == 0 else min(0.92, sy + 0.16)
                sh["w"] = min(max(sh["w"], 0.10), 0.18)
                sh["h"] = min(max(sh["h"], 0.10), 0.20)


def _keys(raw, scene_len=None, props=("x", "y", "scale", "rotate", "opacity")):
    """A small keyframe list: [{"t": 0.4, "scale": 1.1, "ease": "back"}, ...]."""
    if not isinstance(raw, list) or not raw:
        return []
    out = []
    for item in raw[:10]:
        if not isinstance(item, dict):
            continue
        k = {"t": _num(item.get("t"), 0.0, 60.0, 0.0)}
        for pr in props:
            if item.get(pr) is None:
                continue
            if pr in ("x", "y"):
                k[pr] = _num(item.get(pr), -0.4, 1.4, 0.5)
            elif pr == "zoom":
                k[pr] = _num(item.get(pr), 0.3, 3.0, 1.0)
            elif pr == "rotate":
                k[pr] = _num(item.get(pr), -360.0, 360.0, 0.0)
            elif pr == "scale":
                k[pr] = _num(item.get(pr), 0.0, 4.0, 1.0)
            elif pr == "opacity":
                k[pr] = _num(item.get(pr), 0.0, 1.0, 1.0)
        ez = str(item.get("ease") or "out")
        k["ease"] = ez if ez in EASES else "out"
        out.append(k)
    out.sort(key=lambda k: k["t"])
    return out


def _bg(raw, fallback):
    """Background: solid, gradient, radial, with an optional grid and glow."""
    out = {"kind": "radial", "from": fallback, "to": _darken_hex(fallback, 0.35),
           "angle": 160, "glow": 0.5, "grid": "dots", "grid_alpha": 0.08, "vignette": 0.35}
    if isinstance(raw, str) and raw.startswith("#"):
        out["kind"] = "solid"
        out["from"] = raw
        out["to"] = raw
        out["glow"] = 0.0
        return out
    if not isinstance(raw, dict):
        return out
    kind = str(raw.get("kind") or "radial").lower()
    out["kind"] = kind if kind in BG_KINDS else "radial"
    for key in ("from", "to"):
        c = str(raw.get(key) or "").strip()
        if c.startswith("#"):
            out[key] = c
    if out["kind"] == "solid":
        out["to"] = out["from"]
    out["angle"] = _num(raw.get("angle"), 0.0, 360.0, 160.0)
    out["glow"] = _num(raw.get("glow"), 0.0, 1.0, 0.5)
    grid = str(raw.get("grid") or "dots").lower()
    out["grid"] = grid if grid in BG_GRIDS else "dots"
    out["grid_alpha"] = _num(raw.get("grid_alpha"), 0.0, 0.3, 0.08)
    out["vignette"] = _num(raw.get("vignette"), 0.0, 0.9, 0.35)
    return out


def _darken_hex(c, t):
    h = str(c).lstrip("#")
    if len(h) == 3:
        h = "".join(x * 2 for x in h)
    try:
        rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    except (ValueError, IndexError):
        return "#000000"
    return "#%02x%02x%02x" % tuple(max(0, int(v * (1 - t))) for v in rgb)


def normalize(ir):
    """Coerce anything the model produced into a renderable description."""
    out = copy.deepcopy(DEFAULT)
    if not isinstance(ir, dict):
        return out
    out["title"] = str(ir.get("title") or "Untitled")[:120]
    out["width"] = int(_num(ir.get("width"), 320, 3840, 1280))
    out["height"] = int(_num(ir.get("height"), 240, 2160, 720))
    out["fps"] = int(_num(ir.get("fps"), 10, 60, 30))
    scenes = []
    for raw in (ir.get("scenes") or [])[:12]:
        if not isinstance(raw, dict):
            continue
        sc = dict(SCENE_DEFAULTS)
        sc["duration"] = _num(raw.get("duration"), 1.0, 30.0, 4.0)
        bg = str(raw.get("background") or "#0b0d12")
        sc["background"] = bg if bg.startswith("#") else "#0b0d12"
        sc["bg"] = _bg(raw.get("bg"), sc["background"])
        lay = str(raw.get("layout") or "auto").lower()
        sc["layout"] = "fixed" if lay == "fixed" else "auto"
        tr = str(raw.get("transition") or "cut")
        sc["transition"] = tr if tr in TRANSITIONS else "cut"
        els = []
        for r in (raw.get("elements") or [])[:16]:
            if not isinstance(r, dict):
                continue
            e = dict(ELEMENT_DEFAULTS)
            t = str(r.get("type") or "text").lower()
            e["type"] = t if t in TYPES else "text"
            e["text"] = str(r.get("text") or "")[:400]
            items = r.get("items") or []
            e["items"] = [str(x)[:160] for x in items][:6] if isinstance(items, list) else []
            e["x"] = _num(r.get("x"), 0.0, 1.0, 0.5)
            e["y"] = _num(r.get("y"), 0.0, 1.0, 0.5)
            e["size"] = int(_num(r.get("size"), 12, 200, 56))
            c = str(r.get("color") or "#ffffff")
            e["color"] = c if c.startswith("#") else "#ffffff"
            e["w"] = _num(r.get("w"), 0.02, 1.0, 0.6)
            e["h"] = _num(r.get("h"), 0.02, 1.0, 0.2)
            e["weight"] = "bold" if str(r.get("weight", "bold")).lower() == "bold" else "normal"
            e["align"] = str(r.get("align") or "center").lower()
            if e["align"] not in ("left", "center", "right"):
                e["align"] = "center"
            a = str(r.get("anim") or "fadeUp")
            e["anim"] = a if a in ANIMS else "fadeUp"
            e["delay"] = _num(r.get("delay"), 0.0, 20.0, 0.0)
            e["dur"] = _num(r.get("dur"), 0.1, 10.0, 0.7)
            xa = str(r.get("exit") or "")
            e["exit"] = xa if xa in EXITS else ""
            e["exit_at"] = _num(r.get("exit_at"), -1.0, 30.0, -1.0)
            mo = str(r.get("motion") or "")
            e["motion"] = mo if mo in MOTIONS else ""
            e["motion_amp"] = _num(r.get("motion_amp"), 0.0, 0.2, 0.02)
            e["rotate"] = _num(r.get("rotate"), -360.0, 360.0, 0.0)
            if e["type"] in ("path", "arrow", "dot"):
                d = re.sub(r"[^MmLlHhVvCcSsQqTtAaZz0-9 ,.\-]", "", str(r.get("d") or ""))[:600].strip()
                if not d and e["type"] == "arrow":
                    x1 = _num(r.get("x1"), 0.0, 1.0, 0.16)
                    y1 = _num(r.get("y1"), 0.0, 1.0, 0.5)
                    x2 = _num(r.get("x2"), 0.0, 1.0, 0.84)
                    y2 = _num(r.get("y2"), 0.0, 1.0, 0.5)
                    e["x"], e["y"], e["w"], e["h"] = 0.5, 0.5, 1.0, 1.0
                    d = "M%.1f %.1f L%.1f %.1f" % (x1 * 100, y1 * 100, x2 * 100, y2 * 100)
                if d and not d.upper().startswith("M"):
                    d = "M" + d
                e["d"] = d
                if not r.get("w"):
                    e["w"] = 1.0
                if not r.get("h"):
                    e["h"] = 1.0
                e["stroke"] = _num(r.get("stroke"), 1.0, 20.0, 4.0)
                e["size"] = int(_num(r.get("size"), 4.0, 60.0, 14))
            if e["type"] == "morph":
                f = str(r.get("from") or "circle").lower()
                t2 = str(r.get("to") or "square").lower()
                e["shape"] = f if f in MORPH_SHAPES else "circle"
                e["shape_to"] = t2 if t2 in MORPH_SHAPES else "square"
                if not r.get("w"):
                    e["w"] = 0.22
                if not r.get("h"):
                    e["h"] = 0.39
            if e["type"] in ("text", "bullets"):
                eff = str(r.get("effect") or "").lower()
                e["effect"] = eff if eff in TEXT_EFFECTS else ""
            if e["type"] == "counter":
                e["from"] = _num(r.get("from"), -1e9, 1e9, 0.0)
                e["to"] = _num(r.get("to"), -1e9, 1e9, 100.0)
                e["suffix"] = str(r.get("suffix") or "")[:6]
                e["size"] = int(_num(r.get("size"), 12, 200, 96))
                if not r.get("w"):
                    e["w"] = 0.5
                if not r.get("h"):
                    e["h"] = 0.16
            if e["type"] == "ring":
                e["value"] = _num(r.get("value"), 0.0, 1.0, 0.7)
                e["stroke"] = _num(r.get("stroke"), 1.0, 20.0, 6.0)
                if not r.get("w"):
                    e["w"] = 0.22
                if not r.get("h"):
                    e["h"] = 0.39
            if e["type"] == "particles":
                e["count"] = int(_num(r.get("count"), 4, 60, 22))
                if not r.get("w"):
                    e["w"] = 1.0
                if not r.get("h"):
                    e["h"] = 1.0
            if e["type"] == "icon":
                nm = str(r.get("name") or "").lower().strip()
                e["name"] = nm if nm in ICONS else "cloud"
                if not r.get("w"):
                    e["w"] = 0.12
                if not r.get("h"):
                    e["h"] = 0.12
            e["keys"] = _keys(r.get("keys"), scene_len=None,
                              props=("x", "y", "scale", "rotate", "opacity"))
            if e["type"] == "bars":
                vals = r.get("items") or []
                nums = []
                for v in vals[:8] if isinstance(vals, list) else []:
                    nums.append(_num(v, 0.0, 1.0, 0.4))
                e["items"] = nums or [0.4, 0.7, 0.55, 0.9]
            els.append(e)
        sc["camera"] = _keys(raw.get("camera"), scene_len=sc["duration"], props=("x", "y", "zoom", "rotate"))
        sc["elements"] = els
        scenes.append(sc)
    out["scenes"] = scenes
    _motionize(out["scenes"])
    _legible(out["scenes"])
    _layout(out["scenes"])
    return out


def total_seconds(ir):
    return sum(s["duration"] for s in ir.get("scenes", []))


def is_renderable(ir):
    return bool(ir.get("scenes")) and all(s.get("elements") or s.get("background") for s in ir["scenes"])
