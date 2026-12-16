#!/usr/bin/env python3
"""Closed-loop A/B replay of a live decision log against a controller version (v3 vs v4, or any two).

    python3 tools/replay/closed_loop.py --tracker-dir tracker --decisions <data>/decisions.jsonl \
        --config <site>/tracker.json --camera cam1 --start 2026-12-06T12:06 --end 2026-12-06T15:05 \
        [--overlay v4.json] [--motor up=14,down=9] [--excursion 0.35] --out result.json

Unlike fixture_replay (which feeds recorded inputs and compares decisions), this drives a *simulated camera*
with the controller under test, so different versions can be compared on the same recorded behaviour.

WORLD MODEL (an assumption, not ground truth): every recorded detection gives a pet position in WORLD
coordinates (view position + camera pose, using view_shift_pan/tilt). Between consecutive detections the pet moves
linearly; when the recording lost it (gap > --gap-s) it is assumed to have walked `excursion` frame-heights beyond
the border it left through (for most of the gap) and to be back at the next recorded position at the end; gaps
longer than --absent-s mean "away": invisible until shortly before the next detection. The numbers therefore
compare how the controllers *behave* on the same pet track (steps, probes, drift, geofence); they do not measure
the real find rate.

SIM MOTOR: per-direction real step sizes (--motor, e.g. up=14,down=9: real tilt steps are asymmetric), mechanical
limits clamp. Probes are driven like the service does (needs_revalidation -> down/up or up/down probe).
Violations are audited against the camera's geofence independently of the controller.
"""
from __future__ import annotations

import argparse
import bisect
import collections
import datetime
import json
import os
import statistics
import sys

SCORE = 0.6


def parse_ts(s: str) -> float:
    try:
        return float(s)
    except ValueError:
        return datetime.datetime.fromisoformat(s).timestamp()


def load_records(path: str, camera: str, t0: float, t1: float) -> list[dict]:
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("camera") == camera and t0 <= r.get("ts", 0) <= t1:
                out.append(r)
    return out


class World:
    """Pet position in world coordinates over time, rebuilt from recorded detections."""

    def __init__(self, recs: list[dict], cfg, gap_s: float, absent_s: float, excursion: float):
        self.cfg = cfg
        self.sx = 1 if cfg.left_increases_angle != cfg.image_pan_inverted else -1
        self.sy = 1 if cfg.up_increases_elevation != cfg.image_tilt_inverted else -1
        pts = []
        for r in recs:
            t = r.get("trigger")
            if r.get("event") != "decision" or not t or not r.get("pose") or t.get("label") not in cfg.labels:
                continue
            x1, y1, x2, y2 = t["box"]
            wx, wy = self.to_world(t["cx"], t["cy"], r["pose"])
            pts.append({"t": r["ts"], "wx": wx, "wy": wy, "w": x2 - x1, "h": y2 - y1, "box": t["box"]})
        pts.sort(key=lambda p: p["t"])
        self.pts = pts
        self.segs = []          # (t_a, t_b, kind, pa, pb, exc)
        self.gaps = []          # {"t0","t1","kind","edge","gap"}
        for a, b in zip(pts, pts[1:]):
            g = b["t"] - a["t"]
            if g <= gap_s:
                self.segs.append((a["t"], b["t"], "lerp", a, b, None))
                continue
            edge = self._edge(a)
            ex, ey = {"top": (0.0, -excursion), "bottom": (0.0, excursion),
                      "left": (-excursion, 0.0), "right": (excursion, 0.0)}[edge]
            exc = (a["wx"] + ex, a["wy"] + ey)
            kind = "away" if g > absent_s else "excursion"
            self.segs.append((a["t"], b["t"], kind, a, b, exc))
            self.gaps.append({"t0": a["t"], "t1": b["t"], "kind": kind, "edge": edge, "gap": g})
        self._starts = [s[0] for s in self.segs]

    def to_world(self, cx, cy, pose):
        c = self.cfg
        A = pose[0] / c.step_pan * c.view_shift_pan
        E = pose[1] / c.step_tilt * c.view_shift_tilt
        return cx - self.sx * A, cy - self.sy * E

    def to_view(self, wx, wy, pose):
        c = self.cfg
        A = pose[0] / c.step_pan * c.view_shift_pan
        E = pose[1] / c.step_tilt * c.view_shift_tilt
        return wx + self.sx * A, wy + self.sy * E

    @staticmethod
    def _edge(p) -> str:
        x1, y1, x2, y2 = p["box"]
        d = {"top": y1, "bottom": 1 - y2, "left": x1, "right": 1 - x2}
        return min(d, key=d.get)

    def at(self, t: float):
        """(wx, wy, w, h) or None (pet away / outside the recording)."""
        i = bisect.bisect_right(self._starts, t) - 1
        if i < 0:
            return None
        ta, tb, kind, a, b, exc = self.segs[i]
        if t > tb:
            return None
        u = (t - ta) / (tb - ta) if tb > ta else 1.0
        mix = lambda p, q, k: (p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k)  # noqa: E731
        pa, pb = (a["wx"], a["wy"]), (b["wx"], b["wy"])
        if kind == "lerp":
            return (*mix(pa, pb, u), a["w"], a["h"])
        g = tb - ta
        if kind == "away":
            if t >= tb - 10:
                return (*mix(exc, pb, (t - (tb - 10)) / 10), b["w"], b["h"])
            if u < 0.05:
                return (*mix(pa, exc, u / 0.05), a["w"], a["h"])
            return None
        if u < 0.1:
            return (*mix(pa, exc, u / 0.1), a["w"], a["h"])
        if u < 0.9:
            return (exc[0], exc[1], a["w"], a["h"])
        return (*mix(exc, pb, (u - 0.9) / 0.1), b["w"], b["h"])


