"""Replay historical Frigate events through the tracker logic (no camera is moved).

Input: JSONL of Frigate events (`petcam_ptz.py export` or a DB dump) with
data.box = [x, y, w, h] (relative) and data.path_data = [[[x, y_bottom], t], ...].

No camera and no network are touched. Pure rules, no AI model (see controller.py state machine).

Simulation: the recorded boxes are assumed to have been seen from `start_pose`
(default: HOME). When the simulated camera turns, the boxes are shifted by
`view_shift_pan`/`view_shift_tilt` per step (objects leave the view when their
centre leaves the frame). Every simulated command is audited against the
geofence independently of the controller.
"""
from __future__ import annotations

import collections
import json

from controller import CameraConfig, CameraController, Detection
from geofence import apply_step, fmt


def _load(path: str) -> list[dict]:
    evs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                evs.append(json.loads(line))
    return sorted(evs, key=lambda e: e.get("start_time") or 0)


def _points(ev: dict) -> list[tuple[float, float, float, float, float]]:
    """[(t, cx, cy, w, h)] in the recorded view."""
    data = ev.get("data") or {}
    box = data.get("box") or ev.get("box")
    if not box:
        return []
    _, _, w, h = box
    pts = []
    for item in data.get("path_data") or []:
        (x, y_bottom), t = item
        pts.append((float(t), float(x), float(y_bottom) - h / 2, w, h))
    if not pts:
        x, y, w, h = box
        pts.append((float(ev.get("start_time") or 0), x + w / 2, y + h / 2, w, h))
    return pts


class SimExecutor:
    """Executes controller decisions against a simulated motor (exact steps) and audits every landing
    pose against the geofence, independently of the controller. Used by replay and by the tests."""

    def __init__(self, ctl: CameraController, step_s: float | None = None):
        self.ctl, self.cfg, self.gf = ctl, ctl.cfg, ctl.gf
        self.step_s = step_s or ctl.cfg.move_duration
        self.violations: list[dict] = []
        self.log: list[dict] = []          # every executed command
        self.poses: collections.Counter = collections.Counter()

    def audit(self, kind: str, pose, dest, t) -> None:
        hit = self.gf.forbidden_hit(dest)
        if hit and kind in ("home", "recover") and self.gf.forbidden_hit(pose):
            hit = None      # leaving a zone the camera was dropped in (by hand) is allowed
        if hit:
            self.violations.append({"t": t, "kind": kind, "from": pose, "to": dest, "zone": hit.note})
        elif kind in ("track", "patrol") and not self.gf.in_track(dest):
            self.violations.append({"t": t, "kind": kind, "from": pose, "to": dest, "zone": "fuera de geocerca"})

    def _cmd(self, kind: str, direction: str, now: float, scale: float = 1.0) -> float:
        cfg, ctl = self.cfg, self.ctl
        p0 = ctl.pose
        k = scale if direction in ("up", "down") else 1.0
        dest = apply_step(p0, direction, cfg.step_pan, cfg.step_tilt * k, cfg.left_increases_angle,
                          cfg.up_increases_elevation)
        lim = self.gf.limits                      # the motor stops at its mechanical limits
        dest = (min(max(dest[0], lim.a0), lim.a1), min(max(dest[1], lim.e0), lim.e1))
        self.audit(kind, p0, dest, now)
        end = now + self.step_s
        ctl.on_move(direction, end, dest, scale=scale)
        self.poses[fmt(dest)] += 1
        self.log.append({"t": round(now, 1), "kind": kind, "dir": direction, "from": fmt(p0), "to": fmt(dest),
                         "state": ctl.state, "tilt": direction in ("up", "down")})
        return end

    def execute(self, dec, now: float) -> float:
        """Returns the time the motor is free again."""
        ctl, cfg = self.ctl, self.cfg
        if dec.action == "move":
            for _ in range(dec.steps):
                now = self._cmd("track", dec.direction, now, dec.scale)
            return now
        if dec.action == "recover":
            for _ in range(cfg.recover_max_steps):
                plan = ctl.recover_plan(ctl.pose)
                if not plan:
                    break
                now = self._cmd("recover", plan[0], now)
            return now
        if dec.action == "goto":
            for _ in range(30):
                plan, _why = self.gf.plan_walk(ctl.pose, dec.dest, cfg.step_pan, cfg.step_tilt,
                                               left_increases_angle=cfg.left_increases_angle,
                                               up_increases_elevation=cfg.up_increases_elevation,
                                               margin=cfg.pose_margin + ctl.uncertainty)
                if not plan:
                    break
                now = self._cmd("patrol", plan[0], now)
                ctl.note_patrol_steps()
            return now
        if dec.action == "home":
            for _ in range(30):
                plan, _why = ctl.plan_home(ctl.pose, margin=0.0)
                if not plan:
                    break
                now = self._cmd("home", plan[0], now)
            ctl.parked = True
            ctl.end_episode()
            return now
        return now


