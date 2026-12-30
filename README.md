# Motion Studio

Turn one sentence into a short motion-graphics clip, entirely on your own machine.

You describe the animation you want. A local model writes a small scene description.
A fixed renderer turns that description into frames and joins them into an mp4. No
cloud, no API keys, no video editor.

```
"a line draws across the screen, then a dot travels along it, then the word API appears"
        -> 6 second clip, arrow drawing on, dot travelling, label fading in
```

## Why it exists

Most "AI video" tools either generate footage you cannot control or write free-form
code that breaks. This one keeps the model on a short leash:

- The model never writes code. It fills a fixed JSON shape: scenes, elements,
  positions, timing.
- Everything it returns is normalised before rendering, so a bad answer degrades into
  something plain instead of crashing.
- Rendering is deterministic: the same description always produces the same frames.

The result is a clip short enough to drop into a real video, which is the point.

## What it can draw

| Element | What it does |
| --- | --- |
| `arrow` | Draws itself on, with a head that follows the direction of the path |
| `path` | Any SVG path, drawn on with stroke-dashoffset |
| `dot` | Travels along a path, for showing data moving from one place to another |
| `bars` | Bars growing from a baseline, for simple charts |
| `circle`, `rect` | Shapes, with scale, pulse, drift, orbit, float or breathe motion |
| `line` | A rule, drawn on |
| `icon` | Line icons for concepts: cloud, database, server, user, lock, check, chart, bolt, globe, mail, search, play, code, gear, wifi, phone |
| `text` | A short label. Four words, not a paragraph |

Every element can also take a **keyframe list**, which is what makes the motion feel
designed rather than mechanical:

```json
{"type": "circle", "x": 0.5, "y": 0.5, "w": 0.22, "h": 0.38,
 "keys": [{"t": 0, "scale": 0.2, "opacity": 0, "ease": "back"},
          {"t": 0.7, "scale": 1.08, "opacity": 1},
          {"t": 1.4, "scale": 1.0},
          {"t": 3.0, "x": 0.44, "scale": 0.92, "ease": "inout"}]}
```

Easing curves: `linear`, `in`, `out`, `inout`, and `back` (overshoot). A **camera**
does the same for the whole scene, so a clip can push in, drift, or pull out while the
elements move inside it:

```json
"camera": [{"t": 0, "zoom": 1.0}, {"t": 3, "zoom": 1.18, "ease": "inout"},
           {"t": 6, "zoom": 1.0}]
```

Look and feel is handled for you: shapes get a gradient fill and a soft shadow, drawn
lines and icons carry a subtle glow, scenes sit on a soft light with a faint dot grid,
and captions are pushed into a safe area whenever the camera zooms.

Scenes also support entrance animations (`fadeUp`, `fadeIn`, `scaleIn`, `slideRight`,
`slideLeft`, `wipeUp`), exit animations, and transitions between scenes (`fade`,
`wipeLeft`, `zoom`, `cut`).

## How it works

1. **Plan.** `plan.py` asks a local Ollama model for a JSON scene description: one
   scene, 5 to 8 seconds, built from the drawing elements above, with at most four
   words of text. Output that gets cut off mid-object is repaired rather than thrown
   away.
2. **Normalise.** `ir.py` coerces whatever came back into something renderable:
   validates types and ranges, guarantees the frame is composed (text centred, shapes
   at an edge, diagrams left alone), enforces contrast so text is always readable on
   its background, and makes sure every scene moves.
3. **Render.** `render.py` builds a single HTML page whose animation is a pure
   function of time (`renderAt(ms)`), opens it in a headless Brave over the DevTools
   protocol, screenshots every frame, and joins them with ffmpeg. Nothing runs in real
   time, so the output is frame-exact.
4. **GUI.** `app.py` serves a small page on `http://127.0.0.1:8765`: describe the
   animation, pick a model and a device, plan, edit the scenes as JSON if you want,
   render, watch the result inline.

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com) running locally with at least one model
- Brave (for headless frame capture) and `ffmpeg`

A 4 GB GPU is enough for a 3B model. The GUI reports where the model actually ran
(GPU or CPU) after each plan.

## Running it

```bash
python run_app.py          # then open http://127.0.0.1:8765
```

Or from the command line:

```python
from videogen import plan, render

ir, note = plan.plan("a circle pulses, then three bars grow under it")
path, frames = render.render(ir, "out/clip.mp4")
```

## Changelog

- **Drawing layer** — `path`, `arrow`, `dot`, `bars` and `icon` render as inline SVG.
  Paths and arrows draw themselves on, dots travel along a path, bars grow.
- **Keyframes and camera** — per-element keyframes with easing and overshoot, plus a
  scene camera.
- **Visual polish** — gradient shapes, drop shadows, glow on strokes, soft lit
  backgrounds, safe-area captions under camera zoom.
- **One-clip output** — the planner returns a single 5 to 8 second clip by default and
  is told not to add elements the request did not ask for.

## Notes

- Screen text is English only.
- The planner picks the palette from the subject; there is no fixed house style.
- A request that is too thin gets a question back instead of a guess.
- Everything runs locally. Nothing about your prompts leaves the machine.
