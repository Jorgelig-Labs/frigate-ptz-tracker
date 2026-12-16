#!/usr/bin/env python3
"""Sweep a Xiaomi PTZ camera to its mechanical limits and report pan/tilt ranges.

Uses the patched go2rtc endpoint POST /api/xiaomi/ptz?src=CAM&dir=...&ms=N, which
moves, ALWAYS stops the motor, and returns the motor state (cmd 0x113):
{"ret":0,"angle":X,"elevation":Y}.

Fix vs. the first version: the position is not always in `reply`. Depending on
the firmware it arrives in the top-level `angle`/`elevation` fields, in `reply`
(JSON text), or hex-encoded in `hex`/`stop` (prefixed with 00000113). This
script checks all of them, and optionally listens on /api/xiaomi/motor in
parallel as a last resort.

Usage:
  GO2RTC_API=http://127.0.0.1:1984 python3 ptz_sweep.py CAM [CAM...] [--ms 800] [--max-steps 40]
Move only ONE camera at a time.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request

BASE = os.environ.get("GO2RTC_API", "http://127.0.0.1:1984").rstrip("/")
POS_RE = re.compile(r'"angle"\s*:\s*(-?[\d.]+)\s*,\s*"elevation"\s*:\s*(-?[\d.]+)')


def parse_pos(blob):
    """Last angle/elevation found in a text or hex blob (hex may start with 00000113)."""
    if not blob:
        return None
    found = None
    for m in POS_RE.finditer(blob):
        found = (float(m.group(1)), float(m.group(2)))
    if found:
        return found
    h = blob.strip()
    if re.fullmatch(r"[0-9a-fA-F]+", h) and len(h) % 2 == 0:
        raw = bytes.fromhex(h)
        if raw[:4] == b"\x00\x00\x01\x13":
            raw = raw[4:]
        return parse_pos(raw.decode("utf-8", "ignore")) if b"{" in raw else None
    return None


def http(url, method="GET", timeout=30):
    req = urllib.request.Request(url, method=method, data=b"" if method == "POST" else None)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def listen_motor(cam, seconds, box):
    """Collect positions the camera reports on the command channel for `seconds`."""
    try:
        data = json.loads(http(f"{BASE}/api/xiaomi/motor?src={urllib.parse.quote(cam)}&seconds={seconds}",
                               timeout=seconds + 15))
        for m in data.get("messages", []):
            p = parse_pos(m.get("text", "")) or parse_pos(m.get("hex", ""))
            if p:
                box.append(p)
    except Exception as e:  # noqa: BLE001
        box.append(("err", str(e)))


def ptz(cam, direction, ms=None, listen=True, timeout=25):
    """Move (+automatic stop). Returns ((angle, elevation) | None, error | None)."""
    box = []
    t = None
    if listen:
        secs = max(3, int((ms or 400) / 1000) + 3)
        t = threading.Thread(target=listen_motor, args=(cam, secs, box), daemon=True)
        t.start()
        time.sleep(0.3)
    params = {"src": cam, "dir": direction}
    if ms:
        params["ms"] = int(ms)
    pos, err = None, None
    try:
        raw = json.loads(http(f"{BASE}/api/xiaomi/ptz?{urllib.parse.urlencode(params)}", "POST", timeout))
        if "angle" in raw and "elevation" in raw:
            pos = (float(raw["angle"]), float(raw["elevation"]))
        for key in ("reply", "hex", "stop"):
            pos = parse_pos(str(raw.get(key) or "")) or pos
        if pos is None:
            err = f"no position in reply: {json.dumps(raw)[:160]}"
    except Exception as e:  # noqa: BLE001
        err = str(e)
    if t:
        t.join(timeout=15)
        seen = [p for p in box if p and p[0] != "err"]
        if seen:
            pos, err = seen[-1], None
    return pos, err


def stop(cam):
    try:
        http(f"{BASE}/api/xiaomi/ptz?{urllib.parse.urlencode({'src': cam, 'dir': 'stop'})}", "POST", 20)
    except Exception:  # noqa: BLE001
        pass


def sweep(cam, direction, ms, max_steps, stall):
    readings, errors, same = [], 0, 0
    for _ in range(max_steps):
        pos, err = ptz(cam, direction, ms)
        if pos is None:
            errors += 1
            if errors >= 5 and not readings:
                return {"steps": 0, "error": err}
            continue
        if readings and pos == readings[-1]:
            same += 1
            if same >= stall:
                readings.append(pos)
                break
        else:
            same = 0
        readings.append(pos)
    if not readings:
        return {"steps": 0, "error": "no position read-back"}
    a = [r[0] for r in readings]
    e = [r[1] for r in readings]
    return {"steps": len(readings), "angle": [min(a), max(a)], "elev": [min(e), max(e)],
            "last": readings[-1], "missing": errors}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cams", nargs="+")
    ap.add_argument("--ms", type=int, default=800, help="motor run time per move (default 800)")
    ap.add_argument("--max-steps", type=int, default=40)
    ap.add_argument("--stall", type=int, default=2, help="equal readings in a row = limit reached")
    ap.add_argument("--dirs", default="left,right,up,down")
    args = ap.parse_args()
    for cam in args.cams:
        print(f"\n{'=' * 64}\nCAMERA: {cam}\n{'=' * 64}")
        try:
            pos, err = ptz(cam, "left", 80)
            print("  start position:", pos, err or "")
            for d in args.dirs.split(","):
                print(f"  {d:6s} -> {sweep(cam, d, args.ms, args.max_steps, args.stall)}", flush=True)
                time.sleep(1.0)
            pos, err = ptz(cam, "right", 80)
            print("  final position:", pos, err or "")
        finally:
            stop(cam)
    return 0


if __name__ == "__main__":
    sys.exit(main())
