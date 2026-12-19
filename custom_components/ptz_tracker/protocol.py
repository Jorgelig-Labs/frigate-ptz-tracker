"""Pure-Python core of the integration: MQTT topics, request/result correlation, calendar windows, config layering
(value + origin), schema-driven form fields, diffs and secret checks.

Nothing here imports Home Assistant, so it is unit-tested with the standard library only
(`tests/ha`). The HA glue (hub.py, websocket.py, entities) calls into this module.
"""
from __future__ import annotations

import asyncio
import copy
import datetime as _dt
import hashlib
import inspect
import itertools
import json
import os
import re
import time
from typing import Any, Awaitable, Callable

try:  # package import inside Home Assistant
    from .const import (EXEMPT_SCOPES, JOURNAL_KINDS, MODES, PTZ_ACTIONS, PTZ_DIRECTIONS, REDACTED,
                        RESERVED_SEGMENTS, SET_PAYLOADS, WEEKDAYS)
except ImportError:  # plain import in the unit tests
    from const import (EXEMPT_SCOPES, JOURNAL_KINDS, MODES, PTZ_ACTIONS, PTZ_DIRECTIONS, REDACTED,  # type: ignore
                       RESERVED_SEGMENTS, SET_PAYLOADS, WEEKDAYS)

# --------------------------------------------------------------------------------------------------- topics


def normalize_prefix(prefix: str) -> str:
    """'petcam/' -> 'petcam'. Wildcards, empty segments and spaces are refused (ValueError)."""
    p = (prefix or "").strip().strip("/")
    if not p or any(c in p for c in "+#") or any(ch.isspace() for ch in p) or "//" in p:
        raise ValueError("invalid topic prefix")
    return p


class Topics:
    """Every topic of the tracker MQTT contract for one prefix."""

    def __init__(self, prefix: str):
        self.prefix = normalize_prefix(prefix)
        p = self.prefix
        self.state_wildcard = f"{p}/+/state"
        self.status = f"{p}/tracker/status"
        self.config_current = f"{p}/config/current"
        self.config_get = f"{p}/config/get"
        self.config_set = f"{p}/config/set"
        self.config_restore = f"{p}/config/restore"
        self.config_result = f"{p}/config/result"
        self.journal_get = f"{p}/journal/get"
        self.journal_result = f"{p}/journal/result"
        self.ptz_result_wildcard = f"{p}/+/ptz/result"

    def state(self, cam: str) -> str:
        return f"{self.prefix}/{check_camera(cam)}/state"

    def set(self, cam: str) -> str:
        return f"{self.prefix}/{check_camera(cam)}/set"

    def pause_set(self, cam: str) -> str:
        return f"{self.prefix}/{check_camera(cam)}/pause/set"

    def ptz_set(self, cam: str) -> str:
        return f"{self.prefix}/{check_camera(cam)}/ptz/set"

    def camera_of_ptz_result(self, topic: str) -> str | None:
        """'petcam/office/ptz/result' -> 'office'."""
        parts = topic.split("/")
        pre = self.prefix.split("/")
        if len(parts) != len(pre) + 3 or parts[:len(pre)] != pre or parts[-2:] != ["ptz", "result"]:
            return None
        cam = parts[len(pre)]
        return None if cam in RESERVED_SEGMENTS or not cam else cam

    def camera_of_state(self, topic: str) -> str | None:
        """'petcam/office/state' -> 'office'; anything else (or a reserved segment) -> None."""
        parts = topic.split("/")
        pre = self.prefix.split("/")
        if len(parts) != len(pre) + 2 or parts[:len(pre)] != pre or parts[-1] != "state":
            return None
        cam = parts[len(pre)]
        return None if cam in RESERVED_SEGMENTS or not cam else cam


_CAM_RE = re.compile(r"^[A-Za-z0-9_\-.]+$")


def check_camera(cam: str) -> str:
    if not isinstance(cam, str) or not _CAM_RE.match(cam) or cam in RESERVED_SEGMENTS:
        raise ValueError(f"invalid camera name {cam!r}")
    return cam


def mode_payload(mode: str) -> str:
    m = (mode or "").strip().lower()
    if m not in SET_PAYLOADS:
        raise ValueError(f"mode must be one of {SET_PAYLOADS}")
    return m


def pause_payload(paused: Any) -> str:
    if isinstance(paused, str):
        v = paused.strip().upper()
        if v in ("ON", "OFF"):
            return v
        raise ValueError("pause must be ON or OFF")
    return "ON" if bool(paused) else "OFF"


def ptz_body(action: str, step: Any = None, pose: Any = None, waypoint: Any = None) -> dict:
    """Validated body of a manual PTZ command (the tracker validates again and clamps to its geofence)."""
    a = (action or "").strip().lower()
    if a not in PTZ_ACTIONS:
        raise ValueError(f"action must be one of {PTZ_ACTIONS}")
    body: dict = {"action": a}
    if a in PTZ_DIRECTIONS and step not in (None, ""):
        try:
            st = float(step)
        except (TypeError, ValueError):
            raise ValueError("step must be a number (pose units)") from None
        if not 0 < st <= 101:
            raise ValueError("step must be > 0 and <= 101 pose units")
        body["step"] = st
    if a == "goto":
        if isinstance(pose, str):
            pose = [x for x in re.split(r"[,\s]+", pose.strip("[]() ")) if x]
        if isinstance(pose, dict):
            pose = [pose.get("angle"), pose.get("elevation")]
        try:
            p = [float(pose[0]), float(pose[1])] if pose is not None and len(pose) == 2 else None
        except (TypeError, ValueError):
            p = None
        if p is None:
            raise ValueError("goto needs pose [angle, elevation]")
        body["pose"] = p
    if a == "waypoint":
        if not waypoint or not str(waypoint).strip():
            raise ValueError("waypoint needs a name")
        body["waypoint"] = str(waypoint).strip()
    return body


