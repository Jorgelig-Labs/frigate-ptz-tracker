"""Geofence for Xiaomi PTZ poses (pure logic, no I/O).

Poses are (angle, elevation) in the firmware's motor units (0..~101, NOT
degrees; on the tested cameras 1 unit of pan ~ 3.6 deg).

A camera has:
  * track:     boxes where tracking moves may land (e.g. the interior of a room);
  * transit:   boxes a tracking move may only cross while getting CLOSER to the
               track area (e.g. the corridor between the HOME pose and the
               interior). Never used to follow the pet further out;
  * forbidden: boxes that no command may ever land in, tracking or HOME walk;
  * home:      the privacy parking pose.

Per-label zones: a track/transit box may carry `"labels": ["car", "truck"]`; it is then only usable
while following one of those labels (e.g. the street only for vehicles, the interior only for pets).
A box without `labels` is valid for every label (v2 behaviour). Forbidden boxes are always global.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field

Pose = tuple  # (angle, elevation)


@dataclass(frozen=True)
class Box:
    a0: float
    a1: float
    e0: float
    e1: float
    note: str = ""
    labels: tuple = ()          # empty = every label; else only while following one of these labels

    def allows(self, label: str | None) -> bool:
        """label=None (patrol, HOME, generic queries) = union of every zone."""
        return label is None or not self.labels or label in self.labels

    def contains(self, pose: Pose, margin: float = 0.0) -> bool:
        """True if the pose lies inside the box shrunk by `margin` on every side."""
        a, e = pose
        return (self.a0 + margin <= a <= self.a1 - margin) and (self.e0 + margin <= e <= self.e1 - margin)

    def touches(self, pose: Pose, margin: float = 0.0) -> bool:
        """True if the pose lies inside the box grown by `margin`, edges included (forbidden zones; a pose ON the
        edge, e.g. elevation 1 = the mechanical floor, is inside)."""
        a, e = pose
        return (self.a0 - margin <= a <= self.a1 + margin) and (self.e0 - margin <= e <= self.e1 + margin)

    def distance(self, pose: Pose) -> float:
        a, e = pose
        da = max(self.a0 - a, 0.0, a - self.a1)
        de = max(self.e0 - e, 0.0, e - self.e1)
        return math.hypot(da, de)

    @classmethod
    def parse(cls, raw) -> "Box":
        if isinstance(raw, Box):
            return raw
        if isinstance(raw, dict):
            a = _range(raw.get("angle"))
            e = _range(raw.get("elevation"))
            labels = raw.get("labels") or ()
            if isinstance(labels, str):
                labels = (labels,)
            return cls(a[0], a[1], e[0], e[1], str(raw.get("note") or raw.get("motivo") or ""), tuple(labels))
        a0, a1, e0, e1 = raw[:4]
        return cls(float(a0), float(a1), float(e0), float(e1))

    def as_dict(self) -> dict:
        d = {"angle": [self.a0, self.a1], "elevation": [self.e0, self.e1], "note": self.note}
        if self.labels:
            d["labels"] = list(self.labels)
        return d


def _range(spec, lo: float = 0.0, hi: float = 101.0) -> tuple[float, float]:
    """Parse [a, b], "todas"/"all", ">=X", "<=X" into a numeric closed range."""
    if spec is None or (isinstance(spec, str) and spec.strip().lower() in ("todas", "all", "*")):
        return (lo, hi)
    if isinstance(spec, str):
        s = spec.replace(" ", "")
        if s.startswith(">="):
            return (float(s[2:]), hi)
        if s.startswith("<="):
            return (lo, float(s[2:]))
        raise ValueError(f"cannot parse range {spec!r}")
    return (float(spec[0]), float(spec[1]))


@dataclass
class Geofence:
    track: list = field(default_factory=list)
    transit: list = field(default_factory=list)
    forbidden: list = field(default_factory=list)
    home: Pose | None = None
    limits: Box = field(default_factory=lambda: Box(0.0, 101.0, 1.0, 101.0, "mechanical"))

    # ------------------------------------------------------------------ queries
    def _covered(self, boxes: list, pose: Pose, margin: float) -> bool:
        """Pose +- margin lies inside the UNION of `boxes` (8 sample points on the margin ring).

        Adjacent boxes (zone A | zone B) therefore form one continuous area: the margin only
        bites on the outer edge. Sample coordinates are clamped to the mechanical limits so the
        margin never penalises the mechanical end of the range (HOME at elevation 1).
        """
        if not boxes:
            return False
        if margin <= 0:
            return any(b.contains(pose) for b in boxes)
        if not any(b.contains(pose) for b in boxes):
            return False
        a0, a1, e0, e1 = self.limits.a0, self.limits.a1, self.limits.e0, self.limits.e1
        a, e = pose
        for da in (-margin, 0.0, margin):
            for de in (-margin, 0.0, margin):
                pt = (min(max(a + da, a0), a1), min(max(e + de, e0), e1))
                if not any(b.contains(pt) for b in boxes):
                    return False
        return True

    def _for(self, boxes: list, label: str | None) -> list:
        return [b for b in boxes if b.allows(label)]

    def in_track(self, pose: Pose, margin: float = 0.0, label: str | None = None) -> bool:
        return self._covered(self._for(self.track, label), pose, margin)

    def in_transit(self, pose: Pose, margin: float = 0.0, label: str | None = None) -> bool:
        return self._covered(self._for(self.transit, label), pose, margin)

    def forbidden_hit(self, pose: Pose, margin: float = 0.0) -> Box | None:
        for b in self.forbidden:
            if b.touches(pose, margin):
                return b
        return None

    def track_distance(self, pose: Pose, label: str | None = None) -> float:
        return min((b.distance(pose) for b in self._for(self.track, label)), default=float("inf"))

    # ------------------------------------------------------------------ moves
    def check_track_move(self, pose: Pose, dest: Pose, margin: float = 0.0,
                         label: str | None = None) -> tuple[bool, str]:
        """May a TRACKING command (following `label`) take the camera from `pose` to `dest`?"""
        hit = self.forbidden_hit(dest, margin)
        if hit:
            return False, f"destino {fmt(dest)} en zona prohibida {hit.note or hit.as_dict()}"
        if not self.limits.contains(dest):
            return False, f"destino {fmt(dest)} fuera de limites mecanicos"
        if self.in_track(dest, margin, label):
            return True, "destino dentro de la geocerca de seguimiento"
        if self.in_transit(dest, margin, label) and \
                self.track_distance(dest, label) < self.track_distance(pose, label) - 1e-6:
            return True, "destino en corredor de transito, acercandose a la zona de seguimiento"
        if label is not None and self.in_track(dest, margin):
            return False, f"destino {fmt(dest)} en zona no permitida para '{label}'"
        return False, f"destino {fmt(dest)} fuera de la geocerca de seguimiento"

    def check_home_step(self, pose: Pose, dest: Pose, margin: float = 0.0) -> tuple[bool, str]:
        """A HOME-walk step from `pose` to `dest`: must not ENTER a forbidden zone.

        Leaving a zone the camera is already in (e.g. moved by hand) is allowed.
        """
        if self.home is None:
            return False, "sin HOME configurada"
        hit = self.forbidden_hit(dest, margin)
        if hit:
            if hit is self.forbidden_hit(pose, margin):
                return True, f"saliendo de zona prohibida ({hit.note})"
            return False, f"paso hacia HOME cruzaria zona prohibida ({hit.note}) en {fmt(dest)}"
        return True, "ok"

    def plan_walk(self, pose: Pose, dest: Pose, step_pan: float, step_tilt: float, *,
                  left_increases_angle=True, up_increases_elevation=True, margin: float = 0.0,
                  mode: str = "track") -> tuple[list[str] | None, str]:
        """Single-step command plan pose -> dest. mode='track': every step must stay inside the
        tracking geofence (patrol/search); mode='home': steps may only not ENTER a forbidden zone."""
        tol_pan, tol_tilt = step_pan / 2, step_tilt / 2
        problems = []
        for n_pan in _step_counts(dest[0] - pose[0], step_pan, tol_pan):
            for n_tilt in _step_counts(dest[1] - pose[1], step_tilt, tol_tilt):
                pan_dir = ("left" if left_increases_angle else "right") if n_pan > 0 else \
                    ("right" if left_increases_angle else "left")
                tilt_dir = ("up" if up_increases_elevation else "down") if n_tilt > 0 else \
                    ("down" if up_increases_elevation else "up")
                pan_cmds = [pan_dir] * abs(n_pan)
                tilt_cmds = [tilt_dir] * abs(n_tilt)
                for order in (tilt_cmds + pan_cmds, pan_cmds + tilt_cmds):
                    p, ok = pose, True
                    for d in order:
                        nxt = apply_step(p, d, step_pan, step_tilt, left_increases_angle, up_increases_elevation)
                        if mode == "home":
                            good, why = self.check_home_step(p, nxt, margin)
                        else:
                            good, why = self.check_track_move(p, nxt, margin)
                        p = nxt
                        if not good:
                            ok = False
                            problems.append(why)
                            break
                    if ok:
                        return order, "ok" if order else "ya en destino"
        return None, "; ".join(dict.fromkeys(problems))

    def plan_home(self, pose: Pose, step_pan: float, step_tilt: float, *, left_increases_angle=True,
                  up_increases_elevation=True, margin: float = 0.0, tol_pan: float | None = None,
                  tol_tilt: float | None = None) -> tuple[list[str] | None, str]:
        """Plan a sequence of single-step commands from pose to HOME avoiding forbidden zones.

        Tries tilt-first and pan-first orders; returns (directions, reason) or (None, reason).
        """
        if self.home is None:
            return None, "sin HOME configurada"
        ha, he = self.home
        tol_pan = step_pan / 2 if tol_pan is None else tol_pan
        tol_tilt = step_tilt / 2 if tol_tilt is None else tol_tilt
        problems = []
        for n_pan in _step_counts(ha - pose[0], step_pan, tol_pan):
            for n_tilt in _step_counts(he - pose[1], step_tilt, tol_tilt):
                pan_dir = ("left" if left_increases_angle else "right") if n_pan > 0 else \
                    ("right" if left_increases_angle else "left")
                tilt_dir = ("up" if up_increases_elevation else "down") if n_tilt > 0 else \
                    ("down" if up_increases_elevation else "up")
                pan_cmds = [pan_dir] * abs(n_pan)
                tilt_cmds = [tilt_dir] * abs(n_tilt)
                for order in (tilt_cmds + pan_cmds, pan_cmds + tilt_cmds):
                    p, ok = pose, True
                    for d in order:
                        nxt = apply_step(p, d, step_pan, step_tilt, left_increases_angle, up_increases_elevation)
                        good, why = self.check_home_step(p, nxt, margin)
                        p = nxt
                        if not good:
                            ok = False
                            problems.append(why)
                            break
                    if ok:
                        return order, "ok" if order else "ya en HOME"
        return None, "; ".join(dict.fromkeys(problems))


def _step_counts(delta: float, step: float, tol: float) -> list[int]:
    """Candidate step counts to cover `delta`: the rounded one first, then the neighbour toward 0 when
    it still ends within `tol` of the target (half-step ties would otherwise always overshoot)."""
    if abs(delta) <= tol:
        return [0]
    n = round(delta / step)
    out = [n]
    alt = n - (1 if n > 0 else -1)
    if abs(delta - alt * step) <= tol + 1e-6 and alt not in out:
        out.append(alt)
    return out


def apply_step(pose: Pose, direction: str, step_pan: float, step_tilt: float,
               left_increases_angle: bool = True, up_increases_elevation: bool = True) -> Pose:
    a, e = pose
    if direction in ("left", "right"):
        sign = 1 if (direction == "left") == left_increases_angle else -1
        a = a + sign * step_pan
    elif direction in ("up", "down"):
        sign = 1 if (direction == "up") == up_increases_elevation else -1
        e = e + sign * step_tilt
    return (round(a, 2), round(e, 2))


def fmt(pose: Pose | None) -> str:
    if pose is None:
        return "(?)"
    return f"({pose[0]:.1f},{pose[1]:.1f})"


def from_config(raw: dict, map_dir: str | None = None, camera: str | None = None) -> Geofence:
    """Build a Geofence from the tracker config block.

    raw = {"from_map": "recommendations.json", "submode": "perro_dentro",
           "track": [...], "transit": [...], "forbidden": [...], "home": [a, e]}
    Explicit lists are appended to whatever is loaded from the map.
    """
    gf = Geofence()
    src = raw.get("from_map")
    if src:
        import os
        path = src if os.path.isabs(src) or not map_dir else os.path.join(map_dir, src)
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)[camera]
        sub = raw.get("submode")
        if sub:
            gf.track.append(Box.parse({**rec["sub_modos"][sub], "note": f"{camera}:{sub}"}))
        else:
            gf.track.append(Box.parse({**rec["rango_seguimiento_global"], "note": f"{camera}:global"}))
        for p in rec.get("prohibidas", []):
            gf.forbidden.append(Box.parse(p))
        hp = rec.get("home_privacidad")
        if hp and raw.get("home_from_map", True):
            gf.home = (float(hp["angle"]), float(hp["elevation"]))
    gf.track += [Box.parse(b) for b in raw.get("track", [])]
    gf.transit += [Box.parse(b) for b in raw.get("transit", [])]
    gf.forbidden += [Box.parse(b) for b in raw.get("forbidden", [])]
    if "home" in raw:
        gf.home = tuple(float(x) for x in raw["home"]) if raw["home"] else None
    if raw.get("limits"):
        gf.limits = Box.parse(raw["limits"])
    return gf
