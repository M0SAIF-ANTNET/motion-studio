# -*- coding: utf-8 -*-
"""A small local GUI: type a brief, edit the scenes, render the video."""
import json
import os
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import ir as irmod
from . import plan as planmod
from . import render as rendermod

OUT = os.path.expanduser("~/Work/Tools/videogen/out")
STATE = {"last": None}

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Motion Studio</title>
<style>
 :root{--bg:#0b0e14;--panel:#141922;--line:#232c3b;--ink:#e8eef7;--dim:#8b9bb4;--accent:#3b82f6}
 *{box-sizing:border-box}
 body{font-family:ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif;margin:0;
   background:radial-gradient(120% 120% at 20% 0%,#131a26,#0b0e14 60%);color:var(--ink)}
 .wrap{max-width:960px;margin:0 auto;padding:28px 24px 60px}
 h1{font-size:20px;margin:0 0 6px;letter-spacing:-.01em}
 p.sub{color:var(--dim);margin:0 0 18px;font-size:13.5px;line-height:1.5}
 textarea{width:100%;background:var(--panel);color:var(--ink);border:1px solid var(--line);
   border-radius:12px;padding:14px;font-size:15px;font-family:inherit;resize:vertical;outline:none}
 textarea:focus{border-color:var(--accent)}
 .row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:12px 0}
 select,input{background:var(--panel);color:var(--ink);border:1px solid var(--line);
   border-radius:9px;padding:9px 10px;font-size:14px;font-family:inherit}
 button{background:var(--accent);color:#fff;border:0;border-radius:10px;padding:11px 20px;
   font-size:14.5px;font-weight:600;cursor:pointer;transition:filter .15s}
 button:hover{filter:brightness(1.08)}
 button.ghost{background:#1b2230;color:var(--ink);font-weight:500}
 button:disabled{opacity:.45;cursor:default;filter:none}
 .card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin:12px 0}
 .card h3{margin:0;font-size:13px;color:var(--dim);font-weight:600;letter-spacing:.02em}
 .card .top{display:flex;justify-content:space-between;align-items:center;gap:12px}
 .chips{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0 0}
 .chip{background:#1b2230;border:1px solid var(--line);border-radius:999px;
   padding:4px 10px;font-size:12.5px;color:#c9d6ea}
 .chip.ico{color:#93c5fd}
 .chip.txt{color:#fde68a}
 .chip.cam{color:#a7f3d0}
 details{margin-top:10px}
 summary{cursor:pointer;color:var(--dim);font-size:12.5px}
 details textarea{margin-top:8px;min-height:150px;font-family:ui-monospace,monospace;
   font-size:12px;line-height:1.5}
 #log{color:var(--dim);font-size:13px;margin-top:14px;min-height:20px;white-space:pre-wrap}
 #out video{width:100%;border-radius:14px;margin-top:14px;border:1px solid var(--line)}
 .bar{height:3px;background:#1b2230;border-radius:3px;overflow:hidden;margin-top:14px;display:none}
 .chk{display:flex;align-items:center;gap:6px;color:var(--dim);font-size:13px;margin-left:4px}
 .chk input{accent-color:var(--accent)}
 .bar.on{display:block}
 .bar i{display:block;height:100%;width:35%;background:var(--accent);
   animation:slide 1.1s ease-in-out infinite}
 @keyframes slide{0%{transform:translateX(-100%)}100%{transform:translateX(320%)}}
</style></head><body><div class="wrap">
<h1>Motion Studio</h1>
<p class="sub">Describe the animation. One short clip comes back, ready to drop into your own video.</p>
<textarea id="brief" rows="3" placeholder="a line draws across the screen, then a dot travels along it, then the word API appears"></textarea>
<div class="row">
  <select id="model"><option value="">Default model</option></select>
  <select id="device"><option value="auto">Auto device</option><option value="gpu">GPU</option><option value="cpu">CPU</option></select>
  <select id="style">
    <option value="">Auto style</option><option value="dark">Dark</option>
    <option value="light">Light</option><option value="warm">Warm</option><option value="bold">Bold</option>
  </select>
  <input id="secs" type="number" min="4" max="60" value="6" style="width:96px"> seconds
  <button id="go">Plan &amp; Render</button>
  <button id="planOnly" class="ghost">Plan only</button>
  <label class="chk"><input id="alpha" type="checkbox"> transparent background</label>
</div>
<div class="bar" id="bar"><i></i></div>
<div id="scenes"></div>
<div id="log"></div>
<div id="out"></div>
<script>
let IR = null;
(async () => {
  try {
    const d = await (await fetch('/models')).json();
    const sel = document.getElementById('model');
    (d.models || []).forEach(m => {
      const o = document.createElement('option');
      o.value = m.name; o.textContent = m.name + '  (' + m.size_gb + ' GB)';
      sel.appendChild(o);
    });
  } catch (e) {}
})();
const log = m => document.getElementById('log').textContent = m;
const busy = on => {
  document.getElementById('go').disabled = on;
  document.getElementById('planOnly').disabled = on;
  document.getElementById('bar').className = on ? 'bar on' : 'bar';
};
const label = e => {
  if (e.type === 'text') return e.text || 'text';
  if (e.type === 'bullets') return 'bullets';
  if (e.type === 'icon') return e.name;
  if (e.type === 'bars') return 'bars x' + (e.items || []).length;
  return e.type;
};
const kind = e => (e.type === 'text' || e.type === 'bullets') ? 'chip txt'
                : e.type === 'icon' ? 'chip ico' : 'chip';
function draw(){
  const box = document.getElementById('scenes');
  box.innerHTML = '';
  IR.scenes.forEach((s, i) => {
    const chips = (s.elements || []).map(e =>
      '<span class="' + kind(e) + '">' + label(e) + '</span>').join('');
    const cam = (s.camera && s.camera.length)
      ? '<span class="chip cam">camera ' + (s.camera[s.camera.length-1].zoom || 1) + 'x</span>' : '';
    const d = document.createElement('div');
    d.className = 'card';
    d.innerHTML =
      '<div class="top"><h3>Scene ' + (i+1) + '</h3><h3>' + s.duration +
      's · ' + (s.transition || 'cut') + '</h3></div>' +
      '<div class="chips">' + chips + cam + '</div>' +
      '<details><summary>Edit JSON</summary>' +
      '<textarea data-i="' + i + '">' + JSON.stringify(s, null, 1) + '</textarea></details>';
    box.appendChild(d);
  });
  box.querySelectorAll('textarea').forEach(t => {
    t.onchange = () => {
      try { IR.scenes[+t.dataset.i] = JSON.parse(t.value); log('Scene updated.'); draw(); }
      catch(e){ log('Invalid JSON in this scene.'); }
    };
  });
}
async function doRender(){
  log('Rendering...');
  busy(true);
  const d = await (await fetch('/render', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({ir: IR, alpha: document.getElementById('alpha').checked})})).json();
  busy(false);
  if (d.error) return log(d.error);
  log('Rendered in ' + d.seconds + 's · ' + d.frames + ' frames');
  document.getElementById('out').innerHTML = d.alpha
    ? '<p class="sub">Transparent clip written to ' + d.path +
      ' (ProRes 4444 with alpha, ready to drop over footage).</p>'
    : '<video controls autoplay loop src="' + d.url + '"></video>' +
      '<p class="sub">' + d.path + '</p>';
  document.getElementById('out').scrollIntoView({behavior:'smooth', block:'nearest'});
}
async function doPlan(thenRender){
  const brief = document.getElementById('brief').value.trim();
  if (!brief) return log('Describe the animation first.');
  IR = null;
  document.getElementById('scenes').innerHTML = '';
  document.getElementById('out').innerHTML = '';
  log('Planning...');
  busy(true);
  const d = await (await fetch('/plan', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({brief, style: document.getElementById('style').value,
                          seconds: +document.getElementById('secs').value,
                          model: document.getElementById('model').value,
                          device: document.getElementById('device').value})})).json();
  if (d.error) { busy(false); return log(d.error); }
  IR = d.ir;
  const total = IR.scenes.reduce((a,s)=>a+s.duration,0).toFixed(1);
  log((d.note ? d.note + '\n' : '') + IR.scenes.length + ' scene · ' + total + ' seconds');
  draw();
  if (thenRender) await doRender(); else busy(false);
}
document.getElementById('go').onclick = () => doPlan(true);
document.getElementById('planOnly').onclick = () => doPlan(false);
document.getElementById('brief').addEventListener('keydown', e => {
  if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') doPlan(true);
});
</script></div></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if self.path == "/models":
            return self._send(200, json.dumps({"models": planmod.list_models()}, ensure_ascii=False))
        if self.path.startswith("/video/"):
            name = os.path.basename(self.path[len("/video/"):])
            p = os.path.join(OUT, name)
            if os.path.exists(p):
                with open(p, "rb") as f:
                    return self._send(200, f.read(), "video/mp4")
            return self._send(404, b"not found", "text/plain")
        return self._send(404, b"not found", "text/plain")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except ValueError:
            return self._send(400, json.dumps({"error": "bad json"}))
        try:
            if self.path == "/plan":
                brief = str(payload.get("brief") or "")
                if planmod.needs_clarification(brief):
                    return self._send(200, json.dumps({"error":
                        "That request is too thin. Tell me the subject, who it is for, exactly what the video should cover, and how many seconds."},
                        ensure_ascii=False))
                ir, note = planmod.plan(brief, payload.get("style") or None,
                                        payload.get("seconds"),
                                        model=(payload.get("model") or None),
                                        device=(payload.get("device") or "auto"))
                STATE["last"] = ir
                return self._send(200, json.dumps({"ir": ir, "note": note}, ensure_ascii=False))
            if self.path == "/render":
                ir = irmod.normalize(payload.get("ir") or {})
                if not ir["scenes"]:
                    return self._send(200, json.dumps({"error": "No scenes."}, ensure_ascii=False))
                os.makedirs(OUT, exist_ok=True)
                alpha = bool(payload.get("alpha"))
                if alpha:
                    for sc in ir["scenes"]:
                        sc["bg"] = {"kind": "none", "from": "#000000", "to": "#000000",
                                    "glow": 0.0, "grid": "none", "grid_alpha": 0.0,
                                    "vignette": 0.0}
                name = "video-" + time.strftime("%H%M%S") + (".mov" if alpha else ".mp4")
                t0 = time.time()
                path, frames = rendermod.render(ir, os.path.join(OUT, name), alpha=alpha)
                return self._send(200, json.dumps(
                    {"path": path, "url": "/video/" + name, "frames": frames,
                     "alpha": alpha,
                     "seconds": round(time.time() - t0, 1)}, ensure_ascii=False))
        except Exception:
            return self._send(500, json.dumps({"error": traceback.format_exc()[-600:]},
                                              ensure_ascii=False))
        return self._send(404, json.dumps({"error": "no route"}))

    def log_message(self, *a):
        pass


def main(port=8765):
    os.makedirs(OUT, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("Video Studio on http://127.0.0.1:%d" % port, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
