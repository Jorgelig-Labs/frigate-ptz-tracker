#!/usr/bin/env python3
"""Generate docs/configuration.md: every tracker.json key (camera, target, zone, calibration), every environment
variable and every alerts.json top-level key, with its default and the comment next to it in the code.

The code is the single source of truth: a key without an inline comment still gets a row (so nothing is missing),
and tracker/tests/test_config_reference.py fails when this file is stale, so a new key cannot ship undocumented.

    python3 tools/gen_config_ref.py            # rewrite docs/configuration.md
    python3 tools/gen_config_ref.py --check    # exit 1 if it would change
"""
from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "configuration.md")
sys.path.insert(0, os.path.join(ROOT, "tracker"))
from config_schema import (ALERT_KEYS, ALERTS_TOP, CONFIG_SERVICE, LAYERS, TRACKER_TOP,  # noqa: E402
                           dataclass_fields)


def env_vars() -> list[tuple[str, str, str]]:
    rows = {}
    for fn in sorted(os.listdir(os.path.join(ROOT, "tracker"))):
        if not fn.endswith(".py"):
            continue
        for line in open(os.path.join(ROOT, "tracker", fn), encoding="utf-8"):
            for m in re.finditer(r"""(?:environ|env)\.get\(\s*["']([A-Z][A-Z0-9_]+)["']\s*(?:,\s*([^)]*))?\)""", line):
                name, dflt = m.group(1), (m.group(2) or "").strip() or "—"
                c = line.split("#", 1)[1].strip() if "#" in line else ""
                rows.setdefault(name, (name, dflt, f"`{fn}`" + (f": {c}" if c else "")))
    return sorted(rows.values())


def table(rows, head=("Key", "Default", "Meaning")) -> str:
    def esc(s):
        return str(s).replace("|", "\\|")
    lines = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    for k, d, c in rows:
        lines.append(f"| `{esc(k)}` | `{esc(d)}` | {esc(c) or '—'} |")
    return "\n".join(lines)


def build() -> str:
    t = os.path.join(ROOT, "tracker")
    parts = [
        "# Configuration reference",
        "",
        "Generated from the code by `tools/gen_config_ref.py` (do not edit by hand; a test fails when it is stale).",
        "Modes and states: [modes.md](modes.md). Layers and protocols: [protocols.md](protocols.md). "
        "Zones walkthrough: [zone-alerts.md](zone-alerts.md).",
        "",
        "## Top level (`tracker.json`)",
        "",
        table(TRACKER_TOP),
        "",
        "## Config service (`tracker.json` → `config_service`)",
        "",
        "Runtime configuration over MQTT for a panel (Home Assistant): [config-service.md](config-service.md).",
        "",
        table(CONFIG_SERVICE),
        "",
        "## Camera (`tracker.json` → `cameras[]`)",
        "",
        table(dataclass_fields(os.path.join(t, "controller.py"), "CameraConfig")),
        "",
        "## Target (`targets[]` and `target_overrides{}`; a plain string is the label)",
        "",
        table(dataclass_fields(os.path.join(t, "controller.py"), "TargetSpec")),
        "",
        "## Layers (see protocols.md)",
        "",
        table(LAYERS),
        "",
        "## Zone (`tracker.json` → `zone_alerts.zones[]`)",
        "",
        table(dataclass_fields(os.path.join(t, "zones.py"), "Zone")),
        "",
        "## Alert player (`alerts.json`, top level)",
        "",
        table(ALERTS_TOP),
        "",
        "## Alert (`alerts.json` → `alerts{}`)",
        "",
        table(ALERT_KEYS),
        "",
        "## Environment variables",
        "",
        table(env_vars(), head=("Variable", "Default", "Read in")),
        "",
    ]
    return "\n".join(parts)


def main(argv) -> int:
    text = build()
    old = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
    if "--check" in argv:
        if old != text:
            print("docs/configuration.md is stale: run python3 tools/gen_config_ref.py")
            return 1
        return 0
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