def run_replay(cam_raw: dict, events_path: str, start_pose=None, out_path: str | None = None,
               map_dir: str | None = None, latency: float = 0.8, max_report_moves: int = 40,
               idle_horizon: float = 400.0, trace: list | None = None) -> dict:
    cfg = CameraConfig.from_dict({**cam_raw, "mode": "live", "assumed_pose": None})
    ctl = CameraController(cfg, map_dir=map_dir)
    gf = ctl.gf
    start = tuple(start_pose) if start_pose else gf.home
    if start is None:
        raise ValueError("replay needs --start-pose or a HOME")
    ctl.set_pose(start, "read", at=0.0)
    sim = SimExecutor(ctl)
    out = open(out_path, "w", encoding="utf-8") if out_path else None
    stats = collections.Counter()
    blocked = collections.Counter()
    states = collections.Counter()

    def visible(cx, cy):
        p = ctl.pose
        sa = (p[0] - start[0]) / cfg.step_pan * cfg.view_shift_pan
        se = (p[1] - start[1]) / cfg.step_tilt * cfg.view_shift_tilt
        sx = 1 if cfg.left_increases_angle != cfg.image_pan_inverted else -1
        sy = 1 if cfg.up_increases_elevation != cfg.image_tilt_inverted else -1
        return cx + sx * sa, cy + sy * se

    def handle(dec, now):
        stats[f"decision:{dec.action}"] += 1
        if dec.state:
            states[dec.state] += 1
        if out:
            out.write(json.dumps({"t": round(now, 2), "pose": ctl.pose, **dec.as_dict()}, default=str) + "\n")
        if dec.blocked:
            r = dec.reason.split(";")[-1].strip()
            key = "geocerca" if "geocerca" in r else "cooldown" if "cooldown" in r else \
                "rate" if "mov/min" in r else "tope" if "tope" in r else r[:40]
            blocked[key] += 1
        if dec.action in ("move", "goto", "home"):
            stats[f"act:{dec.action}:{(dec.state or '-')}"] += 1
            return sim.execute(dec, now)
        return now

    events = [e for e in _load(events_path) if e.get("label") in cfg.labels]
    timeline = []
    for ev in events:
        pts = _points(ev)
        for t, cx, cy, w, h in pts:
            timeline.append((t, ev, cx, cy, w, h, False))
        if pts:
            end_t = ev.get("end_time") or pts[-1][0]
            timeline.append((float(end_t), ev, pts[-1][1], pts[-1][2], pts[-1][3], pts[-1][4], True))
    timeline.sort(key=lambda x: x[0])
    stats["events"] = len(events)
    stats["points"] = sum(1 for x in timeline if not x[6])

    active: set = set()
    labels_of = {str(e.get("id")): e.get("label") for e in events}
    busy_until = 0.0
    prev_t = None
    for t, ev, cx, cy, w, h, ended in timeline:
        if prev_t is not None and t - prev_t > 1.0:  # idle ticks (search / patrol / HOME logic)
            tick = prev_t + 1.0
            while tick < t and tick < prev_t + idle_horizon:
                if tick >= busy_until:
                    busy_until = max(busy_until, handle(ctl.decide(tick, "live"), tick))
                tick += 1.0
        prev_t = t
        if ended:
            active.discard(str(ev.get("id")))
        else:
            active.add(str(ev.get("id")))
        for lbl in cfg.labels:   # per-label counts, as Frigate publishes them (frigate/<cam>/<label>)
            ctl.counts[lbl] = sum(1 for i in active if labels_of.get(i) == lbl)
        vx, vy = visible(cx, cy)
        if trace is not None:     # (t, visible x, visible y, was the motor busy, id): for lag measurements
            trace.append({"t": round(t, 2), "vx": round(vx, 3), "vy": round(vy, 3), "moving": t < busy_until,
                          "id": str(ev.get("id")), "ended": ended})
        if t < busy_until:
            stats["points_while_moving"] += 1
            continue
        if not (0.0 <= vx <= 1.0 and 0.0 <= vy <= 1.0):
            stats["points_out_of_view"] += 1
            if not ended:
                continue
        det = Detection(camera=cfg.name, label=ev.get("label"), obj_id=str(ev.get("id")), frame_time=t,
                        box=(vx - w / 2, vy - h / 2, vx + w / 2, vy + h / 2),
                        score=float((ev.get("data") or {}).get("top_score") or ev.get("top_score") or 0.7),
                        ended=ended, source="replay")
        now = t + latency
        ctl.on_detection(det, now)
        if not ended:
            busy_until = max(busy_until, handle(ctl.decide(now, "live"), now))
    if out:
        out.close()
    by_kind = collections.Counter(c["kind"] for c in sim.log)
    return {"camera": cfg.name, "start_pose": start, "home": gf.home,
            "events": stats["events"], "detection_points": stats["points"],
            "points_out_of_view": stats["points_out_of_view"], "points_while_moving": stats["points_while_moving"],
            "commands": dict(by_kind), "commands_total": len(sim.log),
            "follow_moves": by_kind["track"],
            "decisions_by_state": dict(states),
            "actions": {k[4:]: v for k, v in stats.items() if k.startswith("act:")},
            "blocked": dict(blocked), "geofence_violations": len(sim.violations),
            "violations_sample": sim.violations[:10], "poses_visited": dict(sim.poses.most_common(15)),
            "first_commands": sim.log[:max_report_moves]}
