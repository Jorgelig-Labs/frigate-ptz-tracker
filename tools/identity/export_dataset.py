#!/usr/bin/env python3
"""Export reviewed clusters / labelled crops as a Frigate `classification.custom` dataset (identity step 3).

Frigate 0.17+/0.18 custom object classification reads training images from
    /media/frigate/clips/<model_name>/dataset/<class_name>/*.jpg|png
(host side: <frigate storage>/clips/<model_name>/dataset/<class_name>/). With
`object_config.classification_type: sub_label` the winning class becomes the event `sub_label`, which the
tracker can prefer or require per target (`identity`, `identity_required`). Train/retrain from the Frigate UI
(Classification) after exporting. Class names are YOURS: they live in the mapping file, never in this repo.

  python3 export_dataset.py --clusters /tmp/crops/clusters.json --crops /tmp/crops \
      --mapping mapping.json --dest <frigate-storage>/clips/<model>/dataset [--dry-run]
mapping.json: {"dog": {"1": "class_a", "2": "class_b", "3": "none"}, "cat": {"1": "class_c"}}
  - cluster -> class name; "none"/"" skips it. A Frigate classification model also needs a `none` class
    (background / other individuals) - map mixed clusters to "none" to fill it.
Never deletes anything in --dest; existing files with the same name are kept.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys

SAFE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clusters", required=True)
    ap.add_argument("--crops", required=True)
    ap.add_argument("--mapping", required=True)
    ap.add_argument("--dest", required=True)
    ap.add_argument("--keep-none", action="store_true", help="export clusters mapped to 'none' into dataset/none")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    with open(a.clusters, encoding="utf-8") as f:
        clusters = json.load(f)
    with open(a.mapping, encoding="utf-8") as f:
        mapping = json.load(f)
    counts: dict = {}
    for m in clusters:
        cls = (mapping.get(m["label"]) or {}).get(str(m["cluster"]))
        if not cls or (cls == "none" and not a.keep_none):
            continue
        if not SAFE.match(cls):
            print(f"nombre de clase invalido: {cls!r}", file=sys.stderr)
            return 2
        src = os.path.join(a.crops, m["file"])
        dst_dir = os.path.join(a.dest, cls)
        dst = os.path.join(dst_dir, os.path.basename(m["file"]))
        counts[cls] = counts.get(cls, 0) + 1
        if a.dry_run or os.path.exists(dst):
            continue
        os.makedirs(dst_dir, exist_ok=True)
        shutil.copy2(src, dst)
    print(json.dumps({"dest": a.dest, "per_class": counts, "dry_run": a.dry_run}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
