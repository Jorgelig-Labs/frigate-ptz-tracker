"""Per-camera tracking decisions (pure logic, clock injected; no I/O).

Label-agnostic: a camera follows any Frigate label listed in `targets` (pets, vehicles, wildlife,
packages... people only with an explicit opt-in, see `person_policy`). The legacy v2 keys
(`labels`, `min_score`, `privacy_labels`) still work and mean "every label, priority 0".

The runtime (ptz_tracker.py, alias petcam_ptz.py) feeds detections and motor results in, asks
`decide(now)` what to do, executes it (live) or only logs it (dry_run), and
reports back with `on_move()`.

100 % deterministic and local: no LLM, no vision model, no network. The only inputs are Frigate's
boxes (YOLO), counts, the motor pose and the geofence. State machine per camera:

  SEGUIR   a target box is known -> centre it (deadzone + hysteresis + box-velocity lead, 1-2 steps)
  BUSCAR   pet lost -> up to `side_max_steps` steps toward the side where the last box left the
           frame (edge of the last box), if the geofence allows
           v4: a configured `exit_hints` entry (exit edge [+ pose zone] -> waypoint, or "hold") replaces the
           repeated side steps: go straight there, look `hint_dwell_s` s, then HOME (or the rest of the patrol)
  PATRULLA still lost -> visit the configured `waypoints` (hint first, then nearest first), `patrol_dwell` s each
  HOME     patrol finished (or `home_after` s without a pet when there is no episode) -> walk to
           HOME and park (privacy). Seeing a pet at any moment returns to SEGUIR.
"""
from __future__ import annotations

import collections
import datetime as _dt
from dataclasses import dataclass, field

from geofence import Geofence, apply_step, fmt, from_config
from stationary import MOVING, STOPPED, UNPROVEN, StationaryFilter

MODES = ("off", "dry_run", "live", "privacy", "silent")
# privacy: park at privacy_pose and stay (no tracking)
# silent:  silent surveillance = exactly `live` (same targets, zones, clips and notifications) with every speaker
#          of that camera muted (zone hits carry "silent": true; the alert player skips only the audio).
#          Needs allow_live like live.
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
MODE_WINDOW_KEYS = {"mode", "from", "to", "days", "dates", "note", "lock"}
EDGES = ("top", "bottom", "left", "right")
OUTSIDE_POLICIES = ("recover", "pause", "off")
HINT_KEYS = {"edge", "from", "waypoint", "hold", "flow", "steps", "dwell_s", "after", "provisional", "note", "comment"}
VIRTUAL_EDGES = ("door", "a")      # v5: inferred exits (see CameraController._flow_edge), only for hints with `flow`
FLOWS = ("door", "a")
PERSON_LABELS = ("person", "face")


@dataclass
class Detection:
    camera: str
    label: str
    box: tuple  # normalized (x1, y1, x2, y2), 0..1
    score: float
    frame_time: float
    obj_id: str = ""
    stationary: bool = False
    ended: bool = False
    source: str = "mqtt"
    sub_label: str | None = None   # Frigate sub_label (face/LPR/custom classification) = identity
    sub_label_score: float | None = None   # its confidence when Frigate reports one (["name", score])
    zones: tuple = ()              # Frigate zones the object is in now (MQTT after.current_zones)
    track_state: str = ""          # stationary filter verdict (unproven | moving | stopped); "" = filter not in use

    @property
    def center(self) -> tuple[float, float]:
        x1, y1, x2, y2 = self.box
        return (x1 + x2) / 2, (y1 + y2) / 2

    @property
    def area(self) -> float:
        x1, y1, x2, y2 = self.box
        return max(0.0, x2 - x1) * max(0.0, y2 - y1)

    def brief(self) -> dict:
        cx, cy = self.center
        return {"id": self.obj_id, "label": self.label, "score": round(self.score, 2),
                "cx": round(cx, 3), "cy": round(cy, 3), "box": [round(v, 3) for v in self.box],
                "frame_time": round(self.frame_time, 3), "stationary": self.stationary, "src": self.source,
                **({"sub_label": self.sub_label} if self.sub_label else {}),
                **({"track": self.track_state} if self.track_state else {})}


PERSON_POLICIES = ("privacy", "ignore", "follow")
TIEBREAKS = ("size_score", "recent")
AIMS = ("center", "head")
STATIONARY_ACTIONS = ("hold", "ignore", "follow")


@dataclass
class TargetSpec:
    """One followed Frigate label.

    priority   higher wins when several targets are in view (then: current target, then tiebreak)
    min_score / min_area   per-label filters (None = camera-wide value)
    identity   Frigate sub_labels (e.g. a custom-classification class or a recognised plate) that
               are preferred over anonymous objects of the same label; with identity_required=True
               anything else with this label is ignored.
    """
    label: str                          # Frigate label (dog, cat, person...)
    priority: int = 0                   # higher wins when several targets are in view
    min_score: float | None = None      # per-label score filter (None = camera min_score)
    min_area: float | None = None       # per-label area filter (None = camera min_area)
    identity: list = field(default_factory=list)   # preferred Frigate sub_labels (face, classifier class, plate)
    identity_required: bool = False     # True: ignore objects of this label without one of those identities
    # ---- face-seeking framing (default `center` = unchanged). Pan/tilt only: there is no zoom.
    aim: str = "center"                 # center: centre the box | head: centre the head region (see head_fraction) and tilt up when the box top is cut by the frame
    head_fraction: float = 0.2          # aim=head: the aimed point is this fraction of the box height below its top (0 < f < 1)
    # ---- stationary filter (default off). A track that never really moves (clothes on a line mistaken for a person) is
    # inert: no follow, no search/patrol freeze, no HOME countdown reset. See docs/design-stationary-filter.md.
    stationary_ignore_s: float = 0.0    # >0 enables the filter: a track that moved is `stopped` after this many s without displacement
    stationary_max_move: float = 0.06   # displacement (fraction of the frame, vs the reference box) that counts as motion; jitter below it is ignored
    stationary_release_on_motion: bool = True   # a stopped track that moves again is a normal target again at once (false: stays stopped until it ends)
    stationary_action: str = "hold"     # what happens to a track that moved and then stopped: hold (no follow moves, but it keeps counting as
                                        # present: no patrol, no HOME) | ignore (inert like clothes) | follow (keep following it)
    # ---- per-target pacing (None = the camera-wide value). Lets a person be followed faster than a dog.
    settle: float | None = None         # s after a move before a box counts again
    cooldown: float | None = None       # s after a move before the next one
    confirm_updates: int | None = None  # consecutive updates wanting the same move
    max_moves_per_min: int | None = None   # motor wear limit for this target
    double_step_x: float | None = None  # |dx| beyond this -> 2 pan steps in one go

    def __post_init__(self):
        if self.aim not in AIMS:
            raise ValueError(f"target {self.label}: aim must be one of {AIMS}")
        if not 0.0 < float(self.head_fraction) < 1.0:
            raise ValueError(f"target {self.label}: head_fraction must be between 0 and 1")
        if self.stationary_action not in STATIONARY_ACTIONS:
            raise ValueError(f"target {self.label}: stationary_action must be one of {STATIONARY_ACTIONS}")
        if float(self.stationary_ignore_s) < 0 or float(self.stationary_max_move) <= 0:
            raise ValueError(f"target {self.label}: stationary_ignore_s must be >= 0 and stationary_max_move > 0")
        for k in ("settle", "cooldown", "double_step_x"):
            if getattr(self, k) is not None and float(getattr(self, k)) < 0:
                raise ValueError(f"target {self.label}: {k} must be >= 0")
        if self.confirm_updates is not None and int(self.confirm_updates) < 1:
            raise ValueError(f"target {self.label}: confirm_updates must be >= 1")
        if self.max_moves_per_min is not None and int(self.max_moves_per_min) < 1:
            raise ValueError(f"target {self.label}: max_moves_per_min must be >= 1")

    @classmethod
    def parse(cls, raw) -> "TargetSpec":
        if isinstance(raw, TargetSpec):
            return raw
        if isinstance(raw, str):
            return cls(label=raw)
        known = set(cls.__dataclass_fields__)
        extra = {k for k in set(raw) - known if not k.startswith("_") and k not in ("comment", "why")}
        if extra:
            raise ValueError(f"target {raw.get('label')}: unknown keys {sorted(extra)}")
        t = cls(**{k: v for k, v in raw.items() if k in known})
        if isinstance(t.identity, str):
            t.identity = [t.identity]
        if t.identity_required and not t.identity:
            raise ValueError(f"target {t.label}: identity_required needs an identity list")
        return t

    def identity_match(self, det: "Detection") -> bool:
        return bool(self.identity) and det.sub_label in self.identity