class Sim:
    def __init__(self, mods, cam_raw: dict, recs, motor: dict, gap_s=12.0, absent_s=240.0, excursion=0.35,
                 step_s=5.0):
        self.m = mods
        cfg = mods["controller"].CameraConfig.from_dict({**cam_raw, "mode": "live", "assumed_pose": None})
        self.cfg = cfg
        self.ctl = mods["controller"].CameraController(cfg)
        self.gf = self.ctl.gf
        self.pose = tuple(self.gf.home)
        self.ctl.set_pose(self.pose, "read", at=0.0)
        self.ctl.parked = True
        self.world = World(recs, cfg, gap_s, absent_s, excursion)
        self.motor = {"up": cfg.step_tilt, "down": cfg.step_tilt, "left": cfg.step_pan, "right": cfg.step_pan, **motor}
        self.step_s = step_s
        self.busy_until = 0.0
        self.log: list[dict] = []         # every motor command
        self.violations: list[dict] = []
        self.probes = 0
        self.last_probe = -1e9
        self.vis = False
        self.last_box = None
        self.vis_s = 0.0
        self.seen_run = 0.0
        self.eps: list[dict] = []
        self.cur: dict | None = None
        self.reenc: list[float] = []
        self.alerts: collections.Counter = collections.Counter()
        self.home_reached: list[dict] = []
        self.idle_s = 0
        self.idle_off_s = 0
        self.paused = False
        self.obj = 0
        self.t0 = self.t = 0.0

    # ------------------------------------------------------------ motor
    def _audit(self, kind, pose, dest):
        hit = self.gf.forbidden_hit(dest)
        if hit and kind in ("home", "recover", "probe") and self.gf.forbidden_hit(pose):
            hit = None
        if hit:
            self.violations.append({"t": self.t, "kind": kind, "from": pose, "to": dest, "why": "forbidden"})
        elif kind in ("track", "patrol", "search") and not self.gf.in_track(dest):
            self.violations.append({"t": self.t, "kind": kind, "from": pose, "to": dest, "why": "outside track"})

    def step(self, kind: str, direction: str, scale: float = 1.0) -> None:
        cfg, gf = self.cfg, self.gf
        a, e = self.pose
        n = self.motor[direction] * (scale if direction in ("up", "down") else 1.0)
        if direction in ("left", "right"):
            a += n if (direction == "left") == cfg.left_increases_angle else -n
        else:
            e += n if (direction == "up") == cfg.up_increases_elevation else -n
        lim = gf.limits
        dest = (round(min(max(a, lim.a0), lim.a1), 2), round(min(max(e, lim.e0), lim.e1), 2))
        prev = self.pose
        self._audit(kind, prev, dest)
        limit = dest == prev
        t_end = self.t + self.step_s
        self.log.append({"t": self.t, "kind": kind, "dir": direction, "from": prev, "to": dest,
                         "state": self.ctl.state, "tilt": direction in ("up", "down"), "scale": scale})
        self.pose = dest
        if limit:
            self.ctl.on_move(direction, t_end, None, limit=True)
        elif scale != 1.0:
            self.ctl.on_move(direction, t_end, dest, scale=scale)
        else:
            self.ctl.on_move(direction, t_end, dest)
        self.t = self.busy_until = t_end

    def probe(self) -> None:
        self.probes += 1
        self.last_probe = self.t0
        if hasattr(self.ctl, "note_probe"):
            self.ctl.note_probe(self.t0)
        first, second = ("up", "down") if self.pose[1] - self.gf.limits.e0 < self.cfg.step_tilt * 0.75 \
            else ("down", "up")
        self.step("probe", first)
        self.step("probe", second)

    # ------------------------------------------------------------ one tick
    def tick(self, t0: float) -> None:
        self.t0 = self.t = t0
        ctl = self.ctl
        if t0 >= self.busy_until:
            self._world_feed(t0)
            if int(t0) % 60 == 0 and ctl.parked and not self.vis:
                self.idle_s += 60
                if abs(self.pose[1] - self.gf.home[1]) > 2.0 or abs(self.pose[0] - self.gf.home[0]) > 2.0:
                    self.idle_off_s += 60
        if self.paused or t0 < self.busy_until:
            return
        if ctl.needs_revalidation(t0) and t0 - self.last_probe > 60:
            self.probe()
            return
        dec = ctl.decide(t0, "live")
        if getattr(dec, "alert", None):
            self.alerts[dec.alert] += 1
        if getattr(dec, "pause", False):
            self.paused = True
            return
        if dec.action == "probe":
            self.probe()
        elif dec.action == "move":
            kind = "search" if ctl.state == "BUSCAR" else "track"
            for _ in range(dec.steps):
                self.step(kind, dec.direction, getattr(dec, "scale", 1.0))
        elif dec.action in ("goto", "home", "recover"):
            self._walk({"goto": "patrol"}.get(dec.action, dec.action), dec.dest)

    def _plan(self, kind, dest):
        ctl, cfg = self.ctl, self.cfg
        if kind == "home":
            if hasattr(ctl, "plan_home"):
                return ctl.plan_home(self.pose, margin=ctl.uncertainty)[0]
            return self.gf.plan_home(self.pose, cfg.step_pan, cfg.step_tilt,
                                     left_increases_angle=cfg.left_increases_angle,
                                     up_increases_elevation=cfg.up_increases_elevation, margin=ctl.uncertainty)[0]
        if kind == "recover":
            return ctl.recover_plan(self.pose)
        if ctl.patrol_steps >= cfg.patrol_max_steps:
            return []
        return self.gf.plan_walk(self.pose, dest, cfg.step_pan, cfg.step_tilt,
                                 left_increases_angle=cfg.left_increases_angle,
                                 up_increases_elevation=cfg.up_increases_elevation,
                                 margin=cfg.pose_margin + ctl.uncertainty, mode="track")[0]

    def _walk(self, kind: str, dest) -> None:
        """Closed-loop walk like Service.walk(): re-plan from the real pose after every step."""
        ctl = self.ctl
        for _ in range(25):
            plan = self._plan(kind, dest)
            if plan is None:
                return
            if not plan:
                if kind == "home":
                    ctl.parked, ctl.state = True, "HOME"
                    ctl.end_episode()
                    self.home_reached.append({"t": self.t, "pose": self.pose,
                                              "drift": [round(self.pose[0] - self.gf.home[0], 2),
                                                        round(self.pose[1] - self.gf.home[1], 2)]})
                return
            if kind == "patrol":
                ctl.parked = False
            self.step(kind, plan[0])
            if kind == "patrol":
                ctl.note_patrol_steps()
            self._world_feed(self.t)
            if ctl.pet_present(self.t) and ctl.last_pet_seen and self.t - ctl.last_pet_seen < 3:
                return        # the pet came back while walking: service walk() is interrupted

    # ------------------------------------------------------------ world -> detections
    def _world_feed(self, t: float) -> None:
        ctl, cfg = self.ctl, self.cfg
        p = self.world.at(t)
        seen, box = False, None
        if p is not None:
            cx, cy = self.world.to_view(p[0], p[1], self.pose)
            if 0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0:
                box = (max(0.0, cx - p[2] / 2), max(0.0, cy - p[3] / 2), min(1.0, cx + p[2] / 2), min(1.0, cy + p[3] / 2))
                seen = True
        lbl = cfg.labels[0]
        D = self.m["controller"].Detection
        if seen:
            if not self.vis:
                self.obj += 1
                self._reencounter(t)
            self.vis_s += 1.0
            det = D(camera=cfg.name, label=lbl, box=box, score=SCORE, frame_time=t, obj_id=f"o{self.obj}", source="sim")
            ctl.counts[lbl] = 1
            ctl.on_detection(det, t + 0.2)
            self.last_box = det
            self.seen_run = self.seen_run + 1.0 if self.vis else 1.0
        elif self.vis and self.last_box is not None:
            ctl.on_detection(D(camera=cfg.name, label=lbl, box=self.last_box.box, score=SCORE, frame_time=t,
                               obj_id=f"o{self.obj}", ended=True, source="sim"), t)
            ctl.counts[lbl] = 0
            self._loss(t)
        if not seen:
            self.seen_run = 0.0
        self.vis = seen

    def _loss(self, t: float) -> None:
        if self.seen_run < 4.0:
            return
        gap = next((g for g in self.world.gaps if g["t0"] - 15 <= t <= g["t1"]), None)
        self.cur = {"t_loss": t, "n0": len(self.log), "pose": self.pose,
                    "edge": gap["edge"] if gap else None, "kind": gap["kind"] if gap else "?"}

    def _reencounter(self, t: float) -> None:
        self.reenc.append(t)
        c = self.cur
        if c is None:
            return
        self.cur = None
        steps = [s for s in self.log[c["n0"]:] if s["kind"] != "probe"]
        self.eps.append({**c, "t_found": t, "dt": t - c["t_loss"], "pose_found": self.pose, "steps": len(steps),
                         "search_tilt": sum(1 for s in steps if s["state"] == "BUSCAR" and s["tilt"])})


