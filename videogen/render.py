# -*- coding: utf-8 -*-
"""Render a scene description to mp4.

The description becomes one HTML page whose animation is driven by a JS
function, renderAt(ms). Frames are captured through the DevTools protocol from
the Brave window that is already running, then joined with ffmpeg. No new
dependencies, and the result is frame-exact because nothing runs in real time.
"""
import base64
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import tempfile
import time

BROWSE = os.path.expanduser("~/.local/bin/roboos-browse")


CDP_PORT = 9223
PROFILE = os.path.expanduser("~/snap/brave/common/videogen-profile")


def _cdp_up():
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/json/version" % CDP_PORT, timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def ensure_browser():
    """A headless Brave of our own, so rendering never touches his browsing."""
    if _cdp_up():
        return True
    os.makedirs(PROFILE, exist_ok=True)
    subprocess.Popen(
        ["/snap/bin/brave", "--headless=new", "--no-first-run", "--no-default-browser-check",
         "--disable-gpu", "--remote-debugging-port=%d" % CDP_PORT,
         "--user-data-dir=%s" % PROFILE, "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(30):
        time.sleep(0.5)
        if _cdp_up():
            return True
    return False


def _browse_mod():
    os.environ["ROBOOS_CDP_PORT"] = str(CDP_PORT)
    spec = importlib.util.spec_from_loader(
        "rb", importlib.machinery.SourceFileLoader("rb", BROWSE))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


HTML = """<!doctype html>
<html><head><meta charset="utf-8">
<style>
  html,body{margin:0;padding:0;background:#000;overflow:hidden}
  #back{position:absolute;inset:0;background:#000}
  #stage{position:relative;width:__W__px;height:__H__px;overflow:hidden;
         font-family:'Noto Sans Arabic','DejaVu Sans',sans-serif}
  .scene{position:absolute;inset:0;display:none}
  .el{position:absolute;transform:translate(-50%,-50%);white-space:pre-wrap;
      line-height:1.2;opacity:0;letter-spacing:-0.01em}
  .bul{display:flex;gap:.5em;align-items:baseline}
  .p{position:absolute;width:3px;height:3px;border-radius:50%;
     background:currentColor;opacity:.5}
  .num{font-variant-numeric:tabular-nums}
  .fx-sweep{background:linear-gradient(100deg,transparent 35%,rgba(125,211,252,.35) 50%,
     transparent 65%);background-size:250% 100%;background-repeat:no-repeat}
  .w{opacity:0}
  .dot{position:absolute;left:0;top:0;border-radius:50%;
       transform:translate(-50%,-50%);opacity:0}
</style></head><body>
<div id="back"></div>
<div id="stage">__STAGE__</div>
<script>
const DATA = __DATA__;
const ease = p => p <= 0 ? 0 : p >= 1 ? 1 : 1 - Math.pow(1 - p, 3);
const easeOut = p => p <= 0 ? 0 : p >= 1 ? 1 : 1 - Math.pow(1 - p, 2.2);
function anchorTf(el){
  if (el.align === 'left') return 'translate(0,-50%)';
  if (el.align === 'right') return 'translate(-100%,-50%)';
  return 'translate(-50%,-50%)';
}
function easeName(p, name){
  p = Math.max(0, Math.min(1, p));
  if (name === 'linear') return p;
  if (name === 'in') return p * p * p;
  if (name === 'inout') return p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
  if (name === 'back'){
    const c1 = 1.9, c3 = c1 + 1;
    return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2);
  }
  return 1 - Math.pow(1 - p, 3);
}
function lerpKeys(keys, t, base){
  let a = keys[0], b = keys[0];
  if (t <= keys[0].t){ a = b = keys[0]; }
  else if (t >= keys[keys.length - 1].t){ a = b = keys[keys.length - 1]; }
  else {
    for (let i = 0; i < keys.length - 1; i++){
      if (t >= keys[i].t && t <= keys[i + 1].t){ a = keys[i]; b = keys[i + 1]; break; }
    }
  }
  const span = b.t - a.t;
  const e = span > 1e-4 ? easeName((t - a.t) / span, b.ease || 'out') : 1;
  const out = {};
  for (const k in base){
    const av = a[k] === undefined ? base[k] : a[k];
    const bv = b[k] === undefined ? base[k] : b[k];
    out[k] = av + (bv - av) * e;
  }
  return out;
}
function keyStyle(el, t){
  const k = lerpKeys(el.keys, t, {x: el.x, y: el.y, scale: 1, rotate: 0, opacity: 1});
  const dx = (k.x - el.x) * (DATA.width || 1280);
  const dy = (k.y - el.y) * (DATA.height || 720);
  const tf = anchorTf(el) + ' translate(' + dx + 'px,' + dy + 'px) scale(' + k.scale +
             ') rotate(' + k.rotate + 'deg)';
  return [tf, Math.max(0, Math.min(1, k.opacity))];
}
function camStyle(cam, t){
  if (!cam || !cam.length) return 'none';
  const k = lerpKeys(cam, t, {x: 0.5, y: 0.5, zoom: 1, rotate: 0});
  const z = Math.max(0.2, k.zoom);
  const lim = Math.max(0, (z - 1) / 2) * 100;
  const ox = Math.max(-lim, Math.min(lim, (0.5 - k.x) * 100 * z));
  const oy = Math.max(-lim, Math.min(lim, (0.5 - k.y) * 100 * z));
  return 'translate(' + ox + '%,' + oy + '%) scale(' + z + ') rotate(' + k.rotate + 'deg)';
}
function styleFor(el, p, t){
  if (el.keys && el.keys.length) return keyStyle(el, t);
  const a = el.anim, q = ease(p);
  let tf = anchorTf(el), op = q;
  if (a === 'fadeUp') tf += ' translateY(' + (1 - q) * 34 + 'px)';
  else if (a === 'scaleIn') tf += ' scale(' + (0.9 + 0.1 * q) + ')';
  else if (a === 'slideRight') tf += ' translateX(' + (1 - q) * -70 + 'px)';
  else if (a === 'slideLeft') tf += ' translateX(' + (1 - q) * 70 + 'px)';
  else if (a === 'wipeUp') { tf += ' translateY(' + (1 - q) * 20 + 'px)'; }
  else if (a === 'none') op = 1;
  // continuous motion, independent of the entrance
  const amp = (el.motion_amp || 0.02);
  const m = el.motion;
  if (m === 'float') tf += ' translateY(' + Math.sin(t * 1.7) * amp * 120 + 'px)';
  else if (m === 'breathe') tf += ' scale(' + (1 + Math.sin(t * 1.2) * amp) + ')';
  else if (m === 'pulse') tf += ' scale(' + (1 + Math.abs(Math.sin(t * 2.4)) * amp) + ')';
  else if (m === 'spin') tf += ' rotate(' + (t * (el.rotate || 40)) + 'deg)';
  else if (m === 'drift') tf += ' translateX(' + (Math.sin(t * 0.6) * amp * 200) + 'px)';
  else if (m === 'orbit') tf += ' translate(' + (Math.cos(t * 1.1) * amp * 200) + 'px,' +
                                   (Math.sin(t * 1.1) * amp * 200) + 'px)';
  if (el.rotate && m !== 'spin') tf += ' rotate(' + el.rotate + 'deg)';
  // exit
  if (el.exit && el.exit_at >= 0 && t >= el.exit_at){
    const e = easeOut((t - el.exit_at) / Math.max(0.15, el.dur));
    op = Math.min(op, 1 - e);
    if (el.exit === 'slideOutUp') tf += ' translateY(' + (-60 * e) + 'px)';
    if (el.exit === 'slideOutLeft') tf += ' translateX(' + (-90 * e) + 'px)';
    if (el.exit === 'scaleOut') tf += ' scale(' + (1 - 0.18 * e) + ')';
  }
  return [tf, op];
}
function sceneStyle(tr, local, dur){
  if (tr === 'fade') return {opacity: Math.min(1, local / 0.45)};
  if (tr === 'zoom') return {transform: 'scale(' + (1.06 - 0.06 * Math.min(1, local / 0.5)) + ')'};
  if (tr === 'wipeLeft') return {clipPath: 'inset(0 ' + (100 - Math.min(100, local / 0.5 * 100)) + '% 0 0)'};
  return {};
}
function extra(el, node, t){
  const p = Math.max(0, Math.min(1, (t - el.delay) / Math.max(0.05, el.dur)));
  const q = ease(p);
  const svg = node.querySelector('svg');
  if (el.type === 'path' || el.type === 'arrow'){
    if (!svg) return;
    const pa = svg.querySelector('path.draw');
    if (!pa) return;
    if (pa.__L === undefined) pa.__L = pa.getTotalLength();
    const L = pa.__L;
    pa.style.strokeDasharray = L;
    pa.style.strokeDashoffset = L * (1 - q);
    const head = svg.querySelector('polygon');
    if (head){
      const tip = pa.getPointAtLength(L * Math.max(0.001, q));
      const back = pa.getPointAtLength(Math.max(0, L * q - 1));
      const ang = Math.atan2(tip.y - back.y, tip.x - back.x) * 180 / Math.PI;
      head.setAttribute('transform', 'translate(' + tip.x + ',' + tip.y + ') rotate(' + ang + ')');
      head.style.opacity = q > 0.08 ? '1' : '0';
    }
  } else if (el.type === 'dot'){
    if (!svg) return;
    const pa = svg.querySelector('path');
    const dot = node.querySelector('.dot');
    if (!pa || !dot) return;
    if (pa.__L === undefined) pa.__L = pa.getTotalLength();
    const pt = pa.getPointAtLength(pa.__L * q);
    dot.style.left = pt.x + '%';
    dot.style.top = pt.y + '%';
    dot.style.opacity = '1';
  } else if (el.type === 'bars'){
    if (!svg) return;
    const rects = svg.querySelectorAll('rect.bar');
    for (let i = 0; i < rects.length; i++){
      const r = rects[i];
      const full = +r.dataset.full;
      const d = Math.max(0, Math.min(1, (p - i * 0.12) / 0.6));
      const h = full * d;
      r.setAttribute('height', h);
      r.setAttribute('y', 100 - h);
    }
  }
}
function extra2(el, node, t){
  if (el.type === 'counter'){
    const n = node.querySelector('.num');
    if (!n) return;
    const p = Math.max(0, Math.min(1, (t - (el.delay || 0)) / Math.max(0.2, el.dur || 1)));
    const q = easeName(p, 'out');
    const v = (+n.dataset.from) + ((+n.dataset.to) - (+n.dataset.from)) * q;
    n.textContent = Math.round(v) + n.dataset.suffix;
  } else if (el.type === 'ring'){
    const arc = node.querySelector('.arc');
    if (!arc) return;
    const p = Math.max(0, Math.min(1, (t - (el.delay || 0)) / Math.max(0.2, el.dur || 1)));
    const q = easeName(p, 'out');
    if (arc.__L === undefined) arc.__L = arc.getTotalLength();
    const L = arc.__L;
    arc.style.strokeDasharray = L;
    arc.style.strokeDashoffset = L * (1 - q * (node.dataset.value || 0.7));
  } else if (el.type === 'particles'){
    const ps = node.querySelectorAll('.p');
    for (let k = 0; k < ps.length; k++){
      const seed = (k * 9301 + 49297) % 233280 / 233280;
      const x = (seed * 100 + Math.sin(t * 0.35 + k) * 2.4) % 100;
      const y = ((k * 37) % 100) + Math.sin(t * 0.5 + k * 1.7) * 3.0;
      ps[k].style.left = x + '%';
      ps[k].style.top = ((y % 100) + 100) % 100 + '%';
      ps[k].style.opacity = String(0.15 + 0.35 * (0.5 + 0.5 * Math.sin(t * 0.8 + k)));
    }
  }
}

function extra3(el, node, t){
  if (el.type === 'morph'){
    const poly = node.querySelector('.morph');
    if (!poly) return;
    const a = JSON.parse(poly.dataset.a || '[]');
    const b = JSON.parse(poly.dataset.b || '[]');
    const p = Math.max(0, Math.min(1, (t - (el.delay || 0)) / Math.max(0.2, el.dur || 1)));
    const q = easeName(p, 'inout');
    let out = '';
    for (let i = 0; i < a.length; i++){
      const x = a[i][0] + (b[i][0] - a[i][0]) * q;
      const y = a[i][1] + (b[i][1] - a[i][1]) * q;
      out += x.toFixed(2) + ',' + y.toFixed(2) + ' ';
    }
    poly.setAttribute('points', out);
  } else if (el.effect === 'typewriter'){
    const full = node.dataset.full || (node.dataset.full = node.textContent);
    const p = Math.max(0, Math.min(1, (t - (el.delay || 0)) / Math.max(0.2, el.dur || 1)));
    node.textContent = full.slice(0, Math.round(full.length * p));
  } else if (el.effect === 'words'){
    const ws = node.querySelectorAll('.w');
    for (let i = 0; i < ws.length; i++){
      const p = Math.max(0, Math.min(1, (t - (el.delay || 0) - i * 0.18) / 0.35));
      ws[i].style.opacity = String(easeName(p, 'out'));
    }
  } else if (el.effect === 'sweep'){
    const p = Math.max(0, Math.min(1, (t - (el.delay || 0)) / Math.max(0.4, el.dur || 1)));
    node.style.backgroundPosition = (120 - 120 * p) + '% 0';
  }
}

function renderAt(ms){
  const t = ms / 1000;
  let acc = 0;
  for (let i = 0; i < DATA.scenes.length; i++){
    const sc = DATA.scenes[i];
    const node = document.getElementById('sc' + i);
    const local = t - acc;
    const active = local >= 0 && local < sc.duration;
    node.style.display = active ? 'block' : 'none';
    const bgk = (sc.bg && sc.bg.kind) || 'radial';
    document.getElementById('back').style.background = (bgk === 'none') ? 'transparent' : sc.background;
    if (!active){ acc += sc.duration; continue; }
    const st = sceneStyle(sc.transition || 'cut', local, sc.duration);
    node.style.opacity = st.opacity === undefined ? '1' : String(st.opacity);
    node.style.transform = (st.transform || '') + ' ' + camStyle(sc.camera, local);
    node.style.clipPath = st.clipPath || 'none';
    const els = node.querySelectorAll('.el');
    for (let k = 0; k < els.length; k++){
      const el = sc.elements[k];
      const p = (local - el.delay) / Math.max(0.05, el.dur);
      const [tf, op] = styleFor(el, p, local);
      els[k].style.transform = tf;
      extra(el, els[k], local);
      extra2(el, els[k], local);
      extra3(el, els[k], local);
      els[k].style.opacity = String(op);
    }
    acc += sc.duration;
  }
}
window.renderAt = renderAt;
renderAt(0);
</script></body></html>
"""


ICON_SVG = {
    "cloud": '<path d="M7 18h10a4 4 0 0 0 .6-8 6 6 0 0 0-11.4 1.6A3.2 3.2 0 0 0 7 18z"/>',
    "database": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/>'
                '<path d="M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/>',
    "server": '<rect x="4" y="4" width="16" height="6" rx="1.5"/>'
              '<rect x="4" y="14" width="16" height="6" rx="1.5"/><path d="M8 7h.01M8 17h.01"/>',
    "user": '<circle cx="12" cy="8" r="3.6"/><path d="M4.8 20a7.2 7.2 0 0 1 14.4 0"/>',
    "lock": '<rect x="5" y="10" width="14" height="10" rx="2.5"/>'
            '<path d="M8.5 10V7.2a3.5 3.5 0 0 1 7 0V10"/>',
    "check": '<path d="M4.5 12.5l4.8 4.8L19.5 7"/>',
    "chart": '<path d="M4 20V4"/><path d="M4 20h16"/><rect x="7" y="12" width="3" height="5" rx="1"/>'
             '<rect x="12" y="8" width="3" height="9" rx="1"/><rect x="17" y="5" width="3" height="12" rx="1"/>',
    "bolt": '<path d="M13 3L5 14h6l-1 7 9-12h-6l0-6z"/>',
    "globe": '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17"/>'
             '<path d="M12 3.5c2.6 2.3 4 5.3 4 8.5s-1.4 6.2-4 8.5c-2.6-2.3-4-5.3-4-8.5s1.4-6.2 4-8.5z"/>',
    "mail": '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M3.5 7.5L12 13l8.5-5.5"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    "play": '<path d="M8 5.5l11 6.5-11 6.5z"/>',
    "code": '<path d="M9 7l-5 5 5 5"/><path d="M15 7l5 5-5 5"/>',
    "gear": '<circle cx="12" cy="12" r="3.4"/>'
            '<path d="M12 3.5v2.6M12 17.9v2.6M3.5 12h2.6M17.9 12h2.6'
            'M6 6l1.9 1.9M16.1 16.1L18 18M18 6l-1.9 1.9M7.9 16.1L6 18"/>',
    "wifi": '<path d="M4 9a12 12 0 0 1 16 0"/><path d="M7 12.5a8 8 0 0 1 10 0"/>'
            '<path d="M10 16a4 4 0 0 1 4 0"/><circle cx="12" cy="19.4" r="0.6"/>',
    "card": '<rect x="3" y="6" width="18" height="12" rx="2.5"/><path d="M3 10h18"/>'
            '<path d="M7 15h4"/>',
    "dollar": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7v10"/>'
              '<path d="M14.5 9.2a2.8 2.8 0 0 0-2.5-1.2c-1.4 0-2.4.8-2.4 2s1 1.8 2.4 2.1 '
              'c1.5.3 2.6 1 2.6 2.2 0 1.2-1.1 2-2.6 2a3 3 0 0 1-2.7-1.3"/>',
    "cart": '<circle cx="9" cy="19" r="1.4"/><circle cx="17" cy="19" r="1.4"/>'
            '<path d="M3 4h2l2.6 10h10.2L20 7H6"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3.2 2"/>',
    "star": '<path d="M12 3.6l2.6 5.4 5.9.8-4.3 4.1 1 5.9-5.2-2.9-5.2 2.9 1-5.9L3.5 9.8l5.9-.8z"/>',
    "box": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5"/>'
           '<path d="M12 12v9"/>',
    "bug": '<rect x="7" y="8" width="10" height="11" rx="5"/><path d="M9 8V6.5a3 3 0 0 1 6 0V8"/>'
           '<path d="M3.5 11H7M17 11h3.5M3.5 16H7M17 16h3.5"/>',
    "square": '<rect x="5" y="5" width="14" height="14" rx="2"/>',
    "circle": '<circle cx="12" cy="12" r="7.5"/>',
    "arrowup": '<path d="M12 20V5"/><path d="M6 11l6-6 6 6"/>',
    "heart": '<path d="M12 20s-7-4.3-7-9a4 4 0 0 1 7-2.6A4 4 0 0 1 19 11c0 4.7-7 9-7 9z"/>',
    "car": '<path d="M4 16.5h16"/><path d="M5.5 16.5V13l2-4h9l2 4v3.5"/>'
           '<circle cx="8" cy="17.5" r="1.6"/><circle cx="16" cy="17.5" r="1.6"/>',
    "flag": '<path d="M6 3v18"/><path d="M6 4h11l-1.8 4L17 12H6z"/>',
    "phone": '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M10.5 19h3"/>',
}


def _rgb(h):
    h = str(h).lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, IndexError):
        return (255, 255, 255)


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(c)))) for c in rgb)