@dataclass
class CameraConfig:
    name: str                           # camera name = Frigate camera name
    mode: str = "dry_run"               # off | dry_run | live | privacy | silent (see docs/modes.md)
    allow_live: bool = False            # an MQTT 'live' request is refused unless True
    labels: list = field(default_factory=lambda: ["dog", "cat"])   # legacy: = targets with priority 0
    privacy_labels: list = field(default_factory=lambda: ["person"])   # labels that freeze search/patrol (person_policy=privacy)
    targets: list = field(default_factory=list)   # [TargetSpec | {"label":..., "priority":...}]; empty = from `labels`
    person_policy: str = "privacy"      # privacy: never follow people, a person in view freezes search/patrol
                                        # ignore:  never follow people, they do not freeze search (e.g. street cams)
                                        # follow:  people may be targets (needs allow_person_tracking=True)
    allow_person_tracking: bool = False # explicit opt-in acknowledgement for person_policy=follow
    tiebreak: str = "size_score"        # same priority: size_score (v2: score*sqrt(area)) | recent (newest frame)
    target_noun: str = "perro"          # word used in decision reasons/logs (profiles override it)
    profile: str | None = None          # informative: profile the config was built from (see config.py)
    ptz_backend: str = "xiaomi_miss"    # motor backend: xiaomi_miss | onvif | sim (see ptz_backends.py)
    ptz: dict = field(default_factory=dict)   # backend options (no secrets: credentials via env var names)
    frame: list = field(default_factory=lambda: [1280, 720])   # Frigate detect resolution
    step_pan: float = 3.38              # motor units per command
    step_tilt: float = 9.0              # motor units per tilt command
    left_increases_angle: bool = True   # motor 'left' increases the reported pan angle
    up_increases_elevation: bool = True # motor 'up' increases the reported elevation
    image_pan_inverted: bool = False    # True if motor 'left' moves the view to the image RIGHT
    image_tilt_inverted: bool = False   # True if motor 'up' moves the view DOWN in the image
    deadzone_x: float = 0.22            # |cx-0.5| must exceed this to pan
    deadzone_y: float = 0.36            # |cy-0.5| must exceed this to tilt
    reverse_deadzone_x: float = 0.34    # stricter threshold to undo the previous move...
    reverse_deadzone_y: float = 0.45    # same as reverse_deadzone_x for tilt
    reverse_window: float = 15.0        # ...during this many seconds
    tilt: bool = True                   # False: never tilt (pan-only following)
    min_score: float = 0.40             # Frigate already filters dog at threshold 0.45 (median score ~0.5-0.66)
    min_area: float = 0.0015            # minimum box area (fraction of the frame) to follow
    confirm_updates: int = 2            # consecutive fresh updates wanting the same move
    confirm_window: float = 4.0         # ...within this many seconds
    confirm_hold: float = 3.0           # a resting box (no new updates) asking for the same move this long counts as confirmed
    cooldown: float = 5.0               # s after a move finished before the next one
    settle: float = 1.5                 # ignore detections with frame_time < move_end + settle
    move_duration: float = 3.5          # expected duration of one command (for replay/dry-run)
    stale_after: float = 20.0           # box age limit. Frigate only sends 'update' when the box changes
                                        # (measured p90 gap 5 s, max 60 s on a resting dog), so a box stays
                                        # valid while the object is active and not 'ended'
    lead_s: float = 1.0                 # box velocity lead: predicted dx = dx + v*lead_s (capped)
    lead_cap: float = 0.15              # max lead added to dx (fraction of the frame)
    double_step_x: float = 0.40         # |dx| beyond this -> 2 pan steps in one go (steps are ~14 deg)
    double_step_y: float = 0.50         # |dy| beyond this -> 2 tilt steps in one go
    revalidate_s: float = 120.0         # idle: re-read the real pose this often (detects hand/app moves)
    external_tol_pan: float = 2.5       # pose read off the expected one by more than this = external move
    external_tol_tilt: float = 6.0      # same for tilt
    search_grace: float = 3.0           # s without a pet before BUSCAR starts
    side_max_steps: int = 2             # BUSCAR: steps toward the exit side before patrol
    side_window: float = 25.0           # BUSCAR toward the exit side only within this many seconds
    edge_margin: float = 0.06           # box edge closer than this to the frame border = left through there
    patrol_dwell: float = 12.0          # s looking at each waypoint
    patrol_max_steps: int = 40          # motor wear bound per patrol
    patrol_min_interval: float = 300.0  # no new patrol within this many s of the previous one (motor wear)
    min_episode_s: float = 4.0          # a pet must be seen at least this long (and 3 sightings) to count as an episode
    waypoints: list = field(default_factory=list)   # [{"name": "...", "pose": [angle, elevation]}]
    presence_timeout: float = 20.0      # pet event without updates counts as present this long
    max_moves_per_min: int = 4          # rate limit (motor wear)
    home_after: float = 60.0            # s without a target before going HOME
    home_when_person: bool = True       # parking is privacy-preserving, allowed with a person in view
    pose_margin: float = 0.5            # units of slack when checking a destination against the geofence
    max_uncertainty: float = 4.0        # re-read the pose before moving if dead-reckoning error exceeds this
    assumed_pose: list | None = None    # pose to assume for dry_run when it was never read
    view_shift_pan: float = 0.12        # image-width fraction one pan step shifts the view (replay sim)
    view_shift_tilt: float = 0.35       # image-height fraction one tilt step shifts the view (replay sim)
    geofence: dict = field(default_factory=dict)
    # ---- v4 (all optional; defaults keep the v3 behaviour unless noted)
    exit_hints: list = field(default_factory=list)   # [{"edge": "top|bottom|left|right|any", "from": {angle, elevation}?,
                                                     #   "waypoint": name | "hold": true, "steps": 1, "dwell_s": n,
                                                     #   "after": "patrol|home", "provisional": bool}]
    hint_dwell_s: float = 150.0         # look this long at the hint target when a pet was seen < hint_recent_s ago
    hint_recent_s: float = 300.0        # exit hints apply only if the pet was seen this recently
    hint_min_interval: float = 90.0     # a hint trip may repeat this often (patrol_min_interval does not apply to hints)
    tilt_edge_scale: float = 1.0        # <1: a tilt step toward a frame edge the pet touches is shortened (0.5 = half step)
    home_tol_pan: float | None = None   # None = step/2 (v3). A smaller value makes HOME verify/correct the pose
    home_tol_tilt: float | None = None  # same as home_tol_pan for tilt
    privacy_pose: list | None = None    # [angle, elevation] mode=privacy parks here (e.g. facing a wall) and stays
    probe_quiet_s: float = 0.0          # no revalidation probe within this many s of any pet activity
    probe_min_interval: float = 0.0     # nor sooner than this after the last probe / pose read
    probe_parked_s: float = 0.0         # a camera parked at HOME is re-read this rarely (external moves are heard passively)
    outside_track: str = "off"          # pose outside every track box: off (v3) | recover | pause
    outside_tol: float = 1.0            # units of slack before a pose counts as outside
    recover_max_steps: int = 6          # RECUPERAR: max steps to walk back inside a track box, then pause
    useful_window_s: float = 15.0       # a search step is "useful" if the pet is seen within this many s after it
    # ---- v5 door flow (all optional; empty door_waypoint = v4 behaviour). Generic: "door" = a waypoint through which pets
    # leave the tracked view toward an outer sector ("terrace"), and come back.
    door_waypoint: str = ""             # name of the door waypoint (must be in `waypoints`)
    terrace_waypoint: str = ""          # name of the outer-sector waypoint
    door_tilt: float | None = None      # elevation override of the door waypoint (PROVISIONAL unless measured)
    terrace_tilt: float | None = None   # idem for the outer-sector waypoint
    terrace_max_pan: float | None = None  # a pose with pan <= this is "in the outer sector" (A)
    door_dwell_s: float = 20.0          # look at the door after an interior exit through it
    terrace_dwell_s: float = 150.0      # look at the outer sector after an exit through the door
    door_return_wait_s: float = 60.0    # wait at the door (>= 60 s) before going HOME after the outer sector
    door_lower_frac: float = 0.6        # last box centre below this fraction of the frame height ...
    door_vy_min: float = 0.02           # ... and moving down faster than this (frame heights/s) = door exit
    unseen_hold_s: float = 0.0          # >0: no pet seen for this long after a loss -> stay at HOME (no more patrols
                                        # or census rounds) until a pet shows up
    view_aliases: list = field(default_factory=list)   # [{"names": [wp|"home", ...], "keep": wp|None}]: same view; only
                                                       # `keep` is patrolled (None = covered by HOME / the tracked view)
    schedule: list = field(default_factory=list)       # [{"name", "from": "HH:MM", "to": "HH:MM", "home": [a, e],
                                                       #   "geofence": "off" | {...} | omitted = base geofence}] first match
                                                       #   wins (ranges may wrap midnight); none matches = base profile
    target_overrides: dict = field(default_factory=dict)   # {label: {priority/min_score/...} | null}: tweak or DROP
                                                           #   (null) a target that came from a profile/protocol
    mode_windows: list = field(default_factory=list)    # [{"mode", "from": "HH:MM", "to": "HH:MM", "days"?: ["mon",..],
                                                        #   "dates"?: ["YYYY-MM-DD"], "note"?, "lock"?: bool}] first active
                                                        #   window sets the mode (over `mode`); a manual /set made inside an
                                                        #   unlocked window wins until the window ends; `lock: true` refuses
                                                        #   every manual mode change while the window is active
    manual_step: float | None = None    # manual PTZ (`<tp>/<cam>/ptz/set`): default step of a manual left/right/up/down in pose units (rounded to whole
                                        # motor commands); None = one motor command (step_pan / step_tilt)
    manual_hold_s: float = 180.0        # after a manual PTZ command automatic tracking, search, patrol, probes and the
                                        # HOME return wait this long; every manual command extends it, `resume` ends it
    allow_manual_in_privacy: bool = False   # manual PTZ is refused in mode privacy unless True (off/paused/dry_run: always)

    @classmethod
    def from_dict(cls, raw: dict) -> "CameraConfig":
        known = set(cls.__dataclass_fields__)
        extra = {k for k in set(raw) - known if not k.startswith("_") and k != "comment"}
        if extra:
            raise ValueError(f"camera {raw.get('name')}: unknown keys {sorted(extra)}")
        cfg = cls(**{k: v for k, v in raw.items() if k in known})
        if cfg.mode not in MODES:
            raise ValueError(f"camera {cfg.name}: bad mode {cfg.mode}")
        cfg.normalize()
        cfg.validate_mode_windows()
        return cfg

    def validate_mode_windows(self) -> None:
        for w in self.mode_windows:
            bad = set(w) - MODE_WINDOW_KEYS
            if bad:
                raise ValueError(f"camera {self.name}: mode_windows unknown keys {sorted(bad)}")
            if w.get("mode") not in MODES:
                raise ValueError(f"camera {self.name}: mode_windows mode must be one of {MODES}")
            for k in ("from", "to"):
                v = str(w.get(k, ""))
                if len(v) != 5 or v[2] != ":" or not (v[:2] + v[3:]).isdigit():
                    raise ValueError(f"camera {self.name}: mode_windows {k} must be HH:MM")
            if any(d not in WEEKDAYS for d in w.get("days") or []):
                raise ValueError(f"camera {self.name}: mode_windows days must be in {WEEKDAYS}")
            for d in w.get("dates") or []:
                _dt.date.fromisoformat(d)
            if "lock" in w and not isinstance(w["lock"], bool):
                raise ValueError(f"camera {self.name}: mode_windows lock must be true or false")

    def window_mode(self, now: float) -> tuple[str, float] | None:
        """(mode, window start epoch) of the first active mode window, else None."""
        w = self.active_window(now)
        return (w["mode"], w["start"]) if w else None

    def active_window(self, now: float) -> dict | None:
        """First active mode window: {index, mode, from, to, locked, note, start, end} (epochs), else None.
        A window that wraps midnight belongs to the day it started on; `to` is exclusive."""
        d = _dt.datetime.fromtimestamp(now)
        t = d.strftime("%H:%M")
        for i, w in enumerate(self.mode_windows):
            a, b = w["from"], w["to"]
            if not ((a <= t < b) if a < b else (t >= a or t < b)):
                continue
            start_day = d.date() if (a < b or t >= a) else d.date() - _dt.timedelta(days=1)
            if w.get("dates") and start_day.isoformat() not in w["dates"]:
                continue
            if w.get("days") and WEEKDAYS[start_day.weekday()] not in w["days"]:
                continue
            hh, mm = map(int, a.split(":"))
            start = _dt.datetime.combine(start_day, _dt.time(hh, mm)).timestamp()
            eh, em = map(int, b.split(":"))
            end_day = start_day if a < b else start_day + _dt.timedelta(days=1)
            end = _dt.datetime.combine(end_day, _dt.time(eh, em)).timestamp()
            return {"index": i, "mode": w["mode"], "from": a, "to": b, "locked": bool(w.get("lock")),
                    "note": w.get("note") or "", "start": start, "end": end}
        return None

    def __post_init__(self):
        self.warnings: list[str] = []

    def normalize(self) -> None:
        """Resolve targets/labels and enforce the person policy (call after changing them)."""
        if self.person_policy not in PERSON_POLICIES:
            raise ValueError(f"camera {self.name}: person_policy must be one of {PERSON_POLICIES}")
        if self.tiebreak not in TIEBREAKS:
            raise ValueError(f"camera {self.name}: tiebreak must be one of {TIEBREAKS}")
        if not self.targets:
            self.targets = [TargetSpec(label=lbl) for lbl in self.labels]
        else:
            self.targets = [TargetSpec.parse(t) for t in self.targets]
        if self.target_overrides:
            unknown = set(self.target_overrides) - {t.label for t in self.targets}
            if unknown:
                raise ValueError(f"camera {self.name}: target_overrides for labels that are not targets {sorted(unknown)}")
            out = []
            for t in self.targets:
                ov = self.target_overrides.get(t.label, {})
                if ov is None:
                    continue   # dropped (e.g. a profile's `cat` on a site whose detector has no cats)
                if set(ov) - (set(TargetSpec.__dataclass_fields__) - {"label"}):
                    raise ValueError(f"camera {self.name}: target_overrides.{t.label} unknown keys "
                                     f"{sorted(set(ov) - set(TargetSpec.__dataclass_fields__))}")
                out.append(TargetSpec.parse({**t.__dict__, **ov}))
            self.targets = out
            self.target_overrides = {}   # applied once (normalize may run again)
        seen = set()
        for t in self.targets:
            if t.label in seen:
                raise ValueError(f"camera {self.name}: duplicated target label {t.label}")
            seen.add(t.label)
        self.labels = [t.label for t in self.targets]
        if self.outside_track not in OUTSIDE_POLICIES:
            raise ValueError(f"camera {self.name}: outside_track must be one of {OUTSIDE_POLICIES}")
        if self.manual_step is not None and not 0 < float(self.manual_step) <= 101:
            raise ValueError(f"camera {self.name}: manual_step must be > 0 and <= 101 pose units (or null)")
        if float(self.manual_hold_s) < 0:
            raise ValueError(f"camera {self.name}: manual_hold_s must be >= 0")
        names = {str(w.get("name")) for w in self.waypoints}
        for h in self.exit_hints:
            extra = set(h) - HINT_KEYS
            if extra:
                raise ValueError(f"camera {self.name}: exit_hint unknown keys {sorted(extra)}")
            if h.get("edge") not in EDGES + VIRTUAL_EDGES + ("any",):
                raise ValueError(f"camera {self.name}: exit_hint edge must be one of {EDGES + VIRTUAL_EDGES + ('any',)}")
            if sum(bool(h.get(k)) for k in ("waypoint", "hold", "flow")) != 1:
                raise ValueError(f"camera {self.name}: exit_hint needs exactly one of waypoint / hold / flow")
            if h.get("flow"):
                if h["flow"] not in FLOWS:
                    raise ValueError(f"camera {self.name}: exit_hint flow must be one of {FLOWS}")
                if not (self.door_waypoint in names and self.terrace_waypoint in names):
                    raise ValueError(f"camera {self.name}: exit_hint flow needs door_waypoint and terrace_waypoint in waypoints")
            if h.get("edge") in VIRTUAL_EDGES and not h.get("flow"):
                raise ValueError(f"camera {self.name}: virtual edge {h['edge']!r} needs a flow")
            if h.get("waypoint") and str(h["waypoint"]) not in names:
                raise ValueError(f"camera {self.name}: exit_hint waypoint {h['waypoint']!r} is not in waypoints")
            if h.get("after", "patrol") not in ("patrol", "home"):
                raise ValueError(f"camera {self.name}: exit_hint after must be patrol|home")
        for g in self.view_aliases:
            gn = list(g.get("names", []))
            if len(gn) < 2 or any(n != "home" and n not in names for n in gn) or \
                    (g.get("keep") is not None and g["keep"] not in gn) or set(g) - {"names", "keep", "note"}:
                raise ValueError(f"camera {self.name}: bad view_aliases entry {g}")
        for k in ("door_waypoint", "terrace_waypoint"):
            if getattr(self, k) and getattr(self, k) not in names:
                raise ValueError(f"camera {self.name}: {k} {getattr(self, k)!r} is not in waypoints")
        people = [lbl for lbl in self.labels if lbl in PERSON_LABELS]
        if people:
            if self.person_policy != "follow" or not self.allow_person_tracking:
                raise ValueError(
                    f"camera {self.name}: following {people} needs person_policy='follow' AND "
                    "allow_person_tracking=true (privacy opt-in; check local law and consent)")
            self.privacy_labels = [lbl for lbl in self.privacy_labels if lbl not in self.labels]
            self.warnings.append(f"PRIVACIDAD: la camara {self.name} sigue personas ({people}) por opt-in explicito")
        elif self.person_policy == "follow":
            self.warnings.append(f"camera {self.name}: person_policy=follow sin 'person' en targets (sin efecto)")

    def spec(self, label: str) -> TargetSpec | None:
        for t in self.targets:
            if t.label == label:
                return t
        return None


