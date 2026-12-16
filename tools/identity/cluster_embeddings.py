#!/usr/bin/env python3
"""Cluster crops into candidate individuals (identity step 2). CPU only; heavy deps are optional extras:
    pip install torch torchvision scikit-learn pillow numpy

Strategy: MobileNetV2 `features`+avgpool (1280-d, L2-normalised) embeddings; partition by
Frigate label first (a generic ImageNet model mixes species), then agglomerative clustering with cosine
distance + average linkage inside each label. Crops whose manifest already has a `sub_label` act as anchors:
the distance between two different anchors calibrates the threshold (typical: 0.45-0.48).

  python3 cluster_embeddings.py --crops /tmp/crops --out /tmp/crops/clusters.json --threshold dog=0.45,cat=0.48
Output: clusters.json [{...manifest, cluster, label}] + clusters_report.json (sizes, anchors per cluster).
Review the clusters by eye, then name them in a mapping file for export_dataset.py.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter


def embed(paths, batch_size=32):
    import numpy as np
    import torch
    from PIL import Image
    from torchvision.models import MobileNet_V2_Weights, mobilenet_v2
    torch.set_num_threads(max(1, (os.cpu_count() or 2) // 2))
    model = mobilenet_v2(weights=MobileNet_V2_Weights.DEFAULT).eval()
    feats, batch, keep = [], [], []

    def flush():
        if batch:
            with torch.no_grad():
                f = model.features(torch.stack(batch))
                f = torch.nn.functional.adaptive_avg_pool2d(f, 1).flatten(1)
                feats.append(torch.nn.functional.normalize(f, dim=1).numpy().astype("float32"))
            batch.clear()
    for i, p in enumerate(paths):
        try:
            im = Image.open(p).convert("RGB").resize((224, 224))
        except Exception:  # noqa: BLE001
            continue
        batch.append(torch.from_numpy(np.array(im)).permute(2, 0, 1).float() / 255.0)
        keep.append(i)
        if len(batch) == batch_size:
            flush()
    flush()
    return (np.concatenate(feats) if feats else np.zeros((0, 1280), "float32")), keep


def cluster(X, thresh):
    import numpy as np
    from sklearn.cluster import AgglomerativeClustering
    if len(X) < 2:
        return [0] * len(X)
    D = 1.0 - X @ X.T
    np.fill_diagonal(D, 0.0)
    D = np.clip(D, 0.0, 2.0)
    return AgglomerativeClustering(n_clusters=None, distance_threshold=thresh, metric="precomputed",
                                   linkage="average").fit_predict(D).tolist()


def parse_thresholds(s, default=0.45):
    out = {}
    for part in filter(None, s.split(",")):
        k, _, v = part.partition("=")
        out[k] = float(v)
    out.setdefault("*", default)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--crops", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--threshold", default="dog=0.45,cat=0.48")
    a = ap.parse_args(argv)
    th = parse_thresholds(a.threshold)
    with open(os.path.join(a.crops, "manifest.json"), encoding="utf-8") as f:
        manifest = [m for m in json.load(f) if os.path.exists(os.path.join(a.crops, m["file"]))]
    X, keep = embed([os.path.join(a.crops, m["file"]) for m in manifest])
    manifest = [manifest[i] for i in keep]
    out, report = [], {}
    for label in sorted({m["label"] for m in manifest}):
        ids = [i for i, m in enumerate(manifest) if m["label"] == label]
        labels = cluster(X[ids], th.get(label, th["*"]))
        order = {c: n + 1 for n, (c, _) in enumerate(Counter(labels).most_common())}
        anchors: dict = {}
        for local, gi in enumerate(ids):
            c = order[labels[local]]
            out.append({**manifest[gi], "cluster": c})
            if manifest[gi].get("sub_label"):
                anchors.setdefault(manifest[gi]["sub_label"], Counter())[c] += 1
        report[label] = {"threshold": th.get(label, th["*"]), "sizes": dict(Counter(order[x] for x in labels)),
                         "anchors": {k: dict(v) for k, v in anchors.items()}}
        print(f"{label}: {len(set(labels))} clusters {report[label]['sizes']}", file=sys.stderr)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    with open(a.out.replace(".json", "_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