def _mix(a, b, t):
    ca, cb = _rgb(a), _rgb(b)
    return _hex(tuple(ca[i] + (cb[i] - ca[i]) * t for i in range(3)))


def _lighten(c, t):
    return _mix(c, "#ffffff", t)


def _darken(c, t):
    return _mix(c, "#000000", t)


def _alpha(c, a):
    r, g, b = _rgb(c)
    return "rgba(%d,%d,%d,%.2f)" % (r, g, b, a)



MORPH_N = 48
import math as _math


def _shape_points(name, n=MORPH_N):
    pts = []
    for i in range(n):
        a = 2 * _math.pi * i / n - _math.pi / 2
        if name == "circle":
            r = 1.0
        elif name == "square":
            # point on a square of half-size 1, sampled by angle
            ca, sa = abs(_math.cos(a)), abs(_math.sin(a))
            r = 1.0 / max(ca, sa)
        elif name == "triangle":
            k = 3
            seg = (i * k / n) % 1.0
            ang = 2 * _math.pi * (int(i * k / n) / k) - _math.pi / 2
            nxt = ang + 2 * _math.pi / k
            p0 = (_math.cos(ang), _math.sin(ang))
            p1 = (_math.cos(nxt), _math.sin(nxt))
            x = p0[0] + (p1[0] - p0[0]) * seg
            y = p0[1] + (p1[1] - p0[1]) * seg
            pts.append((50 + 44 * x, 50 + 44 * y))
            continue
        elif name == "star":
            k = 5
            ang = 2 * _math.pi * i / n - _math.pi / 2
            wob = 0.62 + 0.38 * _math.cos(k * (ang + _math.pi / 2))
            r = wob
        elif name == "hexagon":
            k = 6
            seg = (i * k / n) % 1.0
            ang = 2 * _math.pi * (int(i * k / n) / k) - _math.pi / 2
            nxt = ang + 2 * _math.pi / k
            p0 = (_math.cos(ang), _math.sin(ang))
            p1 = (_math.cos(nxt), _math.sin(nxt))
            x = p0[0] + (p1[0] - p0[0]) * seg
            y = p0[1] + (p1[1] - p0[1]) * seg
            pts.append((50 + 44 * x, 50 + 44 * y))
            continue
        elif name == "diamond":
            ca, sa = abs(_math.cos(a)), abs(_math.sin(a))
            r = 1.0 / max(ca, sa)
        else:
            r = 1.0
        pts.append((50 + 44 * r * _math.cos(a), 50 + 44 * r * _math.sin(a)))
    return [[round(x, 2), round(y, 2)] for x, y in pts]


