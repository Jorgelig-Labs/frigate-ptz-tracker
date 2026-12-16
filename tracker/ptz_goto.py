#!/usr/bin/env python3
"""ptz_goto: fine closed-loop move of one camera to (pan, tilt): pauses the tracker for that camera, uses shortened
steps (scale) for the last degrees, reads the pose after every step, sends stop at the end, removes the pause.
usage: ptz_goto.py CAM (PAN TILT | NAME | list) [TOL] [--keep-pause]
  NAME: home, privacidad, home_<schedule>, or a waypoint name from tracker.json
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ptz_backends import XiaomiMissBackend

args = [x for x in sys.argv[1:] if not x.startswith("--")]
KEEP = "--keep-pause" in sys.argv
CAM = args[0]
cfg = {c["name"]: c for c in json.load(open(os.environ.get("TRACKER_CONFIG", "/config/tracker.json")))["cameras"]}[CAM]


def named_poses(c):
    """home / privacidad / every waypoint name -> (pan, tilt)."""
    out = {"home": tuple(c.get("geofence", {}).get("home") or ())}
    if c.get("privacy_pose"):
        out["privacidad"] = tuple(c["privacy_pose"])
    for s in c.get("schedule") or []:
        if s.get("home"):
            out["home_" + s["name"]] = tuple(s["home"])
    for w in c.get("waypoints") or []:
        out[w["name"]] = tuple(w["pose"])
    return {k: v for k, v in out.items() if v}


if args[1] in ("list", "lista"):
    print(json.dumps(named_poses(cfg))); sys.exit(0)
try:
    TA, TE = float(args[1]), float(args[2])
    rest = args[3:]
except ValueError:
    TA, TE = named_poses(cfg)[args[1]]
    rest = args[2:]
TOL = float(rest[0]) if rest else 2.0
SP, ST = float(cfg.get("step_pan", 4)), float(cfg.get("step_tilt", 13))
LEFT_UP = cfg.get("left_increases_angle", True)
UP_UP = cfg.get("up_increases_elevation", True)
pause = os.path.join(os.environ.get("DATA_DIR", "/data"), f"PAUSE.{CAM}")
had_pause = os.path.exists(pause)
open(pause, "a").close()
time.sleep(3)
b = XiaomiMissBackend(os.environ.get("GO2RTC_API", "http://127.0.0.1:1984"))


def mv(d, scale=1.0):
    r = b.step(CAM, d, scale)
    print(json.dumps({"dir": d, "scale": round(scale, 2), "before": r.before, "after": r.after,
                      "limit": r.limit, "err": r.error}), flush=True)
    return r


try:
    pose = mv("left", 0.27).after       # minimal nudge to read the pose, then undo it
    pose = mv("right", 0.27).after or pose
    print("pose_inicial", pose, flush=True)
    for _ in range(25):
        if pose is None:
            print("SIN_POSE"); sys.exit(3)
        a, e = pose
        da, de = TA - a, TE - e
        if abs(da) <= TOL and abs(de) <= TOL:
            break
        if abs(de) > TOL:
            d = ("up" if de > 0 else "down") if UP_UP else ("down" if de > 0 else "up")
            sc = min(1.0, max(0.27, abs(de) / ST))
        else:
            d = ("left" if da > 0 else "right") if LEFT_UP else ("right" if da > 0 else "left")
            sc = min(1.0, max(0.27, abs(da) / SP))
        r = mv(d, sc)
        if r.after is None:
            print("sin lectura / limite"); break
        pose = r.after
    print("pose_final", pose, flush=True)
finally:
    b.stop(CAM)
    if not KEEP and not had_pause:
        os.remove(pause)
    print("pausa", "conservada" if (KEEP or had_pause) else "retirada", flush=True)
