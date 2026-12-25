#!/usr/bin/env python3
"""ptz-tracker: label-agnostic PTZ follower for cameras without Frigate autotracking (v3).

Frigate's autotracker needs ONVIF PTZ with FOV-relative moves; Xiaomi cameras expose no ONVIF and many
cheap ONVIF cameras (V380/V360 Pro family) only do coarse ContinuousMove. This service drives the motor
through a pluggable backend per camera (`ptz_backend`: xiaomi_miss via the patched go2rtc, onvif, sim)
and follows any Frigate label configured in `targets` (pets, vehicles, wildlife, packages; people
only with an explicit opt-in). Formerly `petcam_ptz.py` (still works as an alias).

Detections come from Frigate's MQTT `frigate/events` (box in pixels + frame_time + sub_label) and the
per-label count topics `frigate/<cam>/<label>`; if MQTT is down the authenticated Frigate API
(/api/events?in_progress=1) is polled. No video is decoded.

Privacy: only target labels are followed; by default (person_policy=privacy) a person never triggers a
move and freezes search/patrol; with no target for `home_after` s the camera walks back to HOME inside
the geofence. Every command is checked against the geofence (per label, see geofence.py).

No LLM / no vision model / no network AI anywhere in the control loop: Frigate's boxes + fixed
rules + geofence + a state machine (SEGUIR / BUSCAR / PATRULLA / HOME, see controller.py). Stdlib only.

Modes per camera: off | dry_run | live. Kill switch: file PAUSE (all cameras)
or PAUSE.<cam> in DATA_DIR, or MQTT <prefix>/<cam>/set = off|dry_run|live|privacy (prefix: `topic_prefix`,
default "petcam" for v2 compatibility). State: <prefix>/<cam>/state (retained). Decision log:
DATA_DIR/decisions.jsonl.

Sub-commands:
  run (default)                         the service
  replay --events F --camera C ...      what the tracker would have done on historical events
  export --camera C [--label dog] ...   dump historical Frigate events (JSONL) for replay
  pose --camera C                       read the current pose (one down+up tilt probe)
  check                                 validate tracker.json (profiles, targets, privacy policy)
Stdlib only, Python >= 3.9.
"""
from __future__ import annotations

import argparse
import copy
import datetime as _dt
import json
import logging
import os
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config as tracker_config  # noqa: E402
import config_schema  # noqa: E402
import config_service  # noqa: E402
import manual_ptz  # noqa: E402
from controller import MODES, CameraConfig, CameraController, Decision, Detection  # noqa: E402
from geofence import apply_step, fmt  # noqa: E402
from mqtt_lite import MQTTClient, MQTTError  # noqa: E402
from zones import ZoneEngine  # noqa: E402
from ptz_backends import (Motor, MoveResult, PTZBackend, XiaomiMissBackend, make_backend,  # noqa: E402,F401
                          parse_pos, pose_from_reply, poses_from_box)

log = logging.getLogger("ptz-tracker")

# CameraController attributes that come from the configuration; everything else is runtime state that a hot
# reload carries over to the rebuilt controller (pose, uncertainty, rate limits, episode, parked...).
CONTROLLER_CONFIG_ATTRS = frozenset({"cfg", "base_cfg", "gf", "base_gf", "profile", "profile_gfs", "waypoints",
                                     "config_issues"})


def carry_controller_state(old: CameraController, new: CameraController) -> None:
    """Hot reload: move the runtime state of `old` into `new` (built from the new config). The pose is never
    re-read and nothing is commanded: the camera stays where it is. A changed waypoint route resets the
    search/patrol plan (it referred to the old waypoints)."""
    same_route = old.waypoints == new.waypoints and \
        (old.cfg.door_waypoint, old.cfg.terrace_waypoint) == (new.cfg.door_waypoint, new.cfg.terrace_waypoint)
    assumed = (new.pose, new.pose_source)
    for k, v in old.__dict__.items():
        if k not in CONTROLLER_CONFIG_ATTRS:
            new.__dict__[k] = v
    if new.pose is None and assumed[0] is not None:
        new.pose, new.pose_source = assumed
    if not same_route:
        new._reset_search()
    if old.profile != "base" and old.profile in new.profile_gfs:
        new.profile = old.profile          # same schedule profile still active: no "profile switched" walk
        new.gf = new.profile_gfs[old.profile]


def carry_zone_state(old: ZoneEngine, new: ZoneEngine) -> None:
    """Hot reload: keep cooldowns / in-flight dwell of zones that keep their name (keys are zone or (zone, ...))."""
    names = {z.name for z in new.zones}

    def zone_of(k):
        return k[0] if isinstance(k, tuple) and k else k
    for f in old.__dataclass_fields__:
        if f in ("zones", "calib"):
            continue
        v = getattr(old, f)
        if f == "_peers":
            setattr(new, f, dict(v))
        elif isinstance(v, dict):
            setattr(new, f, {k: x for k, x in v.items() if zone_of(k) in names})
        elif isinstance(v, set):
            setattr(new, f, {k for k in v if zone_of(k) in names})

# --------------------------------------------------------------------------- Frigate API (fallback)
class FrigateAPI:
    def __init__(self, base: str, user: str = "", password: str = "", verify_tls: bool = False):
        self.base = base.rstrip("/")
        self.user, self.password = user, password
        self.ctx = ssl.create_default_context()
        if not verify_tls:
            self.ctx.check_hostname = False
            self.ctx.verify_mode = ssl.CERT_NONE
        self.token: str | None = None

    def _login(self) -> None:
        body = json.dumps({"user": self.user, "password": self.password}).encode()
        req = urllib.request.Request(f"{self.base}/api/login", data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10, context=self.ctx) as r:
            for h in r.headers.get_all("Set-Cookie") or []:
                m = re.search(r"frigate_token=([^;]+)", h)
                if m:
                    self.token = m.group(1)
        if not self.token:
            raise RuntimeError("Frigate login returned no token")

    def get(self, path: str, params: dict | None = None):
        url = f"{self.base}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
        for attempt in (1, 2):
            if self.user and not self.token:
                self._login()
            req = urllib.request.Request(url)
            if self.token:
                req.add_header("Cookie", f"frigate_token={self.token}")
            try:
                with urllib.request.urlopen(req, timeout=15, context=self.ctx) as r:
                    return json.loads(r.read().decode())
            except urllib.error.HTTPError as e:
                if e.code in (401, 403) and attempt == 1 and self.user:
                    self.token = None
                    continue
                raise
        return None


# --------------------------------------------------------------------------- event parsing
def parse_sub_label(raw) -> str | None:
    """Frigate sub_label: null, "name", or ["name", score] (0.14+)."""
    if raw is None:
        return None
    if isinstance(raw, (list, tuple)):
        return str(raw[0]) if raw and raw[0] is not None else None
    return str(raw) or None


def parse_sub_label_score(raw) -> float | None:
    """Confidence of a Frigate ["name", score] sub_label; None when not reported."""
    if isinstance(raw, (list, tuple)) and len(raw) > 1:
        try:
            return float(raw[1])
        except (TypeError, ValueError):
            return None
    return None


def detection_from_event(payload: dict, frames: dict) -> Detection | None:
    after = payload.get("after") or {}
    cam = after.get("camera")
    box = after.get("box")
    if not cam or not box or cam not in frames:
        return None
    w, h = frames[cam]
    x1, y1, x2, y2 = box
    return Detection(camera=cam, label=after.get("label", ""),
                     box=(x1 / w, y1 / h, x2 / w, y2 / h),
                     score=float(after.get("score") or after.get("top_score") or 0),
                     frame_time=float(after.get("frame_time") or 0), obj_id=str(after.get("id", "")),
                     stationary=bool(after.get("stationary")),
                     ended=payload.get("type") == "end" or bool(after.get("false_positive")),
                     source="mqtt", sub_label=parse_sub_label(after.get("sub_label")),
                     sub_label_score=parse_sub_label_score(after.get("sub_label")),
                     zones=tuple(x for x in (after.get("current_zones") or ()) if isinstance(x, str)))


def detection_from_api(ev: dict) -> Detection | None:
    data = ev.get("data") or {}
    b = data.get("box")
    if not b:
        return None
    x, y, w, h = b
    path = data.get("path_data") or []
    ft = path[-1][1] if path else (ev.get("start_time") or 0)
    return Detection(camera=ev.get("camera", ""), label=ev.get("label", ""), box=(x, y, x + w, y + h),
                     score=float(data.get("score") or data.get("top_score") or 0), frame_time=float(ft),
                     obj_id=str(ev.get("id")), ended=ev.get("end_time") is not None, source="api",
                     sub_label=parse_sub_label(ev.get("sub_label")),
                     sub_label_score=parse_sub_label_score(ev.get("sub_label")))


# --------------------------------------------------------------------------- decision log
class JsonlLog:
    def __init__(self, path: str, max_bytes: int = 20_000_000, keep: int = 5):
        self.path, self.max_bytes, self.keep = path, max_bytes, keep
        self.lock = threading.Lock()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    def write(self, rec: dict) -> None:
        with self.lock:
            try:
                if os.path.exists(self.path) and os.path.getsize(self.path) > self.max_bytes:
                    for i in range(self.keep - 1, 0, -1):
                        src = f"{self.path}.{i}"
                        if os.path.exists(src):
                            os.replace(src, f"{self.path}.{i + 1}")
                    os.replace(self.path, f"{self.path}.1")
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
            except OSError as e:
                log.warning("decision log write failed: %s", e)