@dataclass
class Decision:
    action: str                 # none | move | home | probe
    reason: str
    direction: str | None = None
    target: Detection | None = None
    dest: tuple | None = None
    blocked: bool = False       # a move was wanted but refused (geofence, rate...)
    plan: list | None = None
    steps: int = 1              # consecutive same-direction commands (each followed by an explicit stop)
    state: str = ""
    scale: float = 1.0          # fraction of a normal tilt step (tilt_edge_scale); 1.0 = full step
    alert: str | None = None    # service must raise this alert (pose_outside_track)
    pause: bool = False         # ... and pause the camera

    def as_dict(self) -> dict:
        return {"action": self.action, "direction": self.direction, "reason": self.reason,
                "dest": list(self.dest) if self.dest else None, "blocked": self.blocked,
                "plan": self.plan, "steps": self.steps, "state": self.state,
                **({"scale": self.scale} if self.scale != 1.0 else {}),
                **({"alert": self.alert} if self.alert else {}),
                "target": self.target.brief() if self.target else None}


def _clip(v: float, cap: float) -> float:
    return max(-cap, min(cap, v))


class CameraController:
    def __init__(self, cfg: CameraConfig, geofence: Geofence | None = None, map_dir: str | None = None):
        resolved = bool(cfg.targets) and all(isinstance(t, TargetSpec) for t in cfg.targets)
        if resolved and [t.label for t in cfg.targets] != list(cfg.labels):
            cfg.targets, resolved = [], False      # `labels` was edited after normalize(): rebuild from it
        if not resolved:
            cfg.normalize()
        self.cfg = cfg
        self.base_cfg = cfg
        self.silent = False
        self.gf = geofence or from_config(cfg.geofence, map_dir=map_dir, camera=cfg.name)
        self.base_gf = self.gf
        self.profile = "base"
        self.profile_gfs: dict = {}
        for p in cfg.schedule or []:
            self.profile_gfs[p["name"]] = self._profile_gf(p, map_dir)
        self.pose: tuple | None = tuple(cfg.assumed_pose) if cfg.assumed_pose else None
        self.pose_source = "assumed" if self.pose else "unknown"
        self.pose_time: float = 0.0
        self.uncertainty = 0.0
        self.pets: dict[str, Detection] = {}
        self.pet_last_update: dict[str, float] = {}
        self.vel: dict[str, tuple[float, float]] = {}
        self.counts: dict[str, int] = {}
        self.last_pet_seen: float | None = None
        self.last_box: Detection | None = None
        self.last_box_t: float = 0.0
        self.last_move_end: float = 0.0
        self.move_times: collections.deque = collections.deque()
        self.last_dir: str | None = None
        self.last_dir_time: float = 0.0
        self.pending: tuple[str | None, int, float, float] = (None, 0, 0.0, 0.0)  # dir, count, first_t, last_frame
        self.parked = False
        self.home_blocked_reason: str | None = None
        self.target_id: str | None = None
        self.at_limit: set[str] = set()
        self.state = "HOME"
        self.ext_moves: collections.deque = collections.deque()
        # search / patrol episode
        self.episode = False
        self.sightings = 0
        self.episode_t0 = 0.0
        self.last_patrol_start = -1e9
        self.census_until = 0.0   # census mode (data/CENSUS): patrol also without a previous dog episode
        # v4: episode metrics, exit hints, probes, outside-track recovery
        self.last_vel: tuple[float, float] = (0.0, 0.0)
        self.last_count_t: float = 0.0
        self.last_probe_t: float = -1e9
        self.ep: dict | None = None            # open search episode (see _open_episode)
        self.ep_seq = 0
        self.events: list[dict] = []           # drained by the service: search_episode records
        self.motor_moving = False              # set by the service: a motor command is in flight
        self.stat = StationaryFilter()         # per-track "has it ever really moved?" (TargetSpec.stationary_*)
        self.track_events: list[dict] = []     # drained by the service: track_state transitions (journal)
        self._track_seen: dict[str, str] = {}  # obj_id -> last journaled track state
        self.recover_steps = 0
        self.outside_alerted = False
        self._reset_search()
        # waypoints must lie inside the tracking geofence: bad ones are dropped (and reported)
        self.waypoints: list[tuple[str, tuple]] = []
        self.config_issues: list[str] = []
        for w in cfg.waypoints:
            name, pose = str(w.get("name", "wp")), (float(w["pose"][0]), float(w["pose"][1]))
            if name == cfg.door_waypoint and cfg.door_tilt is not None:
                pose = (pose[0], float(cfg.door_tilt))
            if name == cfg.terrace_waypoint and cfg.terrace_tilt is not None:
                pose = (pose[0], float(cfg.terrace_tilt))
            if self.gf.forbidden_hit(pose, cfg.pose_margin):
                self.config_issues.append(f"waypoint {name} {fmt(pose)} en zona prohibida: descartado")
            elif not self.gf.in_track(pose, cfg.pose_margin):
                self.config_issues.append(f"waypoint {name} {fmt(pose)} fuera de la geocerca: descartado")
            else:
                self.waypoints.append((name, pose))
        if self.gf.home and self.gf.forbidden_hit(self.gf.home):
            self.config_issues.append(f"HOME {fmt(self.gf.home)} cae en zona prohibida")
        self.config_issues += self._home_privacy_issues()

    def _home_privacy_issues(self) -> list[str]:
        """HOME (base or any schedule profile) within one motor step of privacy_pose: the camera would rest where
        privacy parks it, i.e. the normal view and the privacy view are the same. Usually a pose saved for the
        wrong role; a warning, not an error (a camera may legitimately rest facing away)."""
        cfg = self.cfg
        if not cfg.privacy_pose:
            return []
        pa, pe = float(cfg.privacy_pose[0]), float(cfg.privacy_pose[1])
        homes = [("HOME", self.base_gf.home)] + [(f"HOME '{n}'", g.home) for n, g in self.profile_gfs.items()
                                                 if g.home is not None and g.home != self.base_gf.home]
        return [f"{label} {fmt(h)} coincide con privacy_pose {fmt((pa, pe))}: la vista normal seria la de privacidad"
                for label, h in homes
                if h is not None and abs(h[0] - pa) <= cfg.step_pan and abs(h[1] - pe) <= cfg.step_tilt]

    def _reset_search(self) -> None:
        self.search_since: float | None = None
        self.side_dir: str | None = None
        self.side_steps = 0
        self.wp_order: list | None = None
        self.wp_idx = 0
        self.arrive_t: float | None = None
        self.virtual_at: int | None = None
        self.patrol_steps = 0
        self.patrol_done = False
        self.hint: dict | None = None
        self.hold_t0: float | None = None
        self.dwell_s: float | None = None
        self.flow: str | None = None
        self.wp_dwells: list | None = None
        self.wp_flow: list | None = None      # raw flow order: [((name, pose), dwell), ...]

    # ------------------------------------------------------------------ inputs
    def _accepts(self, det: Detection) -> bool:
        spec = self.cfg.spec(det.label)
        if spec is None:
            return False
        return not (spec.identity_required and not spec.identity_match(det))

    def _good(self, det: Detection) -> bool:
        spec = self.cfg.spec(det.label)
        ms = self.cfg.min_score if spec is None or spec.min_score is None else spec.min_score
        ma = self.cfg.min_area if spec is None or spec.min_area is None else spec.min_area
        return det.score >= ms and det.area >= ma

    def set_silent(self, on: bool) -> bool:
        """Silent surveillance changes nothing in tracking (only the alert player's audio): just remember it."""
        on = bool(on)
        changed = on != self.silent
        self.silent = on
        return changed

    # ---- per-target values and the stationary filter
    def _eff(self, label: str | None, name: str):
        """Per-target pacing override (TargetSpec.<name>) or the camera-wide value."""
        spec = self.cfg.spec(label) if label else None
        v = getattr(spec, name, None) if spec is not None else None
        return getattr(self.cfg, name) if v is None else v

    def _filtered(self, label: str | None) -> TargetSpec | None:
        spec = self.cfg.spec(label) if label else None
        return spec if spec is not None and spec.stationary_ignore_s > 0 else None

    def track_state(self, obj_id: str, now: float, label: str | None = None) -> str:
        """Stationary-filter verdict of a track (unproven | moving | stopped); "" when the filter is not in use
        for it. Lazy (decided from the clock): a still object gets no Frigate updates."""
        d = self.pets.get(obj_id)
        label = label or (d.label if d is not None else None)
        spec = self._filtered(label)
        if spec is None or obj_id not in self.stat.tracks:
            return ""
        return self.stat.state(obj_id, now, spec)

    def _inert(self, d: Detection, now: float) -> str:
        """"" = a normal target | "ignore" = inert (clothes: never moved; or stopped + stationary_action=ignore) |
        "hold" = a track that moved and stopped: no follow moves but it still counts as present."""
        spec = self._filtered(d.label)
        if spec is None:
            return ""
        st = self.stat.state(d.obj_id, now, spec)
        if st == UNPROVEN:
            return "ignore"
        if st == STOPPED:
            return {"hold": "hold", "ignore": "ignore"}.get(spec.stationary_action, "")
        return ""

    def _eff_count(self, label: str, now: float) -> int:
        """Frigate's count of `label` minus the tracks the stationary filter makes inert (clothes are counted by
        Frigate as people too)."""
        c = self.counts.get(label, 0)
        if c <= 0 or self._filtered(label) is None:
            return c
        n = sum(1 for d in self.pets.values()
                if d.label == label and now - d.frame_time <= 600 and self._inert(d, now) == "ignore")
        return max(0, c - n)

    def _journal_track(self, det: Detection, now: float) -> None:
        if det.track_state and self._track_seen.get(det.obj_id) != det.track_state:
            self._track_seen[det.obj_id] = det.track_state
            self.track_events.append({"obj_id": det.obj_id, "label": det.label, "track_state": det.track_state,
                                      "t": round(now, 2), "box": [round(v, 3) for v in det.box]})
            if len(self.track_events) > 200:
                del self.track_events[:100]

    def drain_track_events(self) -> list[dict]:
        out, self.track_events = self.track_events, []
        return out

    def on_detection(self, det: Detection, now: float, moving: bool = False) -> None:
        """`moving`: the motor is executing a command, so this frame is no evidence for the stationary filter."""
        if not self._accepts(det):
            return
        good = self._good(det)
        fspec = self._filtered(det.label)
        if det.ended:
            self.pets.pop(det.obj_id, None)
            self.pet_last_update.pop(det.obj_id, None)
            self.vel.pop(det.obj_id, None)
            self.stat.forget(det.obj_id)
            self._track_seen.pop(det.obj_id, None)
            if good:
                self.last_box, self.last_box_t = det, now   # final box = where it left the view
            return
        if fspec is not None:
            usable = not (moving or self.motor_moving) and det.frame_time >= self.last_move_end + self._eff(det.label, "settle")
            det.track_state = self.stat.observe(det, now, fspec, self.pose, usable)
            self._journal_track(det, now)
        prev = self.pets.get(det.obj_id)
        vel = (0.0, 0.0)
        if prev is not None and det.frame_time > prev.frame_time and \
                prev.frame_time >= self.last_move_end + self._eff(det.label, "settle"):   # boxes before a move are not comparable
            dt = det.frame_time - prev.frame_time
            if 0.2 <= dt <= 3.0:
                vel = ((det.center[0] - prev.center[0]) / dt, (det.center[1] - prev.center[1]) / dt)
        self.vel[det.obj_id] = vel
        self.pets[det.obj_id] = det
        if fspec is not None and self._inert(det, now) == "ignore":
            return      # clothes-like track: stored (it may start moving), but it is no activity and no presence
        self.pet_last_update[det.obj_id] = now
        if good:
            self.last_vel = vel
            self._close_episode("refound", now)
            self.last_pet_seen = now
            if self.sightings == 0:
                self.episode_t0 = now
            self.sightings += 1
            self.last_box, self.last_box_t = det, now
            self.parked = False
            self.home_blocked_reason = None

    def on_count(self, label: str, count: int, now: float) -> None:
        self.counts[label] = count
        if label in self.cfg.labels and self._eff_count(label, now) > 0:
            self.last_pet_seen = now
            self.last_count_t = now

    def set_pose(self, pose: tuple, source: str = "read", at: float | None = None) -> None:
        self.pose = (float(pose[0]), float(pose[1]))
        self.pose_source = source
        if source == "read":
            self.uncertainty = 0.0
            self.pose_time = at if at is not None else __import__("time").time()

    def external_move(self, new_pose: tuple, now: float) -> bool:
        """The motor reports a pose we did not command (hand, Mi Home app, camera's own tracking/sleep).
        Adopt it, forget plans made from the old pose, return True if it looks like a repeating pattern
        (>= 3 in 10 min: probably the camera's own motion tracking or sleep/privacy position)."""
        self.set_pose(new_pose, "read", at=now)
        self.parked = False
        self.pending = (None, 0, 0.0, 0.0)
        self.at_limit.clear()
        self.wp_order, self.arrive_t, self.virtual_at = None, None, None
        self.ext_moves.append(now)
        while self.ext_moves and now - self.ext_moves[0] > 600:
            self.ext_moves.popleft()
        return len(self.ext_moves) >= 3

    def activity_age(self, now: float) -> float:
        """Seconds since any pet detection / count (boxes, counts, last good sighting)."""
        t = max(self.last_pet_seen or 0.0, self.last_box_t, self.last_count_t, *self.pet_last_update.values())
        return now - t if t else 1e9

    def note_probe(self, now: float) -> None:
        self.last_probe_t = now

    def needs_revalidation(self, now: float) -> bool:
        """Idle camera whose pose was last read long ago: worth one net-zero probe. v4: never with recent
        activity, never more often than probe_min_interval, and a parked camera only every probe_parked_s
        (a probe from the mechanical floor lands a few units above it; external moves are heard passively)."""
        cfg = self.cfg
        if not (self.pose is not None and self.pose_source in ("read", "estimated")
                and not self.pet_present(now) and not self.person_present()
                and now - self.pose_time > cfg.revalidate_s
                and now - self.last_move_end > cfg.cooldown + 2):
            return False
        if self.activity_age(now) < cfg.probe_quiet_s:
            return False
        if now - self.last_probe_t < cfg.probe_min_interval or now - self.pose_time < cfg.probe_min_interval:
            return False
        if self.parked and not self.home_drift() and now - self.pose_time < cfg.probe_parked_s:
            return False
        return True

    # ------------------------------------------------------------------ helpers
    def target_present(self, now: float) -> bool:
        if any(self._eff_count(lbl, now) > 0 for lbl in self.cfg.labels):
            return True
        return any(now - t <= self.cfg.presence_timeout for oid, t in self.pet_last_update.items()
                   if not (oid in self.pets and self._inert(self.pets[oid], now) == "ignore"))

    pet_present = target_present          # v2 name (kept for compatibility)

    def person_present(self) -> bool:
        if self.cfg.person_policy == "ignore":
            return False
        return any(self.counts.get(lbl, 0) > 0 for lbl in self.cfg.privacy_labels)

    def _fresh_pets(self, now: float) -> tuple[list[Detection], int]:
        """Usable boxes. A box is valid while Frigate still reports the object active: Frigate only
        emits an update when the box changes, so a resting dog is silent for up to a minute. Such a
        box is trusted (up to 5 min) as long as the count says the pet is there and the camera has
        not moved since the box was taken."""
        fresh, waiting = [], 0
        counted = any(self._eff_count(lbl, now) > 0 for lbl in self.cfg.labels)
        for d in self.pets.values():
            if not self._good(d):
                continue
            if self._inert(d, now):
                continue            # stationary filter: clothes-like / stopped track is never a box to follow
            age = now - d.frame_time
            after_move = d.frame_time >= self.last_move_end + self._eff(d.label, "settle")
            if not after_move:
                waiting += 1
                continue
            if age > self.cfg.stale_after and not (counted and age <= 300):
                continue
            fresh.append(d)
        return fresh, waiting

    fresh_targets = _fresh_pets

    def _rank(self, d: Detection) -> tuple:
        spec = self.cfg.spec(d.label)
        if spec is None:
            return (0, 0)
        return (spec.priority, 1 if spec.identity_match(d) else 0)

    def _choose(self, fresh: list[Detection]) -> Detection:
        """Multi-target policy: highest priority (then identified sub_label) wins; within that group
        keep the current target, else tiebreak (size_score = v2 behaviour, or most recent frame)."""
        top = max(self._rank(d) for d in fresh)
        group = [d for d in fresh if self._rank(d) == top]
        for d in group:
            if d.obj_id == self.target_id:
                return d
        if self.cfg.tiebreak == "recent":
            best = max(group, key=lambda d: (d.frame_time, d.score * (d.area ** 0.5)))
        else:
            best = max(group, key=lambda d: (d.score * (d.area ** 0.5), d.frame_time))
        self.target_id = best.obj_id
        return best

    def _pan_for(self, dx: float) -> str:
        return "left" if (dx < 0) != self.cfg.image_pan_inverted else "right"

    def _tilt_for(self, dy: float) -> str:
        return "up" if (dy < 0) != self.cfg.image_tilt_inverted else "down"

    def _wanted(self, det: Detection, now: float) -> tuple[str | None, str, int]:
        cfg = self.cfg
        cx, cy = det.center
        spec = cfg.spec(det.label)
        head_clipped = False
        if spec is not None and spec.aim == "head":
            # face seeking (pan/tilt only): aim at the head region, not at the middle of the body
            cy = det.box[1] + spec.head_fraction * (det.box[3] - det.box[1])
            head_clipped = det.box[1] <= cfg.edge_margin and (det.box[3] - det.box[1]) >= 0.2
        dx, dy = cx - 0.5, cy - 0.5
        vx, vy = self.vel.get(det.obj_id, (0.0, 0.0))
        px = dx + _clip(vx * cfg.lead_s, cfg.lead_cap)       # where the pet will be in ~lead_s
        py = dy + _clip(vy * cfg.lead_s, cfg.lead_cap)
        recent = now - self.last_dir_time < cfg.reverse_window
        opposite = {"left": "right", "right": "left", "up": "down", "down": "up"}

        if head_clipped and cfg.tilt:
            # the top of the box is cut by the frame: the head may be out of view -> ask for a tilt toward it
            # (still subject to deadzone reversal, confirmation, cooldown, rate limit and geofence)
            py = min(py, -(cfg.deadzone_y + 0.01)) if not self.cfg.image_tilt_inverted else max(py, cfg.deadzone_y + 0.01)
        pan_dir = self._pan_for(px) if px != 0 else None
        dz_x = cfg.reverse_deadzone_x if (recent and pan_dir and opposite[pan_dir] == self.last_dir) else cfg.deadzone_x
        tilt_dir = self._tilt_for(py) if py != 0 else None
        dz_y = cfg.reverse_deadzone_y if (recent and tilt_dir and opposite[tilt_dir] == self.last_dir) else cfg.deadzone_y

        excess_x = abs(px) - dz_x
        excess_y = (abs(py) - dz_y) if cfg.tilt else -1
        if excess_x <= 0 and excess_y <= 0:
            return None, f"{cfg.target_noun} centrado (dx={dx:+.2f}, dy={dy:+.2f})", 1
        lead = f", v={vx:+.2f}/s" if abs(vx) > 0.02 else ""
        if excess_x >= excess_y:
            n = 2 if abs(px) > self._eff(det.label, "double_step_x") else 1
            return pan_dir, f"dx={dx:+.2f}{lead} supera deadzone {dz_x:.2f}", n
        return tilt_dir, f"dy={dy:+.2f} supera deadzone {dz_y:.2f}", 1

    def _gate_move(self, direction: str, steps: int, why: str, target, mode: str, now: float,
                   scale: float = 1.0) -> Decision:
        """Cooldown, rate limit, mechanical stops, pose certainty and geofence for 1-2 steps.
        The geofence is checked for the label being followed (zones may be restricted per label); a
        search step uses the label of the last box seen."""
        cfg = self.cfg
        src = target if target is not None else self.last_box
        label = src.label if src is not None else None
        blocked = lambda r, **kw: Decision("none", f"{why}; {r}", direction=direction, target=target,  # noqa: E731
                                            blocked=True, state=self.state, **kw)
        cooldown, max_mpm = self._eff(label, "cooldown"), self._eff(label, "max_moves_per_min")
        if now - self.last_move_end < cooldown:
            return blocked("cooldown")
        room = max_mpm - len(self.move_times)
        if room <= 0:
            return blocked(f"limite {max_mpm} mov/min")
        steps = min(steps, room)
        if direction in self.at_limit:
            return blocked(f"tope mecanico en '{direction}'")
        if self.pose is None:
            if mode == "live":
                return Decision("probe", "pose desconocida: leer antes de mover", target=target, state=self.state)
            return blocked("pose desconocida")
        if mode == "live" and (self.uncertainty > cfg.max_uncertainty or self.pose_source not in ("read", "estimated")):
            return Decision("probe", f"pose {self.pose_source} (+-{self.uncertainty:.1f}u): leer antes de mover",
                            target=target, state=self.state)
        p, n, gwhy = self.pose, 0, ""
        for _ in range(steps):
            dest = apply_step(p, direction, cfg.step_pan, cfg.step_tilt * (scale if direction in ("up", "down") else 1.0),
                              cfg.left_increases_angle, cfg.up_increases_elevation)
            ok, gwhy = self.gf.check_track_move(p, dest, margin=cfg.pose_margin + self.uncertainty, label=label)
            if not ok:
                if n == 0:
                    return blocked(f"geocerca: {gwhy}", dest=dest)
                break
            p, n = dest, n + 1
        return Decision("move", f"{why}; {gwhy}", direction=direction, target=target, dest=p, steps=n,
                        state=self.state, scale=scale if direction in ("up", "down") else 1.0)

    # ------------------------------------------------------------------ decision
    def _profile_gf(self, p: dict, map_dir) -> Geofence:
        g = p.get("geofence")
        if g == "off":     # no restriction: the whole pan/tilt range is trackable
            raw = {"track": [{"angle": [0, 101], "elevation": [0, 101]}]}
        elif isinstance(g, dict):
            raw = g
        else:
            raw = dict(self.cfg.geofence)
        raw = dict(raw)
        if p.get("home"):
            raw["home"] = list(p["home"])
        return from_config(raw, map_dir=map_dir, camera=self.cfg.name)

    def _profile_for(self, now: float) -> str:
        t = _dt.datetime.fromtimestamp(now).strftime("%H:%M")
        for p in self.cfg.schedule or []:
            a, b = p["from"], p["to"]
            if (a <= t < b) if a < b else (t >= a or t < b):
                return p["name"]
        return "base"

    def apply_schedule(self, now: float) -> str | None:
        """Switch geofence/HOME when the active schedule profile changes; returns the new name or None."""
        if not self.cfg.schedule:
            return None
        name = self._profile_for(now)
        if name == self.profile:
            return None
        self.gf = self.profile_gfs.get(name, self.base_gf)
        self.profile = name
        self.parked = False                                  # the new HOME may be elsewhere: go there now,
        self.home_blocked_reason = None                      # without waiting for `home_after` of idle time
        self.last_pet_seen = now - self.cfg.home_after - 1
        return name

    def decide(self, now: float, mode: str) -> Decision:
        cfg = self.cfg
        self.apply_schedule(now)
        if mode == "off":
            return Decision("none", "modo off", state=self.state)
        if mode == "privacy":
            # privacy walks the camera to privacy_pose: it is no longer parked at HOME, so leaving privacy for a
            # moving mode must walk HOME again (a stale `parked` kept it at the privacy pose, reported as HOME)
            self.parked = False
            self.home_blocked_reason = None
            return self._privacy_decision()
        while self.move_times and now - self.move_times[0] > 60:
            self.move_times.popleft()
        if self.last_pet_seen is None:   # start the HOME timer at the first evaluation
            self.last_pet_seen = now
        if any(self._eff_count(lbl, now) > 0 for lbl in cfg.labels):
            self.last_pet_seen = now

        out = self._outside_track(now, mode)
        if out is not None:
            return out
        fresh, waiting = self._fresh_pets(now)
        if not fresh:
            self.pending = (None, 0, 0.0, 0.0)
            if self.pet_present(now):
                why = "esperando deteccion posterior al movimiento" if waiting else \
                    f"{cfg.target_noun} presente sin caja fresca"
                return Decision("none", why, state=self.state)
            return self._decide_lost(now, mode)

        # ---- SEGUIR
        self.state = "SEGUIR"
        if self.sightings >= 3 and now - self.episode_t0 >= cfg.min_episode_s:   # a stray detection must not start a search
            self.episode = True
        self._reset_search()
        target = self._choose(fresh)
        direction, why, steps = self._wanted(target, now)
        if direction is None:
            self.pending = (None, 0, 0.0, 0.0)
            return Decision("none", why, target=target, state=self.state)

        pdir, count, first_t, last_frame = self.pending
        if pdir == direction:
            if target.frame_time > last_frame:
                count += 1
                last_frame = target.frame_time
        else:
            pdir, count, first_t, last_frame = direction, 1, now, target.frame_time
        self.pending = (pdir, count, first_t, last_frame)
        # confirmed by N distinct updates, or by a resting box that keeps asking for the same move
        need = self._eff(target.label, "confirm_updates")
        if count < need and now - first_t < cfg.confirm_hold:
            return Decision("none", f"{why}; confirmando {count}/{need}", direction=direction,
                            target=target, state=self.state)
        scale = 1.0
        if direction in ("up", "down") and cfg.tilt_edge_scale < 1.0:
            # the box touches the frame border the camera is tilting toward: a full step overshoots it
            y1, y2 = target.box[1], target.box[3]
            if (direction == self._tilt_for(-1) and y1 <= cfg.edge_margin) or \
                    (direction == self._tilt_for(1) and y2 >= 1 - cfg.edge_margin):
                scale, steps = cfg.tilt_edge_scale, 1
        return self._gate_move(direction, steps, why, target, mode, now, scale=scale)

    # ------------------------------------------------------------------ pose outside every track box (v4)
    def recover_plan(self, pose) -> list[str] | None:
        """Single steps that bring `pose` back inside the nearest track box; None if a step would ENTER a
        forbidden zone (leaving one is allowed) or the box is not reached within recover_max_steps."""
        cfg = self.cfg
        if not self.gf.track:
            return None
        box = min(self.gf.track, key=lambda b: b.distance(pose))
        plan, p = [], pose
        for _ in range(cfg.recover_max_steps):
            if self.gf.in_track(p):
                return plan
            ga = box.a0 - p[0] if p[0] < box.a0 else (box.a1 - p[0] if p[0] > box.a1 else 0.0)
            ge = box.e0 - p[1] if p[1] < box.e0 else (box.e1 - p[1] if p[1] > box.e1 else 0.0)
            if abs(ga) / cfg.step_pan >= abs(ge) / cfg.step_tilt:
                d = ("left" if cfg.left_increases_angle else "right") if ga > 0 else \
                    ("right" if cfg.left_increases_angle else "left")
            else:
                d = ("up" if cfg.up_increases_elevation else "down") if ge > 0 else \
                    ("down" if cfg.up_increases_elevation else "up")
            nxt = apply_step(p, d, cfg.step_pan, cfg.step_tilt, cfg.left_increases_angle, cfg.up_increases_elevation)
            if not self.gf.check_home_step(p, nxt, 0.0)[0]:
                return None
            plan.append(d)
            p = nxt
        return plan if self.gf.in_track(p) else None

    def _outside_track(self, now: float, mode: str) -> Decision | None:
        cfg = self.cfg
        if cfg.outside_track == "off" or self.pose is None or not self.gf.track or \
                self.pose_source not in ("read", "estimated"):
            return None
        if self.gf.in_track(self.pose) or self.gf.track_distance(self.pose) <= cfg.outside_tol:
            self.recover_steps, self.outside_alerted = 0, False
            return None
        if self.gf.home is not None and abs(self.pose[0] - self.gf.home[0]) <= cfg.step_pan / 2 and \
                abs(self.pose[1] - self.gf.home[1]) <= cfg.step_tilt / 2:
            return None      # parked at a HOME that lies outside the track boxes: HOME logic owns that case
        self.state = "RECUPERAR"
        reason = f"pose_outside_track: {fmt(self.pose)} fuera de toda zona 'track'"
        first = not self.outside_alerted
        self.outside_alerted = True
        if mode != "live":
            return Decision("none", reason + " (dry_run no mueve)", blocked=True, state=self.state)
        if cfg.outside_track == "pause" or self.recover_steps >= cfg.recover_max_steps:
            return Decision("none", reason + "; camara en pausa", blocked=True, state=self.state,
                            alert="pose_outside_track" if first else None, pause=True)
        if now - self.last_move_end < cfg.cooldown:
            return Decision("none", reason + "; cooldown", blocked=True, state=self.state)
        if len(self.move_times) >= cfg.max_moves_per_min:
            return Decision("none", reason + f"; limite {cfg.max_moves_per_min} mov/min", blocked=True, state=self.state)
        plan = self.recover_plan(self.pose)
        dest = self.pose
        for d in plan or []:
            dest = apply_step(dest, d, cfg.step_pan, cfg.step_tilt, cfg.left_increases_angle, cfg.up_increases_elevation)
        if not plan:
            return Decision("none", reason + "; sin ruta segura de vuelta", blocked=True, state=self.state,
                            alert="pose_outside_track" if first else None, pause=True)
        return Decision("recover", reason + f" -> {fmt(dest)} ({len(plan)} pasos)", direction=plan[0], plan=plan,
                        dest=dest, state=self.state, alert="pose_outside_track" if first else None)

    # ------------------------------------------------------------------ lost: BUSCAR / PATRULLA / HOME
    def _dir_of_edge(self, edge: str) -> str:
        return {"left": self._pan_for(-1), "right": self._pan_for(1),
                "top": self._tilt_for(-1), "bottom": self._tilt_for(1)}[edge]

    def _exit_edge(self, now: float) -> tuple[str | None, str]:
        """(edge, source): frame border through which the pet left. source = box (last box touched it),
        centre (it was off-centre), velocity (last measured box velocity) or none."""
        b, cfg = self.last_box, self.cfg
        if b is None or now - self.last_box_t > cfg.side_window + 30:
            return None, "none"
        x1, y1, x2, y2 = b.box
        cx, cy = b.center
        m = cfg.edge_margin
        cands = []
        if x1 <= m:
            cands.append((0.5 - cx, "left"))
        if x2 >= 1 - m:
            cands.append((cx - 0.5, "right"))
        if cfg.tilt and y1 <= m:
            cands.append((0.5 - cy, "top"))
        if cfg.tilt and y2 >= 1 - m:
            cands.append((cy - 0.5, "bottom"))
        if cands:
            return max(cands)[1], "box"
        if abs(cx - 0.5) > 0.2:
            return ("left" if cx < 0.5 else "right"), "centre"
        if cfg.tilt and abs(cy - 0.5) > 0.25:
            return ("top" if cy < 0.5 else "bottom"), "centre"
        vx, vy = self.last_vel
        if max(abs(vx), abs(vy)) > 0.05:
            if abs(vx) >= abs(vy):
                return ("left" if vx < 0 else "right"), "velocity"
            if cfg.tilt:
                return ("top" if vy < 0 else "bottom"), "velocity"
        return None, "none"

    def _exit_dir(self, now: float) -> str | None:
        """Motor direction toward the border the pet left through (v3 API)."""
        edge, src = self._exit_edge(now)
        if edge is None or src == "velocity":
            return None       # v3 never searched on a velocity guess; hints may use it
        return self._dir_of_edge(edge)

    # ------------------------------------------------------------------ exit hints + episode metrics (v4)
    def zone_key(self, pose) -> str:
        """Stable, house-independent label of a pose: HOME / waypoint name within one step / 10-unit bucket."""
        if pose is None:
            return "?"
        cfg = self.cfg
        near = lambda q: abs(pose[0] - q[0]) <= cfg.step_pan / 2 + 0.5 and abs(pose[1] - q[1]) <= cfg.step_tilt / 2 + 0.5  # noqa: E731
        if self.gf.home is not None and near(self.gf.home):
            return "home"
        for name, wp in self.waypoints:
            if near(wp):
                return name
        return f"a{int(pose[0] // 10) * 10}e{int(pose[1] // 10) * 10}"

    def in_terrace(self, pose) -> bool:
        return pose is not None and self.cfg.terrace_max_pan is not None and pose[0] <= self.cfg.terrace_max_pan + 0.5

    def _wp_pose(self, name: str):
        return next((p for n, p in self.waypoints if n == name), None)

    def _flow_edge(self, edge: str | None, src: str) -> str | None:
        """v5 virtual exit edge: 'a' = lost while looking at the outer sector, 'door' = left the interior view through
        the door. Door rule: the last box touched / was centred at the bottom border, or it sat in the lower part of the
        frame (door_lower_frac) moving down. Deterministic, from the last box + velocity only."""
        cfg, b = self.cfg, self.last_box
        if not cfg.door_waypoint or not cfg.terrace_waypoint or self.pose is None:
            return None
        if self.in_terrace(self.pose):
            return "a"
        if b is None:
            return None
        cx, cy = b.center
        if edge == "bottom" and src in ("box", "centre"):
            return "door"
        if b.box[3] >= 1 - cfg.edge_margin:
            return "door"
        if cy >= cfg.door_lower_frac and self.last_vel[1] >= cfg.door_vy_min:
            return "door"
        return None

    def _toward_door_edge(self) -> str | None:
        """Frame border toward the door when the camera looks at the outer sector (door has a larger pan)."""
        door = self._wp_pose(self.cfg.door_waypoint)
        if door is None or self.pose is None:
            return None
        inc = door[0] > self.pose[0]
        left = inc == self.cfg.left_increases_angle     # motor 'left' increases the angle
        return "left" if left != self.cfg.image_pan_inverted else "right"

    def _aliased_away(self, name: str) -> bool:
        for g in self.cfg.view_aliases:
            if name in g["names"] and name != g.get("keep"):
                return True
        return False

    def _flow_order(self, flow: str, edge: str | None) -> list:
        cfg = self.cfg
        door = (cfg.door_waypoint, self._wp_pose(cfg.door_waypoint))
        terr = (cfg.terrace_waypoint, self._wp_pose(cfg.terrace_waypoint))
        back = (door, max(60.0, cfg.door_return_wait_s))
        if flow == "door":
            return [(door, cfg.door_dwell_s), (terr, cfg.terrace_dwell_s), back]
        if edge is not None and edge == self._toward_door_edge():
            return [back]                    # lost looking toward the door: go back to it, wait, HOME
        return [(terr, cfg.terrace_dwell_s), back]

    def find_hint(self, edge: str | None, pose) -> dict | None:
        if edge is None or pose is None:
            return None
        best = None
        for h in self.cfg.exit_hints:
            if h["edge"] not in (edge, "any"):
                continue
            if h.get("waypoint") and h["waypoint"] not in [n for n, _ in self.waypoints]:
                continue      # target waypoint was dropped by the geofence check
            if h.get("flow") and not {self.cfg.door_waypoint, self.cfg.terrace_waypoint} <= {n for n, _ in self.waypoints}:
                continue
            fr = h.get("from")
            if fr:
                a0, a1 = fr.get("angle", [0, 101]); e0, e1 = fr.get("elevation", [0, 101])  # noqa: E702
                if not (a0 <= pose[0] <= a1 and e0 <= pose[1] <= e1):
                    continue
            score = (h["edge"] == edge, bool(fr))
            if best is None or score > best[0]:
                best = (score, h)
        return best[1] if best else None

    def _open_episode(self, now: float, edge, src, side_dir) -> None:
        """A lost pet starts a search episode: remember how/where it left (for hints + metrics)."""
        self.ep_seq += 1
        b = self.last_box
        cx, cy = b.center if b else (None, None)
        self.ep = {"ep": self.ep_seq, "t_loss": round(self.last_pet_seen or now, 2), "t_open": round(now, 2),
                   "edge": edge, "edge_src": src,
                   "cx": round(cx, 3) if cx is not None else None, "cy": round(cy, 3) if cy is not None else None,
                   "vel": [round(v, 3) for v in self.last_vel],
                   "loss_pose": list(self.pose) if self.pose else None,
                   "loss_zone": self.zone_key(self.pose), "hint": None, "hint_kind": None,
                   "flow": None, "vedge": None, "hold_unseen": None,
                   "steps": 0, "tilt_steps": 0, "search_steps": 0, "search_tilt_steps": 0, "patrol_steps": 0,
                   "_step_ends": []}

    def _close_episode(self, outcome: str, now: float) -> None:
        ep = self.ep
        if ep is None:
            return
        self.ep = None
        if outcome == "refound" and now - ep["t_open"] < 0:
            return
        ends = ep.pop("_step_ends")
        useful_tilt = sum(1 for t, d, st in ends if d in ("up", "down") and st == "BUSCAR"
                          and outcome == "refound" and 0 <= now - t <= self.cfg.useful_window_s)
        ep["useless_tilt_steps"] = max(0, ep["search_tilt_steps"] - useful_tilt)
        rec = {**ep, "outcome": outcome, "t_found": round(now, 2),
               "dt_found": round(now - ep["t_loss"], 1) if outcome == "refound" else None,
               "found_pose": list(self.pose) if self.pose else None,
               "found_zone": self.zone_key(self.pose) if outcome == "refound" else None,
               "door_found": bool(outcome == "refound" and self.cfg.door_waypoint
                                  and self.zone_key(self.pose) == self.cfg.door_waypoint),
               "terrace_found": bool(outcome == "refound" and (self.in_terrace(self.pose) or (
                   self.cfg.terrace_waypoint and self.zone_key(self.pose) == self.cfg.terrace_waypoint))),
               "learn_key": f"{ep['edge']}|{ep['loss_zone']}"}
        self.events.append(rec)

    def drain_events(self) -> list[dict]:
        out, self.events = self.events, []
        return out

    def _decide_lost(self, now: float, mode: str) -> Decision:
        cfg = self.cfg
        idle = now - (self.last_pet_seen if self.last_pet_seen is not None else now)
        if not self.episode and self.sightings >= 3 and self.last_box_t - self.episode_t0 >= cfg.min_episode_s:
            self.episode = True
        if self.episode and idle > 900:
            self.end_episode()
        if self.person_present():
            # privacy: with a person in view nothing is searched or followed; parking is still allowed
            if not (cfg.home_when_person and idle > cfg.home_after and self._home_needed()):
                return Decision("none", f"persona sin {cfg.target_noun}: no se mueve ni sigue", state=self.state)
        elif cfg.unseen_hold_s > 0 and idle > cfg.unseen_hold_s and (self.episode or self.census_active(now)):
            # v5: nothing seen for a long time after the loss: park at HOME (looking at the door) instead of
            # patrolling in a loop; a new detection re-arms the search
            self.state = "HOME"
            if self.ep is not None and self.ep.get("hold_unseen") is None:
                self.ep["hold_unseen"] = True
        elif self.episode or self.census_active(now):
            if (not self.episode and self.patrol_done and not self._home_needed()
                    and now - self.last_patrol_start >= cfg.patrol_min_interval):
                self._reset_search()   # census: next patrol round (never faster than patrol_min_interval)
            d = self._search(now, mode, idle)
            if d is not None:
                return d
        else:
            self.state = "HOME"
        return self._home_decision(now, mode, idle)

    def _search(self, now: float, mode: str, idle: float) -> Decision | None:
        cfg = self.cfg
        if idle < cfg.search_grace:
            self.state = "BUSCAR"
            return Decision("none", f"BUSCAR: {cfg.target_noun} perdido hace {idle:.0f}s, espero", state=self.state)
        if self.search_since is None:
            self.search_since = now
            edge, src = self._exit_edge(now)
            self.side_dir = self._exit_dir(now)
            self._open_episode(now, edge, src, self.side_dir)
            vedge = self._flow_edge(edge, src) if self.ep is not None else None
            self.hint = self.find_hint(vedge, self.pose) if vedge else None
            if self.hint is None or not self.hint.get("flow"):
                self.hint = self.find_hint(edge, self.pose) if self.ep is not None else None
            if self.ep is not None:
                self.ep["vedge"] = vedge
            if self.hint is not None:
                if self.hint.get("flow"):
                    self.side_dir, self.flow = None, self.hint["flow"]
                    self.wp_flow = self._flow_order(self.flow, edge)
                    self.wp_dwells = [d for _, d in self.wp_flow]
                    self.ep["hint"], self.ep["hint_kind"], self.ep["flow"] = f"flow:{self.flow}", "flow", self.flow
                    self.dwell_s = None
                elif self.hint.get("waypoint"):
                    self.side_dir = None           # go straight to the waypoint: no side steps
                    self.ep["hint"], self.ep["hint_kind"] = self.hint["waypoint"], "waypoint"
                else:
                    self.side_dir = self._dir_of_edge(edge) if edge else None
                    self.ep["hint"], self.ep["hint_kind"] = "hold", "hold"
                if not self.flow:
                    self.dwell_s = float(self.hint.get("dwell_s") or cfg.hint_dwell_s) \
                        if idle <= cfg.hint_recent_s else cfg.patrol_dwell
        side_max = cfg.side_max_steps
        if self.hint is not None and self.hint.get("hold"):
            side_max = int(self.hint.get("steps", 1))
        # 1) toward the side where it left the frame (hold hints: their own step budget)
        if self.side_dir and self.side_steps < side_max and idle <= cfg.side_window:
            self.state = "BUSCAR"
            if self.side_steps and now - self.last_move_end < cfg.cooldown + cfg.settle:
                return Decision("none", "BUSCAR: esperando tras el paso lateral", state=self.state)
            vert = self.side_dir in ("up", "down")
            d = self._gate_move(self.side_dir, 1, f"BUSCAR lado '{self.side_dir}' (salio por ese borde)",
                                None, mode, now, scale=cfg.tilt_edge_scale if vert else 1.0)
            if d.action == "move":
                self.side_steps += 1
                return d
            if d.action == "probe" or "cooldown" in d.reason or "mov/min" in d.reason:
                return d
            self.side_steps = side_max   # geofence/limit: give up this side, go to the patrol
        if self.side_dir and self.side_steps and now - self.last_move_end < cfg.cooldown + cfg.settle and \
                idle <= cfg.side_window:
            return Decision("none", "BUSCAR: esperando tras el paso lateral", state="BUSCAR")
        # 1b) hold hint: stay at the exit and look for hint_dwell_s, then HOME (or the patrol)
        if self.hint is not None and self.hint.get("hold"):
            self.state = "BUSCAR"
            if self.hold_t0 is None:
                self.hold_t0 = max(now, self.last_move_end + cfg.settle)
            left = (self.dwell_s or cfg.patrol_dwell) - (now - self.hold_t0)
            if left > 0:
                return Decision("none", f"BUSCAR: mirando la salida '{self.ep['edge'] if self.ep else '?'}' ({left:.0f}s)",
                                state=self.state)
            if self.hint.get("after", "patrol") == "home":
                self.patrol_done = True
                return None
        # 2) waypoints
        if not self.waypoints or self.patrol_done:
            return None
        min_interval = cfg.hint_min_interval if (self.hint is not None and self.hint.get("waypoint")) \
            else cfg.patrol_min_interval
        if self.flow:
            min_interval = 0.0 if self.flow == "a" else cfg.hint_min_interval
        if self.wp_order is None and now - self.last_patrol_start < min_interval:
            self.patrol_done = True      # patrolled very recently: only the side search, then HOME
            return None
        self.state = "PATRULLA"
        if self.pose is None or (mode == "live" and (self.uncertainty > cfg.max_uncertainty or
                                                     self.pose_source not in ("read", "estimated"))):
            if mode == "live":
                return Decision("probe", "PATRULLA: leer pose antes de recorrer puntos", state=self.state)
            return Decision("none", "PATRULLA pendiente: pose desconocida", state=self.state)
        if self.wp_order is None and self.flow:
            # rebuild from the raw flow order: wp_dwells holds only the dwell times (floats)
            self.wp_order = [(n, p) for (n, p), _ in (self.wp_flow or [])]
            self.wp_idx, self.arrive_t = 0, None
            self.last_patrol_start = now
        elif self.wp_order is None:
            rest, order, cur = [w for w in self.waypoints if not self._aliased_away(w[0])], [], self.pose
            first = None
            if self.hint is not None and self.hint.get("waypoint"):
                first = next((w for w in rest if w[0] == self.hint["waypoint"]), None)
            if first is not None:     # hint waypoint first, then nearest-first from there
                rest.remove(first)
                order.append(first)
                cur = first[1]
            while rest:   # nearest-first tour
                nxt = min(rest, key=lambda w: abs(w[1][0] - cur[0]) / cfg.step_pan + abs(w[1][1] - cur[1]) / cfg.step_tilt)
                rest.remove(nxt)
                order.append(nxt)
                cur = nxt[1]
            self.wp_order, self.wp_idx, self.arrive_t = order, 0, None
            self.last_patrol_start = now
        while self.wp_idx < len(self.wp_order):
            name, wp = self.wp_order[self.wp_idx]
            near = abs(self.pose[0] - wp[0]) <= cfg.step_pan / 2 + 0.5 and abs(self.pose[1] - wp[1]) <= cfg.step_tilt / 2 + 0.5
            if near or self.virtual_at == self.wp_idx:
                if self.arrive_t is None:
                    self.arrive_t = max(now, self.last_move_end + cfg.settle)
                dwell = cfg.patrol_dwell
                if self.wp_dwells:
                    dwell = self.wp_dwells[self.wp_idx]
                elif self.hint is not None and self.hint.get("waypoint") == name and self.wp_idx == 0 and self.dwell_s:
                    dwell = self.dwell_s
                left = dwell - (now - self.arrive_t)
                if left > 0:
                    return Decision("none", f"PATRULLA: mirando '{name}' {fmt(wp)} ({left:.0f}s)", state=self.state)
                self.wp_idx += 1
                self.arrive_t, self.virtual_at = None, None
                continue
            if self.patrol_steps >= cfg.patrol_max_steps:
                self.patrol_done = True
                return None
            plan, why = self.gf.plan_walk(self.pose, wp, cfg.step_pan, cfg.step_tilt,
                                          left_increases_angle=cfg.left_increases_angle,
                                          up_increases_elevation=cfg.up_increases_elevation,
                                          margin=cfg.pose_margin + self.uncertainty, mode="track")
            if plan is None:      # unreachable inside the geofence: skip this point
                self.wp_idx += 1
                continue
            if not plan:          # within tolerance of the point by plan arithmetic
                self.virtual_at = self.wp_idx
                continue
            self.parked = False   # leaving HOME on a patrol: HOME must be walked again afterwards
            return Decision("goto", f"PATRULLA -> '{name}' {fmt(wp)} ({len(plan)} pasos)", direction=plan[0],
                            plan=plan, dest=wp, state=self.state)
        self.patrol_done = True
        return None

    def census_active(self, now: float) -> bool:
        return now < self.census_until

    def end_episode(self) -> None:
        self.episode, self.sightings = False, 0
        self._close_episode("lost", self.last_move_end or self.last_pet_seen or 0.0)

    def note_patrol_steps(self, n: int = 1) -> None:
        self.patrol_steps += n

    def home_tol(self) -> tuple[float, float]:
        cfg = self.cfg
        return (cfg.step_pan / 2 if cfg.home_tol_pan is None else cfg.home_tol_pan,
                cfg.step_tilt / 2 if cfg.home_tol_tilt is None else cfg.home_tol_tilt)

    def home_drift(self) -> bool:
        """Parked, but the pose we READ is outside the configured home_tol (only when home_tol_* is set)."""
        cfg = self.cfg
        if self.gf.home is None or self.pose is None or self.pose_source != "read" or \
                (cfg.home_tol_pan is None and cfg.home_tol_tilt is None):
            return False
        ta, te = self.home_tol()
        return abs(self.pose[0] - self.gf.home[0]) > ta or abs(self.pose[1] - self.gf.home[1]) > te

    def plan_home(self, pose, margin: float | None = None) -> tuple[list | None, str]:
        """Steps to HOME honouring home_tol_*. When HOME sits on the mechanical floor and the camera is still
        above it by more than home_tol_tilt (a tilt step cannot be shortened), one more 'down' lands on the stop."""
        cfg = self.cfg
        ta, te = self.home_tol()
        plan, why = self.gf.plan_home(pose, cfg.step_pan, cfg.step_tilt,
                                      left_increases_angle=cfg.left_increases_angle,
                                      up_increases_elevation=cfg.up_increases_elevation,
                                      margin=self.uncertainty if margin is None else margin,
                                      tol_pan=ta, tol_tilt=te)
        if plan == [] and cfg.home_tol_tilt is not None and self.gf.home is not None and \
                self.gf.home[1] <= self.gf.limits.e0 + 0.5 and pose[1] - self.gf.home[1] > te:
            down = "down" if cfg.up_increases_elevation else "up"
            nxt = apply_step(pose, down, cfg.step_pan, cfg.step_tilt, cfg.left_increases_angle,
                             cfg.up_increases_elevation)
            if self.gf.check_home_step(pose, nxt, 0.0)[0]:
                return [down], "ultimo paso hasta el tope mecanico"
        return plan, why

    def privacy_plan(self, pose) -> tuple[list | None, str]:
        cfg = self.cfg
        return self.gf.plan_walk(pose, tuple(cfg.privacy_pose), cfg.step_pan, cfg.step_tilt,
                                 left_increases_angle=cfg.left_increases_angle,
                                 up_increases_elevation=cfg.up_increases_elevation,
                                 margin=self.uncertainty, mode="home")

    def _privacy_decision(self) -> Decision:
        """mode=privacy: walk to privacy_pose once, then do nothing (no tracking, search, patrol or probes)."""
        cfg = self.cfg
        if not cfg.privacy_pose:
            return Decision("none", "privacidad: sin privacy_pose configurada (no se mueve)", state="PRIVACY")
        if self.pose is None or self.pose_source not in ("read", "estimated"):
            if getattr(self, "_privacy_probed", False):
                return Decision("none", "privacidad: pose desconocida, no se insiste", state="PRIVACY")
            self._privacy_probed = True
            return Decision("probe", "privacidad: leer pose una vez", state="PRIVACY")
        plan, why = self.privacy_plan(self.pose)
        self.state = "PRIVACY"
        if plan is None:
            return Decision("none", f"privacidad bloqueada: {why}", blocked=True, state=self.state)
        if not plan:
            return Decision("none", "en pose de privacidad", state=self.state)
        return Decision("privacy", f"-> pose de privacidad {fmt(tuple(cfg.privacy_pose))}", direction=plan[0],
                        plan=plan, dest=tuple(cfg.privacy_pose), state=self.state)

    def _home_decision(self, now: float, mode: str, idle: float) -> Decision:
        cfg = self.cfg
        if self.parked and self.home_drift():
            self.parked = False        # pose read after a probe/external move is off HOME by more than home_tol
        due = idle > cfg.home_after or ((self.episode or self.census_active(now)) and self.patrol_done)
        if not (self._home_needed() and due and now - self.last_move_end > cfg.cooldown):
            if not self._home_needed():
                self.end_episode()
                if not self.parked and self.gf.home is not None and not self.pet_present(now):
                    self.parked = True
                self.state = "HOME"
            return Decision("none", f"sin {cfg.target_noun}", state=self.state)
        if self.home_blocked_reason:
            return Decision("none", f"HOME bloqueada: {self.home_blocked_reason}", state=self.state)
        if self.pose is None or self.uncertainty > cfg.max_uncertainty or \
                (mode == "live" and self.pose_source not in ("read", "estimated")):
            if mode != "live":
                return Decision("none", "HOME pendiente: pose desconocida (dry_run no mueve)", state=self.state)
            return Decision("probe", "leer pose antes de volver a HOME", state=self.state)
        plan, why = self.plan_home(self.pose)
        if plan is None:
            self.home_blocked_reason = why
            return Decision("none", f"HOME bloqueada: {why}", blocked=True, state=self.state)
        if not plan:
            self.parked, self.state = True, "HOME"
            self.end_episode()
            return Decision("none", "ya en HOME", state=self.state)
        self.state = "HOME"
        return Decision("home", f"{idle:.0f}s sin {cfg.target_noun} -> HOME {fmt(self.gf.home)}",
                        direction=plan[0], plan=plan, dest=self.gf.home, state=self.state)

    def _home_needed(self) -> bool:
        if self.gf.home is None:
            return False
        if self.parked and not self.home_drift():
            return False
        if self.pose is None:
            return True
        ha, he = self.gf.home
        ta, te = self.home_tol()
        return abs(self.pose[0] - ha) > ta or abs(self.pose[1] - he) > te

    def on_move(self, direction: str, now_end: float, pose_after: tuple | None, limit: bool = False,
                virtual: bool = False, scale: float = 1.0) -> None:
        """Book-keeping after a command (real or virtual). virtual=True keeps the pose (dry_run)."""
        self.last_move_end = now_end
        self.move_times.append(now_end)
        self.last_dir, self.last_dir_time = direction, now_end
        self.pending = (None, 0, 0.0, 0.0)
        tilt = direction in ("up", "down")
        if self.ep is not None:          # episode metrics: every motor step after the loss
            self.ep["steps"] += 1
            self.ep["tilt_steps"] += tilt
            if self.state == "BUSCAR":
                self.ep["search_steps"] += 1
                self.ep["search_tilt_steps"] += tilt
                self.ep["_step_ends"].append((now_end, direction, "BUSCAR"))
            elif self.state == "PATRULLA":
                self.ep["patrol_steps"] += 1
        if virtual:
            return
        if pose_after is not None:
            self.set_pose(pose_after, "read", at=now_end)
            self.at_limit.discard(direction)
        elif limit:
            self.at_limit.add(direction)   # 0x114 without position: treat as mechanical limit
        elif self.pose is not None:
            k = scale if tilt else 1.0
            self.pose = apply_step(self.pose, direction, self.cfg.step_pan, self.cfg.step_tilt * k,
                                   self.cfg.left_increases_angle, self.cfg.up_increases_elevation)
            self.pose_source = "estimated"
            self.uncertainty += self.cfg.step_pan if direction in ("left", "right") else self.cfg.step_tilt * k / 2

    def status(self) -> dict:
        return {"state": self.state, "pose": list(self.pose) if self.pose else None, "pose_source": self.pose_source,
                "uncertainty": round(self.uncertainty, 2), "parked": self.parked, "episode": self.episode,
                "home": list(self.gf.home) if self.gf.home else None,
                "profile": self.profile,
                "waypoints": [{"name": n, "pose": list(p)} for n, p in self.waypoints],
                "pets_tracked": len(self.pets), "targets_tracked": len(self.pets),
                "target_id": self.target_id, "counts": dict(self.counts),
                "home_blocked": self.home_blocked_reason, "config_issues": self.config_issues,
                "census_until": self.census_until or None,
                "home_drift": self.home_drift(), "episode_open": self.ep is not None,
                "hint": (self.hint or {}).get("waypoint") or ("hold" if self.hint else None),
                # geofence summary [a0, a1, e0, e1] (motor units) for map views (HA panel mini-map of zones)
                "range": {"limits": [self.gf.limits.a0, self.gf.limits.a1, self.gf.limits.e0, self.gf.limits.e1],
                          "track": [[b.a0, b.a1, b.e0, b.e1] for b in self.gf.track],
                          "forbidden": [[b.a0, b.a1, b.e0, b.e1] for b in self.gf.forbidden]},
                "left_increases_angle": self.cfg.left_increases_angle}