def load_modules(tracker_dir: str) -> dict:
    sys.path.insert(0, os.path.abspath(tracker_dir))
    for name in ("geofence", "controller"):
        sys.modules.pop(name, None)
    import controller  # noqa: E402
    import geofence  # noqa: E402
    return {"controller": controller, "geofence": geofence}


def summarize(sim: Sim, t0: float, t1: float) -> dict:
    cfg = sim.cfg
    steps = sim.log
    per_min, gated = collections.Counter(), collections.Counter()
    for s in steps:
        per_min[int(s["t"] // 60)] += 1
        if s["kind"] in ("track", "search"):
            gated[int(s["t"] // 60)] += 1
    short = [e for e in sim.eps if e["kind"] == "excursion"]
    by_kind = collections.Counter(s["kind"] for s in steps)
    tilt_search = [s for s in steps if s["state"] == "BUSCAR" and s["tilt"] and s["kind"] == "search"]
    useful = lambda s: any(0 <= r - (s["t"] + sim.step_s) <= getattr(cfg, "useful_window_s", 15.0) for r in sim.reenc)  # noqa: E731
    drift = [abs(h["drift"][1]) for h in sim.home_reached]
    return {
        "tracker": os.path.abspath(sim.m["controller"].__file__),
        "window_h": round((t1 - t0) / 3600, 2),
        "world_gaps": len(sim.world.gaps), "world_gaps_excursion": sum(1 for g in sim.world.gaps if g["kind"] == "excursion"),
        "episodes_short": len(short), "refound_short": len(short),
        "refound_median_s": round(statistics.median([e["dt"] for e in short]), 1) if short else None,
        "refound_mean_s": round(statistics.mean([e["dt"] for e in short]), 1) if short else None,
        "steps_per_episode": round(statistics.mean([e["steps"] for e in short]), 2) if short else None,
        "search_tilt_steps": len(tilt_search),
        "useless_search_tilt_steps": sum(1 for s in tilt_search if not useful(s)),
        "steps_total": len(steps), "steps_by_kind": dict(by_kind),
        "probes": sim.probes, "probe_steps": by_kind.get("probe", 0),
        "patrol_steps": by_kind.get("patrol", 0), "home_steps": by_kind.get("home", 0),
        "gated_moves_per_min_max": max(gated.values(), default=0), "max_moves_per_min_cfg": cfg.max_moves_per_min,
        "all_steps_per_min_max": max(per_min.values(), default=0),
        "home_reached": len(sim.home_reached),
        "home_elev_off_at_arrival_mean": round(statistics.mean(drift), 2) if drift else None,
        "home_parked_off_tol_pct": round(100 * sim.idle_off_s / sim.idle_s, 1) if sim.idle_s else None,
        "end_pose": list(sim.pose),
        "geofence_violations": len(sim.violations), "violations_sample": sim.violations[:5],
        "alerts": dict(sim.alerts), "paused": sim.paused, "visible_s": round(sim.vis_s),
        "episodes": [{k: (round(v, 1) if isinstance(v, float) else v) for k, v in e.items() if k != "n0"}
                     for e in sim.eps][:300],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tracker-dir", required=True)
    ap.add_argument("--decisions", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--camera", required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--overlay", help="JSON file merged over the camera config (e.g. the v4 keys)")
    ap.add_argument("--motor", default="", help="real step sizes, e.g. up=14,down=9")
    ap.add_argument("--excursion", type=float, default=0.35)
    ap.add_argument("--gap-s", type=float, default=12.0)
    ap.add_argument("--absent-s", type=float, default=240.0)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    t0, t1 = parse_ts(a.start), parse_ts(a.end)
    with open(a.config, encoding="utf-8") as f:
        raw = json.load(f)
    cam = next(c for c in raw["cameras"] if c["name"] == a.camera)
    if a.overlay:
        with open(a.overlay, encoding="utf-8") as f:
            cam = {**cam, **json.load(f)}
    cam = {k: v for k, v in cam.items() if not k.startswith("_")}
    motor = {k: float(v) for k, v in (kv.split("=") for kv in a.motor.split(",") if kv)}
    mods = load_modules(a.tracker_dir)
    recs = load_records(a.decisions, a.camera, t0 - 300, t1 + 300)
    sim = Sim(mods, cam, recs, motor, a.gap_s, a.absent_s, a.excursion)
    t = t0
    while t < t1:
        sim.tick(t)
        t += 1.0
    res = summarize(sim, t0, t1)
    res["excursion"] = a.excursion
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1, default=str)
    print(json.dumps({k: v for k, v in res.items() if k not in ("episodes", "violations_sample")}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