def manual_state(st: dict | None, now: float | None = None) -> dict:
    """Manual PTZ view of a camera state: may it move, why not, until when automatic logic is held."""
    st = st or {}
    now = time.time() if now is None else now
    until = st.get("manual_until")
    active = isinstance(until, (int, float)) and until > now
    if "manual_allowed" in st:
        allowed, why = bool(st.get("manual_allowed")), st.get("manual_refusal")
    else:      # a tracker without manual PTZ: derive the obvious refusals, the tracker decides anyway
        m = st.get("mode")
        why = ("camera paused" if st.get("paused") else f"mode {m}" if m in ("off", "dry_run", "privacy") else
               "tracker does not report manual PTZ support")
        allowed = False
    return {"allowed": allowed, "refusal": None if allowed else why, "until": until if active else None,
            "active": active, "last": st.get("manual_last"), "supported": "manual_allowed" in st}


def parse_json(payload: Any) -> Any:
    if isinstance(payload, (bytes, bytearray)):
        payload = payload.decode("utf-8", "replace")
    try:
        return json.loads(payload)
    except (TypeError, ValueError):
        return None


# -------------------------------------------------------------------------------- request/result correlation


class RelayTimeout(Exception):
    """The tracker did not answer within the timeout (service not deployed, offline, or slow)."""


class RequestRelay:
    """Publish `{req, ...}` on a request topic and wait for the matching `{req, ...}` on a result topic.

    `publish(topic, payload_str)` may be sync or async. Results for unknown/expired request ids are ignored, so a
    late answer never resolves a newer request. One instance serves any number of request/result topic pairs.
    """

    def __init__(self, publish: Callable[[str, str], Awaitable[None] | None], timeout: float = 15.0,
                 id_prefix: str | None = None):
        self._publish = publish
        self.timeout = timeout
        self._prefix = id_prefix or f"ha-{os.getpid():x}-{int(time.time()) & 0xffffff:x}"
        self._seq = itertools.count(1)
        self._pending: dict[str, asyncio.Future] = {}

    def new_id(self) -> str:
        return f"{self._prefix}-{next(self._seq)}"

    @property
    def pending(self) -> int:
        return len(self._pending)

    async def request(self, topic: str, body: dict, timeout: float | None = None) -> dict:
        req = self.new_id()
        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        self._pending[req] = fut
        try:
            res = self._publish(topic, json.dumps({**body, "req": req}, ensure_ascii=False))
            if inspect.isawaitable(res):
                await res
            return await asyncio.wait_for(fut, timeout if timeout is not None else self.timeout)
        except asyncio.TimeoutError as e:
            raise RelayTimeout(f"no answer on {topic} within {timeout or self.timeout:.0f} s") from e
        finally:
            self._pending.pop(req, None)

    def handle_result(self, payload: Any) -> bool:
        """Feed a message from a result topic. True if it resolved a pending request."""
        data = parse_json(payload)
        if not isinstance(data, dict):
            return False
        fut = self._pending.get(str(data.get("req")))
        if fut is None or fut.done():
            return False
        fut.set_result(data)
        return True

    def cancel_all(self) -> None:
        for fut in self._pending.values():
            if not fut.done():
                fut.cancel()
        self._pending.clear()


def config_set_body(base_rev: Any, tracker: dict | None, alerts: dict | None, dry_run: bool, reason: str) -> dict:
    if tracker is None and alerts is None:
        raise ValueError("nothing to change: give tracker and/or alerts")
    body: dict = {"base_rev": base_rev, "dry_run": bool(dry_run), "reason": (reason or "").strip() or "home assistant"}
    if tracker is not None:
        if not isinstance(tracker, dict):
            raise ValueError("tracker must be an object")
        body["tracker"] = tracker
    if alerts is not None:
        if not isinstance(alerts, dict):
            raise ValueError("alerts must be an object")
        body["alerts"] = alerts
    return body


def journal_body(kind: str, camera: str | None = None, event: str | None = None, since: Any = None,
                 limit: int = 100, until: Any = None) -> dict:
    if kind not in JOURNAL_KINDS:
        raise ValueError(f"kind must be one of {JOURNAL_KINDS}")
    body: dict = {"kind": kind, "limit": max(1, min(int(limit), 1000))}
    if camera:
        body["camera"] = check_camera(camera)
    if event:
        body["event"] = str(event)
    if since not in (None, ""):
        body["since"] = since
    if until not in (None, ""):
        body["until"] = until      # page cursor (older rows); a tracker without `until` support ignores it
    return body


def fingerprint(base_rev: Any, tracker: dict | None, alerts: dict | None) -> str:
    """Stable id of a proposed change. Saving requires a preview of exactly this change (preview-before-save)."""
    blob = json.dumps({"rev": base_rev, "tracker": tracker, "alerts": alerts}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:24]


# --------------------------------------------------------------------------------------------- mode windows

