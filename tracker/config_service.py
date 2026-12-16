"""Config service: the tracker's configuration managed at runtime over MQTT (stdlib only, deterministic).

A panel (e.g. the Home Assistant integration) reads `<tp>/config/current`, proposes a full `tracker.json` and/or
`alerts.json`, gets a validated dry-run diff, writes with an optimistic lock (`base_rev`), and can restore any
backup. The tracker hot-reloads after a write and tells the alert player through `<tp>/config/reload`.
Contract and security model: docs/config-service.md.

Everything here is pure file / JSON work: no camera is moved and no network call is made. The Service glue
(MQTT topics, hot reload) lives in ptz_tracker.py.
"""
from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import os
import re
import time

import alert_player
import config as tracker_config
import config_schema
from controller import CameraConfig, CameraController
from zones import ZoneEngine

SECRET_KEY_RX = re.compile(r"(token|key|pass|secret|apikey|auth)", re.I)
REDACTED = "[REDACTED]"
MAX_PANEL_BACKUPS = 30          # per file: older `*.bak-*-panel` copies are deleted
MAX_LISTED_BACKUPS = 30
JOURNAL_MAX = 500
JOURNAL_SCAN_BYTES = 16_000_000  # never read more than this from the end of a journal
RESERVED_CAMERA_NAMES = {"config", "journal", "tracker"}   # their topics belong to the service
PANEL_BACKUP_RX = re.compile(r"^(tracker|alerts)\.json\.bak-\d{8}-\d{6}(-\d+)?-panel$")
BACKUP_RX = re.compile(r"^(tracker|alerts)\.json\.bak-[\w.-]+$")
STAMP_RX = re.compile(r"^\d{8}-\d{6}(-\d+)?$")
ZONE_TOP = {"zones", "defaults", "templates", "calibration"}
SERVICE_KEYS = {k for k, _, _ in config_schema.CONFIG_SERVICE}


