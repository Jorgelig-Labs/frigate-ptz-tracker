#!/usr/bin/env python3
"""Lag of following a synthetic person walking across the frame: default pacing vs the per-target `person_fast`
overrides (docs/person-follow.md). Pure simulation (tracker/replay.py: SimExecutor, exact steps, geofence audited),
no camera, no network, no site data.

    python3 tools/replay/person_follow_bench.py [--speed 0.035] [--seconds 60] [--json]

WORLD MODEL (assumption, not hardware truth): the person walks at a constant `--speed` (frame widths per second,
measured in the view the walk starts from); one pan step shifts the view by `view_shift_pan` of the frame and a
command takes `move_duration` s (3.5 s: what a real Xiaomi step costs end to end). The numbers compare how the two
pacings behave on the same walk; they say nothing about the real motor beyond those two constants.

Reports per pacing: seconds from the first detection until the person is inside the deadzone (centred), mean
|offset from centre| while walking, seconds the person was out of the frame, and the number of commands.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tracker"))

from replay import run_replay  # noqa: E402

BASE_CAM = {
    "name": "cam1", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 13.0,
    "person_policy": "follow", "allow_person_tracking": True,
    "geofence": {"track": [{"angle": [0, 101], "elevation": [1, 101]}], "home": [50, 14]},
    "targets": [{"label": "person", "priority": 5, "min_score": 0.55}, {"label": "dog", "priority": 0}],
    "home_after": 300.0,
}
PERSON_FAST = {"settle": 1.0, "cooldown": 2.0, "max_moves_per_min": 8, "double_step_x": 0.30}
START_POSE = (50.0, 14.0)


def synthetic_walk(path: str, speed: float, seconds: float, x0: float = 0.86, w: float = 0.34, h: float = 0.75,
                   dt: float = 1.0) -> None:
    """One person event (box 0.34 x 0.75 of the frame, a point per `dt` s) walking right at `speed`/s."""
    pts, t = [], 0.0
    while t <= seconds:
        pts.append([[round(x0 + speed * t, 4), round(0.5 + h / 2, 4)], 1000.0 + t])
        t += dt
    ev = {"id": "walk1", "label": "person", "start_time": 1000.0, "end_time": 1000.0 + seconds + 1.0,
          "top_score": 0.8, "data": {"box": [x0 - w / 2, 0.5 - h / 2, w, h], "top_score": 0.8, "path_data": pts}}
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(ev) + "\n")


def measure(cam_raw: dict, speed: float, seconds: float) -> dict:
    with tempfile.TemporaryDirectory() as d:
        ev = os.path.join(d, "walk.jsonl")
        synthetic_walk(ev, speed, seconds)
        trace: list = []
        res = run_replay(cam_raw, ev, start_pose=START_POSE, trace=trace, latency=0.8)
    dz = cam_raw.get("deadzone_x", 0.22)
    pts = [p for p in trace if not p["ended"]]
    t0 = pts[0]["t"]
    centred = next((p["t"] - t0 for p in pts if abs(p["vx"] - 0.5) <= dz), None)
    offs = [min(abs(p["vx"] - 0.5), 0.5) for p in pts]
    out_of_frame = sum(1 for p in pts if not 0.0 <= p["vx"] <= 1.0)
    return {"seconds_to_centre": None if centred is None else round(centred, 1),
            "mean_offset": round(sum(offs) / len(offs), 3), "seconds_out_of_frame": out_of_frame,
            "follow_moves": res["follow_moves"], "geofence_violations": res["geofence_violations"],
            "blocked": res["blocked"]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--speed", type=float, default=0.035, help="frame widths per second")
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    default = {**BASE_CAM}
    fast = {**BASE_CAM, "targets": [{**BASE_CAM["targets"][0], **PERSON_FAST}, BASE_CAM["targets"][1]]}
    rows = {"default pacing": measure(default, a.speed, a.seconds),
            "person_fast": measure(fast, a.speed, a.seconds)}
    if a.json:
        print(json.dumps(rows, indent=1))
        return 0
    print(f"person walking right at {a.speed} frame widths/s for {a.seconds:.0f} s (simulated; see docstring)")
    print(f"{'pacing':<16}{'s to centre':>12}{'mean |off|':>12}{'s out of frame':>16}{'moves':>7}{'violations':>12}")
    for k, r in rows.items():
        print(f"{k:<16}{str(r['seconds_to_centre']):>12}{r['mean_offset']:>12}{r['seconds_out_of_frame']:>16}"
              f"{r['follow_moves']:>7}{r['geofence_violations']:>12}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
