# -*- coding: utf-8 -*-
"""Turn a brief into a scene description, using the local model.

The model never writes code. It fills a small, fixed shape: scenes, elements,
positions, animations. Everything it returns is normalised before rendering, so
a bad answer degrades into a plain video instead of a crash.
"""
import json
import os
import re
import urllib.request

from . import ir as irmod
from . import presets as presetmod

OLLAMA = os.environ.get("SLATE_OLLAMA_URL", "http://localhost:11434")
MODEL = os.environ.get("SLATE_PLAN_MODEL", "qwen2.5:3b")
FALLBACK = "qwen2.5-coder:7b"

STYLES = {
    "dark": {"background": "#0b0d12", "text": "#f8fafc", "accent": "#7dd3fc"},
    "light": {"background": "#f8fafc", "text": "#0f172a", "accent": "#2563eb"},
    "warm": {"background": "#1a1210", "text": "#fdf6ec", "accent": "#f59e0b"},
    "bold": {"background": "#111827", "text": "#ffffff", "accent": "#22d3ee"},
}

EXAMPLE = {
    "title": "Data moving between two systems",
    "style": "dark",
    "scenes": [
        {"duration": 6, "background": "#0f172a", "transition": "fade",
         "camera": [{"t": 0, "zoom": 1.0}, {"t": 3, "zoom": 1.18, "ease": "inout"},
                    {"t": 6, "zoom": 1.0, "ease": "inout"}],
         "elements": [
            {"type": "rect", "x": 0.17, "y": 0.52, "w": 0.16, "h": 0.22, "color": "#1e3a8a"},
            {"type": "rect", "x": 0.83, "y": 0.52, "w": 0.16, "h": 0.22, "color": "#1e3a8a"},
            {"type": "arrow", "x1": 0.27, "y1": 0.52, "x2": 0.73, "y2": 0.52,
             "color": "#7dd3fc", "stroke": 5, "delay": 0.2, "dur": 1.2},
            {"type": "dot", "d": "M27 52 L73 52", "color": "#7dd3fc", "size": 18,
             "delay": 1.5, "dur": 2.0},
            {"type": "text", "text": "API", "x": 0.5, "y": 0.12, "size": 42, "anim": "fadeIn"},
        ]},
    ],
}

SCHEMA = """Return ONLY JSON with this shape:
{
 "title": "short title",
 "style": "dark|light|warm|bold",
 "scenes": [
   {"duration": 6,
    "background": "#0f172a",
    "transition": "fade|wipeLeft|zoom|cut",
    "camera": [{"t": 0, "zoom": 1.0}, {"t": 3, "zoom": 1.18, "ease": "inout"},
               {"t": 6, "zoom": 1.0, "ease": "inout"}],
    "elements": [
      {"type": "circle", "x": 0.5, "y": 0.5, "w": 0.22, "h": 0.38, "color": "#1d4ed8",
       "keys": [{"t": 0, "scale": 0.2, "opacity": 0, "ease": "back"},
                {"t": 0.7, "scale": 1.08, "opacity": 1},
                {"t": 1.4, "scale": 1.0},
                {"t": 3.0, "scale": 0.92, "x": 0.44, "ease": "inout"},
                {"t": 5.0, "scale": 1.0, "x": 0.5, "ease": "back"}]},
      {"type": "arrow", "x1": 0.2, "y1": 0.8, "x2": 0.8, "y2": 0.8,
       "color": "#7dd3fc", "stroke": 5, "delay": 1.2, "dur": 1.4},
      {"type": "dot", "d": "M20 80 L80 80", "color": "#7dd3fc", "size": 18,
       "delay": 2.6, "dur": 2.2},
      {"type": "text", "text": "at most four words", "x": 0.5, "y": 0.14,
       "size": 44, "color": "#f8fafc",
       "keys": [{"t": 1.4, "opacity": 0, "scale": 0.86},
                {"t": 2.0, "opacity": 1, "scale": 1.0, "ease": "back"}]}
    ]}
 ]
}
Other element types, used only when the request needs them:
  {"type": "path", "d": "M10 80 C 35 20, 65 20, 90 80", "color": "#38bdf8", "stroke": 4, "delay": 1.0, "dur": 1.5}
  {"type": "bars", "x": 0.5, "y": 0.62, "w": 0.5, "h": 0.3, "items": [0.3, 0.8, 0.5], "color": "#38bdf8"}
  {"type": "icon", "name": "database", "x": 0.25, "y": 0.5, "color": "#7dd3fc", "anim": "scaleIn"}
  {"type": "circle", "x": 0.5, "y": 0.5, "w": 0.2, "h": 0.2, "color": "#1d4ed8", "anim": "scaleIn"}
  {"type": "rect", "x": 0.3, "y": 0.5, "w": 0.16, "h": 0.2, "color": "#1e3a8a", "anim": "scaleIn"}
Rules:
- Write every label, and the title, in the SAME language as the request. Title is
  two or three words, a label and never a sentence, and never contains the word
  "explanation" or "explained".
- If the request describes a process, a benefit or a change, draw the flow: at least
  three elements (what it comes from, what moves, what it becomes) joined by an arrow
  or a path. Two floating icons are not an explanation.
- Fill the frame: spread the elements between x 0.15 and 0.85 and y 0.2 and 0.8, and
  give the eye somewhere to travel. A single icon alone in the middle is a failure.
- Every element earns its place: if a shape carries no meaning, drop it.
- You design ONE short animation, 5 to 8 seconds, that someone drops into their own
  video. One scene unless the request asks for more.
- Draw the idea, do not write it. Text is only a label: at most four words, never a
  sentence.
- Use ONLY the elements the request actually needs. Do not add a shape, a bar or a
  path that the request did not ask for. Two or three elements is usually enough.
- d is an SVG path in a 0 to 100 box: x 0 is left, 100 right; y 0 is top, 100 bottom.
  "M20 50 L80 50" is a straight line across the middle.
- Build the animation over time with delay and dur: a line draws, then a dot travels
  along it, then the label appears. Never everything at once.
- "keys" gives an element a real arc over time: {"t": seconds, "x": 0-1, "y": 0-1,
  "scale": 0-4, "rotate": degrees, "opacity": 0-1, "ease": "out|inout|back|in|linear"}.
  Properties you leave out hold their previous value. Give the main element two to
  four keys so it arrives with overshoot ("back"), settles, then drifts or breathes.
- "camera" moves the whole scene: [{"t": 0, "zoom": 1.0}, {"t": 3, "zoom": 1.2,
  "x": 0.45, "ease": "inout"}, {"t": 6, "zoom": 1.0}]. A slow push-in or a drift makes
  it feel shot rather than laid out. Keep zoom between 0.9 and 1.4.
- Strong animation means ease, overshoot and overlap, not more elements.
- If the request mentions a word or a label, always include a text element with that
  exact word. Never drop it.
- An icon shows a concept: name is one of cloud, database, server, user, lock, check,
  chart, bolt, globe, mail, search, play, code, gear, wifi, phone. Use an icon when the
  request is about a thing (data, a server, a user, security, a message), and combine
  two icons with an arrow when it is about something moving between them.
- A dot travels along its own d path, so give it the same d as the line it follows.
- Use two or three colours that fit the subject and stay visible on the background.
"""