# --------------------------------------------------------------------------- service
class Service:
    HOLD_REFRESH_S = 2.5   # fallback only; the real value is each zone's hold_camera_refresh_s
    def __init__(self, cfg: dict, env: dict, raw: dict | None = None, config_path: str | None = None,
                 alerts_path: str | None = None):
        self.raw_cfg = copy.deepcopy(raw if raw is not None else cfg)   # as written on disk (for the config service)
        cfg = tracker_config.resolve(cfg, env)
        self.cfg = cfg
        self.cam_raw = {c["name"]: copy.deepcopy(c) for c in cfg["cameras"]}   # resolved, to detect changes
        self.tp = cfg.get("topic_prefix") or "petcam"
        self.data_dir = env.get("DATA_DIR", "/data")
        self.auto_retry_s = float(env.get("AUTO_UNPAUSE_S", 120))       # safety pause -> re-read the pose after this
        self.auto_retry_max = int(env.get("AUTO_UNPAUSE_MAX", 3))       # attempts before giving up and telling the owner
        self.auto_next: dict = {}      # cam -> time of the next automatic retry
        self.auto_tries: dict = {}     # cam -> retries since the pose was last inside the track
        self.auto_gave_up: set = set()
        self._env = env
        os.makedirs(self.data_dir, exist_ok=True)
        self.map_dir = cfg.get("map_dir") or env.get("PTZ_MAP_DIR")
        self.prefix = cfg.get("frigate_topic_prefix", "frigate")
        self.cams: dict[str, CameraController] = {}
        for raw in cfg["cameras"]:
            c = CameraConfig.from_dict(raw)
            self.cams[c.name] = CameraController(c, map_dir=self.map_dir)
        self.frames = {n: tuple(c.cfg.frame) for n, c in self.cams.items()}
        # absolute pan/tilt zones -> {tp}/{camera}/zone (see zones.py); independent of mode/tracking
        self.zones = ZoneEngine.from_config(cfg.get("zone_alerts"), set(self.cams))
        self.zones.track_state_fn = self._track_state_for
        self.motor: PTZBackend = Motor(env.get("GO2RTC_API", "http://127.0.0.1:1984"))   # shared xiaomi_miss
        self.backends: dict[str, PTZBackend] = {}
        for n, c in self.cams.items():
            if c.cfg.ptz_backend != "xiaomi_miss" or c.cfg.ptz:
                self.backends[n] = make_backend(c.cfg.ptz_backend, c.cfg.ptz, env)
        self.api = None
        if env.get("FRIGATE_API"):
            self.api = FrigateAPI(env["FRIGATE_API"], env.get("FRIGATE_USER", ""), env.get("FRIGATE_PASSWORD", ""))
        self.mqtt_cfg = (env.get("MQTT_HOST", "127.0.0.1"), int(env.get("MQTT_PORT", "1883")),
                         env.get("MQTT_USER", ""), env.get("MQTT_PASS", ""))
        self.mqtt: MQTTClient | None = None
        self.mqtt_down_since: float | None = time.time()
        self.dlog = JsonlLog(os.path.join(self.data_dir, "decisions.jsonl"))
        self.state_path = os.path.join(self.data_dir, "state.json")
        self.overrides: dict[str, str] = {}
        self.override_at: dict[str, float] = {}   # when each override was set (a mode window drops older ones)
        self.override_until: dict[str, float] = {}   # end of the (unlocked) window an override was made in
        self.state_lock = threading.RLock()
        self.poses: dict[str, list] = {}
        self.last_refusal: dict[str, dict] = {}     # last manual mode change refused by a locked window
        self._load_state()
        self.locks = {n: threading.Lock() for n in self.cams}
        self.busy: dict[str, bool] = {n: False for n in self.cams}
        self.hold_until: dict[str, float] = {}
        self.last_logged: dict[str, str] = {}
        self.last_mode: dict[str, str] = {}
        self.last_state_pub: dict[str, float] = {}
        self.pending_pub: list[tuple[str, str, bool]] = []
        self.pub_lock = threading.Lock()
        self.running = True
        self.last_api_poll = 0.0
        self.last_probe: dict[str, float] = {}
        self.last_assist: dict[str, float] = {}
        self.monitors: dict[str, threading.Thread] = {}
        self.pending_swap: dict[str, CameraController | None] = {}   # hot reload waiting for a busy camera
        config_path = config_path or env.get("TRACKER_CONFIG")
        self.store = config_service.ConfigStore(config_path, alerts_path or env.get("ALERTS_CONFIG")) \
            if config_path else None
        self.loaded_rev = None
        if self.store:
            try:
                self.loaded_rev = self.store.rev()
            except OSError:
                pass
        self._last_svc_msg: tuple = (None, None, 0.0)
        # manual PTZ (<tp>/<cam>/ptz/set): automatic logic held until manual_until[cam]
        self.manual_until: dict[str, float] = {}
        self.manual_last: dict[str, dict] = {}
        self.manual_busy: set = set()
        self.manual_gen: dict[str, int] = {}          # bumped by every new moving command / stop: older runs cancel
        self.manual_progress: dict[str, dict] = {}    # live progress of the running manual command (state topic)
        self.walk_stopped: dict[str, str] = {}        # why the last walk stopped early (mode change, newer command)
        self._spawn = lambda fn, *a: threading.Thread(target=fn, args=a, daemon=True).start()

    def backend(self, name: str) -> PTZBackend:
        return self.backends.get(name) or self.motor

    # ------------------------------------------------------------------ persisted state
    def _load_state(self) -> None:
        try:
            with open(self.state_path, encoding="utf-8") as f:
                st = json.load(f)
            self.overrides = {k: v for k, v in (st.get("overrides") or {}).items() if v in MODES}
            # overrides from an older state file have no timestamp (0): the next mode window drops them
            self.override_at = {k: float(v) for k, v in (st.get("override_at") or {}).items() if k in self.overrides}
            self.override_until = {k: float(v) for k, v in (st.get("override_until") or {}).items()
                                   if k in self.overrides}
            self.poses = st.get("poses") or {}
        except (OSError, ValueError):
            pass
        for name, pose in self.poses.items():
            if name in self.cams and pose:
                ctl = self.cams[name]
                # a stored pose is only a hint: mark it uncertain so live re-reads before moving
                ctl.set_pose(tuple(pose), "stored")
                ctl.uncertainty = ctl.cfg.max_uncertainty + 1

    def _save_state(self) -> None:
        with self.state_lock:
            st = {"overrides": dict(self.overrides),
                  "override_at": {k: v for k, v in self.override_at.items() if k in self.overrides},
                  "override_until": {k: v for k, v in self.override_until.items() if k in self.overrides},
                  "poses": {n: list(c.pose) for n, c in list(self.cams.items())
                            if c.pose and c.pose_source in ("read", "estimated")}}
            tmp = self.state_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(st, f, indent=1)
            os.replace(tmp, self.state_path)

    # ------------------------------------------------------------------ modes
    def _census_until(self, name: str) -> float:
        """Census mode: file DATA_DIR/CENSUS = {"until": epoch, "cameras": [...]} (written by census.py).
        Remove the file (or let `until` pass) to return to the normal behaviour."""
        path = os.path.join(self.data_dir, "CENSUS")
        try:
            mt = os.stat(path).st_mtime
            if getattr(self, "_census_mt", None) != mt:
                self._census_mt = mt
                with open(path) as f:
                    self._census = json.load(f)
        except OSError:
            self._census_mt, self._census = None, {}
        except ValueError:
            self._census = {}
        c = getattr(self, "_census", None) or {}
        cams = c.get("cameras")
        if cams and name not in cams:
            return 0.0
        try:
            return float(c.get("until") or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def paused(self, name: str) -> bool:
        return os.path.exists(os.path.join(self.data_dir, "PAUSE")) or \
            os.path.exists(os.path.join(self.data_dir, f"PAUSE.{name}"))

    def pause_reason(self, name: str) -> str | None:
        """global (data/PAUSE) | manual (made over MQTT) | auto (the tracker's own safety pause) | file (any
        other PAUSE.<cam>, e.g. `touch`) | None (not paused)."""
        if os.path.exists(os.path.join(self.data_dir, "PAUSE")):
            return "global"
        try:
            with open(os.path.join(self.data_dir, f"PAUSE.{name}"), encoding="utf-8") as fh:
                c = fh.read().strip()
        except OSError:
            return None
        return {"auto": "auto", "manual": "manual"}.get(c, "file")

    def set_pause(self, name: str, value: str) -> None:
        """MQTT <tp>/<cam>/pause/set ON|OFF: create / remove data/PAUSE.<cam> (never the global data/PAUSE)."""
        v = value.strip().upper()
        if name not in self.cams or v not in ("ON", "OFF"):
            log.warning("ignoring pause request %s=%s", name, value)
            return
        path = os.path.join(self.data_dir, f"PAUSE.{name}")
        try:
            if v == "ON":
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write("manual\n")       # not "auto": _auto_unpause never removes it
            elif os.path.exists(path):
                os.remove(path)
                self.auto_next.pop(name, None)
                self.auto_gave_up.discard(name)
        except OSError as e:
            log.warning("pause %s=%s failed: %s", name, v, e)
        self._record(name, {"event": "pause_set", "requested": v, "paused": self.paused(name),
                            "pause_reason": self.pause_reason(name)})
        self.publish_state(name, force=True)

    def mode(self, name: str) -> str:
        if self.paused(name):
            return "off"
        m = self._wanted_mode(name, time.time())
        if m in ("live", "silent") and not self.cams[name].cfg.allow_live:
            return "dry_run"
        if m == "privacy" and not self.cams[name].cfg.allow_live:
            return "off"    # parking moves the camera: same opt-in as live
        return m

    def active_window(self, name: str, now: float) -> dict | None:
        """The camera's active `mode_windows` entry (see CameraConfig.active_window), else None."""
        ctl = self.cams[name]
        cfg = getattr(ctl, "base_cfg", ctl.cfg)
        if not getattr(cfg, "mode_windows", None):
            return None
        return cfg.active_window(now)

    def _expire_override(self, name: str, now: float, win: dict | None) -> None:
        """The calendar rules over old manual choices: an override made before the active window started, or made
        inside a window that has ended, is dropped (the camera returns to the window / configured mode)."""
        if name not in self.overrides:
            return
        at = self.override_at.get(name, 0.0)
        until = self.override_until.get(name)
        why = None
        if win is not None and at < win["start"]:
            why = "window_start"
        elif until is not None and now >= until:
            why = "window_end"
        if why is None:
            return
        with self.state_lock:
            old = self.overrides.pop(name, None)
            self.override_at.pop(name, None)
            self.override_until.pop(name, None)
        if old is None:
            return
        try:
            self._save_state()
        except OSError as e:
            log.warning("saving state failed: %s", e)
        self._record(name, {"event": "override_cleared", "override": old, "reason": why})

    def effective_override(self, name: str, now: float | None = None) -> str | None:
        """The manual override that is in force now (None while a window ignores or blocks it)."""
        now = time.time() if now is None else now
        win = self.active_window(name, now)
        self._expire_override(name, now, win)
        if win is not None and win["locked"]:
            return None
        return self.overrides.get(name)

    def _wanted_mode(self, name: str, now: float) -> str:
        """Precedence: a locked window > a manual override made inside the active (unlocked) window > the window >
        override > `mode`. Overrides older than the active window, or made inside a window that ended, are dropped."""
        ctl = self.cams[name]
        cfg = getattr(ctl, "base_cfg", ctl.cfg)
        win = self.active_window(name, now)
        self._expire_override(name, now, win)
        ov = self.overrides.get(name)
        if win is not None:
            if win["locked"]:
                return win["mode"]
            return ov or win["mode"]          # any override left here was made inside this window
        return ov or cfg.mode

    def silent_wanted(self, name: str, now: float | None = None) -> bool:
        """True when the camera's speakers must stay mute: the wanted mode is silent, even while paused or held
        back to dry_run (a locked silent window can never become audible)."""
        return self._wanted_mode(name, time.time() if now is None else now) == "silent"

    def window_state(self, name: str, now: float) -> dict | None:
        win = self.active_window(name, now)
        if win is None:
            return None
        return {"mode": win["mode"], "from": win["from"], "to": win["to"], "locked": win["locked"],
                "until": round(win["end"], 1), "note": win["note"], "index": win["index"],
                "start": _dt.datetime.fromtimestamp(win["start"]).isoformat(timespec="minutes")}

    @staticmethod
    def moves(mode: str) -> bool:
        """Modes in which the tracker commands the camera to follow targets."""
        return mode in ("live", "silent")

    def set_mode(self, name: str, mode: str) -> None:
        mode = mode.strip().lower()
        if name not in self.cams or mode not in MODES + ("default",):
            log.warning("ignoring mode request %s=%s", name, mode)
            return
        now = time.time()
        win = self.active_window(name, now)
        if win is not None and win["locked"] and mode != "default":
            # the calendar rules: nothing is stored, so nothing lingers after the window (pause still works)
            reason = f"ventana de calendario bloqueada (hasta {win['to']})"
            log.warning("%s: mode %s refused: %s", name, mode, reason)
            self.last_refusal[name] = {"requested": mode, "reason": reason, "ts": round(now, 1)}
            self._record(name, {"event": "mode_refused", "requested": mode, "reason": reason,
                                "window": {"mode": win["mode"], "from": win["from"], "to": win["to"]},
                                "effective": self.mode(name)})
            self.publish_state(name, force=True)
            return
        if mode in ("live", "silent") and not self.cams[name].cfg.allow_live:
            log.warning("%s: %s refused (allow_live=false); staying dry_run", name, mode)
            self._record(name, {"event": "mode_refused", "requested": mode})
            mode = "dry_run"
        with self.state_lock:
            if mode == "default":
                self.overrides.pop(name, None)
                self.override_at.pop(name, None)
                self.override_until.pop(name, None)
            else:
                self.overrides[name] = mode
                self.override_at[name] = now
                if win is not None:
                    self.override_until[name] = win["end"]     # ends with the window it was made in
                else:
                    self.override_until.pop(name, None)
        self._save_state()
        self._record(name, {"event": "mode_set", "requested": mode, "effective": self.mode(name)})
        self.publish_state(name, force=True)

    # ------------------------------------------------------------------ mqtt
    def publish(self, topic: str, payload: str, retain: bool = False) -> None:
        with self.pub_lock:
            self.pending_pub.append((topic, payload, retain))

    def _flush_pub(self) -> None:
        with self.pub_lock:
            items, self.pending_pub = self.pending_pub, []
        if not self.mqtt:
            return
        for t, p, r in items:
            try:
                self.mqtt.publish(t, p, r)
            except OSError as e:
                log.warning("publish failed: %s", e)
                break

    def publish_state(self, name: str, force: bool = False) -> None:
        now = time.time()
        if not force and now - self.last_state_pub.get(name, 0) < 30:
            return
        self.last_state_pub[name] = now
        ctl = self.cams[name]
        win = self.window_state(name, now)
        st = {"ts": round(now, 1), "mode": self.mode(name), "configured_mode": ctl.cfg.mode,
              "override": self.effective_override(name, now), "allow_live": ctl.cfg.allow_live,
              "window": win, "override_blocked": bool(win and win["locked"]),
              "silent": self.silent_wanted(name, now), "last_refusal": self.last_refusal.get(name),
              "paused": self.paused(name), "pause_reason": self.pause_reason(name),
              "busy": self.busy.get(name), "last": self.last_logged.get(name), **ctl.status(),
              **self.manual_status(name, now)}
        self.publish(f"{self.tp}/{name}/state", json.dumps(st), retain=True)

    def _mqtt_connect(self) -> None:
        host, port, user, pw = self.mqtt_cfg
        c = MQTTClient(host, port, user, pw, client_id=f"{self.tp}-tracker-{os.getpid()}")
        c.will = (f"{self.tp}/tracker/status", b"offline", True)
        c.connect()
        # <tp>/+/set also carries <tp>/config/set (one subscription, so the broker never sends it twice)
        c.subscribe(f"{self.prefix}/events", f"{self.prefix}/+/+", f"{self.tp}/+/set", f"{self.tp}/+/pause/set",
                    f"{self.tp}/+/ptz/set",
                    f"{self.tp}/config/get", f"{self.tp}/config/restore", f"{self.tp}/journal/get")
        c.publish(f"{self.tp}/tracker/status", "online", retain=True)
        self.mqtt = c
        self.mqtt_down_since = None
        log.info("MQTT connected to %s:%s", host, port)
        for n in self.cams:
            self.publish_state(n, force=True)
        self.publish_config_current()

    def _on_message(self, topic: str, payload: bytes, now: float) -> None:
        parts = topic.split("/")
        if parts[0] == self.tp and len(parts) == 3 and parts[1] in ("config", "journal"):
            self._service_message(parts[1] + "/" + parts[2], payload)
            return
        if parts[0] == self.tp and len(parts) == 4 and parts[2:] == ["pause", "set"]:
            self.set_pause(parts[1], payload.decode("utf-8", "replace"))
            return
        if parts[0] == self.tp and len(parts) == 4 and parts[2:] == ["ptz", "set"]:
            self.manual_command(parts[1], payload)
            return
        if parts[0] == self.tp and len(parts) == 3 and parts[2] == "set":
            self.set_mode(parts[1], payload.decode("utf-8", "replace"))
            return
        if topic == f"{self.prefix}/events":
            try:
                det = detection_from_event(json.loads(payload), self.frames)
            except (ValueError, TypeError) as e:
                log.debug("bad event: %s", e)
                return
            if det:
                self._feed(det, now)
            return
        if len(parts) == 3 and parts[0] == self.prefix and parts[1] in self.cams:
            label = parts[2]
            ctl = self.cams[parts[1]]
            if label in ctl.cfg.labels or label in ctl.cfg.privacy_labels:
                try:
                    count = int(payload)
                except ValueError:
                    return
                with self.locks[parts[1]]:
                    ctl.on_count(label, count, now)

    def _track_state_for(self, det: Detection, now: float) -> str:
        """Stationary-filter verdict of a detection's track (see stationary.py) for the zone engine."""
        ctl = self.cams.get(det.camera)
        return ctl.track_state(det.obj_id, now, det.label) if ctl is not None else ""

    def _flush_events(self, name: str) -> None:
        """Write the controller's finished search episodes to decisions.jsonl and update data/hint_learning.json
        (counts per (exit edge, zone) of where the pet was found again; suggestions only, never auto-applied)."""
        ctl = self.cams[name]
        with self.locks[name]:
            evs = ctl.drain_events()
        with self.locks[name]:
            tevs = ctl.drain_track_events()
        for rec in tevs:        # stationary filter: a track became unproven / moving / stopped
            self._record(name, {"event": "track_state", **rec})
        for rec in evs:
            self._record(name, {"event": "search_episode", **rec})
            try:
                path = os.path.join(self.data_dir, "hint_learning.json")
                try:
                    with open(path, encoding="utf-8") as f:
                        db = json.load(f)
                except (OSError, ValueError):
                    db = {}
                slot = db.setdefault(name, {}).setdefault(rec["learn_key"], {})
                k = rec["found_zone"] if rec["outcome"] == "refound" else "(lost)"
                slot[k] = slot.get(k, 0) + 1
                tmp = path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(db, f, indent=1, sort_keys=True)
                os.replace(tmp, path)
            except OSError as e:
                log.warning("hint_learning write failed: %s", e)

    def _feed(self, det: Detection, now: float) -> None:
        ctl = self.cams.get(det.camera)
        if ctl is None:
            return
        with self.locks[det.camera]:
            ctl.motor_moving = bool(self.busy.get(det.camera))   # frames during a motor command are no stationary evidence
            ctl.on_detection(det, now)
        self._flush_events(det.camera)
        self._zone_check(det, now)
        held = self._zone_holds(det, ctl, now)
        if held:
            # a zone is measuring dwell for this object: moving would invalidate its pose. The hold also covers
            # the 1 s periodic evaluate and the pose-revalidation probe, which run without a trigger detection,
            # for the zone's hold_camera_refresh_s after this detection.
            self.hold_until[det.camera] = now + (held if not isinstance(held, bool) else self.HOLD_REFRESH_S)
            return
        if det.label in ctl.cfg.labels and not det.ended:
            self.evaluate(det.camera, now, trigger=det)

    def _notify_owner(self, text: str) -> None:
        """Best-effort WhatsApp text through the alert player's Evolution notifier (never raises)."""
        def run():
            try:
                from alert_player import EvolutionNotifier
                spec = {"url_env": "NOTIFY_EVOLUTION_URL", "token_env": "NOTIFY_EVOLUTION_TOKEN",
                        "instance_env": "NOTIFY_EVOLUTION_INSTANCE", "to_env": "NOTIFY_PHONE_TO"}
                n = EvolutionNotifier(spec, self._env)
                if n.ok:
                    n.send(text, None, "")
            except Exception as e:  # noqa: BLE001
                log.warning("owner notification failed: %s", e)
        threading.Thread(target=run, daemon=True).start()

    def _auto_unpause(self, now: float) -> None:
        """A pause the tracker made itself (PAUSE.<cam> containing 'auto') is retried: remove it and force a
        fresh pose read. After auto_retry_max failures keep the pause and tell the owner once."""
        for name, ctl in self.cams.items():
            path = os.path.join(self.data_dir, f"PAUSE.{name}")
            try:
                with open(path) as fh:
                    auto = fh.read().strip() == "auto"
            except OSError:
                auto = False
            if not auto:
                self.auto_next.pop(name, None)
                continue
            if ctl.pose_source == "read" and ctl.pose and ctl.gf.in_track(ctl.pose):
                self.auto_tries[name] = 0
            if name in self.auto_gave_up:
                continue
            nxt = self.auto_next.setdefault(name, now + self.auto_retry_s)
            if now < nxt:
                continue
            tries = self.auto_tries.get(name, 0)
            if tries >= self.auto_retry_max:
                self.auto_gave_up.add(name)
                self.auto_next.pop(name, None)
                self._record(name, {"event": "auto_unpause_gave_up", "tries": tries})
                self._notify_owner(f"Tracker de {name} sigue en pausa tras {tries} reintentos "
                                   "(pose fuera de zona). Requiere revision manual.")
                continue
            self.auto_tries[name] = tries + 1
            self.auto_next.pop(name, None)
            try:
                os.remove(path)
            except OSError:
                continue
            with self.locks[name]:
                if ctl.pose:
                    ctl.set_pose(ctl.pose, "assumed")   # forces the initial pose read before any move
            self.last_probe[name] = 0
            self._record(name, {"event": "auto_unpause", "try": tries + 1})
            log.warning("%s: automatic unpause, try %d/%d", name, tries + 1, self.auto_retry_max)

    def _zone_holds(self, det, ctl, now: float) -> bool:
        try:
            return self.zones.holds_camera(det, ctl.pose, ctl.uncertainty, bool(self.busy.get(det.camera)), now)
        except Exception:  # noqa: BLE001
            log.exception("zone hold failed")
            return 0.0

    def _zone_check(self, det: Detection | None, now: float) -> None:
        try:
            if det is None:
                hits = self.zones.tick(now)
            else:
                ctl = self.cams[det.camera]
                hits = self.zones.check(det, ctl.pose, ctl.uncertainty, bool(self.busy.get(det.camera)), now)
        except Exception:  # noqa: BLE001  (a zone bug must never stop tracking)
            log.exception("zone check failed")
            return
        for h in hits:
            rec = h.as_dict()
            if self.mode(h.camera) == "silent" or self.silent_wanted(h.camera, now):
                rec["silent"] = True   # silent surveillance: the alert player must not sound this camera's speaker
            self._record(h.camera, {"event": "zone_hit", **rec})
            self.publish(f"{self.tp}/{h.camera}/zone", json.dumps(rec))
            log.warning("%s: ZONE %s %s %.2f at %s", h.camera, h.zone, h.label, h.score, rec["abs"])

    def _poll_api(self, now: float) -> None:
        if not self.api or now - self.last_api_poll < 2.0:
            return
        self.last_api_poll = now
        for name in self.cams:
            try:
                evs = self.api.get("/api/events", {"cameras": name, "in_progress": 1, "limit": 20})
            except Exception as e:  # noqa: BLE001
                log.warning("API fallback failed: %s", e)
                return
            for ev in evs or []:
                det = detection_from_api(ev)
                if det:
                    self._feed(det, now)

    # ------------------------------------------------------------------ decisions
    def _record(self, name: str, rec: dict) -> None:
        ctl = self.cams[name]
        base = {"ts": round(time.time(), 3), "camera": name, "mode": self.mode(name),
                "pose": list(ctl.pose) if ctl.pose else None, "pose_source": ctl.pose_source,
                "uncertainty": round(ctl.uncertainty, 2)}
        base.update(rec)
        self.dlog.write(base)

    def evaluate(self, name: str, now: float, trigger: Detection | None = None) -> None:
        if self.busy.get(name):
            return
        if now < self.hold_until.get(name, 0.0):
            return   # a zone hold is active (see _feed): no move and no probe until it lapses
        mu = getattr(self, "manual_until", {}).get(name)
        if mu is not None:
            if now < mu:
                return   # manual PTZ hold: no tracking, search, patrol, probe or HOME return until it lapses
            self._manual_hold_end(name, "expired")
        mode = self.mode(name)
        ctl = self.cams[name]
        if mode != self.last_mode.get(name):
            if hasattr(ctl, "set_silent"):
                with self.locks[name]:
                    ctl.set_silent(mode == "silent")
            self._record(name, {"event": "mode", "effective": mode})
            self.last_mode[name] = mode
            self.publish_state(name, force=True)
        dec = None
        if self.moves(mode) and ctl.pose_source not in ("read", "estimated") and \
                now - self.last_probe.get(name, 0) > 300:
            # entering live with an assumed/stored pose: read the real one before anything else
            self.last_probe[name] = now
            dec = Decision("probe", f"entrando en live con pose {ctl.pose_source}: lectura inicial")
        elif self.moves(mode) and ctl.needs_revalidation(now) and now - self.last_probe.get(name, 0) > 60:
            self.last_probe[name] = now
            ctl.note_probe(now)
            dec = Decision("probe", f"revalidar pose (ultima lectura hace {now - ctl.pose_time:.0f}s)")
        if dec is not None:
            self._record(name, {"event": "decision", "decision": dec.as_dict(), "moved": False,
                                "would_execute": True, "trigger": None, "counts": dict(ctl.counts)})
            self.busy[name] = True
            threading.Thread(target=self._execute, args=(name, dec), daemon=True).start()
            return
        with self.locks[name]:
            ctl.census_until = self._census_until(name)
            dec = ctl.decide(now, "live" if mode == "silent" else mode)
        if dec.alert:
            self.alert(name, dec.alert, pose=list(ctl.pose) if ctl.pose else None, policy=ctl.cfg.outside_track)
        if dec.pause:
            try:
                with open(os.path.join(self.data_dir, f"PAUSE.{name}"), "w") as fh:
                    fh.write("auto\n")   # tracker-made pause (a hand-made empty file is never auto-removed)
                self._record(name, {"event": "paused", "reason": dec.reason})
                if name not in self.auto_next and name not in self.auto_gave_up:
                    self._notify_owner(f"Tracker de {name} en pausa: {dec.reason[:120]}. "
                                       f"Reintento en {int(self.auto_retry_s)} s.")
            except OSError as e:
                log.warning("cannot create PAUSE.%s: %s", name, e)
        self._flush_events(name)
        key = f"{dec.action}|{dec.reason.split(';')[0][:40]}|{dec.blocked}"
        is_action = dec.action != "none"
        if trigger is None and not is_action and key == self.last_logged.get(name):
            return
        self.last_logged[name] = key
        moved = False
        if is_action and mode in ("live", "silent", "privacy"):   # privacy only ever parks at privacy_pose
            self.busy[name] = True
            threading.Thread(target=self._execute, args=(name, dec), daemon=True).start()
        elif is_action:
            # dry_run: only book-keep virtual commands so cooldown/rate limits and the state machine behave as in live
            with self.locks[name]:
                if dec.action == "move":
                    for _ in range(dec.steps):
                        ctl.on_move(dec.direction, now + ctl.cfg.move_duration, None, virtual=True)
                elif dec.action == "goto":
                    ctl.virtual_at = ctl.wp_idx
                    ctl.note_patrol_steps(len(dec.plan or []))
                    ctl.last_move_end = now
                elif dec.action == "home":
                    ctl.parked = True
                    ctl.end_episode()
                    ctl.last_move_end = now
                elif dec.action == "probe":
                    ctl.last_move_end = now
        self._record(name, {"event": "decision", "decision": dec.as_dict(), "moved": moved,
                            "would_execute": is_action and mode in ("live", "silent", "privacy"),
                            "trigger": trigger.brief() if trigger else None,
                            "counts": dict(ctl.counts)})
        self.publish_state(name, force=is_action)

    def _execute(self, name: str, dec: Decision) -> None:
        try:
            if dec.action == "move":
                for i in range(max(1, dec.steps)):
                    if self._manual_active(name):
                        self._record(name, {"event": "move_interrupted", "reason": "manual PTZ"})
                        break
                    if self.mode(name) not in ("live", "silent"):   # privacy / off / dry_run win at once
                        self._record(name, {"event": "move_interrupted", "reason": f"mode {self.mode(name)}"})
                        break
                    res = self._step(name, dec.direction, dec.scale)
                    self._record(name, {"event": "executed", "action": "move", "state": dec.state,
                                        "step": f"{i + 1}/{dec.steps}", "moved": res.error is None and not res.limit,
                                        "result": res.as_dict()})
                    if res.error or res.limit:
                        break
            elif dec.action == "probe":
                self.probe(name)
            elif dec.action == "home":
                self.walk(name, "home")
            elif dec.action == "privacy":
                self.walk(name, "privacy", dec.dest)
            elif dec.action == "recover":
                self.walk(name, "recover", dec.dest, max_steps=self.cams[name].cfg.recover_max_steps)
            elif dec.action == "goto":
                self.walk(name, "patrol", dec.dest)
        except Exception as e:  # noqa: BLE001
            log.exception("%s: execution failed", name)
            self._record(name, {"event": "error", "error": str(e)})
        finally:
            self.busy[name] = False
            try:
                self._save_state()
            except OSError:
                pass
            self.publish_state(name, force=True)

    def alert(self, name: str, kind: str, **info) -> None:
        self._record(name, {"event": "alert", "alert": kind, **info})
        self.publish(f"{self.tp}/{name}/alert", json.dumps({"ts": round(time.time(), 1), "alert": kind, **info}))
        log.warning("%s: ALERT %s %s", name, kind, info)

    def _step(self, name: str, direction: str, scale: float = 1.0) -> MoveResult:
        ctl = self.cams[name]
        if self.mode(name) not in ("live", "silent", "privacy"):  # kill switch checked right before every command
            raise RuntimeError("mode changed: command cancelled")
        pre = ctl.pose if (ctl.pose_source == "read" and ctl.uncertainty < 0.5) else None
        res = self.backend(name).step(name, direction, scale) if scale != 1.0 else self.backend(name).step(name, direction)
        with self.locks[name]:
            if pre is not None and res.after is not None and not res.limit and res.error is None:
                exp = apply_step(pre, direction, ctl.cfg.step_pan,
                                 ctl.cfg.step_tilt * (scale if direction in ("up", "down") else 1.0),
                                 ctl.cfg.left_increases_angle, ctl.cfg.up_increases_elevation)
                exp = (exp[0], max(exp[1], ctl.gf.limits.e0))     # the floor stop clamps elevation
                if abs(res.after[0] - exp[0]) > ctl.cfg.external_tol_pan or \
                        abs(res.after[1] - exp[1]) > ctl.cfg.external_tol_tilt:
                    # off by more than a step-to-step spread: somebody/something moved it (or a step was lost)
                    sus = ctl.external_move(res.after, time.time())
                    self.alert(name, "pose_mismatch", expected=list(exp), measured=list(res.after),
                               before=list(pre), cmd=direction)
                    if sus:
                        self.alert(name, "self_motion_suspected", n=len(ctl.ext_moves))
            if res.before and ctl.pose_source != "read":
                ctl.set_pose(res.before, "read")
            ctl.on_move(direction, time.time(), res.after, limit=res.limit, scale=scale)
        log.info("%s: %s -> %s (limit=%s, err=%s)", name, direction, fmt(res.after), res.limit, res.error)
        return res

    def probe(self, name: str) -> tuple | None:
        """Read the pose with a net-zero tilt probe. Near the bottom stop (HOME at elevation 1) it goes
        up first and then back down, otherwise down first (restoring with an extra step if it hit the limit)."""
        ctl = self.cams[name]
        cfg = ctl.cfg
        ctl.note_probe(time.time())
        first, second = "down", "up"
        if ctl.pose is not None and ctl.pose[1] - ctl.gf.limits.e0 < cfg.step_tilt * 0.75:
            first, second = "up", "down"
        if ctl.pose is not None:
            dest = apply_step(ctl.pose, first, cfg.step_pan, cfg.step_tilt, cfg.left_increases_angle,
                              cfg.up_increases_elevation)
            hit = ctl.gf.forbidden_hit(dest)
            if hit and not ctl.gf.forbidden_hit(ctl.pose):
                self._record(name, {"event": "probe_refused", "reason": f"probe would enter {hit.note}"})
                return None
        r1 = self._step(name, first)
        r2 = self._step(name, second)
        if first == "down" and r1.after is None and r2.after is not None:  # down was at the limit: undo the extra up
            self._step(name, "down")
        self._record(name, {"event": "probe", "results": [r1.as_dict(), r2.as_dict()],
                            "pose": list(ctl.pose) if ctl.pose else None})
        return ctl.pose

    def _walk_stop_reason(self, name: str, kind: str, manual: bool, cancel=None) -> str | None:
        """Why a walk must stop before its next step (None = go on). Checked before EVERY step, so a mode change
        or a newer manual command wins within one motor step: privacy always wins over patrol/HOME/manual walks."""
        if cancel is not None and cancel():
            return "replaced by a newer manual command"
        mode = self.mode(name)
        if mode not in ("live", "silent", "privacy"):
            return f"mode {mode}: walk cancelled"
        if mode == "privacy" and kind != "privacy":
            if not manual or not self.cams[name].cfg.allow_manual_in_privacy:
                return "mode privacy: privacy wins, walk cancelled"
        if manual:
            ok, why = self.manual_allowed(name)
            if not ok:
                return f"manual move no longer allowed: {why}"
        return None

    def _progress(self, name: str, done: int, remaining: int | None) -> None:
        """Update the live progress of the running manual command and publish the state (pose included)."""
        p = self.manual_progress.get(name)
        if p is not None:
            now = time.time()
            p["step"] = done
            p["remaining"] = remaining
            p["total"] = done + remaining if remaining is not None else None
            moving_s = now - p.get("moving_since", p["started"])
            p["eta_s"] = round(moving_s / done * remaining, 1) if done and remaining is not None else None
            p["phase"] = "moving"
            p["ts"] = round(now, 1)
        self.publish_state(name, force=True)

    def walk(self, name: str, kind: str, dest: tuple | None = None, max_steps: int = 25, manual: bool = False,
             cancel=None) -> bool:
        """Closed-loop walk (re-plan after every read pose) to HOME (kind='home') or a patrol point
        (kind='patrol', every step inside the tracking geofence). Aborts when the pet comes back, when the mode
        changes (privacy wins: a patrol/HOME walk stops at once and the privacy walk follows) and, for a manual
        walk, when `cancel()` says a newer manual command replaced it."""
        ctl = self.cams[name]
        cfg = ctl.cfg
        done = 0
        self.walk_stopped.pop(name, None)
        if ctl.pose is None or ctl.uncertainty > cfg.max_uncertainty:
            self.probe(name)
        for _ in range(max_steps):
            with self.locks[name]:
                if ctl.pose is None:
                    self._record(name, {"event": f"{kind}_abort", "reason": "pose desconocida"})
                    return False
                if kind == "home":
                    plan, why = ctl.plan_home(ctl.pose)         # honours home_tol_* (v4)
                elif kind == "privacy":
                    plan, why = ctl.privacy_plan(ctl.pose)
                elif kind == "recover":
                    plan = ctl.recover_plan(ctl.pose)
                    why = "recuperar pose" if plan is not None else "sin ruta segura de vuelta a la geocerca"
                else:
                    if ctl.patrol_steps >= cfg.patrol_max_steps:
                        plan, why = [], "tope de pasos de patrulla"
                    else:
                        plan, why = ctl.gf.plan_walk(ctl.pose, dest, cfg.step_pan, cfg.step_tilt,
                                                     left_increases_angle=cfg.left_increases_angle,
                                                     up_increases_elevation=cfg.up_increases_elevation,
                                                     margin=cfg.pose_margin + ctl.uncertainty, mode="track")
            if plan is None:
                if kind == "home":
                    ctl.home_blocked_reason = why
                    self._record(name, {"event": "home_blocked", "reason": why})
                    self.alert(name, "home_blocked", reason=why)
                else:
                    self._record(name, {"event": "patrol_blocked", "reason": why})
                return False
            if not plan:
                with self.locks[name]:
                    if kind == "home":
                        ctl.parked, ctl.state = True, "HOME"
                        ctl.end_episode()
                    elif kind == "recover":
                        ctl.recover_steps += 1
                rec = {"event": {"home": "home_reached", "recover": "recovered",
                                 "privacy": "privacy_reached"}.get(kind, "wp_reached"),
                       "pose": list(ctl.pose), "dest": list(dest) if dest else None}
                if kind == "home":
                    ta, te = ctl.home_tol()
                    rec["home_drift"] = [round(ctl.pose[0] - ctl.gf.home[0], 2), round(ctl.pose[1] - ctl.gf.home[1], 2)]
                    rec["in_tol"] = abs(rec["home_drift"][0]) <= ta and abs(rec["home_drift"][1]) <= te
                self._record(name, rec)
                self._flush_events(name)
                return True
            if not manual and self._manual_active(name):
                self._record(name, {"event": f"{kind}_interrupted", "reason": "manual PTZ"})
                return False
            stop_why = self._walk_stop_reason(name, kind, manual, cancel)
            if stop_why:
                self._record(name, {"event": f"{kind}_interrupted", "reason": stop_why})
                self.walk_stopped[name] = stop_why
                return False
            with self.locks[name]:
                if not manual and kind != "privacy" and ctl.pet_present(time.time()) and ctl.last_pet_seen and time.time() - ctl.last_pet_seen < 3:
                    self._record(name, {"event": f"{kind}_interrupted", "reason": f"{cfg.target_noun} de vuelta"})
                    return False
            res = self._step(name, plan[0])
            if kind == "patrol":
                ctl.note_patrol_steps()
            elif kind == "recover":
                ctl.recover_steps += 1
            self._record(name, {"event": {"home": "home_step", "recover": "recover_step",
                                          "privacy": "privacy_step"}.get(kind, "patrol_step"),
                                "result": res.as_dict(), "remaining": len(plan) - 1})
            done += 1
            self._progress(name, done, len(plan) - 1)   # also refreshes the published pose on every step
            if res.after is None and res.limit:
                self._record(name, {"event": f"{kind}_abort", "reason": f"limite en {plan[0]}"})
                return False
            if res.error:
                return False
        return False

    # ------------------------------------------------------------------ manual PTZ
    def _manual_active(self, name: str, now: float | None = None) -> bool:
        return (now if now is not None else time.time()) < getattr(self, "manual_until", {}).get(name, 0.0)

    def manual_allowed(self, name: str) -> tuple[bool, str | None]:
        """May a manual command MOVE this camera now? (stop / resume are always accepted.)"""
        ctl = self.cams.get(name)
        if ctl is None:
            return False, "unknown camera"
        if self.paused(name):
            return False, f"camera paused ({self.pause_reason(name)})"
        mode = self.mode(name)
        if mode == "off":
            return False, "mode off"
        if mode == "dry_run":
            return False, "mode dry_run never moves the motor (needs live/silent and allow_live)"
        if mode == "privacy" and not ctl.cfg.allow_manual_in_privacy:
            return False, "mode privacy: manual PTZ disabled (allow_manual_in_privacy is false)"
        return True, None

    def manual_status(self, name: str, now: float) -> dict:
        ok, why = self.manual_allowed(name)
        mu = self.manual_until.get(name)
        ctl = self.cams[name]
        return {"manual_until": round(mu, 1) if mu and now < mu else None,
                "manual_active": bool(mu and now < mu), "manual_allowed": ok, "manual_refusal": why,
                "manual_hold_s": ctl.cfg.manual_hold_s, "manual_step": ctl.cfg.manual_step,
                "manual_busy": name in self.manual_busy, "manual_last": self.manual_last.get(name),
                "manual_progress": self.manual_progress.get(name)}

    def _manual_hold_end(self, name: str, why: str) -> bool:
        if self.manual_until.pop(name, None) is None:
            return False
        ctl = self.cams.get(name)
        if ctl is not None and ctl.state == "MANUAL":
            ctl.state = "HOME"      # back to the normal state machine (it walks HOME if the camera is off HOME)
        self._record(name, {"event": "manual_hold_end", "reason": why})
        self.publish_state(name, force=True)
        return True

    def _manual_result(self, name: str, res: dict) -> None:
        ctl = self.cams.get(name)
        out = {"camera": name, "ts": round(time.time(), 1), **res}
        if ctl is not None:
            out.setdefault("pose", list(ctl.pose) if ctl.pose else None)
            mu = self.manual_until.get(name)
            out["manual_until"] = round(mu, 1) if mu and time.time() < mu else None
            self.manual_last[name] = {k: out.get(k) for k in ("req", "action", "ok", "reason", "pose", "ts", "clamped")}
            self._record(name, {"event": "manual_ptz", **{k: v for k, v in out.items() if k not in ("camera", "ts")}})
            self.publish_state(name, force=True)
        self.publish(f"{self.tp}/{name}/ptz/result", json.dumps(out, ensure_ascii=False, default=str))

    def _manual_cancel(self, name: str) -> str | None:
        """Cancel the running manual command (if any) at its next step boundary; returns its action."""
        if name not in self.manual_busy:
            return None
        self.manual_gen[name] = self.manual_gen.get(name, 0) + 1
        return (self.manual_progress.get(name) or {}).get("action") or "?"

    def manual_command(self, name: str, payload) -> None:
        """MQTT <tp>/<cam>/ptz/set. Validates, refuses (with reason) or starts the move in a worker thread; the
        answer is published on <tp>/<cam>/ptz/result. Every motor step goes through _step (backend step + stop).

        A new moving command (direction, home, goto, waypoint) while another manual command is still running
        PREEMPTS it: the running one stops at its next step boundary (its result says `preempted`) and the new one
        starts from wherever the camera is. `stop` cancels the running command too."""
        try:
            cmd = manual_ptz.parse_command(payload)
        except manual_ptz.CommandError as e:
            self._manual_result(name, {"req": None, "action": None, "ok": False, "reason": str(e)})
            return
        base = {"req": cmd.get("req"), "action": cmd["action"]}
        if name not in self.cams:
            self._manual_result(name, {**base, "ok": False, "reason": "unknown camera"})
            return
        ctl = self.cams[name]
        act = cmd["action"]
        if act == "resume":
            ended = self._manual_hold_end(name, "resume")
            self._manual_result(name, {**base, "ok": True,
                                       "reason": "hold ended: normal mode resumed" if ended else "no manual hold active"})
            return
        if act == "stop":
            cancelled = self._manual_cancel(name)
            self._spawn(self.backend(name).stop, name)
            if self._manual_active(name):
                self.manual_until[name] = time.time() + ctl.cfg.manual_hold_s
            self._manual_result(name, {**base, "ok": True, "cancelled": cancelled,
                                       "reason": "stop sent" + (f"; running '{cancelled}' cancelled" if cancelled else "")})
            return
        ok, why = self.manual_allowed(name)
        if not ok:
            self._manual_result(name, {**base, "ok": False, "reason": f"refused: {why}"})
            return
        replaced = self._manual_cancel(name)
        if replaced:
            self._record(name, {"event": "manual_preempt", "old": replaced, "new": act})
        gen = self.manual_gen[name] = self.manual_gen.get(name, 0) + 1
        self.manual_busy.add(name)
        prev = self.manual_until.get(name)
        self.manual_until[name] = time.time() + ctl.cfg.manual_hold_s   # automatic logic stops starting moves now
        self.manual_progress[name] = {"action": act, "req": cmd.get("req"), "started": round(time.time(), 1),
                                      "phase": "waiting", "step": 0, "total": None, "remaining": None,
                                      "eta_s": None, "replaced": replaced}
        self.publish_state(name, force=True)
        self._spawn(self._manual_run, name, cmd, prev, gen, replaced)

    def _manual_run(self, name: str, cmd: dict, prev_until: float | None = None, gen: int | None = None,
                    replaced: str | None = None) -> None:
        base = {"req": cmd.get("req"), "action": cmd["action"]}
        if replaced:
            base["replaced"] = replaced
        res: dict = {"ok": False, "reason": "internal error", "moved": False}
        took = False
        cancel = (lambda: self.manual_gen.get(name) != gen) if gen is not None else (lambda: False)
        try:
            deadline = time.time() + 30.0
            while self.busy.get(name) and time.time() < deadline and not cancel():
                time.sleep(0.2)   # an automatic walk / the preempted manual command stops at its next step
            if cancel():
                res = {"ok": False, "preempted": True, "reason": "replaced by a newer command", "moved": False}
                return
            if self.busy.get(name):
                res = {"ok": False, "reason": "refused: camera busy (previous move did not finish)", "moved": False}
                return
            self.busy[name] = True
            took = True
            ok, why = self.manual_allowed(name)          # the mode may have changed while waiting
            if not ok:
                res = {"ok": False, "reason": f"refused: {why}", "moved": False}
                return
            ctl = self.cams[name]
            with self.locks[name]:
                ctl.state = "MANUAL"                       # what the user sees while his command runs
            p = self.manual_progress.get(name)
            if p is not None and not cancel():
                p["phase"], p["moving_since"] = "moving", time.time()
            self.publish_state(name, force=True)
            res = self._manual_move(name, cmd, cancel)
            if cancel() and not res.get("ok"):
                res = {**res, "ok": False, "preempted": True, "reason": "replaced by a newer command"}
        except Exception as e:  # noqa: BLE001  (a bad command must never stop tracking)
            log.exception("%s: manual PTZ failed", name)
            res = {"ok": False, "reason": f"error: {e}", "moved": bool(res.get("moved"))}
        finally:
            ctl = self.cams.get(name)
            if took:
                self.busy[name] = False
            current = not cancel()
            if current:                                    # a preempting command owns these now
                self.manual_busy.discard(name)
                self.manual_progress.pop(name, None)
                if ctl is not None:
                    if res.get("moved") or res.get("ok"):
                        self.manual_until[name] = time.time() + ctl.cfg.manual_hold_s   # the hold counts from the end
                    elif prev_until is not None:
                        self.manual_until[name] = prev_until
                    else:
                        self.manual_until.pop(name, None)
            try:
                self._save_state()
            except OSError:
                pass
            self._manual_result(name, {**base, **res})

    def _manual_move(self, name: str, cmd: dict, cancel=None) -> dict:
        cancel = cancel or (lambda: False)
        ctl = self.cams[name]
        cfg = ctl.cfg
        act = cmd["action"]
        if ctl.pose is None or ctl.uncertainty > cfg.max_uncertainty or ctl.pose_source not in ("read", "estimated"):
            self.probe(name)                              # read the real pose first (net-zero probe, stops included)
        if ctl.pose is None:
            return {"ok": False, "reason": "pose unknown: cannot check the geofence", "moved": False}
        before = list(ctl.pose)
        out = {"before": before, "moved": False, "clamped": False}
        if act == "home":
            reached = self.walk(name, "home", manual=True, cancel=cancel)
            return {**out, "ok": reached, "moved": list(ctl.pose or []) != before,
                    "reason": "at HOME" if reached else
                    f"HOME not reached: {self.walk_stopped.get(name) or ctl.home_blocked_reason or 'see decisions'}"}
        if act in manual_ptz.DIRECTIONS:
            pan = act in ("left", "right")
            mdir = ctl._pan_for(-1 if act == "left" else 1) if pan else ctl._tilt_for(-1 if act == "up" else 1)
            step = cmd.get("step", cfg.manual_step)
            n, capped = manual_ptz.commands_for(step, cfg.step_pan if pan else cfg.step_tilt)
            out.update(commands=n, clamped=capped, motor_dir=mdir)
            done = 0
            for _ in range(n):
                stop_why = self._walk_stop_reason(name, "manual", True, cancel)
                if stop_why:
                    self._after_manual(name)
                    return {**out, "ok": False, "steps": done, "reason": stop_why}
                dest = apply_step(ctl.pose, mdir, cfg.step_pan, cfg.step_tilt, cfg.left_increases_angle,
                                  cfg.up_increases_elevation)
                ok, gwhy = ctl.gf.check_track_move(ctl.pose, dest, margin=cfg.pose_margin + ctl.uncertainty)
                if not ok:
                    if done == 0:
                        return {**out, "ok": False, "reason": f"refused by the geofence: {gwhy}"}
                    out["clamped"] = True
                    out["clamp_reason"] = gwhy
                    break
                r = self._step(name, mdir)
                done += 1
                out["moved"] = True
                self._record(name, {"event": "manual_step", "result": r.as_dict(), "n": f"{done}/{n}"})
                self._progress(name, done, n - done)
                if r.error:
                    return {**out, "ok": False, "steps": done, "reason": f"motor error: {r.error}"}
                if r.limit:
                    out["clamped"], out["clamp_reason"] = True, "mechanical limit"
                    break
            self._after_manual(name)
            why = "moved" + (f" {done} command(s)" if done else "")
            if out["clamped"]:
                why += f"; clamped ({out.get('clamp_reason') or 'max commands per request'})"
            return {**out, "ok": True, "steps": done, "reason": why}
        # goto / waypoint
        if act == "waypoint":
            target = ctl._wp_pose(cmd["waypoint"])
            if target is None:
                names = [n for n, _ in ctl.waypoints]
                return {**out, "ok": False, "reason": f"unknown waypoint {cmd['waypoint']!r} (known: {names})"}
            note = "waypoint"
        else:
            target, note = manual_ptz.clamp_to_track(ctl.gf, tuple(cmd["pose"]), margin=cfg.pose_margin)
            if target is None:
                return {**out, "ok": False, "reason": f"refused: {note}"}
            out["clamped"] = list(target) != [round(float(x), 2) for x in cmd["pose"]]
        out["target"] = list(target)
        done = 0
        for _ in range(25):
            stop_why = self._walk_stop_reason(name, "manual", True, cancel)
            if stop_why:
                if done:
                    self._after_manual(name)
                return {**out, "ok": False, "steps": done, "reason": stop_why}
            step, why = self._manual_next_step(ctl, target)
            if step is None:
                if done:
                    self._after_manual(name)
                ta, te = abs(target[0] - ctl.pose[0]), abs(target[1] - ctl.pose[1])
                if ta <= cfg.step_pan / 2 and te <= cfg.step_tilt / 2:
                    return {**out, "ok": True, "steps": done,
                            "reason": (f"at target ({note})" if done else f"already at target within half a step ({note})")}
                if done:
                    out["clamped"] = True
                    return {**out, "ok": True, "steps": done,
                            "reason": f"as close as the geofence allows ({why}); {note}"}
                return {**out, "ok": False, "steps": 0, "reason": f"refused by the geofence: {why}"}
            r = self._step(name, step)
            done += 1
            out["moved"] = True
            self._record(name, {"event": "manual_step", "result": r.as_dict(), "target": list(target)})
            self._progress(name, done, self._manual_steps_left(ctl, target))
            if r.error or (r.after is None and r.limit):
                self._after_manual(name)
                return {**out, "ok": False, "steps": done, "reason": f"stopped: {r.error or 'mechanical limit'}"}
        self._after_manual(name)
        return {**out, "ok": False, "steps": done, "reason": "target not reached within 25 steps"}

    @staticmethod
    def _manual_steps_left(ctl, target: tuple) -> int:
        """Rough number of motor steps still needed to reach `target` (progress / ETA only)."""
        cfg = ctl.cfg
        if ctl.pose is None:
            return 0
        return int(round(abs(target[0] - ctl.pose[0]) / cfg.step_pan)) + int(round(abs(target[1] - ctl.pose[1]) / cfg.step_tilt))

    @staticmethod
    def _manual_next_step(ctl, target: tuple) -> tuple[str | None, str]:
        """Closed-loop goto: the single motor step that brings the pose closer to `target` (axis with the larger
        remainder first, in steps) and that the tracking geofence allows; (None, why) when no step helps."""
        cfg = ctl.cfg
        da, de = target[0] - ctl.pose[0], target[1] - ctl.pose[1]
        cands = []
        if abs(da) > cfg.step_pan / 2:
            inc = da > 0
            cands.append((abs(da) / cfg.step_pan, ("left" if inc == cfg.left_increases_angle else "right")))
        if abs(de) > cfg.step_tilt / 2:
            inc = de > 0
            cands.append((abs(de) / cfg.step_tilt, ("up" if inc == cfg.up_increases_elevation else "down")))
        why = "at target"
        for _, d in sorted(cands, reverse=True):
            dest = apply_step(ctl.pose, d, cfg.step_pan, cfg.step_tilt, cfg.left_increases_angle,
                              cfg.up_increases_elevation)
            ok, why = ctl.gf.check_track_move(ctl.pose, dest, margin=cfg.pose_margin + ctl.uncertainty)
            if ok:
                return d, "ok"
        return None, why

    def _after_manual(self, name: str) -> None:
        """The camera is wherever the user put it: forget plans made from the old pose; when the hold lapses the
        normal state machine takes over (HOME after `home_after` without a target, as after any search)."""
        ctl = self.cams[name]
        with self.locks[name]:
            ctl.parked = False
            ctl.home_blocked_reason = None
            ctl.pending = (None, 0, 0.0, 0.0)
            ctl._reset_search()
            ctl.end_episode()
            ctl.state = "MANUAL"

    # ------------------------------------------------------------------ hot reload
    def reload_config(self, raw: dict) -> dict:
        """Apply a new tracker.json without restarting. Everything is built first (a bad config raises before
        any state changes). Unchanged cameras keep their controller object untouched; changed ones get a new
        controller that inherits the runtime state (pose, parked, rate limits...). Nothing is commanded here, so
        a reload never moves a camera; a busy camera (walk in progress) is swapped when its walk ends."""
        cfg = tracker_config.resolve(raw, self._env)
        new_raw = {c["name"]: c for c in cfg["cameras"]}
        built: dict[str, CameraController] = {}
        for name, rc in new_raw.items():
            if name in self.cams and self.cam_raw.get(name) == rc:
                continue
            built[name] = CameraController(CameraConfig.from_dict(copy.deepcopy(rc)), map_dir=self.map_dir)
        zones_changed = cfg.get("zone_alerts") != self.cfg.get("zone_alerts") or set(new_raw) != set(self.cams)
        new_zones = ZoneEngine.from_config(cfg.get("zone_alerts"), set(new_raw)) if zones_changed else None
        # ---- from here on nothing depends on the validity of the new config
        summary: dict = {"kept": [], "rebuilt": [], "added": [], "removed": [], "deferred": [],
                         "zones": "kept"}
        if new_zones is not None:
            carry_zone_state(self.zones, new_zones)
            new_zones.track_state_fn = self._track_state_for
            self.zones = new_zones
            summary["zones"] = "rebuilt"
        for name in list(self.cams):
            if name not in new_raw:
                self._swap(name, None, summary)
        for name in new_raw:
            if name in built:
                self._swap(name, built[name], summary)
            else:
                summary["kept"].append(name)
        old_tp = (self.tp, self.prefix)
        self.cfg, self.raw_cfg, self.cam_raw = cfg, copy.deepcopy(raw), copy.deepcopy(new_raw)
        if (cfg.get("topic_prefix") or "petcam", cfg.get("frigate_topic_prefix", "frigate")) != old_tp:
            summary["restart_needed"] = "topic_prefix / frigate_topic_prefix change takes effect after a restart"
        self._start_monitors()
        for n in self.cams:
            self.publish_state(n, force=True)
        log.info("config reloaded: %s", summary)
        return summary

    def _swap(self, name: str, ctl: CameraController | None, summary: dict | None = None) -> None:
        if self.busy.get(name):
            self.pending_swap[name] = ctl
            if summary is not None:
                summary["deferred"].append(name)
            return
        self._do_swap(name, ctl, summary)

    def _do_swap(self, name: str, new: CameraController | None, summary: dict | None = None) -> None:
        old = self.cams.get(name)
        if new is None:
            if old is not None:
                with self.locks[name]:
                    self.cams.pop(name, None)
            self.frames.pop(name, None)
            self.backends.pop(name, None)
            self.monitors.pop(name, None)       # the monitor thread exits when its camera is gone
            if summary is not None:
                summary["removed"].append(name)
            log.warning("%s: removed by config reload", name)
            return
        if old is None:
            self.locks.setdefault(name, threading.Lock())
            self.busy.setdefault(name, False)
            self.cams[name] = new
            kind = "added"
        else:
            with self.locks[name]:
                carry_controller_state(old, new)
                self.cams[name] = new
            kind = "rebuilt"
        self.frames[name] = tuple(new.cfg.frame)
        if new.cfg.ptz_backend != "xiaomi_miss" or new.cfg.ptz:
            if old is None or name not in self.backends or \
                    (old.cfg.ptz_backend, old.cfg.ptz) != (new.cfg.ptz_backend, new.cfg.ptz):
                self.backends[name] = make_backend(new.cfg.ptz_backend, new.cfg.ptz, self._env)
        else:
            self.backends.pop(name, None)
        if summary is not None:
            summary[kind].append(name)
        self._record(name, {"event": "config_reload", "action": kind, "issues": new.config_issues})

    def _apply_pending_swaps(self) -> None:
        done = False
        for name, ctl in list(self.pending_swap.items()):
            if not self.busy.get(name):
                self.pending_swap.pop(name, None)
                self._do_swap(name, ctl)
                done = True
        if done:
            self._start_monitors()

    # ------------------------------------------------------------------ config service (MQTT)
    def _svc_flags(self) -> dict:
        return config_service.service_flags(self.raw_cfg)

    def _result(self, req, ok: bool, errors=None, warnings=None, diff=None, rev=None, **extra) -> None:
        msg = {"req": req, "ok": ok, "errors": errors or [], "warnings": warnings or [], "diff": diff or {},
               "rev": rev, "ts": config_service.now_ts(), **extra}
        self.publish(f"{self.tp}/config/result", json.dumps(msg, ensure_ascii=False, default=str))

    def _profiles(self, tcfg: dict) -> dict:
        out: dict = {}
        for d in tracker_config.profile_dirs(tcfg, self._env):
            try:
                names = sorted(f for f in os.listdir(d) if f.endswith(".json"))
            except OSError:
                continue
            for fn in names:
                try:
                    with open(os.path.join(d, fn), encoding="utf-8") as fh:
                        out.setdefault(fn[:-5], json.load(fh))
                except (OSError, ValueError):
                    continue
        return out

    def config_current(self) -> dict:
        tb, ab = self.store.raw()
        rev = self.store.rev_of(tb, ab)
        t = json.loads(tb.decode("utf-8"))
        a = json.loads(ab.decode("utf-8")) if ab else None
        errors, warnings, eff = config_service.validate(t, a, self._env, map_dir=self.map_dir)
        return {"enabled": True, "allow_write": self._svc_flags()["allow_write"], "rev": rev,
                "loaded_rev": self.loaded_rev, "tracker": config_service.redact(t), "alerts": config_service.redact(a),
                "effective": config_service.redact(eff), "errors": errors, "warnings": warnings,
                "schema": config_schema.schema(), "profiles": self._profiles(t),
                "backups": self.store.backups(), "topic_prefix": self.tp, "ts": config_service.now_ts()}

    def publish_config_current(self) -> None:
        if not self.store:
            return
        if not self._svc_flags()["enabled"]:
            # retained marker: also clears a config published while the service was enabled
            self.publish(f"{self.tp}/config/current", json.dumps({"enabled": False, "ts": config_service.now_ts()}),
                         retain=True)
            return
        try:
            cur = self.config_current()
        except (OSError, ValueError) as e:
            cur = {"enabled": True, "error": str(e), "ts": config_service.now_ts()}
        self.publish(f"{self.tp}/config/current", json.dumps(cur, ensure_ascii=False, default=str), retain=True)

    def _service_message(self, op: str, payload: bytes) -> None:
        now = time.time()
        last = self._last_svc_msg
        if last[0] == op and last[1] == payload and now - last[2] < 2.0:
            return       # the same request delivered twice (overlapping subscriptions on some brokers)
        self._last_svc_msg = (op, payload, now)
        msg: dict = {}
        if payload.strip():
            try:
                msg = json.loads(payload)
            except ValueError:
                msg = None
        if not isinstance(msg, dict):
            if op != "config/get":
                self._result(None, False, ["payload must be a JSON object"])
            return
        req = msg.get("req")
        if not self.store:
            self._result(req, False, ["config service unavailable: no TRACKER_CONFIG path"])
            return
        flags = self._svc_flags()
        if not flags["enabled"]:
            if op == "config/get":
                self.publish_config_current()
            elif op == "journal/get":
                self.publish(f"{self.tp}/journal/result", json.dumps(
                    {"req": req, "ok": False, "error": "config service disabled", "items": []}))
            else:
                self._result(req, False, ["config service disabled (tracker.json config_service.enabled=false)"])
            return
        try:
            if op == "config/get":
                self.publish_config_current()
            elif op == "config/set":
                self._config_set(req, msg, flags)
            elif op == "config/restore":
                self._config_restore(req, msg, flags)
            elif op == "journal/get":
                threading.Thread(target=self._journal_get, args=(req, msg), daemon=True).start()
        except Exception as e:  # noqa: BLE001  (a bad request must never stop tracking)
            log.exception("config service %s failed", op)
            self._result(req, False, [f"internal error: {e}"])

    def _config_set(self, req, msg: dict, flags: dict) -> None:
        dry = bool(msg.get("dry_run"))
        if not dry and not flags["allow_write"]:
            self._result(req, False, ["writes disabled (tracker.json config_service.allow_write=false)"])
            return
        tb, ab = self.store.raw()
        rev = self.store.rev_of(tb, ab)
        if msg.get("base_rev") != rev:
            if msg.get("dry_run"):
                self._log_review("set", str(msg.get("reason") or ""), rev, False, ["conflict: base_rev is stale"])
            self._result(req, False, [f"conflict: base_rev does not match the current rev (files changed); "
                                      "read <tp>/config/current again"], rev=rev, conflict=True)
            return
        cur_t = json.loads(tb.decode("utf-8"))
        cur_a = json.loads(ab.decode("utf-8")) if ab else None
        if msg.get("tracker") is None and msg.get("alerts") is None:
            self._result(req, False, ["nothing to change: give `tracker` and/or `alerts`"], rev=rev)
            return
        docs, errors = {}, []
        for kind, cur in (("tracker", cur_t), ("alerts", cur_a)):
            if msg.get(kind) is not None:
                doc, errs = config_service.unredact(msg[kind], cur)
                docs[kind] = doc
                errors += [f"{kind}: {e}" for e in errs]
        if errors:
            self._result(req, False, errors, rev=rev)
            return
        self._apply_docs(req, "set", docs, {}, cur_t, cur_a, rev, dry, str(msg.get("reason") or ""))

    def _config_restore(self, req, msg: dict, flags: dict) -> None:
        dry = bool(msg.get("dry_run"))
        if not dry and not flags["allow_write"]:
            self._result(req, False, ["writes disabled (tracker.json config_service.allow_write=false)"])
            return
        name = str(msg.get("name") or "")
        tb, ab = self.store.raw()
        rev = self.store.rev_of(tb, ab)
        if msg.get("base_rev") is not None and msg["base_rev"] != rev:
            self._result(req, False, ["conflict: base_rev does not match the current rev"], rev=rev, conflict=True)
            return
        available = set(self.store.backups(limit=10_000))
        if config_service.STAMP_RX.match(name):      # a stamp restores every file backed up at that moment
            files = [n for n in available if n.endswith(f".bak-{name}-panel")]
        else:
            files = [name] if name in available else []
        if not files:
            self._result(req, False, [f"unknown backup {name!r}"], rev=rev)
            return
        docs, raw_docs = {}, {}
        for fn in files:
            kind = self.store.backup_kind(fn)
            with open(os.path.join(self.store.dir, fn), "rb") as fh:
                data = fh.read()
            try:
                docs[kind] = json.loads(data.decode("utf-8"))
            except ValueError as e:
                self._result(req, False, [f"{fn}: not valid JSON ({e})"], rev=rev)
                return
            raw_docs[kind] = data
        cur_t = json.loads(tb.decode("utf-8"))
        cur_a = json.loads(ab.decode("utf-8")) if ab else None
        self._apply_docs(req, "restore", docs, raw_docs, cur_t, cur_a, rev, dry, f"restore {name}", restored=files)

    def _apply_docs(self, req, action: str, docs: dict, raw_docs: dict, cur_t: dict, cur_a, rev: str, dry: bool,
                    reason: str, **extra) -> None:
        t = docs.get("tracker", cur_t)
        a = docs.get("alerts", cur_a)
        errors, warnings, eff_new = config_service.validate(t, a, self._env, map_dir=self.map_dir)
        if errors:
            if dry:
                self._log_review(action, reason, rev, False, errors)
            self._result(req, False, errors, warnings, rev=rev, dry_run=dry, **extra)
            return
        _, _, eff_old = config_service.validate(cur_t, cur_a, self._env, map_dir=self.map_dir)
        diff = config_service.redact(config_service.diff_effective(eff_old, eff_new))
        changed = {"tracker": config_service.changed_keys(cur_t, t), "alerts": config_service.changed_keys(cur_a, a)}
        res_t = tracker_config.resolve(t, self._env)
        if (res_t.get("topic_prefix"), res_t.get("frigate_topic_prefix", "frigate")) != (self.tp, self.prefix):
            warnings.append("topic_prefix / frigate_topic_prefix change takes effect after a restart")
        if dry:
            self._log_review(action, reason, rev, True, [], changed)
            self._result(req, True, [], warnings, diff, rev=rev, dry_run=True, changed=changed, **extra)
            return
        write = {k: raw_docs.get(k, docs[k]) for k in docs
                 if docs[k] != (cur_t if k == "tracker" else cur_a) or k in raw_docs}
        if not write:
            self._result(req, True, [], warnings + ["no changes: nothing written"], diff, rev=rev, changed=changed,
                         **extra)
            return
        try:
            backups = self.store.write(write)
        except OSError as e:
            self._result(req, False, [f"cannot write the config files ({e}); the config directory must be mounted "
                                      "read-write (docs/config-service.md)"], rev=rev, **extra)
            return
        new_rev = self.store.rev()
        summary = None
        if "tracker" in write:
            try:
                summary = self.reload_config(t)
            except Exception as e:  # noqa: BLE001  validated above, so this is a bug: put the old file back
                log.exception("hot reload failed, rolling back")
                tb_name = next((b for b in backups if b.startswith(os.path.basename(self.store.tracker_path))), None)
                if tb_name:
                    with open(os.path.join(self.store.dir, tb_name), "rb") as fh:
                        self.store._atomic_write(self.store.tracker_path, fh.read())
                self._result(req, False, [f"hot reload failed, file rolled back: {e}"], rev=self.store.rev())
                self.publish_config_current()
                return
        self.loaded_rev = new_rev
        self.dlog.write({"ts": config_service.now_ts(), "event": "config_write", "action": action,
                         "reason": reason[:200], "files": sorted(write), "backups": backups, "rev": new_rev,
                         "changed": changed, "reload": summary})
        self.publish(f"{self.tp}/config/reload", json.dumps({"rev": new_rev, "files": sorted(write),
                                                             "ts": config_service.now_ts()}))
        self.publish_config_current()
        self._result(req, True, [], warnings, diff, rev=new_rev, changed=changed, backups=backups, reload=summary,
                     **extra)

    def _log_review(self, action: str, reason: str, rev: str, ok: bool, errors: list, changed: dict | None = None) -> None:
        """A dry run (panel "Review") leaves a `config_review` row in decisions.jsonl: proof that the request reached
        the tracker even when nothing was written."""
        try:
            self.dlog.write({"ts": config_service.now_ts(), "event": "config_review", "action": action, "ok": ok,
                             "reason": reason[:200], "rev": rev, "errors": [str(e)[:200] for e in errors[:5]],
                             "changed": changed})
        except Exception:  # noqa: BLE001  (journal is best effort)
            log.debug("config_review log failed", exc_info=True)

    def _journal_get(self, req, msg: dict) -> None:
        kind = msg.get("kind", "decisions")
        if kind == "decisions":
            path = os.path.join(self.data_dir, "decisions.jsonl")
        elif kind == "alerts":
            path = os.path.join(self.data_dir, "alerts.jsonl")
            try:
                a = self.store.load()[1] or {}
                if a.get("journal"):
                    path = a["journal"]
            except (OSError, ValueError):
                pass
        else:
            self.publish(f"{self.tp}/journal/result", json.dumps(
                {"req": req, "ok": False, "error": "kind must be alerts|decisions", "items": []}))
            return
        try:
            since = float(msg["since"]) if msg.get("since") is not None else None
            until = float(msg["until"]) if msg.get("until") is not None else None
            limit = int(msg.get("limit") or 100)
        except (TypeError, ValueError):
            self.publish(f"{self.tp}/journal/result", json.dumps(
                {"req": req, "ok": False, "error": "since/until must be epoch seconds, limit an integer", "items": []}))
            return
        items = config_service.query_journal(path, msg.get("camera"), msg.get("event"), since, limit, until=until)
        self.publish(f"{self.tp}/journal/result", json.dumps(
            {"req": req, "ok": True, "kind": kind, "items": items, "ts": config_service.now_ts()},
            ensure_ascii=False, default=str))

    # ------------------------------------------------------------------ passive pose monitor
    def _monitor(self, name: str) -> None:
        """The camera pushes a motor message (0x113) by itself whenever it moves. Listen in 5 s windows;
        a pose that we did not command (no command of ours overlapping the window, tracker not busy)
        is an external move: hand, Mi Home app, or the camera's own motion tracking / sleep position."""
        while self.running:
            ctl = self.cams.get(name)      # re-read every round: a hot reload may have replaced the controller
            if ctl is None:
                return                     # camera removed by a reload
            if not self.moves(self.mode(name)) or self.busy.get(name):
                time.sleep(2)
                continue
            t0 = time.time()
            box: list = []
            be = self.backend(name)
            if not be.reads_pose:
                time.sleep(5)
                continue
            be._listen(name, 5, box)
            t1 = time.time()
            if any(c == "err" for c, _ in box):
                time.sleep(10)
                continue
            if self.busy.get(name) or be.overlaps(name, t0 - 1, t1 + 1):
                continue
            poses = poses_from_box(box)
            if not poses:
                continue
            new = poses[-1]
            with self.locks[name]:
                ctl = self.cams.get(name) or ctl
                old = ctl.pose
                if old is None or ctl.pose_source not in ("read", "estimated"):
                    ctl.set_pose(new, "read", at=t1)
                    continue
                big = abs(new[0] - old[0]) > ctl.cfg.external_tol_pan or abs(new[1] - old[1]) > ctl.cfg.external_tol_tilt
                if not big:
                    ctl.set_pose(new, "read", at=t1)
                    continue
                sus = ctl.external_move(new, t1)
            self.alert(name, "external_move", frm=list(old), to=list(new), msgs=len(poses))
            if sus:
                self.alert(name, "self_motion_suspected", n=len(ctl.ext_moves),
                           hint="3+ movimientos no comandados en 10 min: revisar seguimiento de movimiento / modo sueno en la app Mi Home")
            self._save_state()

    def _start_monitors(self) -> None:
        for n, ctl in list(self.cams.items()):
            if ctl.cfg.allow_live and (n not in self.monitors or not self.monitors[n].is_alive()):
                th = threading.Thread(target=self._monitor, args=(n,), daemon=True, name=f"monitor-{n}")
                th.start()
                self.monitors[n] = th

    def _assist_api(self, now: float) -> None:
        """Count says a pet is there but we hold no usable box: ask Frigate for the in-progress events
        (some resting objects stop publishing updates). Cheap: one call per camera every 6 s, only then."""
        if not self.api:
            return
        for n, ctl in self.cams.items():
            if not self.moves(self.mode(n)) or now - self.last_assist.get(n, 0) < 6:
                continue
            if not any(ctl.counts.get(lbl, 0) > 0 for lbl in ctl.cfg.labels):
                continue
            with self.locks[n]:
                fresh, _ = ctl._fresh_pets(now)
            if fresh:
                continue
            self.last_assist[n] = now
            try:
                evs = self.api.get("/api/events", {"cameras": n, "in_progress": 1, "limit": 10})
            except Exception as e:  # noqa: BLE001
                log.debug("assist API failed: %s", e)
                continue
            for ev in evs or []:
                det = detection_from_api(ev)
                if det and det.label in ctl.cfg.labels:
                    with self.locks[n]:
                        ctl.on_detection(det, now)

    # ------------------------------------------------------------------ main loop
    def run(self) -> None:
        log.info("cameras: %s", {n: self.mode(n) for n in self.cams})
        self._start_monitors()
        for n, ctl in self.cams.items():
            if ctl.config_issues:
                self.alert(n, "config_issue", issues=ctl.config_issues)
            for w in getattr(ctl.cfg, "warnings", []):
                log.warning("%s", w)
                self.alert(n, "config_warning", warning=w)
            self._record(n, {"event": "start", "effective": self.mode(n), "geofence": {
                "track": [b.as_dict() for b in ctl.gf.track], "transit": [b.as_dict() for b in ctl.gf.transit],
                "forbidden": [b.as_dict() for b in ctl.gf.forbidden], "home": ctl.gf.home},
                "targets": [t.__dict__ for t in ctl.cfg.targets], "person_policy": ctl.cfg.person_policy,
                "profile": ctl.cfg.profile, "ptz_backend": ctl.cfg.ptz_backend})
        backoff = 1.0
        last_tick = 0.0
        while self.running:
            now = time.time()
            if self.mqtt is None:
                try:
                    self._mqtt_connect()
                    backoff = 1.0
                except (OSError, MQTTError) as e:
                    if self.mqtt_down_since is None:
                        self.mqtt_down_since = now
                    log.warning("MQTT connect failed (%s); retry in %.0fs", e, backoff)
                    self._poll_api(now)
                    time.sleep(backoff)
                    backoff = min(backoff * 2, 30)
                    continue
            try:
                msgs = self.mqtt.loop(0.5)
            except (OSError, MQTTError) as e:
                log.warning("MQTT error: %s", e)
                self.mqtt.close()
                self.mqtt = None
                continue
            now = time.time()
            for topic, payload in msgs:
                self._on_message(topic, payload, now)
            if now - last_tick >= 1.0:
                last_tick = now
                if self.pending_swap:
                    self._apply_pending_swaps()
                for n in list(self.cams):
                    self.evaluate(n, now)
                    self.publish_state(n)
                self._zone_check(None, now)
                self._auto_unpause(now)
                self._assist_api(now)
            self._flush_pub()
        for n in self.cams:
            if self.moves(self.mode(n)):
                self.backend(n).stop(n)
        if self.mqtt:
            try:
                self.mqtt.publish(f"{self.tp}/tracker/status", "offline", retain=True)
            finally:
                self.mqtt.close()


# --------------------------------------------------------------------------- CLI
def load_json(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", default="run",
                    choices=["run", "replay", "export", "pose", "set", "status", "check"])
    ap.add_argument("--mode", help="set: off|dry_run|live|default")
    ap.add_argument("--config", default=os.environ.get("TRACKER_CONFIG", "tracker.json"))
    ap.add_argument("--camera")
    ap.add_argument("--label", default="dog")
    ap.add_argument("--events", help="replay: JSONL from `export`")
    ap.add_argument("--since-hours", type=float, default=24 * 10)
    ap.add_argument("--limit", type=int, default=2000)
    ap.add_argument("--start-pose", help="replay: a,e (default: HOME)")
    ap.add_argument("--out", help="replay: per-decision JSONL output")
    args = ap.parse_args(argv)
    env = dict(os.environ)

    if args.cmd == "export":
        api = FrigateAPI(env.get("FRIGATE_API", "https://127.0.0.1:8971"), env.get("FRIGATE_USER", ""),
                         env.get("FRIGATE_PASSWORD", ""))
        before, n = None, 0
        after = time.time() - args.since_hours * 3600
        while n < args.limit:
            params = {"cameras": args.camera, "labels": args.label, "after": int(after), "limit": 200,
                      "include_thumbnails": 0}
            if before:
                params["before"] = before
            evs = api.get("/api/events", params) or []
            if not evs:
                break
            for ev in evs:
                ev.pop("thumbnail", None)
                print(json.dumps(ev))
                n += 1
            before = min(e["start_time"] for e in evs)
            if len(evs) < 200:
                break
        log.info("exported %d events", n)
        return 0

    if args.cmd in ("set", "status"):
        tp = "petcam"
        try:
            tp = tracker_config.load(args.config, env).get("topic_prefix") or tp
        except (OSError, ValueError):
            pass
        c = MQTTClient(env.get("MQTT_HOST", "127.0.0.1"), int(env.get("MQTT_PORT", "1883")),
                       env.get("MQTT_USER", ""), env.get("MQTT_PASS", ""), client_id=f"petcam-ctl-{os.getpid()}")
        c.connect()
        if args.cmd == "set":
            if not args.camera or args.mode not in MODES + ("default",):
                print("usage: set --camera CAM --mode off|dry_run|live|privacy|default")
                return 2
            c.publish(f"{tp}/{args.camera}/set", args.mode)
            c.loop(1.5)
        c.subscribe(f"{tp}/+/state", f"{tp}/tracker/status")
        deadline = time.time() + 3
        while time.time() < deadline:
            for t, p in c.loop(0.5):
                if not args.camera or f"/{args.camera}/" in t or t.endswith("tracker/status"):
                    print(t, p.decode("utf-8", "replace"))
        c.close()
        return 0

    raw_cfg = load_json(args.config)
    cfg = tracker_config.resolve(raw_cfg, env)
    if args.cmd == "check":
        ok = True
        for raw in cfg["cameras"]:
            try:
                cc = CameraConfig.from_dict(raw)
                ctl = CameraController(cc, map_dir=cfg.get("map_dir") or env.get("PTZ_MAP_DIR"))
                print(json.dumps({"camera": cc.name, "profile": cc.profile, "backend": cc.ptz_backend,
                                  "targets": [t.__dict__ for t in cc.targets], "person_policy": cc.person_policy,
                                  "warnings": cc.warnings, "issues": ctl.config_issues}, ensure_ascii=False))
            except (ValueError, OSError, KeyError) as e:
                ok = False
                print(json.dumps({"camera": raw.get("name"), "error": str(e)}, ensure_ascii=False))
        return 0 if ok else 1
    if args.cmd == "replay":
        from replay import run_replay
        cam_raw = next(c for c in cfg["cameras"] if c["name"] == args.camera)
        start = tuple(float(x) for x in args.start_pose.split(",")) if args.start_pose else None
        report = run_replay(cam_raw, args.events, start_pose=start, out_path=args.out,
                            map_dir=cfg.get("map_dir") or env.get("PTZ_MAP_DIR"))
        print(json.dumps(report, indent=1, ensure_ascii=False))
        return 0

    svc = Service(raw_cfg, env, raw=raw_cfg, config_path=args.config)
    if args.cmd == "pose":
        if not svc.moves(svc.mode(args.camera)):
            print("refusing: camera is not in live mode (a pose probe moves the motor)")
            return 2
        print(svc.probe(args.camera))
        return 0

    import signal

    def _stop(*_):
        svc.running = False

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    svc.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
