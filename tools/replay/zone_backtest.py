#!/usr/bin/env python3
"""Backtest zone alerts against the tracker's own decision log (no camera, no sound, read-only).

Every `decisions.jsonl` record that carries a `trigger` (the Frigate detection the tracker acted on) and a `pose`
is fed, in time order, to the same `ZoneEngine` the tracker runs live. Records written while the camera was moving
(`moved: true` within --moving-s) are passed as `moving=True`, exactly like live.

    python3 tools/replay/zone_backtest.py --decisions <site>/data/decisions.jsonl* --config <site>/tracker.json
    # sweep a parameter grid (each key=v1,v2 multiplies the grid) for zone index 0:
    python3 tools/replay/zone_backtest.py ... --grid min_score=0.5,0.7 dwell_s=1,2,3 exit_grace_s=0,2
    # score against human-reviewed ground truth (Frigate object ids that really were in the zone):
    python3 tools/replay/zone_backtest.py ... --truth confirmed_ids.txt

Ground truth matters: a high detector score does not mean the object was in the zone (shadows, objects, a pet on
the floor right behind the zone). Review snapshots by eye, list the true ids, then pick the strictest parameters
that still fire on all of them and on nothing else.
"""
from __future__ import annotations

import argparse
import bisect
import glob
import itertools
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tracker"))
from controller import Detection  # noqa: E402
from zones import ZoneEngine  # noqa: E402


def load(paths: list[str], camera: str | None) -> tuple[list[dict], list[float]]:
    recs, moves = [], []
    for p in sorted({f for pat in paths for f in glob.glob(pat)}):
        with open(p, encoding="utf-8") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if camera and d.get("camera") != camera:
                    continue
                if d.get("moved"):
                    moves.append(d["ts"])
                if d.get("trigger") and d.get("pose"):
                    recs.append(d)
    recs.sort(key=lambda d: d["ts"])
    moves.sort()
    return recs, moves


def run(zcfg: dict, recs: list[dict], moves: list[float], moving_s: float) -> list[dict]:
    cams = {d["camera"] for d in recs}
    eng = ZoneEngine.from_config(zcfg, cams)
    hits = []
    for d in recs:
        i = bisect.bisect_right(moves, d["ts"]) - 1
        moving = i >= 0 and d["ts"] - moves[i] < moving_s
        tr = d["trigger"]
        det = Detection(camera=d["camera"], label=tr["label"], box=tuple(tr["box"]), score=tr["score"],
                        frame_time=tr.get("frame_time", d["ts"]), obj_id=tr["id"])
        for h in eng.check(det, tuple(d["pose"]), d.get("uncertainty") or 0, moving, d["ts"]):
            hits.append({"ts": d["ts"], "local": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(d["ts"])),
                         "zone": h.zone, "obj": h.obj_id, "score": round(h.score, 3),
                         "abs": ([round(v, 1) for v in h.abs_pose] if h.abs_pose else None)})
    return hits


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--decisions", nargs="+", required=True, help="decisions.jsonl files or globs")
    ap.add_argument("--config", required=True, help="tracker.json with a zone_alerts section")
    ap.add_argument("--camera")
    ap.add_argument("--zone", type=int, default=0, help="index of the zone the --grid applies to")
    ap.add_argument("--grid", nargs="*", default=[], help="key=v1,v2 ... (numbers or JSON lists)")
    ap.add_argument("--truth", help="file with confirmed object ids (one per line)")
    ap.add_argument("--moving-s", type=float, default=2.0, help="treat the camera as moving this long after a move")
    a = ap.parse_args()

    with open(a.config, encoding="utf-8") as fh:
        base = json.load(fh)["zone_alerts"]
    recs, moves = load(a.decisions, a.camera)
    print(f"{len(recs)} detections with pose, {len({d['trigger']['id'] for d in recs})} objects, "
          f"{len(moves)} moves", file=sys.stderr)
    truth = set()
    if a.truth:
        with open(a.truth, encoding="utf-8") as fh:
            truth = {ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")}

    keys, values = [], []
    for g in a.grid:
        k, v = g.split("=", 1)
        keys.append(k)
        values.append([json.loads(x) for x in (v.split(";") if v.startswith("[") else v.split(","))])
    for combo in itertools.product(*values) if keys else [()]:
        cfg = json.loads(json.dumps(base))
        cfg["zones"][a.zone].update(dict(zip(keys, combo)))
        hits = run(cfg, recs, moves, a.moving_s)
        row = {"params": dict(zip(keys, combo)), "hits": len(hits)}
        if truth:
            got = {h["obj"] for h in hits}
            row.update(tp=len(got & truth), fp=len(got - truth), missed=sorted(truth - got))
        print(json.dumps(row))
        for h in hits:
            print("   ", json.dumps(h))
    return 0


if __name__ == "__main__":
    sys.exit(main())
