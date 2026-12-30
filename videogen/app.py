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

PAGE = """<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8">
<title>Video Studio</title>
<style>
 body{font-family:'Noto Sans Arabic',system-ui,sans-serif;margin:0;background:#0f1117;color:#e8eef7}
 .wrap{max-width:1000px;margin:0 auto;padding:24px}
 h1{font-size:22px;margin:0 0 4px}
 p.sub{color:#93a4bd;margin:0 0 20px;font-size:14px}
 textarea{width:100%;min-height:96px;background:#161a23;color:#e8eef7;border:1px solid #263043;
   border-radius:10px;padding:12px;font-size:15px;font-family:inherit}
 .row{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0}
 select,input{background:#161a23;color:#e8eef7;border:1px solid #263043;border-radius:8px;padding:9px}
 button{background:#2563eb;color:#fff;border:0;border-radius:8px;padding:11px 18px;font-size:15px;cursor:pointer}
 button.ghost{background:#1f2735}
 button:disabled{opacity:.5;cursor:default}
 .card{background:#161a23;border:1px solid #263043;border-radius:10px;padding:12px;margin:10px 0}
 .card h3{margin:0 0 8px;font-size:14px;color:#93a4bd}
 .card textarea{min-height:120px;font-family:ui-monospace,monospace;font-size:12px;direction:ltr;text-align:left}
 #log{color:#93a4bd;font-size:13px;white-space:pre-wrap;margin-top:12px}
 video{width:100%;border-radius:10px;margin-top:12px}
</style></head><body><div class="wrap">
<h1>Video Studio</h1>
<p class="sub">Describe the animation you want. It comes back as one short clip you can drop into your own video.</p>
<textarea id="brief" placeholder="e.g. a line draws across the screen, then a dot travels along it, then the word API appears"></textarea>
<div class="row">
  <select id="model"><option value="">Default model</option></select>
  <select id="device"><option value="auto">Auto</option><option value="gpu">GPU</option><option value="cpu">CPU</option></select>
  <select id="style">
    <option value="">Auto style</option><option value="dark">Dark</option>
    <option value="light">Light</option><option value="warm">Warm</option><option value="bold">Bold</option>
  </select>
  <input id="secs" type="number" min="5" max="180" value="6" style="width:110px"> seconds
  <button id="go">Plan</button>
  <button id="render" class="ghost" disabled>Render</button>
</div>
<div id="scenes"></div>
<div id="log"></div>
<div id="out"></div>
<script>
let IR = null;
(async () => {
  try {
    const r = await fetch('/models');
    const d = await r.json();
    const sel = document.getElementById('model');
    (d.models || []).forEach(m => {
      const o = document.createElement('option');
      o.value = m.name;
      o.textContent = m.name + '  (' + m.size_gb + ' GB)';
      sel.appendChild(o);
    });
  } catch (e) {}
})();
const log = m => document.getElementById('log').textContent = m;
document.getElementById('go').onclick = async () => {
  const brief = document.getElementById('brief').value.trim();
  if (!brief) return log('Write the idea first.');
  log('Planning...');
  const r = await fetch('/plan', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({brief, style: document.getElementById('style').value,
                          seconds: +document.getElementById('secs').value,
                          model: document.getElementById('model').value,
                          device: document.getElementById('device').value})});
  const d = await r.json();
  if (d.error) return log(d.error);
  IR = d.ir;
  log((d.note ? d.note + '\\n' : '') + 'Scenes: ' + IR.scenes.length +
      ' · Duration: ' + IR.scenes.reduce((a,s)=>a+s.duration,0).toFixed(1) + ' seconds');
  draw();
  document.getElementById('render').disabled = false;
};
function draw(){
  const box = document.getElementById('scenes');
  box.innerHTML = '';
  IR.scenes.forEach((s, i) => {
    const d = document.createElement('div');
    d.className = 'card';
    d.innerHTML = '<h3>Scene ' + (i+1) + ' · ' + s.duration + ' seconds</h3>' +
      '<textarea data-i="' + i + '">' + JSON.stringify(s, null, 1) + '</textarea>';
    box.appendChild(d);
  });
  box.querySelectorAll('textarea').forEach(t => {
    t.onchange = () => {
      try { IR.scenes[+t.dataset.i] = JSON.parse(t.value); log('Updated.'); }
      catch(e){ log('Invalid JSON in this scene.'); }
    };
  });
}
document.getElementById('render').onclick = async () => {
  log('Rendering...');
  document.getElementById('render').disabled = true;
  const r = await fetch('/render', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({ir: IR})});
  const d = await r.json();
  document.getElementById('render').disabled = false;
  if (d.error) return log(d.error);
  log('Done in ' + d.seconds + ' seconds · ' + d.frames + ' frames');
  document.getElementById('out').innerHTML =
    '<video controls src="' + d.url + '"></video><p class="sub">' + d.path + '</p>';
};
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
                name = "video-" + time.strftime("%H%M%S") + ".mp4"
                t0 = time.time()
                path, frames = rendermod.render(ir, os.path.join(OUT, name))
                return self._send(200, json.dumps(
                    {"path": path, "url": "/video/" + name, "frames": frames,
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
