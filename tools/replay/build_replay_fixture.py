#!/usr/bin/env python3
"""Build an ANONYMISED no-regression fixture from a live tracker decision log.

    python3 tools/replay/build_replay_fixture.py --decisions <site>/data/decisions.jsonl \
        --config <site>/tracker.json --out tracker/tests/fixtures/replay_fixture.jsonl.gz

What is kept: relative times (t=0 at the first record), motor poses (angle/elevation units), normalised
boxes, labels, scores, counts, modes and the resolved geofence numbers.
What is dropped/replaced: camera names (cam1..N), Frigate event ids (o1..N), absolute timestamps,
waypoint names (wp1..N), zone notes (zone-N), comments, map paths. No images, no network data.

Then generate the golden answers with the reference controller (see tests/test_fixture_replay.py docstring).
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys

SERVICE_PROBES = ("entrando en live", "revalidar pose")


def anonymise_config(raw: dict, cam_alias: str, gf_start: dict | None) -> dict:
    cfg = {k: v for k, v in raw.items() if not k.startswith("_") and k not in ("comment", "geofence", "waypoints")}
    cfg["name"] = cam_alias
    cfg["waypoints"] = [{"name": f"wp{i + 1}", "pose": w["pose"]} for i, w in enumerate(raw.get("waypoints") or [])]
    zone = iter(range(1, 1000))
    gf: dict = {}
    src = gf_start or raw.get("geofence") or {}
    for kind in ("track", "transit", "forbidden"):
        gf[kind] = [{"angle": b["angle"], "elevation": b["elevation"], "note": f"zone-{next(zone)}"}
                    for b in src.get(kind) or []]
    if src.get("home") is not None:
        gf["home"] = src["home"]
    lim = (raw.get("geofence") or {}).get("limits")
    if lim:
        gf["limits"] = lim
    cfg["geofence"] = gf
    return cfg


def build(decisions: str, config: str) -> list[dict]:
    with open(config, encoding="utf-8") as f:
        cams = {c["name"]: c for c in json.load(f)["cameras"]}
    recs = []
    with open(decisions, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                recs.append(json.loads(line))
    t0 = recs[0]["ts"]
    alias = {name: f"cam{i + 1}" for i, name in enumerate(cams)}
    ids: dict[str, str] = {}
    out: list[dict] = []
    seg_of: dict[str, int] = {}
    last_pose: dict[str, tuple] = {}
    nseg = 0
    n = 0

    def rel(x):
        return round(float(x) - t0, 3)

    for r in recs:
        cam = r.get("camera")
        if cam not in cams:
            continue
        ev = r.get("event")
        if ev == "start":
            seg_of[cam] = nseg
            out.append({"seg": nseg, "camera": alias[cam], "config": anonymise_config(cams[cam], alias[cam], r.get("geofence"))})
            nseg += 1
            last_pose.pop(cam, None)
            continue
        if cam not in seg_of:
            continue
        seg, t = seg_of[cam], rel(r["ts"])
        pose, src = r.get("pose"), r.get("pose_source")
        if pose and src == "read" and last_pose.get(cam) != (tuple(pose), src):
            out.append({"seg": seg, "t": t, "k": "pose", "pose": pose})
        last_pose[cam] = (tuple(pose) if pose else None, src)
        if ev == "decision":
            d = r.get("decision") or {}
            if d.get("action") == "probe" and not d.get("state") and str(d.get("reason", "")).startswith(SERVICE_PROBES):
                continue
            trig = r.get("trigger")
            det = None
            if trig:
                oid = ids.setdefault(trig["id"], f"o{len(ids) + 1}")
                det = {"id": oid, "label": trig["label"], "score": trig["score"], "box": trig["box"],
                       "frame_time": rel(trig["frame_time"]), "stationary": trig.get("stationary", False)}
            n += 1
            out.append({"seg": seg, "i": n, "t": t, "k": "decide", "mode": r.get("mode"),
                        "counts": r.get("counts") or {}, "det": det})
        elif ev in ("executed", "home_step", "patrol_step"):
            res = r.get("result") or {}
            if not res.get("dir"):
                continue
            kind = {"executed": "track", "home_step": "home", "patrol_step": "patrol"}[ev]
            out.append({"seg": seg, "t": t, "k": "move", "dir": res["dir"], "after": res.get("after"),
                        "limit": bool(res.get("limit")), "kind": kind})
        elif ev == "probe":
            for res in r.get("results") or []:
                if res and res.get("dir"):
                    out.append({"seg": seg, "t": t, "k": "move", "dir": res["dir"], "after": res.get("after"),
                                "limit": bool(res.get("limit")), "kind": "probe"})
        elif ev == "home_reached":
            out.append({"seg": seg, "t": t, "k": "home_reached"})
    # keep only segments that contain decisions
    live_segs = {x["seg"] for x in out if x.get("k") == "decide"}
    return [x for x in out if x["seg"] in live_segs]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--decisions", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    fx = build(a.decisions, a.config)
    opener = gzip.open if a.out.endswith(".gz") else open
    with opener(a.out, "wt", encoding="utf-8") as f:
        for x in fx:
            f.write(json.dumps(x, separators=(",", ":")) + "\n")
    print(f"{sum(1 for x in fx if x.get('k') == 'decide')} decisions, {sum(1 for x in fx if 'config' in x)} segments -> {a.out}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