def _post(prompt, model, timeout=300, device="auto"):
    opts = {"temperature": 0.35, "num_ctx": 4096, "num_predict": 1500}
    if device == "cpu":
        opts["num_gpu"] = 0
    body = json.dumps({"model": model, "prompt": prompt, "stream": False,
                       "options": opts}).encode()
    req = urllib.request.Request(OLLAMA + "/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode()).get("response", "")


def _open_stack(txt):
    st, ins, esc = [], False, False
    for ch in txt:
        if ins:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                ins = False
            continue
        if ch == '"':
            ins = True
        elif ch == "{":
            st.append("}")
        elif ch == "[":
            st.append("]")
        elif ch in "}]":
            if st and st[-1] == ch:
                st.pop()
    return st, ins


def _extract_json(raw):
    """Parse the model's JSON, repairing an answer cut off mid-object."""
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    txt = m.group(0)
    try:
        return json.loads(txt)
    except ValueError:
        pass
    cand = txt
    for _ in range(600):
        st, ins = _open_stack(cand)
        attempt = cand + ('"' if ins else "") + "".join(reversed(st))
        try:
            return json.loads(attempt)
        except ValueError:
            pass
        idx = max(cand.rfind(","), cand.rfind(":"))
        if idx < 2:
            return None
        cand = cand[:idx]
    return None


def needs_clarification(brief):
    """A brief this thin cannot become a video without a guess he did not ask for."""
    words = [w for w in re.split(r"\s+", (brief or "").strip()) if w]
    return len(words) < 3


def list_models():
    """Every model installed in Ollama, so the user can pick one."""
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=8) as r:
            tags = json.loads(r.read().decode()).get("models", [])
    except Exception:
        return []
    out = []
    for m in tags:
        out.append({"name": m.get("name"), "size_gb": round((m.get("size") or 0) / 1e9, 1)})
    return out


def running_on(model):
    """Where the model actually sits right now: vram bytes or zero for CPU."""
    try:
        with urllib.request.urlopen(OLLAMA + "/api/ps", timeout=6) as r:
            for m in json.loads(r.read().decode()).get("models", []):
                if m.get("name") == model or m.get("model") == model:
                    return "GPU" if (m.get("size_vram") or 0) > 0 else "CPU"
    except Exception:
        pass
    return ""


