#!/usr/bin/env python3
"""Summarize the petcam tracker decision log (decisions.jsonl).

Usage: python3 tools/petcam_log.py [path/to/decisions.jsonl] [--since-min N] [--camera CAM] [--tail N]
"""
import argparse
import collections
import json
import time


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default="data/decisions.jsonl")
    ap.add_argument("--since-min", type=float, default=0)
    ap.add_argument("--camera")
    ap.add_argument("--tail", type=int, default=0, help="also print the last N actions/moves")
    a = ap.parse_args()
    since = time.time() - a.since_min * 60 if a.since_min else 0
    recs = []
    with open(a.path, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("ts", 0) >= since and (not a.camera or r.get("camera") == a.camera):
                recs.append(r)
    if not recs:
        print("no records")
        return 0
    print(f"{len(recs)} records  {time.strftime('%H:%M:%S', time.localtime(recs[0]['ts']))}"
          f" -> {time.strftime('%H:%M:%S', time.localtime(recs[-1]['ts']))}")
    per = collections.defaultdict(collections.Counter)
    actions = []
    for r in recs:
        cam = r.get("camera")
        ev = r.get("event")
        if ev == "decision":
            d = r["decision"]
            per[cam][f"decision:{d['action']}"] += 1
            if d.get("blocked"):
                per[cam]["blocked:" + d["reason"].split(";")[-1].strip()[:50]] += 1
            if d.get("target"):
                per[cam]["pet_evaluations"] += 1
            if d["action"] != "none":
                actions.append(r)
        else:
            per[cam][f"event:{ev}"] += 1
            if ev in ("executed", "home_step", "probe", "home_blocked", "home_reached", "error"):
                actions.append(r)
    for cam, c in per.items():
        print(f"\n[{cam}]")
        for k, v in sorted(c.items()):
            print(f"  {v:6d}  {k}")
    for r in actions[-a.tail:] if a.tail else []:
        d = r.get("decision") or {}
        print(time.strftime("%H:%M:%S", time.localtime(r["ts"])), r["camera"], r["mode"], r.get("event"),
              d.get("action"), d.get("direction"), r.get("pose"), (d.get("reason") or r.get("reason") or "")[:90],
              r.get("result") or "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