SHAPE_POINTS = {n: _shape_points(n) for n in ("circle", "square", "triangle", "star",
                                             "hexagon", "diamond")}


def _bg_css(bg):
    """Layer a scene background: base, glow, grid, vignette."""
    if not bg:
        return "background:#0b0d12"
    kind = bg.get("kind", "radial")
    if kind == "none":
        return "background:transparent"
    a, b = bg.get("from", "#0b0d12"), bg.get("to", "#070b14")
    if kind == "solid":
        base = "linear-gradient(0deg,%s,%s)" % (a, a)
    elif kind == "gradient":
        base = "linear-gradient(%gdeg,%s,%s)" % (bg.get("angle", 160), a, b)
    else:
        base = "radial-gradient(150%% 150%% at 22%% 12%%, %s, %s 88%%)" % (a, b)
    layers = [base]
    glow = float(bg.get("glow") or 0)
    if glow > 0:
        layers.append("radial-gradient(60%% 60%% at 26%% 16%%, %s, transparent 65%%)"
                      % _alpha("#ffffff", 0.05 + 0.10 * glow))
    grid = bg.get("grid", "dots")
    ga = float(bg.get("grid_alpha") or 0)
    if grid == "dots" and ga > 0:
        layers.append("radial-gradient(%s 1.6px, transparent 1.6px)" % _alpha("#ffffff", ga))
    elif grid == "lines" and ga > 0:
        layers.append("linear-gradient(%s 1px, transparent 1px)" % _alpha("#ffffff", ga * 0.9))
        layers.append("linear-gradient(90deg, %s 1px, transparent 1px)" % _alpha("#ffffff", ga * 0.9))
    vig = float(bg.get("vignette") or 0)
    if vig > 0:
        layers.append("radial-gradient(115%% 115%% at 50%% 50%%, transparent 52%%, %s 100%%)"
                      % _alpha("#000000", vig))
    sizes = ["100% 100%", "100% 100%"]
    if grid == "dots" and ga > 0:
        sizes.append("34px 34px")
    elif grid == "lines" and ga > 0:
        sizes += ["34px 34px", "34px 34px"]
    sizes.append("100% 100%")
    # CSS paints the first background-image on top, so the base goes last.
    return ("background:%s;background-image:%s;background-size:%s"
            % (a, ",".join(reversed(layers)), ",".join(reversed(sizes))))



