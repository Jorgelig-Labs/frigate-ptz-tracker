"""Deterministic no-regression replay of a recorded decision log (pure logic, no I/O besides files).

A *replay fixture* (built by tools/replay/build_replay_fixture.py from a live `decisions.jsonl`, anonymised)
is a list of records per camera segment:

  {"seg": 0, "camera": "cam1", "config": {...}}                 new controller (service (re)start)
  {"seg": 0, "t": 12.3, "k": "pose", "pose": [a, e]}             pose read from the motor
  {"seg": 0, "t": 12.3, "k": "decide", "mode": "live", "counts": {...}, "det": {...}|null}
  {"seg": 0, "t": 15.0, "k": "move", "dir": "left", "after": [a, e]|null, "limit": false, "kind": "track|home|patrol"}
  {"seg": 0, "t": 40.0, "k": "home_reached"}

`run_fixture()` feeds those inputs into CameraController exactly like the service does (dry_run
book-keeping included) and returns the list of decisions the controller produced. The golden file
(tests/fixtures/replay_golden.jsonl.gz) holds what the v2 pet tracker (commit cf81fd3) answered; the
`pets` profile must reproduce it byte for byte (see tests/test_fixture_replay.py).

Only uses the controller API that already existed in v2 so the same harness runs the old code too.
"""
from __future__ import annotations

import gzip
import json


def _open(path: str):
    return gzip.open(path, "rt", encoding="utf-8") if path.endswith(".gz") else open(path, encoding="utf-8")


def load_jsonl(path: str) -> list[dict]:
    with _open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def run_fixture(records: list[dict], make_config=None, map_dir: str | None = None) -> list[dict]:
    """make_config(raw_camera_dict) -> CameraConfig (default: CameraConfig.from_dict)."""
    from controller import CameraConfig, CameraController, Detection

    make_config = make_config or CameraConfig.from_dict
    out: list[dict] = []
    ctl = None
    for r in records:
        if "config" in r:
            ctl = CameraController(make_config(r["config"]), map_dir=map_dir)
            continue
        k, t = r["k"], r["t"]
        if k == "pose":
            ctl.set_pose(tuple(r["pose"]), "read", at=t)
        elif k == "decide":
            for lbl, n in (r.get("counts") or {}).items():
                ctl.on_count(lbl, int(n), t)
            d = r.get("det")
            if d:
                kw = dict(camera=r.get("camera", ""), label=d["label"], box=tuple(d["box"]),
                          score=d["score"], frame_time=d["frame_time"], obj_id=d["id"],
                          stationary=d.get("stationary", False), source="replay")
                if d.get("sub_label") is not None:
                    kw["sub_label"] = d["sub_label"]
                ctl.on_detection(Detection(**kw), t)
            mode = r["mode"]
            dec = ctl.decide(t, mode)
            if mode != "live" and dec.action != "none":     # same book-keeping as the service in dry_run
                if dec.action == "move":
                    for _ in range(dec.steps):
                        ctl.on_move(dec.direction, t + ctl.cfg.move_duration, None, virtual=True)
                elif dec.action == "goto":
                    ctl.virtual_at = ctl.wp_idx
                    ctl.note_patrol_steps(len(dec.plan or []))
                    ctl.last_move_end = t
                elif dec.action == "home":
                    ctl.parked = True
                    ctl.end_episode()
                    ctl.last_move_end = t
                elif dec.action == "probe":
                    ctl.last_move_end = t
            dd = dec.as_dict()
            out.append({"i": r["i"], "seg": r["seg"], "t": t, "action": dd["action"], "direction": dd["direction"],
                        "reason": dd["reason"], "dest": dd["dest"], "blocked": dd["blocked"], "plan": dd["plan"],
                        "steps": dd["steps"], "state": dd["state"],
                        "target": (dd["target"] or {}).get("id")})
        elif k == "move":
            after = tuple(r["after"]) if r.get("after") else None
            ctl.on_move(r["dir"], t, after, limit=bool(r.get("limit")))
            if r.get("kind") == "patrol":
                ctl.note_patrol_steps()
        elif k == "home_reached":
            ctl.parked, ctl.state = True, "HOME"
            ctl.end_episode()
    return out


def diff(a: list[dict], b: list[dict], limit: int = 10) -> list[tuple]:
    """First differences between two decision lists (empty = identical)."""
    out = []
    if len(a) != len(b):
        out.append(("length", len(a), len(b)))
    for x, y in zip(a, b):
        if x != y:
            out.append((x.get("i"), x, y))
            if len(out) >= limit:
                break
    return out