# --------------------------------------------------------------------------- secrets
def redact(obj):
    """Copy of obj with every scalar under a secret-looking key replaced by "[REDACTED]"."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                out[k] = redact(v)
            elif SECRET_KEY_RX.search(str(k)) and v not in (None, "") and not isinstance(v, bool):
                out[k] = REDACTED
            else:
                out[k] = v
        return out
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    return obj


def unredact(new, old, path: str = "") -> tuple:
    """Put back the on-disk value wherever an incoming document still says "[REDACTED]".
    Returns (document, errors); a placeholder with no counterpart on disk is an error (it would store the
    literal placeholder as a secret)."""
    errors: list[str] = []
    if isinstance(new, dict):
        out = {}
        for k, v in new.items():
            o = old.get(k) if isinstance(old, dict) else None
            out[k], e = unredact(v, o, f"{path}.{k}" if path else str(k))
            errors += e
        return out, errors
    if isinstance(new, list):
        out = []
        for i, v in enumerate(new):
            o = old[i] if isinstance(old, list) and i < len(old) else None
            x, e = unredact(v, o, f"{path}[{i}]")
            out.append(x)
            errors += e
        return out, errors
    if new == REDACTED:
        if old is None or old == REDACTED or isinstance(old, (dict, list)):
            return new, [f"{path}: \"{REDACTED}\" has no stored value to keep"]
        return old, []
    return new, []


PHONE_RX = re.compile(r"(?<![\w.])\+?\d{10,15}(?![\w.])")
JID_RX = re.compile(r"[\w.+-]+@(?:s\.whatsapp\.net|g\.us|c\.us|lid|broadcast)\b")
CONTACT_KEYS = {"to", "number", "phone", "jid", "remotejid", "chat_id", "recipient"}


def redact_contacts(obj):
    """Journal rows: hide phone numbers and messaging JIDs (string values only; epoch numbers are untouched)."""
    if isinstance(obj, dict):
        return {k: (REDACTED if str(k).lower() in CONTACT_KEYS and isinstance(v, (str, int)) and v != ""
                    else redact_contacts(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact_contacts(v) for v in obj]
    if isinstance(obj, str):
        return PHONE_RX.sub(REDACTED, JID_RX.sub(REDACTED, obj))
    return obj


# --------------------------------------------------------------------------- effective config
def effective(tcfg: dict, acfg: dict | None, env: dict | None = None) -> dict:
    """What each camera really runs once the layers are merged (also used by tools/effective_config.py)."""
    env = env if env is not None else {}
    dirs = tracker_config.profile_dirs(tcfg, env)
    defaults = tcfg.get("defaults") or {}
    alerts = alert_player.apply_alert_defaults(copy.deepcopy(acfg or {})).get("alerts") or {}
    zones = ZoneEngine.from_config(tcfg.get("zone_alerts"), {c["name"] for c in tcfg.get("cameras", [])}).zones
    out = {}
    for raw in tcfg.get("cameras", []):
        origins: dict = {}
        merged = tracker_config.resolve_camera(raw, defaults, dirs, origins)
        c = CameraConfig.from_dict(merged)
        czones = []
        for z in zones:
            if z.camera != c.name:
                continue
            zd = {k: v for k, v in z.__dict__.items()}
            names = [z.alert] + ([z.welcome_alert] if z.welcome_alert else [])
            czones.append({"zone": zd, "alerts": {n: alerts.get(n) for n in names}})
        out[c.name] = {
            "mode": c.mode, "allow_live": c.allow_live, "mode_windows": c.mode_windows,
            "protocols": raw.get("profile") or defaults.get("profile"),
            "targets": [{"label": t.label, "priority": t.priority, "min_score": t.min_score} for t in c.targets],
            "person_policy": c.person_policy, "privacy_labels": c.privacy_labels,
            "allow_person_tracking": c.allow_person_tracking,
            "camera_overrides": sorted(k for k, v in origins.items() if v == "camera" and not k.startswith("_")),
            "from_defaults": sorted(k for k, v in origins.items() if v == "defaults"),
            "zones": czones,
            "warnings": c.warnings,
        }
    return out


def jsonable(obj):
    return json.loads(json.dumps(obj, default=lambda o: list(o) if isinstance(o, (tuple, set)) else str(o)))


def diff_effective(old: dict, new: dict) -> dict:
    """{camera: {key: {"old", "new"}}} with only the keys that changed; added/removed cameras are marked."""
    old, new = jsonable(old or {}), jsonable(new or {})
    out = {}
    for cam in list(old) + [c for c in new if c not in old]:
        if cam not in new:
            out[cam] = {"_removed": True}
            continue
        if cam not in old:
            out[cam] = {"_added": True}
            continue
        ch = {k: {"old": old[cam].get(k), "new": new[cam].get(k)}
              for k in sorted(set(old[cam]) | set(new[cam])) if old[cam].get(k) != new[cam].get(k)}
        if ch:
            out[cam] = ch
    return out


def changed_keys(old: dict | None, new: dict | None) -> list:
    old, new = old or {}, new or {}
    return sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))


# --------------------------------------------------------------------------- validation
def service_flags(tcfg: dict) -> dict:
    cs = tcfg.get("config_service") or {}
    return {"enabled": bool(cs.get("enabled", False)), "allow_write": bool(cs.get("allow_write", False))}


def validate(tcfg, acfg, env: dict | None = None, map_dir: str | None = None) -> tuple:
    """Validate a full tracker.json + alerts.json pair. Returns (errors, warnings, effective|None).
    Same checks the tracker and the alert player run at start, plus unknown-key checks everywhere."""
    env = env if env is not None else {}
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(tcfg, dict):
        return ["tracker: must be a JSON object"], [], None
    if acfg is not None and not isinstance(acfg, dict):
        return ["alerts: must be a JSON object"], [], None
    try:
        resolved = tracker_config.resolve(tcfg, env)
    except (ValueError, OSError, TypeError) as e:
        return [f"tracker: {e}"], [], None
    cams = tcfg.get("cameras")
    if not isinstance(cams, list) or not cams:
        errors.append("tracker: `cameras` must be a non-empty list")
        cams = []
    names = [c.get("name") if isinstance(c, dict) else None for c in cams]
    if len(set(names)) != len(names):
        errors.append("tracker: duplicated camera names")
    for n in names:
        if not n or not isinstance(n, str) or "/" in n or "+" in n or "#" in n:
            errors.append(f"tracker: bad camera name {n!r}")
        elif n in RESERVED_CAMERA_NAMES:
            errors.append(f"tracker: camera name {n!r} is reserved (MQTT topics of the config service)")
    cs = tcfg.get("config_service")
    if cs is not None:
        if not isinstance(cs, dict):
            errors.append("config_service: must be an object")
        else:
            bad = {k for k in cs if not k.startswith("_") and k not in SERVICE_KEYS and k != "comment"}
            if bad:
                errors.append(f"config_service: unknown keys {sorted(bad)}")
    for raw in resolved.get("cameras", []) if not errors else []:
        try:
            cc = CameraConfig.from_dict(copy.deepcopy(raw))
            ctl = CameraController(cc, map_dir=tcfg.get("map_dir") or map_dir or env.get("PTZ_MAP_DIR"))
            warnings += [f"{cc.name}: {w}" for w in cc.warnings]
            warnings += [f"{cc.name}: {w}" for w in ctl.config_issues]
        except (ValueError, OSError, KeyError, TypeError) as e:
            errors.append(f"camera {raw.get('name')}: {e}")
    za = tcfg.get("zone_alerts")
    eng = None
    if za is not None:
        if not isinstance(za, dict):
            errors.append("zone_alerts: must be an object")
        else:
            bad = {k for k in za if not k.startswith("_") and k not in ZONE_TOP and k != "comment"}
            if bad:
                errors.append(f"zone_alerts: unknown keys {sorted(bad)}")
            try:
                eng = ZoneEngine.from_config(za, {n for n in names if n})
            except (ValueError, KeyError, TypeError) as e:
                errors.append(f"zone_alerts: {e}")
                eng = None
    else:
        eng = None
    if acfg is not None:
        errors += _validate_alerts(acfg, warnings)
        if eng is not None and not errors:
            defined = set((acfg.get("alerts") or {}))
            for z in eng.zones:
                for a in [z.alert] + ([z.welcome_alert] if z.welcome_alert else []):
                    if a not in defined:
                        warnings.append(f"zone {z.name}: alert {a!r} is not defined in alerts.json")
    eff = None
    if not errors:
        try:
            eff = jsonable(effective(tcfg, acfg, env))
        except (ValueError, OSError, KeyError, TypeError) as e:
            errors.append(f"effective: {e}")
    return errors, warnings, eff


def _validate_alerts(acfg: dict, warnings: list) -> list:
    errors = []
    top = {k for k, _, _ in config_schema.ALERTS_TOP}
    bad = {k for k in acfg if not k.startswith("_") and k not in top and k != "comment"}
    if bad:
        errors.append(f"alerts: unknown top-level keys {sorted(bad)}")
    akeys = {k for k, _, _ in config_schema.ALERT_KEYS}
    resolved = alert_player.apply_alert_defaults(copy.deepcopy(acfg))
    notifiers = resolved.get("notifiers") or {}
    for name, spec in notifiers.items():
        if not isinstance(spec, dict) or spec.get("type") not in alert_player.NOTIFIERS:
            errors.append(f"notifier {name}: type must be one of {sorted(alert_player.NOTIFIERS)}")
    for name, a in (resolved.get("alerts") or {}).items():
        if not isinstance(a, dict):
            errors.append(f"alert {name}: must be an object")
            continue
        bad = {k for k in a if not k.startswith("_") and k not in akeys and k not in ("comment", "note")}
        if bad:
            errors.append(f"alert {name}: unknown keys {sorted(bad)}")
        steps = a.get("steps")
        if steps is None and a.get("speakers"):
            errors.append(f"alert {name}: `steps` is required when it has speakers")
        elif steps is not None and not isinstance(steps, list):
            errors.append(f"alert {name}: `steps` must be a list")
        elif steps:
            for st in steps:
                if not isinstance(st, dict) or st.get("type") not in config_schema.STEP_TYPES:
                    errors.append(f"alert {name}: step type must be one of {list(config_schema.STEP_TYPES)}")
                    break
        sch = a.get("schedule")
        if sch is not None:
            if not isinstance(sch, list) or not all(isinstance(w, str) and re.match(
                    r"^\d\d:\d\d-\d\d:\d\d$", w) for w in sch):
                errors.append(f"alert {name}: schedule must be a list of \"HH:MM-HH:MM\"")
        for t in ((a.get("notify") or {}).get("to") or []) if isinstance(a.get("notify"), dict) else []:
            if t not in notifiers:
                warnings.append(f"alert {name}: notifier {t!r} is not defined")
    if not errors:
        try:
            alert_player.Player(copy.deepcopy(acfg))
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            errors.append(f"alerts: {e}")
    return errors


# --------------------------------------------------------------------------- files
class ConfigStore:
    """tracker.json + alerts.json on disk: revision, backups (rotated), atomic writes, restore."""

    def __init__(self, tracker_path: str, alerts_path: str | None = None):
        self.tracker_path = tracker_path
        self.alerts_path = alerts_path or os.path.join(os.path.dirname(tracker_path) or ".", "alerts.json")
        self.dir = os.path.dirname(os.path.abspath(tracker_path))

    def _read(self, path: str) -> bytes:
        try:
            with open(path, "rb") as f:
                return f.read()
        except FileNotFoundError:
            return b""

    def raw(self) -> tuple:
        return self._read(self.tracker_path), self._read(self.alerts_path)

    @staticmethod
    def rev_of(tb: bytes, ab: bytes) -> str:
        return hashlib.sha256(tb + b"\0" + ab).hexdigest()

    def rev(self) -> str:
        return self.rev_of(*self.raw())

    def load(self) -> tuple:
        tb, ab = self.raw()
        return json.loads(tb.decode("utf-8")), (json.loads(ab.decode("utf-8")) if ab else None)

    def path_for(self, kind: str) -> str:
        return self.tracker_path if kind == "tracker" else self.alerts_path

    def backups(self, limit: int = MAX_LISTED_BACKUPS) -> list:
        """Backup file names of both files, newest first."""
        try:
            names = [n for n in os.listdir(self.dir) if BACKUP_RX.match(n)]
        except OSError:
            return []
        names.sort(key=lambda n: (os.path.getmtime(os.path.join(self.dir, n)), n), reverse=True)
        return names[:limit]

    def backup(self, kind: str, stamp: str) -> str | None:
        src = self.path_for(kind)
        data = self._read(src)
        if not data:
            return None
        base = os.path.basename(src)
        name, i = f"{base}.bak-{stamp}-panel", 1
        while os.path.exists(os.path.join(self.dir, name)):
            i += 1
            name = f"{base}.bak-{stamp}-{i}-panel"
        dst = os.path.join(self.dir, name)
        self._atomic_write(dst, data, src)
        self.rotate(kind)
        return name

    def rotate(self, kind: str, keep: int = MAX_PANEL_BACKUPS) -> list:
        base = os.path.basename(self.path_for(kind))
        mine = [n for n in os.listdir(self.dir) if PANEL_BACKUP_RX.match(n) and n.startswith(base + ".")]
        mine.sort(key=lambda n: (os.path.getmtime(os.path.join(self.dir, n)), n), reverse=True)
        gone = mine[keep:]
        for n in gone:
            try:
                os.remove(os.path.join(self.dir, n))
            except OSError:
                pass
        return gone

    @staticmethod
    def _atomic_write(path: str, data: bytes, mode_from: str | None = None) -> None:
        tmp = f"{path}.tmp-{os.getpid()}"
        try:
            mode = os.stat(mode_from or path).st_mode & 0o777
        except OSError:
            mode = 0o600
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)

    @staticmethod
    def dumps(doc) -> bytes:
        return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")

    def write(self, docs: dict, stamp: str | None = None) -> list:
        """docs = {"tracker": bytes|dict, "alerts": bytes|dict}; back up each current file, then replace it
        atomically. Returns the backup names."""
        stamp = stamp or _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        made = []
        for kind, doc in docs.items():
            b = self.backup(kind, stamp)
            if b:
                made.append(b)
            data = doc if isinstance(doc, bytes) else self.dumps(doc)
            self._atomic_write(self.path_for(kind), data)
        return made

    def backup_kind(self, name: str) -> str | None:
        m = BACKUP_RX.match(name or "")
        return m.group(1) if m else None


# --------------------------------------------------------------------------- journal
def query_journal(path: str, camera: str | None = None, event: str | None = None, since: float | None = None,
                  limit: int = 100, scan_bytes: int = JOURNAL_SCAN_BYTES, until: float | None = None) -> list:
    """Newest-first rows of a JSONL journal, read backwards from the end (never the whole file).
    `camera` matches row.camera or row.hit.camera; `event` matches the row type (`event`) or a Frigate object id;
    rows older than `since` (epoch s) end the scan; rows newer than `until` (epoch s) are skipped (a page cursor:
    pass the oldest `ts` of the previous page). Rows without `ts` are never skipped by `until`, so a page can repeat
    one of them: callers de-duplicate. Phone numbers / JIDs are redacted."""
    limit = max(1, min(int(limit or 100), JOURNAL_MAX))
    out: list = []
    try:
        f = open(path, "rb")
    except OSError:
        return out
    with f:
        f.seek(0, os.SEEK_END)
        pos = f.tell()
        read = 0
        tail = b""
        done = False
        while pos > 0 and not done and read < scan_bytes:
            n = min(65536, pos)
            pos -= n
            f.seek(pos)
            chunk = f.read(n)
            read += n
            buf = chunk + tail
            lines = buf.split(b"\n")
            tail = lines[0] if pos > 0 else b""
            body = lines[1:] if pos > 0 else lines
            for line in reversed(body):
                row = _row(line)
                if row is None:
                    continue
                ts = row.get("ts")
                if since is not None and isinstance(ts, (int, float)) and ts < float(since):
                    done = True
                    break
                if until is not None and isinstance(ts, (int, float)) and ts > float(until):
                    continue
                if _match(row, camera, event):
                    out.append(redact_contacts(row))
                    if len(out) >= limit:
                        done = True
                        break
    return out


def _row(line: bytes):
    line = line.strip()
    if not line:
        return None
    try:
        r = json.loads(line.decode("utf-8", "replace"))
    except ValueError:
        return None
    return r if isinstance(r, dict) else None


def _ids(row: dict) -> set:
    ids = set()
    for d in (row, row.get("hit") or {}, row.get("trigger") or {}, (row.get("decision") or {}).get("target") or {}):
        if isinstance(d, dict):
            for k in ("obj_id", "id", "event_id"):
                if d.get(k):
                    ids.add(str(d[k]))
    return ids


def _match(row: dict, camera, event) -> bool:
    if camera:
        cams = {row.get("camera"), (row.get("hit") or {}).get("camera") if isinstance(row.get("hit"), dict) else None}
        if camera not in cams:
            return False
    if event and row.get("event") != event and str(event) not in _ids(row):
        return False
    return True


def now_ts() -> float:
    return round(time.time(), 3)