_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_mode_windows(windows: Any) -> list[str]:
    """Same rules the tracker applies; returns human-readable errors (empty = valid)."""
    if windows in (None, []):
        return []
    if not isinstance(windows, list):
        return ["mode_windows must be a list"]
    errs = []
    for i, w in enumerate(windows):
        at = f"mode_windows[{i}]"
        if not isinstance(w, dict):
            errs.append(f"{at}: must be an object")
            continue
        extra = set(w) - {"mode", "from", "to", "days", "dates", "note", "lock"}
        if extra:
            errs.append(f"{at}: unknown keys {sorted(extra)}")
        if w.get("mode") not in MODES:
            errs.append(f"{at}: mode must be one of {MODES}")
        for k in ("from", "to"):
            if not isinstance(w.get(k), str) or not _HHMM.match(w[k]):
                errs.append(f"{at}: {k} must be HH:MM")
        if w.get("from") == w.get("to") and w.get("from") is not None:
            errs.append(f"{at}: from and to are equal (empty window)")
        days = w.get("days")
        if days is not None and (not isinstance(days, list) or any(d not in WEEKDAYS for d in days)):
            errs.append(f"{at}: days must be a list of {WEEKDAYS}")
        dates = w.get("dates")
        if dates is not None:
            if not isinstance(dates, list):
                errs.append(f"{at}: dates must be a list of YYYY-MM-DD")
            else:
                for d in dates:
                    try:
                        if not _DATE.match(str(d)):
                            raise ValueError
                        _dt.date.fromisoformat(d)
                    except ValueError:
                        errs.append(f"{at}: bad date {d!r}")
        if "note" in w and not isinstance(w["note"], str):
            errs.append(f"{at}: note must be text")
        if "lock" in w and not isinstance(w["lock"], bool):
            errs.append(f"{at}: lock must be true or false")
    return errs


def active_window(windows: Any, now: _dt.datetime) -> dict | None:
    """First active window at local time `now` (tracker semantics: `to` exclusive, wraps belong to the start day).

    Returns {"index", "mode", "from", "to", "note", "locked", "start"} or None."""
    if not isinstance(windows, list):
        return None
    t = now.strftime("%H:%M")
    for i, w in enumerate(windows):
        if not isinstance(w, dict) or not w.get("from") or not w.get("to"):
            continue
        a, b = w["from"], w["to"]
        if not ((a <= t < b) if a < b else (t >= a or t < b)):
            continue
        start_day = now.date() if (a < b or t >= a) else now.date() - _dt.timedelta(days=1)
        if w.get("dates") and start_day.isoformat() not in w["dates"]:
            continue
        if w.get("days") and WEEKDAYS[start_day.weekday()] not in w["days"]:
            continue
        hh, mm = map(int, a.split(":"))
        return {"index": i, "mode": w.get("mode"), "from": a, "to": b, "note": w.get("note") or "",
                "locked": w.get("lock") is True,
                "start": _dt.datetime.combine(start_day, _dt.time(hh, mm)).isoformat(timespec="minutes")}
    return None


MODE_LABELS = {
    "es": {"off": "Apagado", "dry_run": "Simulación", "live": "Seguimiento normal", "privacy": "Privacidad",
           "silent": "Vigilancia silenciosa"},
    "en": {"off": "Off", "dry_run": "Simulation", "live": "Normal tracking", "privacy": "Privacy",
           "silent": "Silent surveillance"},
}
_WINDOW_TEXT = {"es": ("{mode} hasta {to}", " (bloqueada)"), "en": ("{mode} until {to}", " (locked)")}


def lang_of(language: Any) -> str:
    """HA language -> "es" | "en" (Spanish by default, English for en*)."""
    return "en" if str(language or "").lower().startswith("en") else "es"


def window_text(w: dict | None, language: Any = "es") -> str:
    """Plain text of an active window: 'Vigilancia silenciosa hasta 12:00 (bloqueada)'; 'none' without a window."""
    if not isinstance(w, dict):
        return "none"
    lg = lang_of(language)
    mode = MODE_LABELS[lg].get(w.get("mode"), str(w.get("mode")))
    base, locked = _WINDOW_TEXT[lg]
    return base.format(mode=mode, to=w.get("to") or "?") + (locked if w.get("locked") else "")


def window_refusal(st: dict | None, option: str) -> str | None:
    """Why a mode change would be refused right now (locked calendar window), else None. `default` is allowed."""
    st = st or {}
    w = st.get("window")
    if option == "default" or not st.get("override_blocked") or not isinstance(w, dict):
        return None
    return f"ventana de calendario bloqueada (hasta {w.get('to')})"


# --------------------------------------------------------------------------------------------- config layers


def find_camera(tracker: dict, name: str) -> dict | None:
    for c in (tracker or {}).get("cameras") or []:
        if isinstance(c, dict) and c.get("name") == name:
            return c
    return None


def _profile_body(entry: Any) -> dict:
    """A catalog entry may be the profile file ({name, description, camera: {...}}) or already its camera keys."""
    if not isinstance(entry, dict):
        return {}
    body = entry.get("camera", entry)
    return {k: v for k, v in body.items() if k not in ("_comment", "comment", "why", "description", "name")}


def profile_names(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value] if value else []
    return [x for x in (value or []) if isinstance(x, str)]


def compose_profiles(names: list[str], catalog: dict) -> dict:
    """Mirror of tracker/config.py: first profile = base, the rest only add targets and their person policy."""
    if not names:
        return {}
    base = dict(_profile_body(catalog.get(names[0])))
    targets = list(base.get("targets") or [])
    seen = {(x if isinstance(x, str) else x.get("label")) for x in targets}
    for name in names[1:]:
        extra = _profile_body(catalog.get(name))
        for tg in extra.get("targets") or []:
            tg = {"label": tg} if isinstance(tg, str) else dict(tg)
            if tg.get("label") in seen:
                continue
            for k in ("min_score", "min_area"):
                if tg.get(k) is None and extra.get(k) is not None:
                    tg[k] = extra[k]
            targets.append(tg)
            seen.add(tg.get("label"))
        if extra.get("person_policy") == "follow":
            base["person_policy"] = "follow"
        base["privacy_labels"] = [x for x in base.get("privacy_labels", []) if x not in seen]
    if names:
        base["targets"] = targets
    return base


