#!/usr/bin/env python3
"""Controlled PTZ check. Moves ONLY the given camera, inside its geofence.

1. read the pose (tilt probe down+up, never changes the angle)
2. walk to HOME with the geofence planner (refuses paths through forbidden zones)
3. one 'left' and one 'right' step, reading the pose after each; snapshots before/after 'left'
Everything is logged as JSONL. Usage:
  GO2RTC_API=http://127.0.0.1:1984 python3 tools/ptz_check.py --config tracker.json --camera cam1 \
      --map-dir ptz_map --out out/
"""
import argparse
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tracker"))
from controller import CameraConfig, CameraController  # noqa: E402
from geofence import apply_step, fmt  # noqa: E402
from petcam_ptz import Motor  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--camera", required=True)
    ap.add_argument("--map-dir")
    ap.add_argument("--out", default=".")
    ap.add_argument("--no-lr", action="store_true", help="only go HOME, skip the left/right test")
    a = ap.parse_args()
    base = os.environ.get("GO2RTC_API", "http://127.0.0.1:1984")
    cfg_all = json.load(open(a.config))
    raw = next(c for c in cfg_all["cameras"] if c["name"] == a.camera)
    cfg = CameraConfig.from_dict({**raw, "assumed_pose": None})
    ctl = CameraController(cfg, map_dir=a.map_dir or cfg_all.get("map_dir"))
    gf = ctl.gf
    motor = Motor(base)
    os.makedirs(a.out, exist_ok=True)
    logf = open(os.path.join(a.out, f"motor_check_{a.camera}.jsonl"), "a")

    def rec(**kw):
        kw["ts"] = round(time.time(), 2)
        logf.write(json.dumps(kw) + "\n")
        logf.flush()
        print(json.dumps(kw), flush=True)

    def snap(name):
        try:
            data = urllib.request.urlopen(f"{base}/api/frame.jpeg?src={a.camera}", timeout=30).read()
            path = os.path.join(a.out, name)
            open(path, "wb").write(data)
            return path
        except Exception as e:  # noqa: BLE001
            return f"error: {e}"

    def step(d):
        if ctl.pose is not None:
            dest = apply_step(ctl.pose, d, cfg.step_pan, cfg.step_tilt)
            hit = gf.forbidden_hit(dest)
            if hit and hit is not gf.forbidden_hit(ctl.pose):
                rec(event="refused", dir=d, dest=dest, zone=hit.note)
                raise SystemExit(3)
        r = motor.step(a.camera, d)
        if r.before and ctl.pose_source != "read":
            ctl.set_pose(r.before, "read")
        ctl.on_move(d, time.time(), r.after, limit=r.limit)
        rec(event="step", **r.as_dict(), pose=ctl.pose, src=ctl.pose_source)
        return r

    try:
        r1 = step("down")
        r2 = step("up")
        if r1.after is None and r2.after is not None:
            step("down")
        rec(event="pose_read", pose=ctl.pose, src=ctl.pose_source)
        if ctl.pose_source != "read":
            rec(event="abort", reason="no position read-back")
            return 2
        for _ in range(25):
            plan, why = gf.plan_home(ctl.pose, cfg.step_pan, cfg.step_tilt, margin=ctl.uncertainty)
            rec(event="plan", plan=plan, why=why, pose=ctl.pose)
            if plan is None:
                return 4
            if not plan:
                break
            step(plan[0])
        rec(event="at_home", pose=ctl.pose, home=gf.home, src=ctl.pose_source)
        if a.no_lr:
            return 0
        time.sleep(2)
        rec(event="snapshot", path=snap(f"check_{a.camera}_home.jpg"))
        p0 = ctl.pose
        for d in ("left", "right"):
            dest = apply_step(ctl.pose, d, cfg.step_pan, cfg.step_tilt)
            ok_track, why_t = gf.check_track_move(ctl.pose, dest, cfg.pose_margin)
            ok_home, _ = gf.check_home_step(ctl.pose, dest)
            rec(event="check", dir=d, dest=dest, track_ok=ok_track, why=why_t, home_ok=ok_home)
            if not (ok_track or (d == "right" and ok_home)):
                rec(event="abort", reason=f"{d} not allowed: {why_t}")
                return 5
            step(d)
            if d == "left":
                time.sleep(2)
                rec(event="snapshot", path=snap(f"check_{a.camera}_left.jpg"))
        rec(event="done", start=p0, end=ctl.pose, delta=[round(ctl.pose[0] - p0[0], 2), round(ctl.pose[1] - p0[1], 2)],
            home=gf.home, summary=f"{fmt(p0)} -> {fmt(ctl.pose)}")
    finally:
        motor.stop(a.camera)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
