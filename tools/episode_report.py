#!/usr/bin/env python3
"""Summarise how well the tracker finds a pet again after losing it (and how much it moves doing so).

    python3 tools/episode_report.py --decisions data/decisions.jsonl --camera cam1 [--since 2026-12-06T12:00]
        [--until ...] [--config tracker.json] [--json]

Works on both log generations:
  * v4 logs have `search_episode` records (exit edge, hint used, time to re-find, steps, useless tilt steps);
  * older logs are reconstructed from the decision stream (BUSCAR/PATRULLA/HOME decisions + detections).
Also reports probes, motor steps per minute, HOME drift (`home_reached` vs HOME) and, with --config, the number of
logged poses inside a forbidden zone (must be 0).

"Useless tilt step": a BUSCAR (side-search) tilt step that was not followed by the pet being seen again within
--useful-s seconds.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import json
import os
import statistics
import sys

STEP_EVENTS = ("executed", "patrol_step", "home_step", "recover_step")


def ts(s: str | None) -> float | None:
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return datetime.datetime.fromisoformat(s).timestamp()


def load(path: str, camera: str, t0, t1) -> list[dict]:
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("camera") != camera:
                continue
            if (t0 and r["ts"] < t0) or (t1 and r["ts"] > t1):
                continue
            out.append(r)
    return out


def step_dirs(r: dict) -> list[str]:
    """Motor directions actually commanded by one record (probe = 2 steps)."""
    ev = r.get("event")
    if ev == "probe":
        return [x.get("dir") for x in r.get("results", [])]
    if ev in STEP_EVENTS:
        d = (r.get("result") or {}).get("dir")
        return [d] if d else []
    return []


def legacy_episodes(recs: list[dict], useful_s: float) -> list[dict]:
    """Rebuild episodes from decisions: opens at the first BUSCAR/PATRULLA decision after a sighting,
    closes at the next record carrying a detection."""
    eps, cur, last_seen = [], None, None
    for r in recs:
        ev = r.get("event")
        if ev == "decision":
            d = r.get("decision") or {}
            if r.get("trigger") and (r["trigger"].get("label") in ("dog", "cat") or True) and d.get("target"):
                if cur is not None:
                    steps = cur["steps"]
                    cur["tilt_ends"] = [t for t in cur["tilt_ends"]]
                    cur["useless_tilt_steps"] = sum(1 for t in cur["tilt_ends"] if not (0 <= r["ts"] - t <= useful_s))
                    cur.update(outcome="refound", t_found=r["ts"], dt_found=r["ts"] - cur["t_loss"], found_pose=r.get("pose"))
                    cur.pop("tilt_ends", None)
                    eps.append(cur)
                    cur = None
                last_seen = r["ts"]
            elif d.get("state") in ("BUSCAR", "PATRULLA") and cur is None and last_seen is not None:
                cur = {"t_loss": last_seen, "loss_pose": r.get("pose"), "edge": None, "hint": None, "steps": 0,
                       "search_tilt_steps": 0, "tilt_ends": [], "legacy": True}
        elif cur is not None:
            n = step_dirs(r)
            cur["steps"] += len(n) if r.get("event") != "probe" else 0
            if r.get("event") == "executed" and r.get("state") == "BUSCAR" or \
                    (r.get("event") == "executed" and (r.get("action") == "move")):
                for dname in n:
                    if dname in ("up", "down"):
                        cur["search_tilt_steps"] += 1
                        cur["tilt_ends"].append(r["ts"])
            if r.get("event") == "home_reached":
                cur.update(outcome="lost", t_found=None, dt_found=None)
                cur["useless_tilt_steps"] = cur["search_tilt_steps"]
                cur.pop("tilt_ends", None)
                eps.append(cur)
                cur = None
    return eps


def pct(a, b):
    return round(100.0 * a / b, 1) if b else None


def report(recs: list[dict], home=None, tol=2.0, useful_s=15.0, forbidden_check=None) -> dict:
    if not recs:
        return {"records": 0}
    span = recs[-1]["ts"] - recs[0]["ts"]
    v4 = [r for r in recs if r.get("event") == "search_episode"]
    eps = v4 if v4 else legacy_episodes(recs, useful_s)
    refound = [e for e in eps if e.get("outcome") == "refound"]
    dts = [e["dt_found"] for e in refound if e.get("dt_found") is not None]
    by_edge = collections.Counter(e.get("edge") or "?" for e in eps)
    hints = collections.Counter(e.get("hint") or "none" for e in eps)
    probes = [r for r in recs if r.get("event") == "probe"]
    per_min = collections.Counter()
    gated = collections.Counter()
    for r in recs:
        for _ in step_dirs(r):
            per_min[int(r["ts"] // 60)] += 1
        if r.get("event") == "executed":
            gated[int(r["ts"] // 60)] += 1
    homes = [r for r in recs if r.get("event") == "home_reached"]
    drift = []
    if home:
        drift = [abs(r["pose"][1] - home[1]) for r in homes if r.get("pose")]
    viol = 0
    if forbidden_check:
        viol = sum(1 for r in recs if r.get("pose") and forbidden_check(tuple(r["pose"])))
    alerts = collections.Counter(r.get("alert") for r in recs if r.get("event") == "alert")
    return {
        "records": len(recs), "span_min": round(span / 60, 1), "log_format": "v4" if v4 else "reconstructed",
        "episodes": len(eps), "refound": len(refound), "refound_pct": pct(len(refound), len(eps)),
        "refound_median_s": round(statistics.median(dts), 1) if dts else None,
        "refound_mean_s": round(statistics.mean(dts), 1) if dts else None,
        "steps_per_episode": round(statistics.mean([e.get("steps", 0) for e in eps]), 2) if eps else None,
        "search_tilt_steps": sum(e.get("search_tilt_steps", 0) for e in eps),
        "useless_tilt_steps": sum(e.get("useless_tilt_steps", 0) for e in eps),
        "exit_edges": dict(by_edge), "hints_used": dict(hints),
        "door_found": sum(1 for e in refound if e.get("door_found")),
        "terrace_found": sum(1 for e in refound if e.get("terrace_found")),
        "flows": dict(collections.Counter(e.get("flow") or "none" for e in eps)),
        "unseen_hold_episodes": sum(1 for e in eps if e.get("hold_unseen")),
        "probes": len(probes), "probes_per_hour": round(len(probes) / (span / 3600), 1) if span > 0 else None,
        "motor_steps_total": sum(per_min.values()), "motor_steps_per_min_max": max(per_min.values(), default=0),
        "executed_moves_per_min_max": max(gated.values(), default=0),
        "home_reached": len(homes), "home_elev_drift_max": max(drift, default=None),
        "home_outside_tol": sum(1 for d in drift if d > tol) if home else None,
        "poses_in_forbidden": viol if forbidden_check else None,
        "alerts": dict(alerts),
        "errors": sum(1 for r in recs if r.get("event") == "error"),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--decisions", required=True)
    ap.add_argument("--camera", required=True)
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--config", help="tracker.json: HOME and forbidden zones of the camera")
    ap.add_argument("--home", help="A,E (overrides the config HOME)")
    ap.add_argument("--tol", type=float, default=2.0, help="HOME elevation tolerance for the drift count")
    ap.add_argument("--useful-s", type=float, default=15.0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    home, forb = None, None
    if a.config:
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, os.path.join(os.path.dirname(here), "tracker"))
        from geofence import from_config  # noqa: E402
        with open(a.config, encoding="utf-8") as f:
            cam = next(c for c in json.load(f)["cameras"] if c["name"] == a.camera)
        gf = from_config(cam.get("geofence") or {}, camera=a.camera)
        home = gf.home
        forb = lambda p: gf.forbidden_hit(p) is not None  # noqa: E731
    if a.home:
        home = tuple(float(x) for x in a.home.split(","))
    recs = load(a.decisions, a.camera, ts(a.since), ts(a.until))
    res = report(recs, home, a.tol, a.useful_s, forb)
    if a.json:
        print(json.dumps(res, indent=1))
    else:
        for k, v in res.items():
            print(f"{k:28} {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