def resolve_camera(camera: dict, defaults: dict | None, catalog: dict | None,
                   builtin: dict | None = None) -> dict[str, dict]:
    """key -> {"value", "origin", "inherited", "inherited_origin"} for every key known at any layer.

    origin: camera | defaults | profile:<a+b> | builtin. `inherited*` = what the key falls back to when the camera
    override is reset (what the form shows next to an override)."""
    camera, defaults, catalog, builtin = camera or {}, defaults or {}, catalog or {}, builtin or {}
    names = profile_names(camera.get("profile") or defaults.get("profile"))
    layers = [("builtin", builtin), ("profile:" + "+".join(names) if names else "profile",
                                     compose_profiles(names, catalog)),
              ("defaults", {k: v for k, v in defaults.items() if k != "profile" and not k.startswith("_")}),
              ("camera", {k: v for k, v in camera.items() if not k.startswith("_")})]
    out = _stack(layers, top="camera")
    if "profile" in camera or "profile" in defaults:
        out["profile"] = {"value": camera.get("profile", defaults.get("profile")),
                          "origin": "camera" if "profile" in camera else "defaults",
                          "inherited": defaults.get("profile") if "profile" in camera else None,
                          "inherited_origin": "defaults" if "profile" in camera and "profile" in defaults else None,
                          "overridden": "profile" in camera}
    return out


def resolve_zone(zone: dict, zone_defaults: dict | None, templates: dict | None,
                 builtin: dict | None = None) -> dict[str, dict]:
    """defaults < template < zone, same row shape as resolve_camera."""
    zone = zone or {}
    tpl = (templates or {}).get(zone.get("template")) or {}
    layers = [("builtin", builtin or {}), ("zone_defaults", zone_defaults or {}),
              (f"template:{zone.get('template')}" if zone.get("template") else "template", tpl),
              ("zone", zone)]
    return _stack(layers, top="zone")


def resolve_alert(alert: dict, alert_defaults: dict | None) -> dict[str, dict]:
    """alert_defaults < alert; notify/clip merge one level, an explicit null opts out (alert_player semantics)."""
    alert, d = alert or {}, alert_defaults or {}
    out = _stack([("alert_defaults", d), ("alert", alert)], top="alert")
    for k in ("notify", "clip"):
        if k in alert and alert[k] is None:
            out[k] = {"value": None, "origin": "alert", "inherited": d.get(k),
                      "inherited_origin": "alert_defaults" if k in d else None, "overridden": True}
        elif isinstance(d.get(k), dict) and isinstance(alert.get(k), dict):
            out[k] = {"value": {**d[k], **alert[k]}, "origin": "alert+alert_defaults", "inherited": d[k],
                      "inherited_origin": "alert_defaults", "overridden": True}
    return out


def _stack(layers, top: str) -> dict[str, dict]:
    """Later layers win; each row remembers the value/origin of the layer below (`inherited`): that is what the
    key falls back to when the top-layer value is reset. `top` names the layer the user edits."""
    out: dict[str, dict] = {}
    for origin, layer in layers:
        for k, v in (layer or {}).items():
            if str(k).startswith("_"):
                continue
            prev = out.get(k)
            out[k] = {"value": v, "origin": origin, "inherited": prev["value"] if prev else None,
                      "inherited_origin": prev["origin"] if prev else None, "overridden": origin == top}
    return out


def set_override(tracker: dict, camera: str, key: str, value: Any) -> dict:
    """Copy of `tracker` with cameras[name][key] = value."""
    t = copy.deepcopy(tracker)
    cam = find_camera(t, camera)
    if cam is None:
        raise KeyError(camera)
    cam[key] = value
    return t


def reset_override(tracker: dict, camera: str, key: str) -> dict:
    """Copy of `tracker` without the camera's own value for `key` (it falls back to the inherited layer)."""
    if key == "name":
        raise ValueError("name cannot be reset")
    t = copy.deepcopy(tracker)
    cam = find_camera(t, camera)
    if cam is None:
        raise KeyError(camera)
    cam.pop(key, None)
    return t


def zone_warnings(zone_resolved: dict[str, dict]) -> list[str]:
    """Warnings the panel shows next to a zone (never blocks a save)."""
    w = []
    scope = (zone_resolved.get("exempt_scope") or {}).get("value")
    if scope is not None and scope not in EXEMPT_SCOPES:
        w.append(f"exempt_scope must be one of {EXEMPT_SCOPES}")
    if scope == "person":
        w.append("exempt_scope 'person' alarms on a household member whose face is not recognised while another "
                 "one is: backtest it against past events before enabling (docs/protocols.md)")
    ex = (zone_resolved.get("exclude_sub_labels") or {}).get("value")
    if (zone_resolved.get("welcome_alert") or {}).get("value") and not ex:
        w.append("welcome_alert has no effect without exclude_sub_labels")
    return w


# ------------------------------------------------------------------------------------------ schema-driven form


def schema_section(schema: Any, section: str) -> dict:
    """Keys of one section (camera, target, zone, alert, alerts_top, tracker_top) from config/current.schema.

    Accepts {section: {key: spec}}, {sections: {...}}, plural names, or a flat {key: spec}; {} when unknown."""
    if not isinstance(schema, dict):
        return {}
    if isinstance(schema.get("sections"), dict):
        schema = schema["sections"]
    for name in (section, section + "s", section.replace("_top", "")):
        if isinstance(schema.get(name), dict):
            return schema[name]
    if section == "camera" and schema and all(isinstance(v, dict) and ("default" in v or "description" in v)
                                              for v in schema.values()):
        return schema
    return {}


