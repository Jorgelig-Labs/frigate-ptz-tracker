"""Coverage matrix: how every tracker/alert-player setting is managed from Home Assistant.

The key list comes from docs/configuration.md (generated from the tracker code), so a new tracker key that is not
classified here fails `tests/ha/test_coverage.py`. `python3 coverage_matrix.py` prints the markdown table that
docs/home-assistant-integration.md embeds between the COVERAGE markers (the test also checks it is not stale).

How:
* form       - a typed field in the panel (number, switch, select, time list, pose, calendar, protocol list...)
* json       - a JSON field of the panel or the raw JSON editor, validated locally and by the tracker dry run
* read-only  - shown in the panel, changed elsewhere on purpose
* no         - not possible from Home Assistant (with the reason)
"""
from __future__ import annotations

import re
import sys

HOW = ("form", "json", "read-only", "no")

# camera keys that are structures: edited as validated JSON fields inside the camera form
CAMERA_JSON = {
    "geofence": "nested boxes (home/limits/track/forbidden); JSON field with dry-run validation",
    "exit_hints": "list of hint objects; JSON field",
    "waypoints": "list of {name, pose}; JSON field (pose values can be copied from the live pose sensor)",
    "schedule": "list of day/night profiles with nested geofence; JSON field",
    "view_aliases": "list of alias groups; JSON field",
    "targets": "list of TargetSpec; JSON field (usually inherited from the protocols)",
    "ptz": "backend options object (credentials only as env var NAMES); JSON field",
    "name": "camera identity = Frigate camera name; adding/renaming a camera is a raw JSON edit of `cameras`",
}
CAMERA_FORM_SPECIAL = {
    "mode": "select (configured mode); the live mode is the mode select entity",
    "mode_windows": "calendar editor (mode, from/to time pickers, weekday chips, dates, note, lock checkbox, plain-language preview)",
    "profile": "protocol list built from the available profiles",
    "target_overrides": "targets tab: per label Follow yes/no (no = null), priority/min_score/min_area/identity, Remove adjustment",
    "allow_person_tracking": "protocols tab switch (explicit opt-in)",
    "allow_live": "switch",
    "privacy_pose": "pose field with 'use current pose'",
    "assumed_pose": "pose field with 'use current pose'",
    "frame": "pair field",
    "manual_step": "number (pose units; empty = one motor command); the PTZ pad's step selector overrides it per press",
    "manual_hold_s": "number (seconds the automatic logic waits after a manual PTZ command)",
    "allow_manual_in_privacy": "switch (manual PTZ in mode privacy; refused by default)",
}
ZONE_JSON = {"calibration": "per camera calibration object; JSON field with a key table, example, 'Insert example' and live validation"}
TARGET_JSON = frozenset({"aim", "head_fraction", "stationary_ignore_s", "stationary_max_move",
                         "stationary_release_on_motion", "stationary_action", "settle", "cooldown",
                         "confirm_updates", "max_moves_per_min", "double_step_x"})
