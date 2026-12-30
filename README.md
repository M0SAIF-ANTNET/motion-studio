# Motion Studio

Turn one sentence into a short motion-graphics clip, entirely on your own machine.

You describe the animation you want. A local model writes a small scene description.
A fixed renderer turns that description into frames and joins them into an mp4. No
cloud, no API keys, no video editor.

```
"a line draws across the screen, then a dot travels along it, then the word API appears"
        -> 6 second clip, arrow drawing on, dot travelling, label fading in
```

## What it looks like


One clip, everything the engine does: icons arriving on keyframes, arrows drawing
themselves, data travelling along them, bars growing, a badge landing, and a camera
that pushes in the whole time.

Each of these was produced from one sentence, with no editing.

| | |
| --- | --- |
| ![race](docs/race.gif)<br>`one vertical line in the middle and 2 cars race, the winner takes number 1` | ![morph](docs/morph.gif)<br>`a circle morphs into a star, words typing in` |
| ![grid](docs/grid.gif)<br>`our product: fast, secure and simple` | ![Motion Studio showcase](docs/showcase.gif) |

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
| `morph` | One shape turning into another, point by point |
| `counter` | A number counting up, with a suffix |
| `ring` | A progress ring drawn by stroke-dashoffset |
| `particles` | A drifting field of dots, for depth |
| `text` | A short label, with `effect`: typewriter, words, or sweep |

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

The **background** is its own thing, with more control than a single colour:

```json
"bg": {"kind": "gradient",        // solid | gradient | radial | none
       "from": "#0b1220",          // base colour, or the first stop
       "to":   "#1e3a8a",          // second stop for gradient / radial
       "angle": 140,               // gradient direction
       "glow": 0.7,                // soft light in the upper-left, 0 to 1
       "grid": "lines",            // none | dots | lines
       "grid_alpha": 0.08,         // how visible the grid is
       "vignette": 0.35}           // darkening at the edges
```

`"kind": "none"` gives a transparent scene, for laying the clip over footage.

### Transparent export

Tick **transparent background** in the GUI (or render to a `.mov`) and the clip is
written as ProRes 4444 with a real alpha channel, ready to drop on top of footage in
any editor. The `.mp4` path stays H.264; `.webm` is offered too, but note that alpha
in VP9 needs a libvpx build with alpha support, so on many systems the `.mov` is the
one to use.

Look and feel is handled for you: shapes get a gradient fill and a soft shadow, drawn
lines and icons carry a subtle glow, scenes sit on a soft light with a faint dot grid,
and captions are pushed into a safe area whenever the camera zooms.

Scenes also support entrance animations (`fadeUp`, `fadeIn`, `scaleIn`, `slideRight`,
`slideLeft`, `wipeUp`), exit animations, and transitions between scenes (`fade`,
`wipeLeft`, `zoom`, `cut`).

## Presets: how complex requests stay reliable

A 3B model can pick a word or two; it cannot compose a scene. So composition is
code, not generation. The planner answers a tiny question first ("which shape of
animation is this, and what are the words?") and a builder in `presets.py` turns
that into a full scene with layout, timing, easing and camera.

| Preset | What it draws |
| --- | --- |
| `flow` | Things moving from one node to the next, with data travelling between them |
| `race` | Two or three racers, a finish line, and a badge on the winner |
| `compare` | Two sides shown one after the other, with a divider |
| `timeline` | Milestones appearing in order along a line |
| `chart` | Bars growing from a baseline, with labels |
| `progress` | A bar filling toward a value, with the number |
| `grid` | Several icons arriving in sequence |
| `title` | A word revealed with a rule and a push-in |
| `lower_third` | A name and role sliding in at the bottom left |
| `counter` | One big number counting up, inside a ring that fills |
| `callout` | A ring closing in on one detail, with a label |
| `equalizer` | A row of bars pulsing like audio |

The same request that made the model produce nonsense ("a vertical line and two
cars race, the winner takes number 1") becomes a clean 6 second clip, because the
model only had to answer: preset = race, labels = the two cars.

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
- **Morph and text effects** — shapes interpolate point by point (circle, square,
  triangle, star, hexagon, diamond), and text can type itself, arrive word by word, or
  catch a sweeping highlight.
- **Transparent export** — ProRes 4444 `.mov` with alpha, plus a checkbox in the GUI
  that strips the background from every scene.
- **More presets and elements** — lower_third, counter, callout and equalizer, plus
  counter, ring and particles elements.
- **Preset library** — eight scene templates built by code (flow, race, compare,
  timeline, chart, progress, grid, title) so the model only chooses and fills slots.
- **Background control** — solid, gradient, radial or transparent, with a glow, a
  dot or line grid, and a vignette, each adjustable per scene.
- **Visual polish** — gradient shapes, drop shadows, glow on strokes, soft lit
  backgrounds, safe-area captions under camera zoom.
- **One-clip output** — the planner returns a single 5 to 8 second clip by default and
  is told not to add elements the request did not ask for.

## Notes

- Screen text is English only.
- The planner picks the palette from the subject; there is no fixed house style.
- A request that is too thin gets a question back instead of a guess.
- Everything runs locally. Nothing about your prompts leaves the machine.