_ENUM_HINT = re.compile(r"^\s*((?:\w+\s*\\?\|\s*)+\w+)\s*(?:\(|$|:)")
KNOWN_ENUMS = {
    "mode": list(MODES), "person_policy": ["privacy", "ignore", "follow"], "tiebreak": ["size_score", "recent"],
    "ptz_backend": ["xiaomi_miss", "onvif", "sim"], "outside_track": ["off", "recover", "pause"],
    "anchor": ["bottom", "center"], "exempt_scope": list(EXEMPT_SCOPES),
}
JSON_WIDGET_KEYS = frozenset({"geofence", "exit_hints", "waypoints", "schedule", "view_aliases", "targets", "ptz",
                              "target_overrides", "mode_windows", "steps", "notify", "clip", "names", "calibration"})


def field_for(key: str, spec: dict | None, value: Any = None, section: str = "camera") -> dict:
    """Form descriptor for one key: {key, widget, options?, default, description}.

    widget: boolean | integer | number | select | text | time_list | string_list | pose | range | json.
    `range` = [min, max] (zone `pan` / `tilt`: absolute motor units); `pose` = [angle, elevation].
    Unknown structure degrades to `json` (edited with validation), never to "not editable"."""
    spec = spec or {}
    default = spec.get("default")
    desc = spec.get("description") or spec.get("meaning") or ""
    typ = str(spec.get("type") or "").lower()
    enum = spec.get("enum") or spec.get("options") or KNOWN_ENUMS.get(key)
    probe = value if value is not None else default
    if not enum and isinstance(desc, str):
        m = _ENUM_HINT.match(desc)
        if m and typ in ("", "str", "string"):
            opts = [o.strip() for o in m.group(1).replace("\\|", "|").split("|")]
            if isinstance(probe, str) and probe in opts:
                enum = opts
    row = {"key": key, "default": default, "description": desc}
    if section in ("zone", "alert") and key == "schedule":
        widget = "time_list"
    elif section == "zone" and key in ("pan", "tilt"):
        widget = "range"
    elif section == "zone" and key in ("labels", "exclude_sub_labels", "overlap_labels"):
        widget = "string_list"
    elif key in JSON_WIDGET_KEYS:
        widget = "json"
    elif enum:
        widget, row["options"] = "select", list(enum)
    elif typ in ("bool", "boolean") or isinstance(probe, bool):
        widget = "boolean"
    elif typ in ("int", "integer") or (isinstance(probe, int) and not isinstance(probe, bool)):
        widget = "integer"
    elif typ in ("float", "number") or isinstance(probe, float):
        widget = "number"
    elif typ in ("str", "string") or isinstance(probe, str):
        widget = "text"
    elif key in ("home", "assumed_pose", "privacy_pose", "frame", "pan", "tilt") or (
            isinstance(probe, list) and len(probe) == 2 and all(isinstance(x, (int, float)) for x in probe)):
        widget = "pose"
    elif isinstance(probe, list) and all(isinstance(x, str) for x in probe):
        widget = "string_list"
    else:
        widget = "json"
    row["widget"] = widget
    return row


def parse_field(widget: str, raw: Any, nullable: bool = True) -> Any:
    """Turn a form value (string from an input) into JSON; ValueError with a short reason when invalid."""
    if isinstance(raw, str):
        s = raw.strip()
    else:
        return raw
    if s == "" or s.lower() in ("none", "null"):
        if nullable:
            return None
        raise ValueError("a value is required")
    if widget == "boolean":
        if s.lower() in ("true", "1", "on", "yes"):
            return True
        if s.lower() in ("false", "0", "off", "no"):
            return False
        raise ValueError("expected true/false")
    if widget == "integer":
        return int(s)
    if widget == "number":
        return float(s)
    if widget in ("pose", "range"):
        parts = [p for p in re.split(r"[,\s]+", s.strip("[]() ")) if p]
        if len(parts) != 2:
            raise ValueError("expected two numbers: min, max" if widget == "range" else "expected two numbers: a, b")
        out = [float(parts[0]), float(parts[1])]
        if widget == "range" and out[0] > out[1]:
            raise ValueError("min must be <= max")
        return out
    if widget in ("string_list", "time_list"):
        items = [p.strip() for p in s.split(",") if p.strip()]
        if widget == "time_list":
            for it in items:
                if not re.match(r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-4]):[0-5]\d$", it):
                    raise ValueError(f"bad range {it!r} (HH:MM-HH:MM)")
        return items
    if widget == "json":
        try:
            return json.loads(s)
        except ValueError as e:
            raise ValueError(f"invalid JSON: {e}") from None
    return s


def form_for_camera(current: dict, camera: str, tracker: dict | None = None) -> list[dict]:
    """Every camera key (schema + whatever any layer sets) with descriptor, value and origin, for the panel."""
    tracker = tracker if tracker is not None else (current or {}).get("tracker") or {}
    schema = schema_section((current or {}).get("schema"), "camera")
    builtin = {k: v.get("default") for k, v in schema.items() if isinstance(v, dict)}
    cam = find_camera(tracker, camera)
    if cam is None:
        raise KeyError(camera)
    rows = resolve_camera(cam, tracker.get("defaults"), (current or {}).get("profiles"), builtin)
    keys = list(dict.fromkeys(list(schema) + list(rows)))
    out = []
    for k in keys:
        r = rows.get(k, {"value": builtin.get(k), "origin": "builtin", "inherited": None, "inherited_origin": None,
                         "overridden": False})
        out.append({**field_for(k, schema.get(k), r["value"]), **r})
    return out


# -------------------------------------------------------------------------------------- diff and secret checks