LAYER_ROWS = {
    "defaults": ("form", "site defaults tab: schema form of every camera key"),
    "profile": ("form", "protocol list"),
    "zone_alerts.defaults": ("form", "zones tab, 'zone defaults' form"),
    "zone_alerts.templates": ("form", "zones tab, template forms (add/remove/rename)"),
    "template": ("form", "select in the zone form"),
    "zone_alerts.calibration": ("json", "per camera pan/tilt calibration object (measured with tools/); JSON field with key table, example and live validation"),
}
ALERTS_TOP_ROWS = {
    "topics": ("json", "raw JSON; changes the MQTT contract of the alert player (it re-subscribes on reload)"),
    "state_topics": ("json", "raw JSON"),
    "silent_notify": ("form", "switch in the alerts tab"),
    "alert_defaults": ("form", "alerts tab: defaults form (speakers, schedule, notify, clip, cooldowns)"),
    "go2rtc": ("json", "raw JSON (URL)"),
    "journal": ("json", "raw JSON (path inside the container)"),
    "http": ("json", "raw JSON (bind/port of the clip server)"),
    "tts": ("json", "raw JSON (wyoming/http endpoint, voice)"),
    "notifiers": ("json", "raw JSON for type and env var NAMES; secret values stay in the container environment"),
    "speakers": ("form", "alerts tab: speaker editor (add/remove a camera speaker; codec, rate, header_rate, input fields)"),
    "alerts": ("form", "alerts tab: speakers, schedule, cooldown_s, max_seconds, steps editor, notify, clip and names forms"),
}
TRACKER_TOP_ROWS = {
    "cameras": ("json", "add/remove a camera in the raw JSON editor; per-key edits through the camera form"),
    "defaults": ("form", "site defaults tab"),
    "zone_alerts": ("form", "zones tab (zones, defaults, templates); calibration as a guided JSON field"),
    "topic_prefix": ("json", "raw JSON; changing it also needs the integration re-added with the new prefix"),
    "tracker_topic_prefix": ("json", "legacy alias of topic_prefix"),
    "frigate_topic_prefix": ("json", "raw JSON"),
    "map_dir": ("json", "raw JSON (path inside the container)"),
    "profiles_dir": ("json", "raw JSON (path inside the container)"),
    "watchdog": ("json", "raw JSON"),
    "site": ("json", "raw JSON"),
    "config_service": ("read-only", "the panel's own write switch: editing it from the panel would defeat it; "
                                    "set it in tracker.json on the host"),
}
CONFIG_SERVICE_ROWS = {
    "enabled": ("read-only", "host-side switch of the MQTT config service (shown in the panel)"),
    "allow_write": ("read-only", "host-side write guard; when false the panel can preview but not save/restore"),
}
ALERT_ROWS = {
    "speakers": ("form", "list of cameras (speaker names)"),
    "steps": ("form", "step editor: ordered cards per type (beeps/siren/tone/melody/pause/tts) with units, ranges, reorder, summary line"),
    "cooldown_s": ("form", "number"), "max_seconds": ("form", "number"), "lead_s": ("form", "number"),
    "tail_s": ("form", "number"), "schedule": ("form", "list of HH:MM-HH:MM"),
    "clip": ("form", "form (pre_s, post_s, delay_s, retries, retry_s): inherit / off (null) / adjust here; merged over alert_defaults"),
    "notify": ("form", "form (to, min_gap_s, title, unknown_label, retries, retry_s): inherit / off (null) / adjust here; merged over alert_defaults"),
    "names": ("form", "key/value rows: identity -> spoken name (used by the {name} TTS placeholder)"),
}
OUTSIDE_CONFIG = [
    ("runtime", "manual mode override (`<tp>/<cam>/set`)", "form", "mode select + silent switch + set_mode service"),
    ("runtime", "pause (`PAUSE.<cam>` / `<tp>/<cam>/pause/set`)", "form", "pause switch + pause service"),
    ("runtime", "manual PTZ (`<tp>/<cam>/ptz/set`: arrows, home, goto, waypoint, stop, resume)", "form",
     "PTZ buttons per camera + `ptz_tracker.ptz` service + PTZ pad in the camera tab; hold shown as `manual_until`"),
    ("runtime", "backups list / restore", "form", "backups tab + restore_backup service (dry-run diff first)"),
    ("runtime", "alert / decision journal", "read-only", "journal tab (filter by camera/event)"),
    ("catalog", "protocol definitions (`tracker/profiles/*.json`)", "read-only",
     "shipped with the tracker image; listed in the panel. Tune them per site with `defaults`/camera keys/"
     "`target_overrides`, or add a profile file in the repo"),
    ("host", "environment variables (MQTT/Frigate/notifier credentials, LOG_LEVEL, AUTO_UNPAUSE_*)", "no",
     "container environment (.env): secrets never travel over MQTT; needs a container restart"),
    ("host", "PTZ map sweep (`ptz_map/`, panoramas, recommendations)", "no",
     "produced by tools/ptz_sweep.py moving the motor with the tracker paused; not part of the MQTT contract"),
    ("host", "pet clip notifier, census and stream watchdog services", "no",
     "separate host services with their own settings; outside tracker.json/alerts.json"),
    ("frigate", "Frigate objects, masks, Frigate zones, recordings, face/classifier training", "no",
     "managed by Frigate (and its own Home Assistant integration) by design"),
]


def parse_configuration_md(text: str) -> dict[str, list[str]]:
    """{section title: [keys]} of the generated reference."""
    out: dict[str, list[str]] = {}
    sec = None
    for line in text.splitlines():
        if line.startswith("## "):
            sec = line[3:].strip()
            out[sec] = []
            continue
        m = re.match(r"^\| `([^`]+)` \|", line)
        if sec and m:
            out[sec].append(m.group(1))
    return out


def _section_kind(title: str) -> str:
    t = title.lower()
    if t.startswith("top level"):
        return "tracker.json top"
    for kind in ("camera", "target", "layers", "zone", "alert player", "alert", "environment", "config service"):
        if t.startswith(kind):
            return kind
    return t


