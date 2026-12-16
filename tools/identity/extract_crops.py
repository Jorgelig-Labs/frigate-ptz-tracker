#!/usr/bin/env python3
"""Extract object crops of one or more Frigate labels into a folder + manifest.json (identity step 1).

Two sources (no house paths hard-coded):
  --api URL       Frigate API (internal http://127.0.0.1:5000 inside the container, or https://HOST:8971 with
                  FRIGATE_USER/FRIGATE_PASSWORD). Uses /api/events/<id>/snapshot.jpg?crop=1 (Frigate crops it).
  --clips DIR     Frigate's clips folder (<cam>-<id>-clean.webp|png) + --events events.json (from the API).
                  NOTE: Frigate's box is [x, y, w, h] with x,y = TOP-LEFT corner (verified empirically: with
                  the centre convention the crop shows background).

  python3 extract_crops.py --api http://127.0.0.1:5000 --labels dog,cat --since-hours 240 --out /tmp/crops
Output: <out>/<label>_<event_id>.jpg|png and <out>/manifest.json [{file,id,label,camera,sub_label,t,size}].
Pillow is only needed for --clips. Keep the output OUTSIDE the repo (private images).
"""
from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import time
import urllib.parse
import urllib.request

MIN_SIZE = 24


def crop_from_box(img, box, pad=0.18):
    """box = [x, y, w, h] normalised, x,y top-left."""
    w, h = img.size
    x, y, bw, bh = box
    bw, bh = bw * (1 + pad), bh * (1 + pad)
    x0, y0 = int(max(0, x * w)), int(max(0, y * h))
    x1, y1 = int(min(w, (x + bw) * w)), int(min(h, (y + bh) * h))
    if x1 - x0 < MIN_SIZE or y1 - y0 < MIN_SIZE:
        return None
    return img.crop((x0, y0, x1, y1)).convert("RGB")


def sub_label_of(ev):
    s = ev.get("sub_label")
    return s[0] if isinstance(s, list) and s else s


class Api:
    def __init__(self, base):
        self.base = base.rstrip("/")
        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname, self.ctx.verify_mode = False, ssl.CERT_NONE
        self.cookie = None
        user, pw = os.environ.get("FRIGATE_USER"), os.environ.get("FRIGATE_PASSWORD")
        if user and pw:
            req = urllib.request.Request(f"{self.base}/api/login", method="POST",
                                         data=json.dumps({"user": user, "password": pw}).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, context=self.ctx, timeout=15) as r:
                for hd in r.headers.get_all("Set-Cookie") or []:
                    if hd.startswith("frigate_token="):
                        self.cookie = hd.split(";")[0]

    def get(self, path, params=None, raw=False):
        url = f"{self.base}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(url)
        if self.cookie:
            req.add_header("Cookie", self.cookie)
        with urllib.request.urlopen(req, context=self.ctx, timeout=30) as r:
            data = r.read()
        return data if raw else json.loads(data)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--api")
    src.add_argument("--clips")
    ap.add_argument("--events", help="--clips mode: JSON list of events (Frigate /api/events output)")
    ap.add_argument("--labels", default="dog,cat")
    ap.add_argument("--cameras", default="")
    ap.add_argument("--since-hours", type=float, default=240)
    ap.add_argument("--limit", type=int, default=2000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    labels = [x for x in a.labels.split(",") if x]
    os.makedirs(a.out, exist_ok=True)
    manifest = []
    if a.api:
        api = Api(a.api)
        params = {"labels": ",".join(labels), "after": int(time.time() - a.since_hours * 3600), "limit": a.limit,
                  "has_snapshot": 1, "include_thumbnails": 0}
        if a.cameras:
            params["cameras"] = a.cameras
        for ev in api.get("/api/events", params):
            try:
                img = api.get(f"/api/events/{ev['id']}/snapshot.jpg", {"crop": 1, "bbox": 0, "timestamp": 0}, raw=True)
            except Exception:  # noqa: BLE001
                continue
            name = f"{ev['label']}_{ev['id']}.jpg"
            with open(os.path.join(a.out, name), "wb") as f:
                f.write(img)
            manifest.append({"file": name, "id": ev["id"], "label": ev["label"], "camera": ev.get("camera"),
                             "sub_label": sub_label_of(ev), "t": ev.get("start_time")})
    else:
        from PIL import Image
        with open(a.events, encoding="utf-8") as f:
            events = json.load(f)
        for ev in events:
            box = (ev.get("data") or {}).get("box") or ev.get("box")
            if not box or ev.get("label") not in labels:
                continue
            path = next((os.path.join(a.clips, f"{ev['camera']}-{ev['id']}-clean.{ext}") for ext in ("webp", "png")
                         if os.path.exists(os.path.join(a.clips, f"{ev['camera']}-{ev['id']}-clean.{ext}"))), None)
            if not path:
                continue
            with Image.open(path) as im:
                crop = crop_from_box(im, box)
            if crop is None:
                continue
            name = f"{ev['label']}_{ev['id']}.png"
            crop.save(os.path.join(a.out, name))
            manifest.append({"file": name, "id": ev["id"], "label": ev["label"], "camera": ev.get("camera"),
                             "sub_label": sub_label_of(ev), "t": ev.get("start_time"), "size": list(crop.size)})
    with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    print(f"recortes: {len(manifest)} -> {a.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