def json_diff(old: Any, new: Any, path: str = "") -> list[dict]:
    """Structural diff: [{path, op: add|remove|change, old?, new?}]. Lists of named objects diff by name."""
    if isinstance(old, dict) and isinstance(new, dict):
        out = []
        for k in sorted(set(old) | set(new), key=str):
            p = f"{path}.{k}" if path else str(k)
            if k not in old:
                out.append({"path": p, "op": "add", "new": new[k]})
            elif k not in new:
                out.append({"path": p, "op": "remove", "old": old[k]})
            else:
                out.extend(json_diff(old[k], new[k], p))
        return out
    if isinstance(old, list) and isinstance(new, list):
        if _named(old) and _named(new):
            return json_diff({x["name"]: x for x in old}, {x["name"]: x for x in new}, path)
        if len(old) == len(new) and all(isinstance(x, (dict, list)) for x in old + new):
            out = []
            for i, (a, b) in enumerate(zip(old, new)):
                out.extend(json_diff(a, b, f"{path}[{i}]"))
            return out
    num = (int, float)
    same_kind = type(old) is type(new) or (isinstance(old, num) and isinstance(new, num)
                                           and not isinstance(old, bool) and not isinstance(new, bool))
    if old == new and same_kind:
        return []
    return [{"path": path, "op": "change", "old": old, "new": new}]


def _named(lst: list) -> bool:
    names = [x.get("name") for x in lst if isinstance(x, dict)]
    return len(names) == len(lst) and all(isinstance(n, str) for n in names) and len(set(names)) == len(names)


def redacted_paths(obj: Any, path: str = "") -> list[str]:
    if isinstance(obj, dict):
        return [p for k, v in obj.items() for p in redacted_paths(v, f"{path}.{k}" if path else str(k))]
    if isinstance(obj, list):
        return [p for i, v in enumerate(obj) for p in redacted_paths(v, f"{path}[{i}]")]
    return [path] if obj == REDACTED else []


def _get(obj: Any, path: str) -> Any:
    cur = obj
    for tok in re.findall(r"[^.\[\]]+|\[\d+\]", path):
        if tok.startswith("["):
            i = int(tok[1:-1])
            if not isinstance(cur, list) or i >= len(cur):
                return None
            cur = cur[i]
        else:
            if not isinstance(cur, dict) or tok not in cur:
                return None
            cur = cur[tok]
    return cur


def check_redactions(original: Any, edited: Any) -> list[str]:
    """Paths where a "[REDACTED]" secret of the current config was changed: secrets are not editable from HA
    (the service keeps the real value only when the placeholder comes back unchanged). A removed secret key is
    allowed (deleting a notifier), a changed one is not."""
    errs = []
    for p in redacted_paths(original):
        v = _get(edited, p)
        if v is not None and v != REDACTED:
            errs.append(f"{p}: secret values cannot be edited from Home Assistant (keep {REDACTED})")
    for p in redacted_paths(edited):
        if _get(original, p) != REDACTED:
            errs.append(f"{p}: {REDACTED} is not a valid value here")
    return errs


def validate_proposal(current: dict | None, tracker: dict | None, alerts: dict | None) -> list[str]:
    """Local checks before anything is sent (the tracker service does the authoritative validation)."""
    errs = []
    cur = current or {}
    if tracker is not None:
        errs += check_redactions(cur.get("tracker"), tracker)
        cams = tracker.get("cameras")
        if not isinstance(cams, list):
            errs.append("tracker.cameras must be a list")
        else:
            names = [c.get("name") for c in cams if isinstance(c, dict)]
            if len(names) != len(cams) or any(not n for n in names):
                errs.append("every camera needs a name")
            if len(set(names)) != len(names):
                errs.append("camera names must be unique")
            for c in cams:
                if isinstance(c, dict):
                    errs += [f"{c.get('name')}: {e}" for e in validate_mode_windows(c.get("mode_windows"))]
                    if c.get("mode") is not None and c.get("mode") not in MODES:
                        errs.append(f"{c.get('name')}: mode must be one of {MODES}")
        errs += [f"defaults: {e}" for e in validate_mode_windows((tracker.get("defaults") or {}).get("mode_windows"))]
    if alerts is not None:
        errs += check_redactions(cur.get("alerts"), alerts)
        if not isinstance(alerts.get("alerts", {}), dict):
            errs.append("alerts.alerts must be an object")
    return errs


def form_for_zone(current: dict, zone_name: str, tracker: dict | None = None) -> list[dict]:
    tracker = tracker if tracker is not None else (current or {}).get("tracker") or {}
    za = tracker.get("zone_alerts") or {}
    zone = next((z for z in za.get("zones") or [] if isinstance(z, dict) and z.get("name") == zone_name), None)
    if zone is None:
        raise KeyError(zone_name)
    schema = schema_section((current or {}).get("schema"), "zone")
    builtin = {k: v.get("default") for k, v in schema.items() if isinstance(v, dict)}
    rows = resolve_zone(zone, za.get("defaults"), za.get("templates"), builtin)
    out = []
    for k in dict.fromkeys(list(schema) + list(rows) + ["template"]):
        r = rows.get(k, {"value": builtin.get(k), "origin": "builtin", "inherited": None, "inherited_origin": None,
                         "overridden": False})
        out.append({**field_for(k, schema.get(k), r["value"], section="zone"), **r})
    return out


def normalize_default(v: Any) -> Any:
    """The tracker schema carries defaults as source text ('"dry_run"', '0.40', 'None', 'required', '[1, 2]').
    Turn them into JSON values; anything unparsable stays as text."""
    import ast
    if not isinstance(v, str):
        return v
    t = v.strip()
    if t.lower() in ("required", "none", "null", "—", "") or t.lower().startswith("none ("):
        return None
    if t.lower() in ("true", "false"):
        return t.lower() == "true"
    try:
        out = ast.literal_eval(t)
    except (ValueError, SyntaxError):
        return t
    return list(out) if isinstance(out, tuple) else out


