"""Track-level 'has this object ever really moved?' filter (pure logic, clock injected, stdlib only).

Why: a shirt on a clothes line is detected as `person` again and again with a decent score. Masking the area
would also blind the camera when somebody really walks there, and a higher `min_area` would drop a distant
real person. What separates the two is behaviour, not size or score: clothes never *move* (or only sway),
a person does. The filter watches every Frigate track (`obj_id`) of a label that opted in
(`TargetSpec.stationary_ignore_s > 0`) and reports one of three states:

  unproven   the track has never shown confirmed motion (clothes, or a person who has just appeared and has not
             moved yet). The controller treats it as inert: no follow, no search/patrol freeze, no HOME countdown
             reset. A zone may hold or demote its alert (`static_policy`).
  moving     confirmed motion within the last `stationary_ignore_s` seconds. Normal target.
  stopped    it did move once, and has not moved for `stationary_ignore_s` seconds (a person who walked in and
             stands still). What happens is the explicit `stationary_action` policy of the target.

Motion = the box moved by more than `stationary_max_move` (fraction of the frame) relative to a *reference box*
on at least MOTION_CONFIRM consecutive distinct frames (one jittery frame is never motion). The reference is
the box at the time the track last moved (or was first seen), so a slow drift still ends up counting.
"Moved" is judged per axis on three reference points (left edge / centre / right edge, and top / centre /
bottom) and requires ALL of them to have moved: a box that only flickers in size (clothes swaying, a box
glued to a frame border that grows and shrinks) keeps at least one point in place and is not motion, while a
translation moves all three. A change of the box size by more than SCALE_MOVE (a person walking toward the
lens) also counts as motion.

The camera moving changes where a still object appears in the frame: when the pose changes the reference box is
re-anchored (the displacement caused by the motor is not the object's) and an unproven/stopped track keeps its
state; a moving track must prove it is still moving for a full `stationary_ignore_s` before it can be called
stopped. Frames taken while the motor moves, or just after it (settle), are not used as evidence.
"""
from __future__ import annotations

from dataclasses import dataclass

MOTION_CONFIRM = 2      # consecutive distinct frames beyond the tolerance that make a motion
SCALE_MOVE = 0.6        # |w/w0 - 1| or |h/h0 - 1| beyond this = motion (walking toward / away from the lens)
POSE_EPS = 0.5          # pose units: a change smaller than this is the same view
UNPROVEN, MOVING, STOPPED = "unproven", "moving", "stopped"
STATES = (UNPROVEN, MOVING, STOPPED)


def _centre(b) -> tuple:
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def box_moved(ref: tuple, cur: tuple, tol: float) -> bool:
    """True if `cur` is a real displacement/growth of `ref` (see module docstring)."""
    rw, rh = max(ref[2] - ref[0], 1e-6), max(ref[3] - ref[1], 1e-6)
    cw, ch = cur[2] - cur[0], cur[3] - cur[1]
    if max(abs(cw / rw - 1.0), abs(ch / rh - 1.0)) > SCALE_MOVE:
        return True
    rcx, rcy = _centre(ref)
    ccx, ccy = _centre(cur)
    dx = min(abs(ccx - rcx), abs(cur[0] - ref[0]), abs(cur[2] - ref[2]))
    dy = min(abs(ccy - rcy), abs(cur[1] - ref[1]), abs(cur[3] - ref[3]))
    return dx > tol or dy > tol


@dataclass
class _Track:
    ref: tuple                    # reference box
    ref_t: float                  # time of the last confirmed motion (or first sight): `stopped` counts from here
    ever_moved: bool = False
    pend: int = 0                 # consecutive frames beyond the tolerance
    pend_ft: float = -1.0         # frame_time of the last counted frame
    pose: tuple | None = None
    sticky: bool = False          # release_on_motion=False: once stopped, motion does not release it


class StationaryFilter:
    """One per camera. `observe()` on every detection of a filtered label, `state()` any time (lazy: a still object
    gets no Frigate updates, so `stopped` is decided from the clock, not from messages)."""

    def __init__(self) -> None:
        self.tracks: dict[str, _Track] = {}

    def forget(self, obj_id: str) -> None:
        self.tracks.pop(obj_id, None)

    def observe(self, det, now: float, spec, pose: tuple | None = None, usable: bool = True) -> str:
        """Feed one detection. `usable=False` (motor moving / settling): the frame is not evidence."""
        tr = self.tracks.get(det.obj_id)
        if tr is None:
            tr = self.tracks[det.obj_id] = _Track(ref=tuple(det.box), ref_t=now, pose=pose)
            return self.state(det.obj_id, now, spec)
        if not usable:
            return self.state(det.obj_id, now, spec)
        if pose is not None and tr.pose is not None and \
                (abs(pose[0] - tr.pose[0]) > POSE_EPS or abs(pose[1] - tr.pose[1]) > POSE_EPS):
            # the camera moved: the box shifted by itself. Re-anchor; nothing learned about the object.
            st = self.state(det.obj_id, now, spec)
            tr.ref, tr.pend, tr.pose = tuple(det.box), 0, pose
            tr.ref_t = now if st == MOVING else tr.ref_t
            return st
        if pose is not None:
            tr.pose = pose
        if det.frame_time <= tr.pend_ft:
            return self.state(det.obj_id, now, spec)      # same frame again: no new evidence
        if box_moved(tr.ref, tuple(det.box), float(spec.stationary_max_move)):
            tr.pend += 1
            tr.pend_ft = det.frame_time
            if tr.pend >= MOTION_CONFIRM:
                cur = self.state(det.obj_id, now, spec)
                if cur == STOPPED and tr.sticky:           # release_on_motion=false: a stopped track stays stopped
                    tr.ref, tr.pend = tuple(det.box), 0
                else:
                    tr.ever_moved = True
                    tr.ref, tr.ref_t, tr.pend = tuple(det.box), now, 0
        else:
            tr.pend = 0
            tr.pend_ft = det.frame_time
        return self.state(det.obj_id, now, spec)

    def state(self, obj_id: str, now: float, spec) -> str:
        tr = self.tracks.get(obj_id)
        if tr is None:
            return MOVING                                   # unknown: never hide something we have not judged
        if not tr.ever_moved:
            return UNPROVEN
        if now - tr.ref_t >= float(spec.stationary_ignore_s):
            if not spec.stationary_release_on_motion:
                tr.sticky = True
            return STOPPED
        return MOVING

    def moved_ever(self, obj_id: str) -> bool:
        tr = self.tracks.get(obj_id)
        return bool(tr and tr.ever_moved)
