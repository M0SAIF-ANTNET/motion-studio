import os, sys, time
sys.path.insert(0, "/home/shon/Work/Tools/videogen")
from videogen import ir as irmod, render as rmod
raw = {"title": "motion demo", "scenes": [
 {"duration": 4, "background": "#0b0d12", "transition": "fade", "elements": [
   {"type": "circle", "x": 0.8, "y": 0.5, "w": 0.2, "h": 0.36, "color": "#1d4ed8",
    "anim": "scaleIn", "motion": "breathe", "motion_amp": 0.06},
   {"type": "text", "text": "Motion", "x": 0.35, "y": 0.45, "size": 96, "anim": "wipeUp"},
   {"type": "line", "x": 0.35, "y": 0.6, "w": 0.3, "color": "#7dd3fc", "anim": "slideRight",
    "delay": 0.5, "exit": "slideOutLeft", "exit_at": 3.0}]},
 {"duration": 4, "background": "#111827", "transition": "wipeLeft", "elements": [
   {"type": "text", "text": "مش مجرد شرائح", "x": 0.5, "y": 0.4, "size": 64, "anim": "fadeUp",
    "motion": "float", "motion_amp": 0.03},
   {"type": "circle", "x": 0.2, "y": 0.7, "w": 0.1, "h": 0.18, "color": "#22d3ee",
    "anim": "scaleIn", "motion": "orbit", "motion_amp": 0.08}]},
]}
ir = irmod.normalize(raw)
t0 = time.time()
p, n = rmod.render(ir, "/tmp/motion-demo.mp4")
print("frames", n, "secs", round(time.time()-t0,1), p)
