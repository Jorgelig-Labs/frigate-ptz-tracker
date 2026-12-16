"""Machine-readable configuration reference, read from the code itself (stdlib only).

Single source for both `tools/gen_config_ref.py` (docs/configuration.md) and the runtime config service
(`<tp>/config/current` -> "schema"), so the panel and the docs can never disagree. Every key of the camera /
target / zone dataclasses comes with its default, its inline comment and its type annotation; known value sets
(modes, policies...) are added as `enum`.
"""
from __future__ import annotations

import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))


def dataclass_fields(path: str, cls: str, with_type: bool = False) -> list[tuple]:
    """(name, default, comment[, type]) of the annotated fields of `cls`, comments joined across continuation lines."""
    with open(path, encoding="utf-8") as f:
        src = f.read().splitlines()
    out, inside = [], False
    for line in src:
        if re.match(rf"class {cls}\b", line):
            inside = True
            continue
        if not inside:
            continue
        if line and not line.startswith(" "):
            break
        if re.match(r"    (def |@|\"\"\")", line):
            if line.startswith("    def ") or line.startswith("    @"):
                break
            continue
        m = re.match(r"    (\w+): ([^=#]+?)(?:\s*=\s*(.*?))?\s*(?:#\s*(.*))?$", line)
        if m and not line.strip().startswith("#"):
            default = (m.group(3) or "required").strip()
            default = re.sub(r"field\(default_factory=lambda: (.*)\)$", r"\1", default)
            default = re.sub(r"field\(default_factory=(\w+)\)", lambda x: {"list": "[]", "dict": "{}"}.get(
                x.group(1), x.group(1) + "()"), default)
            out.append([m.group(1), default, (m.group(4) or "").strip(), m.group(2).strip()])
            continue
        c = re.match(r"\s+#\s*(.*)$", line)
        if c and out:
            out[-1][2] = (out[-1][2] + " " + c.group(1).strip()).strip()
    rows = [x for x in out if not x[0].startswith("_")]
    return [tuple(x) if with_type else tuple(x[:3]) for x in rows]


LAYERS = [
    ("defaults", "{}", "`tracker.json` top level: site-wide camera keys (profile < defaults < camera)"),
    ("profile", "none", "camera: a protocol name or a list of them; the first is the base, the rest add targets"),
    ("zone_alerts.defaults", "{}", "values under every zone"),
    ("zone_alerts.templates", "{}", "named zone protocols: {name: {zone keys}}"),
    ("template", "none", "zone: name of a template in zone_alerts.templates (defaults < template < zone)"),
    ("zone_alerts.calibration", "{}", "per camera pan/tilt calibration for zones with pan/tilt"),
]

ALERTS_TOP = [
    ("topics", '["petcam/+/zone"]', "MQTT topics whose JSON payload has an `alert` key"),
    ("state_topics", "topics with /state", "tracker state; a camera in mode `silent` never sounds"),
    ("silent_notify", "true", "muted (silent) alerts still send their notification"),
    ("alert_defaults", "{}", "site-wide values under every alert; notify/clip merge one level; null opts out"),
    ("go2rtc", '"http://127.0.0.1:1984"', "go2rtc API used to push the clip to a speaker"),
    ("journal", "none", "JSONL with every alert played / skipped / silenced / clip"),
    ("http", '{"bind": "127.0.0.1", "port": 18791}', "local HTTP server go2rtc downloads the clips from"),
    ("tts", "{}", '`{"wyoming": "host:port", "voice": ...}` or `{"http": url, "voice", "rate"}`'),
    ("notifiers", "{}", "named notifiers; secrets only through env var NAMES (see `alert_player.py`)"),
    ("speakers", "required", "per camera speaker format, see [speaker.md](speaker.md)"),
    ("alerts", "required", "per alert: `speakers`, `steps`, `cooldown_s`, `max_seconds`, `schedule`, `clip`, `notify`"),
]

