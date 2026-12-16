"""Manual PTZ commands (`<tp>/<cam>/ptz/set`): payload parsing and geofence clamping. Pure logic, no I/O.

The service (ptz_tracker.Service.manual_command) decides whether a command may run (mode, pause, privacy opt-in),
holds the automatic logic for `manual_hold_s` and executes the steps through the normal `_step` path, so every
motor step is followed by the backend's explicit `stop` and checked against the geofence like an automatic move.

Payload: JSON `{"action": ..., "step": n, "pose": [angle, elevation], "waypoint": name, "req": id}` or plain text
`left`, `left 5`, `goto 40 20`, `goto 40,20`, `waypoint door`, `home`, `stop`, `resume`.

Directions are VIEW directions (what the user sees): `left` turns the view left whatever the motor wiring
(`image_pan_inverted` / `image_tilt_inverted` are applied by the controller). `step` is in pose units (the
firmware motor units of `pose`, `track`, `waypoints`), not degrees: a step is rounded to whole motor commands
(`step_pan` / `step_tilt` units each), at least one and at most MAX_COMMANDS.
"""
from __future__ import annotations

import json
import math

DIRECTIONS = ("left", "right", "up", "down")
ACTIONS = DIRECTIONS + ("home", "goto", "waypoint", "stop", "resume")
MOVING = DIRECTIONS + ("home", "goto", "waypoint")   # actions that may move the motor
MAX_COMMANDS = 10                                    # cap of motor commands for one directional request
MAX_STEP = 101.0                                     # whole mechanical range in pose units


class CommandError(ValueError):
    """The payload is not a valid manual PTZ command (message = reason sent back on ptz/result)."""


def _num(v, what: str) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise CommandError(f"{what} must be a number") from None
    if not math.isfinite(x):
        raise CommandError(f"{what} must be a finite number")
    return x


def _pose(v) -> tuple:
    if isinstance(v, str):
        v = [p for p in v.replace(",", " ").split() if p]
    if isinstance(v, dict):
        v = [v.get("angle"), v.get("elevation")]
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        raise CommandError("pose must be [angle, elevation]")
    return (_num(v[0], "pose angle"), _num(v[1], "pose elevation"))


def parse_command(payload) -> dict:
    """bytes/str/dict -> {"action", "step"?, "pose"?, "waypoint"?, "req"?}. Raises CommandError."""
    if isinstance(payload, (bytes, bytearray)):
        payload = payload.decode("utf-8", "replace")
    msg = None
    if isinstance(payload, dict):
        msg = dict(payload)
    elif isinstance(payload, str):
        s = payload.strip()
        if not s:
            raise CommandError("empty payload")
        if s[0] in "{\"":
            try:
                j = json.loads(s)
            except ValueError:
                raise CommandError("invalid JSON") from None
            if isinstance(j, str):
                s = j.strip()
            elif isinstance(j, dict):
                msg = j
            else:
                raise CommandError("payload must be a JSON object or a plain command")
        if msg is None:
            parts = s.split(None, 1)
            msg = {"action": parts[0]}
            arg = parts[1].strip() if len(parts) > 1 else ""
            act = parts[0].lower()
            if arg:
                if act in DIRECTIONS:
                    msg["step"] = arg
                elif act == "goto":
                    msg["pose"] = arg
                elif act == "waypoint":
                    msg["waypoint"] = arg
                else:
                    raise CommandError(f"'{act}' takes no argument")
    else:
        raise CommandError("payload must be a JSON object or a plain command")
    act = str(msg.get("action") or "").strip().lower()
    if act not in ACTIONS:
        raise CommandError(f"action must be one of {', '.join(ACTIONS)}")
    out: dict = {"action": act}
    if msg.get("req") is not None:
        out["req"] = str(msg["req"])[:80]
    if act in DIRECTIONS and msg.get("step") not in (None, ""):
        st = _num(msg["step"], "step")
        if not 0 < st <= MAX_STEP:
            raise CommandError(f"step must be > 0 and <= {MAX_STEP:g} pose units")
        out["step"] = st
    if act == "goto":
        if msg.get("pose") is None:
            raise CommandError("goto needs pose [angle, elevation]")
        out["pose"] = _pose(msg["pose"])
    if act == "waypoint":
        name = str(msg.get("waypoint") or msg.get("name") or "").strip()
        if not name:
            raise CommandError("waypoint needs a name")
        out["waypoint"] = name
    return out


def commands_for(step: float | None, unit: float) -> tuple[int, bool]:
    """Motor commands for a directional request of `step` pose units (None = one command).
    Returns (n, capped). Never 0: a step smaller than one command still moves one command."""
    if step is None or unit <= 0:
        return 1, False
    n = max(1, int(round(step / unit)))
    return min(n, MAX_COMMANDS), n > MAX_COMMANDS


def clamp_to_track(gf, pose: tuple, margin: float = 0.0, label=None) -> tuple[tuple | None, str]:
    """Nearest pose inside the tracking geofence (the union of `track` boxes, shrunk by `margin` where the box
    is large enough) and never inside a `forbidden` box. Returns (pose, note) or (None, reason)."""
    boxes = [b for b in gf.track if b.allows(label)]
    if not boxes:
        return None, "no `track` boxes in the geofence: a manual target cannot be checked"
    if gf.in_track(pose) and not gf.forbidden_hit(pose):
        return (round(pose[0], 2), round(pose[1], 2)), "inside the geofence"
    cands = []
    for b in boxes:
        ma = margin if (b.a1 - b.a0) > 2 * margin else (b.a1 - b.a0) / 2
        me = margin if (b.e1 - b.e0) > 2 * margin else (b.e1 - b.e0) / 2
        p = (min(max(pose[0], b.a0 + ma), b.a1 - ma), min(max(pose[1], b.e0 + me), b.e1 - me))
        p = (round(p[0], 2), round(p[1], 2))
        if gf.forbidden_hit(p):
            continue
        cands.append((math.hypot(p[0] - pose[0], p[1] - pose[1]), p))
    if not cands:
        return None, "the nearest pose inside the geofence is in a forbidden zone"
    d, p = min(cands)
    return p, f"clamped to the geofence ({d:.1f} u)"