def _stage_html(ir):
    parts = []
    for i, sc in enumerate(ir["scenes"]):
        els = []
        for e in sc["elements"]:
            common = ("left:%.4f%%;top:%.4f%%;color:%s;font-size:%dpx;font-weight:%s;"
                      "text-align:%s;" % (e["x"] * 100, e["y"] * 100, e["color"],
                                          e["size"], e["weight"], e["align"]))
            if e["type"] in ("text", "bullets"):
                common += "width:84%;"
            if e["type"] == "bullets":
                items = "".join(
                    '<div class="bul"><span style="color:%s">•</span><span>%s</span></div>'
                    % (e["color"], _esc(x)) for x in (e["items"] or []))
                els.append('<div class="el" style="%s">%s</div>' % (common, items))
            elif e["type"] in ("rect", "circle"):
                shape = ("border-radius:50%;" if e["type"] == "circle"
                         else "border-radius:16px;")
                fill = ("linear-gradient(155deg,%s,%s)"
                        % (_lighten(e["color"], 0.28), _darken(e["color"], 0.12)))
                els.append('<div class="el" style="%s;width:%.1f%%;height:%.1f%%;'
                           'background:%s;%s;box-shadow:0 18px 50px %s"></div>'
                           % (common, e["w"] * 100, e["h"] * 100, fill, shape,
                              _alpha(_darken(e["color"], 0.5), 0.55)))
            elif e["type"] == "line":
                els.append('<div class="el" style="%s;width:%.1f%%;height:4px;'
                           'background:%s;border-radius:2px"></div>'
                           % (common, e["w"] * 100, e["color"]))
            elif e["type"] == "counter":
                st = ("left:%.4f%%;top:%.4f%%;width:%.1f%%;height:%.1f%%;color:%s;"
                      "font-size:%dpx;font-weight:%s;text-align:center;"
                      % (e["x"] * 100, e["y"] * 100, e["w"] * 100, e["h"] * 100,
                         e["color"], e["size"], e["weight"]))
                inner = ('<div class="num" data-from="%.4f" data-to="%.4f" data-suffix="%s">'
                         '%d%s</div>' % (e["from"], e["to"], _esc(e["suffix"]),
                                         int(round(e["from"])), _esc(e["suffix"])))
                els.append('<div class="el" style="%s">%s</div>' % (st, inner))
            elif e["type"] == "ring":
                st = ("left:%.4f%%;top:%.4f%%;width:%.1f%%;height:%.1f%%;color:%s;"
                      % (e["x"] * 100, e["y"] * 100, e["w"] * 100, e["h"] * 100, e["color"]))
                inner = ('<svg viewBox="0 0 100 100" style="width:100%%;height:100%%;'
                         'transform:rotate(-90deg)">'
                         '<circle cx="50" cy="50" r="44" fill="none" stroke="%s" '
                         'stroke-opacity="0.22" stroke-width="%.1f"/>'
                         '<circle class="arc" cx="50" cy="50" r="44" fill="none" stroke="%s" '
                         'stroke-width="%.1f" stroke-linecap="round"/></svg>'
                         % (e["color"], e["stroke"], e["color"], e["stroke"]))
                els.append('<div class="el" style="%s" data-value="%.4f">%s</div>'
                           % (st, e["value"], inner))
            elif e["type"] == "particles":
                st = ("left:%.4f%%;top:%.4f%%;width:%.1f%%;height:%.1f%%;color:%s;"
                      % (e["x"] * 100, e["y"] * 100, e["w"] * 100, e["h"] * 100, e["color"]))
                dots = "".join('<i class="p" data-i="%d"></i>' % k for k in range(e["count"]))
                els.append('<div class="el" style="%s">%s</div>' % (st, dots))
            elif e["type"] == "morph":
                st = ("left:%.4f%%;top:%.4f%%;width:%.1f%%;height:%.1f%%;color:%s;"
                      % (e["x"] * 100, e["y"] * 100, e["w"] * 100, e["h"] * 100, e["color"]))
                a_pts = SHAPE_POINTS.get(e["shape"], SHAPE_POINTS["circle"])
                b_pts = SHAPE_POINTS.get(e["shape_to"], SHAPE_POINTS["square"])
                inner = ('<svg viewBox="0 0 100 100" preserveAspectRatio="none" '
                         'style="width:100%%;height:100%%;overflow:visible">'
                         '<polygon class="morph" data-a=\'%s\' data-b=\'%s\' '
                         'points="" fill="%s" style="filter:drop-shadow(0 10px 30px %s)"/></svg>'
                         % (json.dumps(a_pts), json.dumps(b_pts), e["color"],
                            _alpha(_darken(e["color"], 0.5), 0.5)))
                els.append('<div class="el" style="%s">%s</div>' % (st, inner))
            elif e["type"] == "icon":
                st = ("left:%.4f%%;top:%.4f%%;width:%.1f%%;height:%.1f%%;color:%s;"
                      % (e["x"] * 100, e["y"] * 100, e["w"] * 100, e["h"] * 100, e["color"]))
                inner = ('<svg viewBox="0 0 24 24" fill="none" stroke="%s" stroke-width="1.7" '
                         'stroke-linecap="round" stroke-linejoin="round" '
                         'style="width:100%%;height:100%%;filter:drop-shadow(0 0 8px %s)">%s</svg>'
                         % (e["color"], _alpha(e["color"], 0.45),
                            ICON_SVG.get(e["name"], ICON_SVG["cloud"])))
                els.append('<div class="el" style="%s">%s</div>' % (st, inner))
            elif e["type"] in ("path", "arrow", "dot", "bars"):
                u = 100.0 / max(1, ir["width"])
                sw = max(0.2, e["stroke"] * u)
                st = ("left:%.4f%%;top:%.4f%%;width:%.1f%%;height:%.1f%%;color:%s;"
                      % (e["x"] * 100, e["y"] * 100, e["w"] * 100, e["h"] * 100, e["color"]))
                svg_open = ('<svg viewBox="0 0 100 100" preserveAspectRatio="none" '
                            'style="width:100%;height:100%;overflow:visible">')
                if e["type"] in ("path", "arrow"):
                    hs = max(1.5, sw * 3.2)
                    head = ('<polygon points="0,%.2f %.2f,0 0,%.2f" fill="%s" style="opacity:0"/>'
                            % (-hs, hs * 2.0, hs, e["color"])) if e["type"] == "arrow" else ""
                    inner = (svg_open + '<path class="draw" d="%s" fill="none" stroke="%s" '
                             'stroke-width="%.2f" stroke-linecap="round" stroke-linejoin="round" '
                             'style="filter:drop-shadow(0 0 6px %s)"/>%s</svg>'
                             % (_esc(e["d"]), e["color"], sw, _alpha(e["color"], 0.55), head))
                elif e["type"] == "dot":
                    inner = (svg_open + '<path d="%s" fill="none" stroke="%s" stroke-opacity="0.18" '
                             'stroke-width="%.2f"/></svg>'
                             '<div class="dot" style="width:%dpx;height:%dpx;background:%s"></div>'
                             % (_esc(e["d"]), e["color"], sw * 0.6, e["size"], e["size"], e["color"]))
                else:
                    vals = e["items"] or [0.5]
                    n = len(vals)
                    bw = 78.0 / n
                    rects = "".join(
                        '<rect class="bar" data-full="%.1f" x="%.1f" y="100" width="%.1f" '
                        'height="0" fill="%s" rx="1.5"/>'
                        % (v * 92.0, 6 + i * bw, bw * 0.60, e["color"])
                        for i, v in enumerate(vals))
                    inner = svg_open + rects + "</svg>"
                els.append('<div class="el" style="%s">%s</div>' % (st, inner))
            else:
                txt = _esc(e["text"])
                if e.get("effect") == "words":
                    words = "".join('<span class="w">%s</span> ' % w for w in txt.split())
                    txt = words
                els.append('<div class="el%s" style="%s" data-effect="%s">%s</div>'
                           % (" fx-" + e["effect"] if e.get("effect") else "",
                              common, e.get("effect") or "", txt))
        parts.append('<div class="scene" id="sc%d" style="%s">%s</div>'
                     % (i, _bg_css(sc.get("bg")), "".join(els)))
    return "".join(parts)


