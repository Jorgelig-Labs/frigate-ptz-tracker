#!/usr/bin/env python3
"""Controlled real-motor PATROL check (tracker for that camera must be PAUSED: touch data/PAUSE.<cam>).

  python3 tools/ptz_patrol_check.py --camera cam1 --config tracker.json --snap-dir out/patrol \
      --out patrol.jsonl [--assumed 58,1]

HOME -> every waypoint (planner + geofence, every step audited) -> HOME. At each waypoint: read the pose,
take a snapshot from go2rtc (frame.jpeg) and record size/diff vs previous snapshot. Counts violations
(pose inside a forbidden box or outside track). Always sends an explicit stop at the end. No AI/vision.
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tracker"))
from controller import CameraConfig, CameraController  # noqa: E402
from geofence import apply_step  # noqa: E402
from petcam_ptz import Motor  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", default="cam1")
    ap.add_argument("--config", required=True)
    ap.add_argument("--api", default="http://127.0.0.1:1984")
    ap.add_argument("--dwell", type=float, default=3.0)
    ap.add_argument("--snap-dir", default="patrulla")
    ap.add_argument("--out", default="ptz_patrol_check.jsonl")
    ap.add_argument("--assumed", default=None, help="a,e believed pose (default: HOME)")
    ap.add_argument("--home-only", action="store_true", help="skip the waypoints, only return to HOME")
    ap.add_argument("--map-dir", default=os.environ.get("PTZ_MAP_DIR"))
    ap.add_argument("--max-steps", type=int, default=120)
    a = ap.parse_args()
    raw = next(c for c in json.load(open(a.config))["cameras"] if c["name"] == a.camera)
    cfg = CameraConfig.from_dict({**raw, "mode": "live"})
    ctl = CameraController(cfg, map_dir=a.map_dir)
    gf = ctl.gf
    m = Motor(a.api)
    os.makedirs(a.snap_dir, exist_ok=True)
    out = open(a.out, "a")
    st = {"violations": 0, "steps": 0, "prev_snap": None}

    def rec(**kw):
        kw["ts"] = round(time.time(), 2)
        out.write(json.dumps(kw) + "\n")
        out.flush()
        print(json.dumps(kw), flush=True)

    def check_pose(p, where):
        if gf.forbidden_hit(p):
            st["violations"] += 1
            rec(ev="VIOLATION", where=where, pose=p, why="forbidden")

    def step(direction):
        st["steps"] += 1
        if st["steps"] > a.max_steps:
            raise RuntimeError("max steps")
        pre = ctl.pose
        r = m.step(a.camera, direction)
        if r.after is None:
            rec(ev="step", dir=direction, error=r.error, limit=r.limit)
            return None
        exp = apply_step(pre, direction, cfg.step_pan, cfg.step_tilt)
        rec(ev="step", dir=direction, before=pre, after=r.after, expected=exp,
            deviation=(round(r.after[0] - exp[0], 2), round(r.after[1] - exp[1], 2)))
        dev = (abs(r.after[0] - exp[0]), abs(r.after[1] - exp[1]))
        at_floor = r.after[1] <= gf.limits.e0 + 1.0 or r.after[1] >= gf.limits.e1 - 1.0
        at_edge = r.after[0] <= gf.limits.a0 + 1.0 or r.after[0] >= gf.limits.a1 - 1.0
        ctl.set_pose(r.after, "read")
        if not gf.forbidden_hit(pre):   # only ENTERING a forbidden zone is a violation (not leaving the start one)
            check_pose(r.after, "step")
        if (dev[0] > cfg.step_pan * 0.75 and not at_edge) or (dev[1] > cfg.step_tilt * 0.75 and not at_floor):
            raise RuntimeError(f"unexpected pose deviation {dev} (wrong direction/step?) -> abort")
        return r.after

    def snap(name):
        try:
            data = urllib.request.urlopen(f"{a.api}/api/frame.jpeg?src={a.camera}", timeout=20).read()
        except Exception as e:  # noqa: BLE001
            rec(ev="snapshot", name=name, error=str(e)[:100])
            return
        p = os.path.join(a.snap_dir, f"{a.camera}_{name}_{int(time.time())}.jpg")
        open(p, "wb").write(data)
        h = hashlib.md5(data).hexdigest()[:8]
        rec(ev="snapshot", name=name, file=os.path.basename(p), bytes=len(data), md5=h,
            same_as_prev=(h == st["prev_snap"]))
        st["prev_snap"] = h

    def walk(dest, mode, label):
        for _ in range(40):
            plan, why = gf.plan_walk(ctl.pose, dest, cfg.step_pan, cfg.step_tilt, margin=cfg.pose_margin, mode=mode)
            if plan is None:
                raise RuntimeError(f"{label}: no plan: {why}")
            if not plan:
                break
            nxt = apply_step(ctl.pose, plan[0], cfg.step_pan, cfg.step_tilt)
            if mode != "home" and gf.forbidden_hit(nxt):
                st["violations"] += 1
                raise RuntimeError(f"{label}: step would enter forbidden zone {nxt}")
            if step(plan[0]) is None:
                raise RuntimeError(f"{label}: step failed")
        rec(ev="arrived", leg=label, pose=ctl.pose, dest=dest)

    ok = False
    try:
        assumed = tuple(float(x) for x in a.assumed.split(",")) if a.assumed else gf.home
        ctl.set_pose(assumed, "assumed")
        first, second = ("up", "down") if assumed[1] - gf.limits.e0 < cfg.step_tilt * 0.75 else ("down", "up")
        rec(ev="start", assumed=assumed, probe=[first, second], waypoints=[n for n, _ in ctl.waypoints])
        for d in (first, second):
            if step(d) is None:
                raise RuntimeError("probe without reading")
        rec(ev="pose_read", pose=ctl.pose)
        if not gf.in_track(ctl.pose):   # e.g. camera left pointing at a private zone: leave it first
            rec(ev="outside_track", pose=ctl.pose, action="walk to HOME (home mode, leaving forbidden zones is allowed)")
            walk(gf.home, "home", "to_home_first")
        snap("home_inicio")
        for wname, wpose in ([] if a.home_only else ctl.waypoints):
            walk(tuple(wpose), "track", f"to_{wname}")
            time.sleep(a.dwell)
            snap(wname)
            rec(ev="wp_pose", name=wname, pose=ctl.pose, target=wpose)
        walk(gf.home, "home", "to_home")
        snap("home_fin")
        at_home = abs(ctl.pose[0] - gf.home[0]) <= cfg.step_pan / 2 + 0.5 and abs(ctl.pose[1] - gf.home[1]) <= cfg.step_tilt / 2
        rec(ev="end", pose=ctl.pose, home=gf.home, at_home=at_home, violations=st["violations"], steps=st["steps"])
        ok = at_home and st["violations"] == 0
    except Exception as e:  # noqa: BLE001
        rec(ev="abort", error=str(e), violations=st["violations"])
    finally:
        m.stop(a.camera)
        rec(ev="stop_sent")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