def _normalize_section(sec: dict) -> dict:
    out = {}
    for k, spec in (sec or {}).items():
        if isinstance(spec, dict):
            spec = dict(spec)
            if "default" in spec:
                spec["default"] = normalize_default(spec["default"])
        out[k] = spec
    return out


def merge_schema(primary: Any, fallback: dict) -> dict:
    """config/current.schema when the tracker publishes one, else (or for missing sections) the bundled fallback.
    Defaults are normalized to JSON values."""
    out = {}
    for sec in set(fallback) | {"camera", "target", "zone", "alert"}:
        got = schema_section(primary, sec)
        out[sec] = _normalize_section(got or fallback.get(sec, {}))
    if isinstance(primary, dict):
        for k, v in primary.items():
            if isinstance(v, dict) and k not in out and k != "sections":
                out[k] = _normalize_section(v)
    return out


def camera_mode_windows(current: dict | None, camera: str) -> list:
    """mode_windows that apply to a camera: the resolved (effective) config when published, else camera > defaults."""
    cur = current or {}
    eff = cur.get("effective")
    if isinstance(eff, dict) and isinstance(eff.get(camera), dict) and "mode_windows" in eff[camera]:
        return eff[camera].get("mode_windows") or []          # {camera: resolved block} (config service)
    cams = eff.get("cameras") if isinstance(eff, dict) else None
    if isinstance(cams, dict) and isinstance(cams.get(camera), dict):
        return cams[camera].get("mode_windows") or []
    if isinstance(cams, list):
        c = next((x for x in cams if isinstance(x, dict) and x.get("name") == camera), None)
        if c is not None:
            return c.get("mode_windows") or []
    tracker = cur.get("tracker") or {}
    cam = find_camera(tracker, camera) or {}
    if "mode_windows" in cam:
        return cam.get("mode_windows") or []
    return (tracker.get("defaults") or {}).get("mode_windows") or []


# ------------------------------------------------------------------------------------------- Frigate labels


def frigate_tracked_labels(frigate_config: Any) -> dict[str, list[str]]:
    """{camera: [labels Frigate tracks]} from a Frigate config dict (as the Frigate integration keeps it).

    Camera `objects.track` wins over the global `objects.track`; Frigate's own default is ["person"]. Used only for
    an informative panel warning ("Frigate does not detect this label here"), never to block a save."""
    if not isinstance(frigate_config, dict):
        return {}
    glob = (frigate_config.get("objects") or {}).get("track") if isinstance(frigate_config.get("objects"), dict) else None
    glob = [x for x in glob if isinstance(x, str)] if isinstance(glob, list) else ["person"]
    out = {}
    for name, cam in (frigate_config.get("cameras") or {}).items():
        if not isinstance(cam, dict):
            continue
        objs = cam.get("objects") if isinstance(cam.get("objects"), dict) else {}
        track = objs.get("track")
        out[str(name)] = sorted({x for x in track if isinstance(x, str)}) if isinstance(track, list) else sorted(set(glob))
    return out


def merge_frigate_zones(configs: list) -> dict[str, list[str]]:
    """{camera: [Frigate zone names]} (drawn in Frigate's UI) over several Frigate config entries. The panel offers
    them for a tracker zone's `frigate_zones` (fixed cameras)."""
    out: dict[str, set] = {}
    for cfg in configs or []:
        if not isinstance(cfg, dict):
            continue
        for name, cam in (cfg.get("cameras") or {}).items():
            if isinstance(cam, dict) and isinstance(cam.get("zones"), dict):
                out.setdefault(str(name), set()).update(str(z) for z in cam["zones"])
    return {k: sorted(v) for k, v in out.items()}


def merge_frigate_labels(configs: list) -> dict[str, list[str]]:
    """Union over several Frigate config entries (one per Frigate server)."""
    out: dict[str, set] = {}
    for cfg in configs or []:
        for cam, labels in frigate_tracked_labels(cfg).items():
            out.setdefault(cam, set()).update(labels)
    return {k: sorted(v) for k, v in out.items()}


# --------------------------------------------------------------------------------------------------- alert media
# The "History" tab shows each alert's Frigate thumbnail / snapshot / clip through ONE admin-only Home Assistant view
# (`MEDIA_URL/<kind>/<id>`). The browser never sees Frigate's address or credentials; <img>/<video> use short-lived
# signed paths (HA `authSig`, bound to the session's refresh token: revoking the session kills them).
MEDIA_URL = "/api/ptz_tracker/media"
MEDIA_KINDS = ("thumb", "snapshot", "event_clip", "export")
MEDIA_EVENT_PATHS = {             # closed map: event id -> Frigate API path (no free paths towards Frigate)
    "thumb": "api/events/{id}/thumbnail.jpg",
    "snapshot": "api/events/{id}/snapshot.jpg?bbox=1",
    "event_clip": "api/events/{id}/clip.mp4",
}
MEDIA_ID_RX = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._-]{0,127}$")
MEDIA_FILE_RX = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._-]{0,200}\.mp4$")
MEDIA_DL_RX = re.compile(r"^alerta-[0-9A-Za-z_-]{1,40}-\d{4}-\d{2}-\d{2}-\d{4}\.(jpg|mp4)$")
MEDIA_SIGN_TTL_S = 300            # signed paths live 5 min; the panel re-signs on demand
MEDIA_BATCH_MAX = 60
MEDIA_WANT = ("thumb", "snapshot", "event_clip", "export", "snapshot_dl", "export_dl", "event_clip_dl", "state")
MEDIA_CONTENT_TYPES = ("image/jpeg", "image/webp", "image/png", "video/mp4")
EXPORT_STATES = ("ready", "processing", "expired", "unknown")