ALERT_KEYS = [
    ("speakers", "[]", "cameras whose speaker plays this alert (keys of `speakers`)"),
    ("steps", "required", "sound program: `beeps`, `siren`, `tone`, `melody`, `pause`, `tts` steps"),
    ("cooldown_s", "60", "minimum seconds between two plays of this alert"),
    ("max_seconds", "none", "cap of the rendered clip length"),
    ("lead_s", "none", "silence before the clip (speaker wake-up)"),
    ("tail_s", "none", "silence after the clip"),
    ("schedule", "none (24 h)", 'local windows `["HH:MM-HH:MM", ...]`; outside them the alert is journaled only'),
    ("clip", "none", "Frigate export around the alarm: `pre_s`, `post_s`, `delay_s`, `retries`, `retry_s`"),
    ("notify", "none", "`to` (notifier names), `min_gap_s`, `title`, `unknown_label`, `retries`, `retry_s`"),
    ("names", "{}", "identity -> display name for the `{name}` TTS placeholder"),
]
STEP_TYPES = ("beeps", "siren", "tone", "melody", "pause", "tts")

CONFIG_SERVICE = [
    ("enabled", "false", "`tracker.json` → `config_service`: answer `<tp>/config/*` and `<tp>/journal/get` "
                         "(see [config-service.md](config-service.md))"),
    ("allow_write", "false", "also accept `<tp>/config/set` (not dry_run) and `<tp>/config/restore`"),
]

TRACKER_TOP = [
    ("cameras", "required", "list of camera blocks (see Camera)"),
    ("defaults", "{}", "site-wide camera keys"),
    ("zone_alerts", "{}", "zones: `zones`, `defaults`, `templates`, `calibration`"),
    ("topic_prefix", '"petcam"', "MQTT prefix of this service (a change needs a restart)"),
    ("tracker_topic_prefix", "none", "legacy alias of topic_prefix"),
    ("frigate_topic_prefix", '"frigate"', "Frigate's MQTT prefix (a change needs a restart)"),
    ("profiles_dir", "none", "extra directory with protocol (profile) JSON files"),
    ("map_dir", "none", "PTZ map directory (geofence `from_map`)"),
    ("watchdog", "none", "stream watchdog block (stream_watchdog.py)"),
    ("site", "none", "free-form site notes"),
    ("config_service", "{}", "runtime configuration over MQTT (see Config service)"),
]


def _enums() -> dict:
    """Known value sets, imported lazily from the modules that enforce them."""
    import controller
    import zones
    return {
        ("camera", "mode"): list(controller.MODES),
        ("camera", "person_policy"): list(controller.PERSON_POLICIES),
        ("camera", "tiebreak"): list(controller.TIEBREAKS),
        ("camera", "outside_track"): list(controller.OUTSIDE_POLICIES),
        ("camera", "ptz_backend"): ["xiaomi_miss", "onvif", "sim"],
        ("zone", "exempt_scope"): list(zones.EXEMPT_SCOPES),
        ("zone", "anchor"): ["bottom", "center"],
        ("mode_window", "mode"): list(controller.MODES),
        ("mode_window", "days"): list(controller.WEEKDAYS),
    }


def _rows(rows, section: str, enums: dict, typed: bool) -> dict:
    out = {}
    for r in rows:
        k, d, c = r[0], r[1], r[2]
        e = {"default": d, "description": c}
        if typed and len(r) > 3:
            e["type"] = r[3]
        if (section, k) in enums:
            e["enum"] = enums[(section, k)]
        out[k] = e
    return out


def schema() -> dict:
    """Per section: key -> {default, description, type?, enum?}. Defaults are the code literals (strings)."""
    import controller
    enums = _enums()
    ctl = os.path.join(HERE, "controller.py")
    zn = os.path.join(HERE, "zones.py")
    return {
        "tracker": _rows(TRACKER_TOP, "tracker", enums, False),
        "camera": _rows(dataclass_fields(ctl, "CameraConfig", True), "camera", enums, True),
        "target": _rows(dataclass_fields(ctl, "TargetSpec", True), "target", enums, True),
        "mode_window": {k: ({"enum": enums[("mode_window", k)]} if ("mode_window", k) in enums else {})
                        for k in sorted(controller.MODE_WINDOW_KEYS)},
        "layers": _rows(LAYERS, "layers", enums, False),
        "zone": _rows(dataclass_fields(zn, "Zone", True), "zone", enums, True),
        "alerts": _rows(ALERTS_TOP, "alerts", enums, False),
        "alert": {**_rows(ALERT_KEYS, "alert", enums, False),
                  "steps": {"default": "required", "description": ALERT_KEYS[1][2], "enum": list(STEP_TYPES)}},
        "config_service": _rows(CONFIG_SERVICE, "config_service", enums, False),
    }
