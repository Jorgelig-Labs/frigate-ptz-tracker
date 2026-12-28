"""Absolute (pan/tilt) zones for PTZ cameras -> zone hits for alerting. Stdlib only, no I/O.

A Frigate zone is drawn on the image, so it moves with the camera: on a PTZ camera that tracks, "the counter"
is at a different pixel position for every pose. Here zones are boxes in the camera's own motor coordinates
(the same units as `pose`), and each detection is projected to those coordinates using the pose at that time
and a per-camera calibration (how many motor units one full frame spans). A zone therefore stays put whatever
the tracker does with the camera, and it can span several views (sectors may overlap).

Config (top-level key `zone_alerts` of tracker.json):

    "zone_alerts": {
      "calibration": {
        "cam1": {"pan_units_per_frame": 21.5, "tilt_units_per_frame": 104.0,
                 "pan_sign": -1, "tilt_sign": 1}
      },
      "defaults": {"labels": ["dog", "cat"], "min_score": 0.6, "dwell_s": 2.0, "cooldown_s": 60,
                   "anchor": "bottom", "max_uncertainty": 4.0},
      "zones": [
        {"name": "counter", "camera": "cam1", "pan": [76, 101], "tilt": [1, 45], "alert": "counter_alert",
         "schedule": ["08:00-22:00"]}
      ]
    }

Calibration: measure it once with a pose grid (tools/ptz_panorama.py prints both values). pan_sign = -1 means
"content moves right when pan grows" (point left of centre has a larger pan value), which is what
`abs = pose + sign * (x - 0.5) * units_per_frame` encodes. `anchor: bottom` uses the box bottom-centre (feet /
contact point), `center` the box centre.

A hit is emitted once per (zone, object) after the object stayed inside for `dwell_s` (frames scoring at least
`frame_min_score` count as presence; the object must reach `min_score` at least once; gaps shorter than
`exit_grace_s` and jitter within `hold_margin` units do not reset the dwell), and at most once per
`cooldown_s` per zone. The consumer (tools/alert_player.py, Home Assistant, a notifier...) decides what an
alert does; this module only says *which zone* saw *what*.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

ZONE_KEYS = {"name", "camera", "pan", "tilt", "alert", "labels", "min_score", "dwell_s", "cooldown_s", "anchor",
             "max_uncertainty", "schedule", "enabled", "comment", "_comment",
             "frame_min_score", "exit_grace_s", "hold_margin", "exclude_sub_labels", "exclude_hold_s", "repeat_s",
             "min_box_h", "max_box_top", "welcome_alert", "welcome_named_min", "overlap_labels", "overlap_iou", "overlap_window_s", "min_frames", "max_stale_s",
             "identity_grace_s", "dwell_on_frames", "max_repeats", "hold_camera_margin", "hold_camera_max_s",
             "hold_camera_refresh_s", "exempt_scope", "reappear_s", "reappear_dist", "template", "frigate_zones",
             "static_policy", "static_delay_s", "static_alert"}
EXEMPT_SCOPES = ("zone", "person", "hybrid")
STATIC_POLICIES = ("off", "suppress", "watch")
CAL_KEYS = {"pan_units_per_frame", "tilt_units_per_frame", "pan_sign", "tilt_sign", "comment", "_comment"}


@dataclass
class Calibration:
    pan_units_per_frame: float
    tilt_units_per_frame: float
    pan_sign: float = -1.0
    tilt_sign: float = 1.0

    def project(self, pose: tuple, x: float, y: float) -> tuple[float, float]:
        """Normalized image point (0..1, y down) seen at `pose` -> absolute (pan, tilt)."""
        pan = pose[0] + self.pan_sign * (x - 0.5) * self.pan_units_per_frame
        tilt = pose[1] + self.tilt_sign * (0.5 - y) * self.tilt_units_per_frame
        return pan, tilt


def _names(v, zone: str) -> tuple:
    if v in (None, "", []):
        return ()
    if isinstance(v, str):
        v = [v]
    if not isinstance(v, (list, tuple)) or not all(isinstance(x, str) and x for x in v):
        raise ValueError(f"zone {zone}: frigate_zones must be a list of Frigate zone names")
    return tuple(v)


def _window_ok(spec: list | None, t: float) -> bool:
    if not spec:
        return True
    lt = time.localtime(t)
    m = lt.tm_hour * 60 + lt.tm_min
    for w in spec:
        a, b = w.split("-")
        a = int(a[:2]) * 60 + int(a[3:5])
        b = int(b[:2]) * 60 + int(b[3:5])
        if (a <= m < b) if a <= b else (m >= a or m < b):
            return True
    return False


@dataclass
class Zone:
    name: str                  # unique zone name (appears in hits and logs)
    camera: str                # camera the zone belongs to
    pan: tuple | None          # None (with tilt None) = the whole camera view: no calibration / pose needed
    tilt: tuple | None         # [min, max] absolute tilt of the zone (with pan)
    alert: str                 # alert name published in the hit (alerts.json key)
    labels: tuple = ("dog", "cat")   # Frigate labels that can fire the zone
    min_score: float = 0.6     # best score the object must reach to fire
    dwell_s: float = 2.0       # seconds inside before firing
    cooldown_s: float = 60.0   # per zone: no new hit within this many s
    anchor: str = "bottom"     # box point projected to the room: bottom (feet) | center
    max_uncertainty: float = 4.0     # ignore frames when the pose uncertainty exceeds this
    schedule: list | None = None     # ["HH:MM-HH:MM", ...] local windows when the zone is active
    enabled: bool = True       # False: zone kept in the file but inactive
    frame_min_score: float | None = None   # per-frame gate to count presence (default: min_score)
    exit_grace_s: float = 0.0              # brief exits / low-score frames shorter than this do not reset dwell
    hold_margin: float = 0.0               # once inside, stay "inside" within the zone grown by this many units
    exclude_sub_labels: tuple = ()         # identities (Frigate sub_label: face, custom classifier...) that never fire
    exclude_hold_s: float = 300.0          # scope zone: after an excluded identity is seen, mute the WHOLE zone this
                                           #   long. Scope person: greet the same identity again only after this long
                                           #   without seeing it (it never mutes anybody else)
    exempt_scope: str = "zone"             # zone | person | hybrid. hybrid: alarms muted for the whole zone like
                                           #   `zone` (a recognised person is present), greetings per identity like
                                           #   `person` (one recognised person never swallows another's welcome)
    reappear_s: float = 60.0               # scope person: an UNNAMED object that appears within this many s after a
                                           #   recognised one stopped being seen (and, same camera pose, near where it
                                           #   was) inherits its identity: a face lost on a track break is not alarmed
    reappear_dist: float = 0.2             # scope person: max distance (fraction of the frame) between that last box
                                           #   centre and the new one when the camera has not moved in between
    repeat_s: float = 0.0                  # >0: fire again for the same object every repeat_s while it stays
    min_box_h: float = 0.0                 # the box must reach this height (fraction of the frame) at least once
                                           # while inside: tells a standing person from a dog/low object
    max_box_top: float = 1.0               # <1: the box top (y1, fraction from the frame top) must reach this high
                                           # at least once. With a roughly level camera a standing person's head is
                                           # near the horizon at any distance; a dog close to the lens is tall but
                                           # its top stays in the lower part of the frame.
    min_frames: int = 0                    # distinct detector frames (frame_time) needed inside before firing
    max_repeats: int = -1                  # with repeat_s: cap of repeats per object after the first alert (-1 = no cap)
    dwell_on_frames: bool = False          # also accept dwell measured on camera time (span of frame_time seen
                                           # inside): detections delivered late in a burst still count real dwell
    hold_camera_margin: float = 0.0        # >0: while a matching object is within the zone grown by this many units
                                           # (and the zone has not fired for it) the tracker must NOT move the camera:
                                           # a move invalidates the pose the dwell is measured with
    hold_camera_max_s: float = 12.0        # upper bound of that hold per object (then following resumes)
    hold_camera_refresh_s: float = 2.5     # the hold also blocks periodic moves/probes this long after the last
                                           #   held detection (Frigate reports a still object rarely)
    max_stale_s: float = 0.0               # >0: only fire if a NEW frame of the object arrived within this many s
    welcome_alert: str = ""                # alert fired (once per exclude_hold_s) when an excluded identity shows up
    overlap_labels: tuple = ()             # a frame of this object is ignored while it overlaps a track of one of
    overlap_iou: float = 0.35              # these labels (IoU >= overlap_iou, seen <= overlap_window_s ago): the
    overlap_window_s: float = 1.0          # detector double-labelling one animal as e.g. dog AND person
    welcome_named_min: float = 0.0         # identity confidence needed to greet BY NAME; below it the greeting is
                                           # anonymous (hit.identity empty, hit.candidate set). Unknown score = named.
    identity_grace_s: float = 0.0          # >0: while the object has NO sub_label yet, its first alert waits until
                                           # it has been inside this long (time for face/classifier recognition to
                                           # name it); if still unnamed then, it fires at once. An object that already
                                           # carries a sub_label (excluded or not) is not delayed. Trade-off: an
                                           # unknown object hears the alert up to this many s later, and one that
                                           # leaves before it expires is never alerted.
    static_policy: str = "off"             # off | suppress | watch. Only for labels whose target uses the stationary filter
                                           # (target.stationary_ignore_s). A track that has NEVER shown real motion
                                           # (clothes on a line) is `unproven`. suppress: it never alerts (it alerts
                                           # the moment it moves). watch: it alerts ONCE after static_delay_s of dwell,
                                           # as `static_alert`, flagged static (a still intruder is not missed)
    static_delay_s: float = 30.0           # static_policy=watch: dwell an unproven track needs before its single alert
    static_alert: str = ""                 # static_policy=watch: alert name of that single alert ("" = the zone's alert)
    frigate_zones: tuple = ()              # Frigate zone names (drawn in Frigate's UI): when set, the object must be in
                                           # one of them (MQTT `current_zones`) to count as inside. For FIXED cameras
                                           # with pan/tilt omitted (whole view); no calibration needed

    @property
    def whole_view(self) -> bool:
        return self.pan is None and self.tilt is None

    def contains(self, pan: float, tilt: float, margin: float = 0.0) -> bool:
        if self.whole_view:
            return True
        return (min(self.pan) - margin <= pan <= max(self.pan) + margin
                and min(self.tilt) - margin <= tilt <= max(self.tilt) + margin)


@dataclass
class ZoneHit:
    zone: str
    camera: str
    alert: str
    label: str
    score: float
    obj_id: str
    abs_pose: tuple
    ts: float
    identity: str = ""
    candidate: str = ""
    identity_score: float | None = None
    static: bool = False       # fired by static_policy=watch: the object has never moved

    def as_dict(self) -> dict:
        d = {"zone": self.zone, "camera": self.camera, "alert": self.alert, "label": self.label,
             "score": round(self.score, 3), "obj_id": self.obj_id,
             "abs": ([round(self.abs_pose[0], 2), round(self.abs_pose[1], 2)] if self.abs_pose else None),
             "ts": round(self.ts, 3)}
        if self.identity:
            d["identity"] = self.identity
        if self.candidate:
            d["candidate"] = self.candidate
        if self.identity_score is not None:
            d["identity_score"] = round(self.identity_score, 3)
        if self.static:
            d["static"] = True
        return d


@dataclass
class ZoneEngine:
    zones: list = field(default_factory=list)
    calib: dict = field(default_factory=dict)
    _inside_since: dict = field(default_factory=dict)   # (zone, obj) -> first time seen inside
    _hold_since: dict = field(default_factory=dict)     # (zone, obj) -> first time the camera was held
    _fired: set = field(default_factory=set)            # (zone, obj) already alerted
    _last_fire: dict = field(default_factory=dict)      # zone -> ts
    _last_inside: dict = field(default_factory=dict)    # (zone, obj) -> last time seen inside
    _best: dict = field(default_factory=dict)           # (zone, obj) -> best score while inside
    _fired_at: dict = field(default_factory=dict)       # (zone, obj) -> last alert ts (repeat_s)
    _exempt_until: dict = field(default_factory=dict)   # zone -> ts: excluded identity seen recently
    _known: dict = field(default_factory=dict)          # (zone, obj) -> [identity, last_seen, centre, pose, ended]
    _id_seen: dict = field(default_factory=dict)        # (zone, identity) -> last time it was seen (greeting)
    _alive: dict = field(default_factory=dict)          # (zone, obj) -> last detection (whole-view zones)
    _peers: dict = field(default_factory=dict)          # camera -> {obj_id: (label, box, ts)} recent boxes
    suppressed: dict = field(default_factory=dict)      # zone -> frames ignored for overlapping another label
    _highest: dict = field(default_factory=dict)        # (zone, obj) -> min box top (y1) seen inside
    _tallest: dict = field(default_factory=dict)        # (zone, obj) -> max box height seen inside
    _repeats: dict = field(default_factory=dict)        # (zone, obj) -> repeats already fired
    _frames: dict = field(default_factory=dict)         # (zone, obj) -> set of frame_times seen inside
    _fresh_at: dict = field(default_factory=dict)       # (zone, obj) -> receive time of the last NEW frame
    _last_inside_ft: dict = field(default_factory=dict)  # (zone, obj) -> camera frame_time of the last inside sighting
    track_state_fn: object = None                       # (det, now) -> "unproven"|"moving"|"stopped"|"" (stationary filter)

    @classmethod
    def from_config(cls, cfg: dict | None, cameras: set | None = None) -> "ZoneEngine":
        cfg = cfg or {}
        calib = {}
        for cam, c in (cfg.get("calibration") or {}).items():
            bad = set(c) - CAL_KEYS
            if bad:
                raise ValueError(f"zone_alerts.calibration.{cam}: unknown keys {sorted(bad)}")
            calib[cam] = Calibration(float(c["pan_units_per_frame"]), float(c["tilt_units_per_frame"]),
                                     float(c.get("pan_sign", -1)), float(c.get("tilt_sign", 1)))
        defaults = cfg.get("defaults") or {}
        templates = cfg.get("templates") or {}
        zones = []
        for raw in cfg.get("zones") or []:
            tpl = raw.get("template")
            if tpl is not None and tpl not in templates:
                raise ValueError(f"zone {raw.get('name')}: unknown template {tpl!r}")
            z = {**defaults, **(templates.get(tpl) or {}), **raw}
            z.pop("template", None)
            bad = set(z) - ZONE_KEYS
            if bad:
                raise ValueError(f"zone {raw.get('name')}: unknown keys {sorted(bad)}")
            whole = z.get("pan") is None and z.get("tilt") is None
            if (z.get("pan") is None) != (z.get("tilt") is None):
                raise ValueError(f"zone {z['name']}: give both pan and tilt, or neither (whole view)")
            if not whole and z["camera"] not in calib:
                raise ValueError(f"zone {z['name']}: camera {z['camera']!r} has no calibration")
            if cameras is not None and z["camera"] not in cameras:
                raise ValueError(f"zone {z['name']}: unknown camera {z['camera']!r}")
            if z.get("exempt_scope", "zone") not in EXEMPT_SCOPES:
                raise ValueError(f"zone {z['name']}: exempt_scope must be one of {EXEMPT_SCOPES}")
            if z.get("static_policy", "off") not in STATIC_POLICIES:
                raise ValueError(f"zone {z['name']}: static_policy must be one of {STATIC_POLICIES}")
            if z.get("anchor", "bottom") not in ("bottom", "center"):
                raise ValueError(f"zone {z['name']}: anchor must be bottom|center")
            zones.append(Zone(name=z["name"], camera=z["camera"], pan=None if whole else tuple(map(float, z["pan"])),
                              tilt=None if whole else tuple(map(float, z["tilt"])), alert=z.get("alert") or z["name"],
                              labels=tuple(z.get("labels", ("dog", "cat"))), min_score=float(z.get("min_score", 0.6)),
                              dwell_s=float(z.get("dwell_s", 2.0)), cooldown_s=float(z.get("cooldown_s", 60)),
                              anchor=z.get("anchor", "bottom"), max_uncertainty=float(z.get("max_uncertainty", 4.0)),
                              schedule=z.get("schedule"), enabled=bool(z.get("enabled", True)),
                              frame_min_score=(float(z["frame_min_score"]) if z.get("frame_min_score") is not None
                                               else None),
                              exit_grace_s=float(z.get("exit_grace_s", 0.0)),
                              hold_margin=float(z.get("hold_margin", 0.0)),
                              exclude_sub_labels=tuple(str(x).lower() for x in z.get("exclude_sub_labels") or ()),
                              exclude_hold_s=float(z.get("exclude_hold_s", 300.0)),
                              exempt_scope=str(z.get("exempt_scope", "zone")),
                              reappear_s=float(z.get("reappear_s", 60.0)),
                              reappear_dist=float(z.get("reappear_dist", 0.2)),
                              repeat_s=float(z.get("repeat_s", 0.0)),
                              min_box_h=float(z.get("min_box_h", 0.0)),
                              max_box_top=float(z.get("max_box_top", 1.0)),
                              welcome_alert=str(z.get("welcome_alert") or ""),
                              welcome_named_min=float(z.get("welcome_named_min", 0.0)),
                              overlap_labels=tuple(z.get("overlap_labels") or ()),
                              overlap_iou=float(z.get("overlap_iou", 0.35)),
                              overlap_window_s=float(z.get("overlap_window_s", 1.0)), min_frames=int(z.get("min_frames", 0)), dwell_on_frames=bool(z.get("dwell_on_frames", False)), max_repeats=int(z.get("max_repeats", -1)),
                              max_stale_s=float(z.get("max_stale_s", 0.0)),
                              hold_camera_margin=float(z.get("hold_camera_margin", 0.0)),
                              hold_camera_max_s=float(z.get("hold_camera_max_s", 12.0)),
                              hold_camera_refresh_s=float(z.get("hold_camera_refresh_s", 2.5)),
                              identity_grace_s=float(z.get("identity_grace_s", 0.0)),
                              static_policy=str(z.get("static_policy", "off")),
                              static_delay_s=float(z.get("static_delay_s", 30.0)),
                              static_alert=str(z.get("static_alert") or ""),
                              frigate_zones=_names(z.get("frigate_zones"), z["name"])))
        names = [z.name for z in zones]
        if len(set(names)) != len(names):
            raise ValueError("zone_alerts: duplicate zone names")
        return cls(zones=zones, calib=calib)

    def cameras(self) -> set:
        return {z.camera for z in self.zones}

    def tick(self, now: float, max_age_s: float = 600.0) -> list[ZoneHit]:
        """Re-evaluate live objects of whole-view zones without a new message. Frigate stops publishing updates
        for an object that stands still, so dwell / repeat_s would otherwise never complete. An object is alive
        from its first detection until its `end` event (or max_age_s without any update)."""
        hits = []
        for (zname, _obj), det in list(self._alive.items()):
            if now - (self._last_inside.get((zname, _obj)) or now) > max_age_s:
                self._alive.pop((zname, _obj), None)
                continue
            for h in self.check(det, None, 0.0, False, now):
                if h.zone == zname:
                    hits.append(h)
        return hits

    @staticmethod
    def _iou(a, b) -> float:
        ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
        iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
        inter = ix * iy
        union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
        return inter / union if union > 0 else 0.0

    def _overlaps(self, det, z, peers: dict, now: float) -> bool:
        for oid, (lab, box, ts) in list(peers.items()):
            if now - ts > max(z.overlap_window_s, 5.0):
                peers.pop(oid, None)
                continue
            if oid != det.obj_id and lab in z.overlap_labels and now - ts <= z.overlap_window_s \
                    and self._iou(det.box, box) >= z.overlap_iou:
                return True
        return False

    def holds_camera(self, det, pose: tuple | None, uncertainty: float, moving: bool, now: float) -> float:
        """True while the camera must stay still for `det`: it is (nearly) inside a zone that has not fired
        for it yet and that sets hold_camera_margin. Moving would change the pose mid-dwell and the zone
        would never see the object. Bounded by hold_camera_max_s per (zone, object). Returns the zone's
        hold_camera_refresh_s (truthy) while holding, else 0.0."""
        if det.ended or pose is None or moving:
            return False
        for z in self.zones:
            if (not z.enabled or z.camera != det.camera or z.whole_view or z.hold_camera_margin <= 0
                    or det.label not in z.labels):
                continue
            key = (z.name, det.obj_id)
            if key in self._fired or det.score < (z.min_score if z.frame_min_score is None else z.frame_min_score):
                continue
            ap = self.calib[z.camera].project(pose, (det.box[0] + det.box[2]) / 2,
                                              det.box[3] if z.anchor == "bottom" else (det.box[1] + det.box[3]) / 2)
            if not z.contains(*ap, z.hold_camera_margin):
                continue
            t0 = self._hold_since.setdefault(key, now)
            if now - t0 <= z.hold_camera_max_s:
                return max(z.hold_camera_refresh_s, 1e-6)
        return 0.0

    def _track_state(self, det, now: float) -> str:
        fn = self.track_state_fn
        if fn is not None:
            try:
                return fn(det, now) or ""
            except Exception:  # noqa: BLE001  (a filter bug must never mute or break an alert)
                return ""
        return getattr(det, "track_state", "") or ""

    @staticmethod
    def _centre(det) -> tuple:
        x1, y1, x2, y2 = det.box
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    def _remember(self, z, det, identity: str, pose, now: float) -> None:
        old = self._known.get((z.name, det.obj_id))
        self._known[(z.name, det.obj_id)] = [identity, now, self._centre(det),
                                             pose if pose is not None else (old[3] if old else None), False]

    def _is_known(self, z, det, pose, now: float) -> bool:
        """Scope person: is this (unnamed) object a recognised person? Same track, or a track break right after a
        recognised track stopped being seen (near it if the camera did not move). Never while that recognised
        track is still visible: then this is somebody else."""
        key = (z.name, det.obj_id)
        k = self._known.get(key)
        if k:
            k[1], k[2] = now, self._centre(det)
            if pose is not None:
                k[3] = pose
            return True
        for (zn, oid), (ident, last, c, p, ended) in list(self._known.items()):
            if now - last > max(z.reappear_s, z.exclude_hold_s) + 60:
                self._known.pop((zn, oid), None)   # forget old tracks
                continue
            if zn != z.name or oid == det.obj_id or now - last > z.reappear_s:
                continue
            if not ended and now - last < 2.0:
                continue   # that person is on screen right now: this one is somebody else
            same_view = (pose is not None and p is not None and abs(pose[0] - p[0]) <= 1.0
                         and abs(pose[1] - p[1]) <= 1.0)
            if same_view:
                cx, cy = self._centre(det)
                if ((cx - c[0]) ** 2 + (cy - c[1]) ** 2) ** 0.5 > z.reappear_dist:
                    continue
            self._known[key] = [ident, now, self._centre(det), pose, False]
            return True
        return False

    def check(self, det, pose: tuple | None, uncertainty: float, moving: bool, now: float) -> list[ZoneHit]:
        """Feed one detection; return the hits it completes. `moving`: the camera is executing a move, so the
        pose of this frame is not known -> the detection is ignored (never guessed)."""
        zs = [z for z in self.zones if z.enabled and z.camera == det.camera]
        if not zs:
            return []
        sub = (getattr(det, "sub_label", None) or "").lower()
        welcome = []
        for z in zs:   # an excluded identity anywhere in this camera mutes the zone (and that object) for a while
            if sub and sub in z.exclude_sub_labels and z.exempt_scope == "person":
                self._remember(z, det, sub, pose, now)
                prev = self._id_seen.get((z.name, sub))
                self._id_seen[(z.name, sub)] = now
                if z.welcome_alert and (prev is None or now - prev >= z.exclude_hold_s):   # (re)appeared: greet
                    sc = getattr(det, "sub_label_score", None)
                    named = sc is None or sc >= z.welcome_named_min
                    welcome.append(ZoneHit(z.name, z.camera, z.welcome_alert, det.label, det.score, det.obj_id,
                                           None, now, identity=sub if named else "",
                                           candidate="" if named else sub, identity_score=sc))
                continue
            if sub and sub in z.exclude_sub_labels and z.exempt_scope == "hybrid":
                prev = self._id_seen.get((z.name, sub))
                self._id_seen[(z.name, sub)] = now
                if z.welcome_alert and (prev is None or now - prev >= z.exclude_hold_s):
                    sc = getattr(det, "sub_label_score", None)
                    named = sc is None or sc >= z.welcome_named_min
                    welcome.append(ZoneHit(z.name, z.camera, z.welcome_alert, det.label, det.score, det.obj_id,
                                           None, now, identity=sub if named else "",
                                           candidate="" if named else sub, identity_score=sc))
                self._exempt_until[z.name] = max(self._exempt_until.get(z.name, 0.0), now + z.exclude_hold_s)
                continue
            if sub and sub in z.exclude_sub_labels:
                if z.welcome_alert and now >= self._exempt_until.get(z.name, -1e18):   # newly recognised: greet
                    sc = getattr(det, "sub_label_score", None)
                    named = sc is None or sc >= z.welcome_named_min
                    welcome.append(ZoneHit(z.name, z.camera, z.welcome_alert, det.label, det.score, det.obj_id,
                                           None, now, identity=sub if named else "",
                                           candidate="" if named else sub, identity_score=sc))
                self._exempt_until[z.name] = max(self._exempt_until.get(z.name, 0.0), now + z.exclude_hold_s)
        peers = self._peers.setdefault(det.camera, {})
        if det.ended:
            peers.pop(det.obj_id, None)
        else:
            peers[det.obj_id] = (det.label, det.box, now)
        if det.ended:
            for z in zs:
                k = self._known.get((z.name, det.obj_id))
                if k:
                    k[1], k[4] = now, True   # keep it: a new unnamed track may reappear from it
                for d in (self._inside_since, self._last_inside, self._best, self._fired_at, self._alive,
                          self._tallest, self._highest, self._frames, self._fresh_at, self._last_inside_ft):
                    d.pop((z.name, det.obj_id), None)
                for zz in self.zones:   # the same object on other cameras: its camera-time sighting is over too
                    self._last_inside_ft.pop((zz.name, det.obj_id), None)
                self._fired.discard((z.name, det.obj_id))
                self._hold_since.pop((z.name, det.obj_id), None)
                self._repeats.pop((z.name, det.obj_id), None)
            return welcome
        x1, y1, x2, y2 = det.box
        hits = []
        ft_now = getattr(det, "frame_time", None) or None   # camera time of this frame (None = unknown)
        for z in zs:
            key = (z.name, det.obj_id)
            if det.label not in z.labels:
                continue
            if z.whole_view:
                ap = None
                self._alive[key] = det
            else:
                if pose is None or moving or uncertainty > z.max_uncertainty:
                    continue   # pose unknown for this frame: skip it, but keep the dwell already accumulated
                y = y2 if z.anchor == "bottom" else (y1 + y2) / 2
                ap = self.calib[z.camera].project(pose, (x1 + x2) / 2, y)
            gate = z.min_score if z.frame_min_score is None else z.frame_min_score
            margin = z.hold_margin if key in self._inside_since else 0.0
            if z.overlap_labels and self._overlaps(det, z, peers, now):
                self.suppressed[z.name] = self.suppressed.get(z.name, 0) + 1
                continue   # neither inside nor outside: a double-labelled frame carries no evidence
            in_fz = not z.frigate_zones or bool(set(getattr(det, "zones", ()) or ()) & set(z.frigate_zones))
            if det.score < gate or not in_fz or (ap is not None and not z.contains(*ap, margin)):
                # outside (or too weak to count): reset only after exit_grace_s without being seen inside
                # (measured on camera time for zones that count their dwell on camera frames: the MQTT
                # delivery can lag the camera by seconds and must not fake an exit)
                if ft_now is not None and key in self._last_inside_ft:
                    gap = ft_now - self._last_inside_ft[key]
                else:
                    gap = now - self._last_inside.get(key, -1e18)
                if gap > z.exit_grace_s:
                    for d in (self._inside_since, self._last_inside, self._best, self._tallest, self._highest, self._frames,
                              self._fresh_at, self._last_inside_ft):
                        d.pop(key, None)
                continue
            # hole since the last inside sighting: on camera time when the zone counts frames
            last_ft = self._last_inside_ft.get(key)
            if z.dwell_on_frames and ft_now is not None:
                hole = (ft_now - last_ft) if last_ft is not None else 0.0
                gap_reset = bool(z.exit_grace_s) and hole > (z.dwell_s + z.exit_grace_s)
            else:
                gap_reset = bool(z.exit_grace_s) and now - self._last_inside.get(key, now) > z.exit_grace_s
            if gap_reset:   # long gap: restart
                for d in (self._inside_since, self._best, self._tallest, self._highest, self._frames, self._fresh_at,
                          self._last_inside_ft):
                    d.pop(key, None)
            since = self._inside_since.setdefault(key, now)
            self._last_inside[key] = now
            best = self._best[key] = max(self._best.get(key, 0.0), det.score)
            tallest = self._tallest[key] = max(self._tallest.get(key, 0.0), y2 - y1)
            highest = self._highest[key] = min(self._highest.get(key, 1.0), y1)
            frames = self._frames.setdefault(key, set())
            ft = getattr(det, "frame_time", None) or 0.0
            if ft and ft not in frames:      # a re-fed detection (tick) carries the same frame_time: not new
                frames.add(ft)
                self._fresh_at[key] = now
            elif not ft:
                self._fresh_at[key] = now if key not in self._fresh_at else self._fresh_at[key]
            if ft_now is not None:           # last camera sighting inside this zone (for the camera-time gap)
                self._last_inside_ft[key] = ft_now
            if z.dwell_on_frames and (frames or ft_now is not None):
                # the dwell is the span of the camera frames seen INSIDE the zone: the MQTT delivery
                # can lag the camera by seconds and must not inflate (or cut) the dwell
                dwelt = (max(frames) - min(frames)) if len(frames) >= 2 else 0.0
            else:
                dwelt = now - since
            need, static_hit = z.dwell_s, False
            if z.static_policy != "off" and self._track_state(det, now) == "unproven":
                if z.static_policy == "suppress":
                    continue        # never moved (clothes on a line): silent until it does move
                need, static_hit = max(z.dwell_s, z.static_delay_s), True
                if key in self._fired:
                    continue        # a static watch alert is a single one
            if dwelt < need or best < z.min_score or tallest < z.min_box_h \
                    or highest > z.max_box_top:
                continue
            if z.min_frames and len(frames) < z.min_frames:
                continue
            if z.max_stale_s and now - self._fresh_at.get(key, -1e18) > z.max_stale_s:
                continue
            if z.identity_grace_s and not sub and key not in self._fired and now - since < z.identity_grace_s:
                continue   # not named yet: give recognition time before the first alert
            if key in self._fired and not (z.repeat_s and now - self._fired_at.get(key, 0.0) >= z.repeat_s):
                continue
            if key in self._fired and z.max_repeats >= 0 and self._repeats.get(key, 0) >= z.max_repeats:
                continue   # repeated enough for this object: a still person must not loop the alarm forever
            if z.exempt_scope == "person":
                if self._is_known(z, det, pose, now):
                    continue
            elif now < self._exempt_until.get(z.name, 0.0):
                continue
            if not _window_ok(z.schedule, now):
                continue
            if now - self._last_fire.get(z.name, -1e18) < z.cooldown_s:
                continue
            if key in self._fired:
                self._repeats[key] = self._repeats.get(key, 0) + 1
            self._fired.add(key)
            self._fired_at[key] = now
            self._last_fire[z.name] = now
            hits.append(ZoneHit(z.name, z.camera, (z.static_alert if static_hit and z.static_alert else z.alert),
                                det.label, best, det.obj_id, ap, now, static=static_hit))
        return welcome + hits