def check_media_id(ident: Any) -> str:
    """A Frigate event id (`1700000000.123-abc`) or export id (`cam_x1y2z3`): letters, digits, `.`, `_`, `-`."""
    if not isinstance(ident, str) or not MEDIA_ID_RX.match(ident) or ".." in ident:
        raise ValueError("invalid media id")
    return ident


def media_path(kind: str, ident: str, download: str | None = None) -> str:
    """Path served by the media view (signed by HA before it reaches the browser)."""
    if kind not in MEDIA_KINDS:
        raise ValueError(f"kind must be one of {MEDIA_KINDS}")
    path = f"{MEDIA_URL}/{kind}/{check_media_id(ident)}"
    if download:
        if not MEDIA_DL_RX.match(download):
            raise ValueError("invalid download name")
        path += f"?dl={download}"
    return path


def frigate_event_path(kind: str, ident: str) -> str:
    """Frigate API path for an event media kind (thumb / snapshot / event_clip)."""
    if kind not in MEDIA_EVENT_PATHS:
        raise ValueError("not an event media kind")
    return MEDIA_EVENT_PATHS[kind].format(id=check_media_id(ident))


def export_file_path(record: Any) -> str | None:
    """`exports/<file>.mp4` (Frigate serves exports there) from an export record's `video_path`; None if odd."""
    vp = record.get("video_path") if isinstance(record, dict) else None
    if not isinstance(vp, str):
        return None
    name = vp.replace("\\", "/").rsplit("/", 1)[-1]
    return f"exports/{name}" if MEDIA_FILE_RX.match(name) else None


def export_state(status: int | None, record: Any) -> str:
    """State of a Frigate export from `GET /api/exports/<id>`: ready | processing | expired (deleted by retention or
    never created) | unknown (Frigate unreachable or an odd record)."""
    if status == 404:
        return "expired"
    if status != 200 or not isinstance(record, dict):
        return "unknown"
    if record.get("in_progress"):
        return "processing"
    return "ready" if export_file_path(record) else "unknown"


def export_states(records: Any, ids: list) -> dict[str, str]:
    """States for several exports from ONE `GET /api/exports` list (cheaper than one request per id)."""
    if not isinstance(records, list):
        return {i: "unknown" for i in ids}
    by_id = {r.get("id"): r for r in records if isinstance(r, dict)}
    return {i: (export_state(200, by_id[i]) if i in by_id else "expired") for i in ids}


def media_headers(kind: str, download: str | None = None) -> dict[str, str]:
    """Response headers of the media view: thumbnails may sit in the browser cache for 5 min (private), the rest is
    never stored; never sniffed; a download name only when asked (it never contains a person's name)."""
    h = {"Cache-Control": "private, max-age=300" if kind == "thumb" and not download else "private, no-store",
         "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}
    if download:
        if not MEDIA_DL_RX.match(download):
            raise ValueError("invalid download name")
        h["Content-Disposition"] = f'attachment; filename="{download}"'
    return h


def download_name(camera: Any, ts: Any, ext: str) -> str | None:
    """`alerta-<camera>-YYYY-MM-DD-HHMM.<ext>` in the server's local time; no identity in file names (privacy)."""
    cam = re.sub(r"[^0-9A-Za-z_-]", "_", str(camera or "cam"))[:40] or "cam"
    try:
        stamp = time.strftime("%Y-%m-%d-%H%M", time.localtime(float(ts)))
    except (TypeError, ValueError, OverflowError, OSError):
        return None
    name = f"alerta-{cam}-{stamp}.{ext}"
    return name if MEDIA_DL_RX.match(name) else None


def media_request(items: Any, want: Any) -> tuple[list[dict], list[str], list[str]]:
    """Validate a panel media request: items [{key, event_id?, export_id?, camera?, ts?}] (max MEDIA_BATCH_MAX) and
    what to sign. Invalid ids are dropped (their keys reported), never passed on to Frigate."""
    if not isinstance(items, list):
        raise ValueError("items must be a list")
    want = [w for w in (want or ["thumb"]) if w in MEDIA_WANT]
    out, bad = [], []
    for it in items[:MEDIA_BATCH_MAX]:
        if not isinstance(it, dict) or not isinstance(it.get("key"), str):
            continue
        row = {"key": it["key"][:200], "camera": it.get("camera"), "ts": it.get("ts")}
        for k in ("event_id", "export_id"):
            v = it.get(k)
            if v in (None, ""):
                continue
            try:
                row[k] = check_media_id(v)
            except ValueError:
                bad.append(row["key"])
        out.append(row)
    return out, want, bad


def media_links(item: dict, want: list, sign: Callable[[str], str]) -> dict:
    """Signed links for one validated item (`sign` = HA's async_sign_path bound to the caller's session)."""
    links: dict = {}
    ev, ex = item.get("event_id"), item.get("export_id")
    if ev:
        for k in ("thumb", "snapshot", "event_clip"):
            if k in want:
                links[k] = sign(media_path(k, ev))
        if "snapshot_dl" in want and (n := download_name(item.get("camera"), item.get("ts"), "jpg")):
            links["snapshot_dl"] = sign(media_path("snapshot", ev, n))
        if "event_clip_dl" in want and (n := download_name(item.get("camera"), item.get("ts"), "mp4")):
            links["event_clip_dl"] = sign(media_path("event_clip", ev, n))
    if ex:
        if "export" in want:
            links["export"] = sign(media_path("export", ex))
        if "export_dl" in want and (n := download_name(item.get("camera"), item.get("ts"), "mp4")):
            links["export_dl"] = sign(media_path("export", ex, n))
    return links