def _esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def build_html(ir, alpha=False):
    page = HTML
    if alpha:
        page = page.replace("html,body{margin:0;padding:0;background:#000;overflow:hidden}",
                            "html,body{margin:0;padding:0;background:transparent;overflow:hidden}")
    return (page.replace("__W__", str(ir["width"]))
                .replace("__H__", str(ir["height"]))
                .replace("__STAGE__", _stage_html(ir))
                .replace("__DATA__", json.dumps({"scenes": ir["scenes"], "width": ir["width"],
                                               "height": ir["height"]}, ensure_ascii=False)))


def _capture(ir, frames_dir, progress=None, alpha=False):
    if not ensure_browser():
        raise RuntimeError("could not start the headless browser")
    rb = _browse_mod()
    path = os.path.expanduser("~/snap/brave/common/videogen.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(build_html(ir, alpha=alpha))
    rb.new_tab("file://" + path)
    time.sleep(1.2)
    ws = rb.WS(rb.page_ws())
    ws.call("Page.enable")
    ws.call("Runtime.enable")
    ws.call("Emulation.setDeviceMetricsOverride",
            {"width": ir["width"], "height": ir["height"],
             "deviceScaleFactor": 1, "mobile": False})
    if alpha:
        # Chromium keeps painting a page background unless it is told the
        # default is transparent, even with omitBackground on the screenshot.
        try:
            ws.call("Emulation.setDefaultBackgroundColorOverride",
                    {"color": {"r": 0, "g": 0, "b": 0, "a": 0}})
        except Exception:
            pass
    fps = ir["fps"]
    total = int(round(sum(s["duration"] for s in ir["scenes"]) * fps))
    for n in range(total):
        ms = int(n * 1000.0 / fps)
        ws.call("Runtime.evaluate", {"expression": "renderAt(%d)" % ms})
        shot_args = {"format": "png"}
        if alpha:
            shot_args["omitBackground"] = True
        shot = ws.call("Page.captureScreenshot", shot_args)
        data = shot.get("data")
        if not data:
            continue
        with open(os.path.join(frames_dir, "f%05d.png" % n), "wb") as f:
            f.write(base64.b64decode(data))
        if progress and n % 30 == 0:
            progress(n, total)
    rb.close_tab()
    return total


def render(ir, out_path, progress=None, alpha=None):
    """alpha defaults to True for .webm/.mov output, False for .mp4."""
    if alpha is None:
        alpha = str(out_path).lower().endswith((".webm", ".mov"))
    frames_dir = tempfile.mkdtemp(prefix="vg-frames-")
    total = _capture(ir, frames_dir, progress, alpha=alpha)
    if str(out_path).lower().endswith(".webm"):
        codec = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "30"]
    elif str(out_path).lower().endswith(".mov"):
        codec = ["-c:v", "prores_ks", "-pix_fmt", "yuva444p10le", "-profile:v", "4444"]
    else:
        codec = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20"]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(ir["fps"]),
           "-i", os.path.join(frames_dir, "f%05d.png")] + codec + [out_path]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + (r.stderr or "")[-400:])
    return out_path, total
