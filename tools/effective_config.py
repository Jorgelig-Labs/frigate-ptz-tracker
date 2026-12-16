#!/usr/bin/env python3
"""Effective configuration per camera: what each camera really runs once the layers are merged.

Layers (lowest first): built-in defaults < profile(s) = tracking protocols < site `defaults` < camera keys; zones:
`zone_alerts.defaults` < `zone_alerts.templates[...]` < zone keys; alerts: `alert_defaults` < alert keys.

    python3 tools/effective_config.py --tracker tracker.json --alerts alerts.json            # markdown, all cameras
    python3 tools/effective_config.py --tracker tracker.json --alerts alerts.json --camera cam1 --json

Read-only: never contacts a camera, MQTT or Frigate. Use it before and after a config change and diff the outputs.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tracker"))
from config_service import effective  # noqa: E402,F401  (shared with the runtime config service)


def markdown(eff: dict) -> str:
    lines = ["# Effective configuration", ""]
    for name, e in eff.items():
        lines += [f"## {name}", "",
                  f"- mode: `{e['mode']}` (allow_live={e['allow_live']}); mode_windows: "
                  + (", ".join(f"{w['mode']} {w['from']}-{w['to']}"
                               + (f" days={','.join(w['days'])}" if w.get('days') else "")
                               + (f" dates={','.join(w['dates'])}" if w.get('dates') else "")
                               for w in e["mode_windows"]) or "none"),
                  f"- protocols (profiles): `{e['protocols']}`",
                  "- targets: " + ", ".join(f"{t['label']} (p{t['priority']}"
                                            + (f", min {t['min_score']}" if t['min_score'] is not None else "") + ")"
                                            for t in e["targets"]),
                  f"- people: policy `{e['person_policy']}`, privacy_labels {e['privacy_labels']}, "
                  f"allow_person_tracking={e['allow_person_tracking']}",
                  f"- {len(e['from_defaults'])} keys from site defaults; camera overrides: "
                  + (", ".join(f"`{k}`" for k in e["camera_overrides"]) or "none")]
        for zz in e["zones"]:
            z = zz["zone"]
            lines.append(f"- zone `{z['name']}` labels {list(z['labels'])}, dwell {z['dwell_s']} s, schedule "
                         f"{z['schedule'] or '24 h'}, exempt_scope {z['exempt_scope']}")
            for an, a in zz["alerts"].items():
                if a is None:
                    lines.append(f"  - alert `{an}`: NOT DEFINED in alerts config")
                    continue
                lines.append(f"  - alert `{an}`: speakers {a.get('speakers')}, schedule {a.get('schedule') or '24 h'}, "
                             f"notify {'yes' if a.get('notify') else 'no'}, clip {'yes' if a.get('clip') else 'no'}")
        for w in e["warnings"]:
            lines.append(f"- warning: {w}")
        lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tracker", required=True)
    ap.add_argument("--alerts")
    ap.add_argument("--camera")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    with open(a.tracker, encoding="utf-8") as f:
        tcfg = json.load(f)
    acfg = None
    if a.alerts:
        with open(a.alerts, encoding="utf-8") as f:
            acfg = json.load(f)
    eff = effective(tcfg, acfg, dict(os.environ))
    if a.camera:
        eff = {a.camera: eff[a.camera]}
    print(json.dumps(eff, indent=1, ensure_ascii=False, default=str) if a.json else markdown(eff))
    return 0


if __name__ == "__main__":
    sys.exit(main())
