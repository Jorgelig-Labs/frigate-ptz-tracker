#!/usr/bin/env python3
"""Borra de Frigate los eventos de un label (p. ej. person) y las grabaciones de esos momentos.

Solo usa la API HTTP de Frigate (sin tocar la base). Por defecto es DRY-RUN: cuenta y no borra.
Irreversible con --apply: haz antes una copia de frigate.db (ver docs/troubleshooting.md#borrado-por-label).

  python3 tools/frigate_purge_label.py --label person                # cuenta
  python3 tools/frigate_purge_label.py --label person --apply        # borra eventos + grabaciones
  python3 tools/frigate_purge_label.py --label person --apply --events-only

--base: puerto interno sin auth (5000 dentro del contenedor de Frigate, rol admin) o la URL con token.
Solo stdlib.
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request


def call(base, method, path, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base.rstrip("/") + path, method=method, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"null")


def list_events(base, label):
    out, before = [], None
    while True:
        q = {"labels": label, "limit": 500}
        if before:
            q["before"] = before
        page = call(base, "GET", "/api/events?" + urllib.parse.urlencode(q))
        if not page:
            return out
        out += page
        nxt = min(e["start_time"] for e in page)
        if before is not None and nxt >= before:
            return out
        before = nxt
        if len(page) < 500:
            return out


def merge_ranges(events, pad):
    per = {}
    for e in events:
        end = e.get("end_time") or e["start_time"] + 60
        per.setdefault(e["camera"], []).append([e["start_time"] - pad, end + pad])
    merged = {}
    for cam, rng in per.items():
        m = []
        for s, e in sorted(rng):
            if m and s <= m[-1][1]:
                m[-1][1] = max(m[-1][1], e)
            else:
                m.append([s, e])
        merged[cam] = m
    return merged


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="http://127.0.0.1:5000")
    ap.add_argument("--label", required=True)
    ap.add_argument("--pad", type=float, default=5.0, help="segundos de margen en las grabaciones")
    ap.add_argument("--events-only", action="store_true", help="no borrar grabaciones")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    events = list_events(a.base, a.label)
    ranges = merge_ranges(events, a.pad)
    print(f"label={a.label} eventos={len(events)} rangos_de_grabacion={ {c: len(r) for c, r in ranges.items()} }")
    if not a.apply:
        print("dry-run: no se borro nada (usa --apply)")
        return 0
    if not a.events_only:
        for cam, rng in ranges.items():
            for s, e in rng:
                call(a.base, "DELETE", f"/api/recordings/start/{s}/end/{e}?cameras={cam}")
    ids = [e["id"] for e in events]
    done = 0
    for i in range(0, len(ids), 50):
        r = call(a.base, "DELETE", "/api/events/", {"event_ids": ids[i:i + 50]})
        done += len(r.get("deleted_events", []))
    print(f"borrados eventos={done}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
