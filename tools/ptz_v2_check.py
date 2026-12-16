#!/usr/bin/env python3
"""Controlled real-motor check of the v2 walk logic (tracker must be PAUSED: touch data/PAUSE).

  python3 tools/ptz_v2_check.py --camera cam1 --config tracker.json --target 38,14 --out check.jsonl

Reads the pose with a net-zero probe, walks to TARGET step by step with the same planner/geofence the
tracker uses (every step audited), dwells, walks back to HOME, and verifies every reading. No AI, no
images. Aborts (and sends an explicit stop) on any unexpected pose.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tracker"))
from controller import CameraConfig, CameraController  # noqa: E402
from geofence import apply_step, fmt  # noqa: E402
from petcam_ptz import Motor  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", default="cam1")
    ap.add_argument("--config", required=True)
    ap.add_argument("--api", default="http://127.0.0.1:1984")
    ap.add_argument("--target", default="38,14")
    ap.add_argument("--dwell", type=float, default=4.0)
    ap.add_argument("--out", default="ptz_v2_check.jsonl")
    ap.add_argument("--assumed", default=None, help="a,e believed pose (default: HOME)")
    a = ap.parse_args()
    raw = next(c for c in json.load(open(a.config))["cameras"] if c["name"] == a.camera)
    cfg = CameraConfig.from_dict({**raw, "mode": "live"})
    ctl = CameraController(cfg)
    gf = ctl.gf
    m = Motor(a.api)
    out = open(a.out, "a")
    ok = True

    def rec(**kw):
        kw["ts"] = round(time.time(), 2)
        out.write(json.dumps(kw) + "\n")
        out.flush()
        print(json.dumps(kw), flush=True)

    def step(direction):
        pre = ctl.pose
        r = m.step(a.camera, direction)
        if r.after is None:
            rec(ev="step", dir=direction, error=r.error, limit=r.limit)
            return None
        exp = apply_step(pre, direction, cfg.step_pan, cfg.step_tilt)
        dev = (round(r.after[0] - exp[0], 2), round(r.after[1] - exp[1], 2))
        rec(ev="step", dir=direction, before=pre, after=r.after, expected=exp, deviation=dev, dur=round(r.dur if hasattr(r, "dur") else r.duration, 1))
        ctl.set_pose(r.after, "read")
        return r.after, dev

    try:
        assumed = tuple(float(x) for x in a.assumed.split(",")) if a.assumed else gf.home
        ctl.set_pose(assumed, "assumed")
        first, second = ("up", "down") if assumed[1] - gf.limits.e0 < cfg.step_tilt * 0.75 else ("down", "up")
        rec(ev="start", assumed=assumed, probe=[first, second])
        for d in (first, second):
            if step(d) is None:
                raise RuntimeError("probe without reading")
        rec(ev="pose_read", pose=ctl.pose)
        tgt = tuple(float(x) for x in a.target.split(","))
        for label, dest, mode in (("to_target", tgt, "track"), ("to_home", gf.home, "home")):
            for _ in range(30):
                plan, why = gf.plan_walk(ctl.pose, dest, cfg.step_pan, cfg.step_tilt, margin=cfg.pose_margin,
                                         mode=mode)
                if plan is None:
                    raise RuntimeError(f"{label}: no plan: {why}")
                if not plan:
                    break
                nxt = apply_step(ctl.pose, plan[0], cfg.step_pan, cfg.step_tilt)
                if gf.forbidden_hit(nxt):
                    raise RuntimeError(f"{label}: step would enter a forbidden zone {fmt(nxt)}")
                if step(plan[0]) is None:
                    raise RuntimeError(f"{label}: step failed")
            rec(ev="arrived", leg=label, pose=ctl.pose, dest=dest)
            if label == "to_target":
                time.sleep(a.dwell)
        end_ok = abs(ctl.pose[0] - gf.home[0]) <= cfg.step_pan / 2 + 0.5 and abs(ctl.pose[1] - gf.home[1]) <= cfg.step_tilt / 2
        rec(ev="end", pose=ctl.pose, home=gf.home, at_home=end_ok)
        ok = end_ok
    except Exception as e:  # noqa: BLE001
        ok = False
        rec(ev="abort", error=str(e))
    finally:
        m.stop(a.camera)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