def classify(kind: str, key: str) -> tuple[str, str]:
    if kind == "camera":
        if key in CAMERA_FORM_SPECIAL:
            return "form", CAMERA_FORM_SPECIAL[key]
        if key in CAMERA_JSON:
            return "json", CAMERA_JSON[key]
        return "form", "schema-driven camera form (value, inherited value + origin, reset to inherited)"
    if kind == "target":
        if key == "identity":
            return "form", "protocols tab: list of sub_labels"
        if key in TARGET_JSON:
            return "json", ("camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor "
                            "covers priority/min_score/min_area/identity only")
        return "form", "protocols tab, target override editor"
    if kind == "layers":
        return LAYER_ROWS.get(key, ("json", "raw JSON"))
    if kind == "zone":
        if key == "exempt_scope":
            return "form", "select; choosing `person` shows the backtest warning"
        if key == "exclude_sub_labels":
            return "form", "list of recognised identities (Frigate sub_labels)"
        if key in ("pan", "tilt"):
            return "form", ("visual editor: draw a rectangle on the camera snapshot (needs calibration) or type "
                            "[min, max] in motor units; 'whole image' leaves both empty")
        if key == "frigate_zones":
            return "form", "list of Frigate zone names (drawn in Frigate); for fixed cameras with the whole image"
        if key == "schedule":
            return "form", "list of HH:MM-HH:MM"
        return "form", "schema-driven zone form"
    if kind == "alert player":
        return ALERTS_TOP_ROWS.get(key, ("json", "raw JSON"))
    if kind == "alert":
        return ALERT_ROWS.get(key, ("json", "alert form JSON field"))
    if kind == "tracker.json top":
        return TRACKER_TOP_ROWS.get(key, ("json", "raw JSON"))
    if kind == "config service":
        return CONFIG_SERVICE_ROWS.get(key, ("read-only", "host-side config service setting"))
    if kind == "environment":
        return "no", "container environment (.env/compose): needs a container restart; secrets never travel over MQTT"
    return "json", "raw JSON"


def matrix(configuration_md: str, tracker_top_keys=None) -> list[tuple[str, str, str, str]]:
    rows = []
    for title, keys in parse_configuration_md(configuration_md).items():
        kind = _section_kind(title)
        for k in keys:
            how, why = classify(kind, k)
            rows.append((kind, k, how, why))
    have = {(r[0], r[1]) for r in rows}
    for k in sorted(tracker_top_keys or TRACKER_TOP_ROWS):
        if k.startswith("_") or k == "comment" or ("tracker.json top", k) in have:
            continue
        how, why = TRACKER_TOP_ROWS.get(k, ("json", "raw JSON"))
        rows.append(("tracker.json top", k, how, why))
    rows.extend(OUTSIDE_CONFIG)
    return rows


_SCHEMA_SECTIONS = {"camera": "camera", "target": "target", "zone": "zone", "alert": "alert"}


def _literal(text: str):
    import ast
    t = text.strip()
    if t in ("required", "none", "—", ""):
        return None
    try:
        v = ast.literal_eval(t)
    except (ValueError, SyntaxError):
        return t.strip('"')
    return list(v) if isinstance(v, tuple) else v


def fallback_schema(configuration_md: str) -> dict:
    """{camera|target|zone: {key: {default, description}}} parsed from the generated reference. Bundled as
    schema_fallback.json so the forms work before the tracker publishes its own schema in config/current."""
    out: dict = {v: {} for v in _SCHEMA_SECTIONS.values()}
    sec = None
    for line in configuration_md.splitlines():
        if line.startswith("## "):
            sec = _SCHEMA_SECTIONS.get(_section_kind(line[3:].strip()))
            continue
        m = re.match(r"^\| `([^`]+)` \| `(.*?)` \| (.*) \|$", line)
        if sec and m:
            out[sec][m.group(1)] = {"default": _literal(m.group(2).replace("\\|", "|")),
                                    "description": m.group(3).replace("\\|", "|").strip()}
    return out


def counts(rows) -> dict[str, int]:
    out = {h: 0 for h in HOW}
    for r in rows:
        out[r[2]] += 1
    return out


def markdown(rows) -> str:
    c = counts(rows)
    lines = [f"Total {len(rows)} rows: " + ", ".join(f"{h} {c[h]}" for h in HOW) + ".", "",
             "| Section | Key | How | Notes |", "| --- | --- | --- | --- |"]
    for sec, key, how, why in rows:
        k = key if " " in key else f"`{key}`"
        lines.append(f"| {sec} | {k} | {how} | {why.replace('|', '/')} |")
    return "\n".join(lines)


if __name__ == "__main__":
    # python3 coverage_matrix.py docs/configuration.md            -> markdown matrix
    # python3 coverage_matrix.py docs/configuration.md --schema   -> schema_fallback.json content
    import json
    path = sys.argv[1] if len(sys.argv) > 1 else "docs/configuration.md"
    md = open(path, encoding="utf-8").read()
    if "--schema" in sys.argv:
        print(json.dumps(fallback_schema(md), indent=1, ensure_ascii=False, sort_keys=True))
    else:
        print(markdown(matrix(md)))