DIRECTOR = """You choose how to animate a short clip. Answer with JSON only.
Presets:
- "flow": something travels from one thing to another (data, a message, a request)
- "compare": two things side by side (A vs B, before vs after)
- "timeline": steps or milestones in order over time
- "chart": numbers or growth, bars
- "grid": several things appearing together (features, services, tools)
- "race": two or more things competing to a finish line, a winner
- "progress": a bar filling toward a number or a percentage
- "title": a word or a short phrase revealed on its own
- "lower_third": a name and a role sliding in at the bottom, for a person
- "counter": one big number or percentage counting up, with a ring
- "callout": pointing at one detail, a ring closing in on it
- "equalizer": sound, music, or a row of bars pulsing
- "custom": only when none of the above fits

Icons you may use (use one of these exact names, never invent one): cloud, database,
server, user, lock, check, chart, bolt, globe, mail, search, play, code, gear, wifi,
phone, car, flag, card, dollar, cart, clock, star, box, bug, square, circle, arrowup,
heart.

Return JSON in this shape, filling only what the request needs:
{"preset": "flow|compare|timeline|chart|grid|title|race|progress|lower_third|counter|callout|equalizer|custom",
 "caption": "at most four words",
 "subtitle": "optional, only for title",
 "labels": ["short label", "..."],
 "icons": ["database", "cloud"],
 "values": [0.3, 0.7]}

Rules: labels and caption are English, four words maximum. Two to four labels.
Several unrelated things listed together (features, services, tools) is "grid".
A transformation, a morph, or anything the presets do not describe is "custom".
Pick icons that name the things in the request. For chart, give values between 0
and 1. For progress, give "value" between 0 and 1. Do not invent things the
request does not mention.
"""


def direct(brief, style=None, model=None, device="auto"):
    """Ask for a preset and its slots. Returns (spec, note) or (None, note)."""
    prompt = DIRECTOR + "\nRequest: " + str(brief or "")[:400]
    note = ""
    chain = ([model] if model else []) + [MODEL, FALLBACK]
    for m in [x for i, x in enumerate(chain) if x and x not in chain[:i]]:
        try:
            raw = _post(prompt, m, device=device)
        except Exception as e:
            note += "model %s failed: %s; " % (m, e)
            continue
        data = _extract_json(raw)
        if isinstance(data, dict) and data.get("preset"):
            where = running_on(m)
            if where:
                note = (note + " ran on %s." % where).strip()
            return data, note.strip()
        note += "model %s gave no preset; " % m
    return None, note.strip()



def plan(brief, style=None, target_seconds=None, on_note=None, model=None, device="auto"):
    """Return (ir, note). ir is always renderable."""
    note = ""
    if style and style in STYLES:
        st = STYLES[style]
        style_line = ("Use this palette: background %s, text %s, accent %s."
                      % (st["background"], st["text"], st["accent"]))
    else:
        style_line = ("Choose a palette that fits the subject. Do not default to black and white; "
                      "pick a background and an accent that suit the topic.")
    length = ""
    if target_seconds:
        length = ("The whole video should be about %d seconds in total." % int(target_seconds))
    lang = ("Write every on-screen word in the SAME language as the brief: an Arabic "
            "brief gets Arabic labels, an English brief gets English ones. Never mix two "
            "languages in one video.")
    prompt = ("You design short motion-graphics videos.\nBrief: %s\n%s\n%s\n%s\n\n%s\n\nExample of the shape only "
              "(do not copy its content):\n%s" %
              (brief, style_line, length, lang, SCHEMA, json.dumps(EXAMPLE, ensure_ascii=False)))
    # Free-form composition first: the model designs the scene itself. The preset
    # templates further down are only a fallback when it cannot produce a usable one.
    raw = ""
    chain = ([model] if model else []) + [MODEL, FALLBACK]
    for m in [x for i, x in enumerate(chain) if x and x not in chain[:i]]:
        try:
            raw = _post(prompt, m, device=device)
        except Exception as e:
            note += "model %s failed: %s; " % (m, e)
            continue
        data = _extract_json(raw)
        if data and data.get("scenes"):
            if "scene" not in (brief or "").lower():
                data["scenes"] = data["scenes"][:1]
            ir = irmod.normalize(data)
            if ir["scenes"]:
                where = running_on(m)
                if where:
                    note = (note + " ran on %s." % where).strip()
                if on_note:
                    on_note(note)
                return ir, note.strip()
        note += "model %s returned no usable scenes; " % m
    # Fallback: ask for a preset and build it from a template.
    spec, dnote = direct(brief, style, model=model, device=device)
    if spec:
        scene = presetmod.build(spec.get("preset"), spec, style)
        if scene:
            ir = irmod.normalize({"title": spec.get("caption") or brief[:40],
                                  "scenes": [scene]})
            if ir["scenes"]:
                note = (dnote + " preset: " + str(spec.get("preset"))).strip()
                if on_note:
                    on_note(note)
                return ir, note
    if spec and str(spec.get("preset")).lower() == "custom":
        name = "grid" if (spec.get("labels") or spec.get("icons")) else "title"
        scene = presetmod.build(name, spec, style)
        if scene:
            ir = irmod.normalize({"title": spec.get("caption") or brief[:40],
                                  "scenes": [scene]})
            if ir["scenes"]:
                return ir, ((dnote + " custom, used the " + name + " template").strip())
    # Last resort: one readable title card from the brief itself.
    ir = irmod.normalize({"title": brief[:60], "scenes": [
        {"duration": 4, "background": "#0b0d12", "elements": [
            {"type": "text", "text": brief[:120], "x": 0.5, "y": 0.5, "size": 60}]}]})
    return ir, (note + "fell back to a single title card").strip()
