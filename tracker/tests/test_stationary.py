"""Stationary filter (clothes on a line mistaken for a person), face-seeking aim and per-target pacing.

Synthetic tracks mimic the numbers seen in the field: a narrow box (~0.11 x 0.33 of the frame) glued to the top
border, no real horizontal motion, a handful of updates per minute, score 0.58-0.83; versus a real person
(~0.34 x 0.75, crossing the frame, many updates). Deterministic: injected clock, simulated motor, no network.
Run:  cd tracker && python3 -m unittest discover -s tests -v
"""
import json
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from controller import CameraConfig, CameraController, Detection, TargetSpec  # noqa: E402
from replay import SimExecutor, run_replay  # noqa: E402
from stationary import MOVING, STOPPED, UNPROVEN, StationaryFilter, box_moved  # noqa: E402
from zones import ZoneEngine  # noqa: E402

CAM = {
    "name": "cam1", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 13.0,
    "person_policy": "follow", "allow_person_tracking": True, "home_after": 60.0,
    "targets": [{"label": "person", "priority": 5, "min_score": 0.55, "stationary_ignore_s": 20.0},
                {"label": "dog", "priority": 0}],
    "geofence": {"track": [{"angle": [0, 101], "elevation": [1, 101]}], "home": [57, 1]},
}


def mk(pose=(40.0, 14.0), cam=None, **over):
    c = CameraController(CameraConfig.from_dict({**(cam or CAM), **over}))
    if pose:
        c.set_pose(pose, "read", at=0.0)
    c.last_move_end = -1000.0       # no move happened yet: cooldown/settle must not depend on the test's clock origin
    return c


def person(t, box, oid="p1", score=0.7, ended=False):
    return Detection("cam1", "person", box, score, t, oid, ended=ended)


def clothes_box(rnd=None, x0=0.04):
    """Narrow tall box glued to the top border; optional jitter (position +-0.012, bottom edge flicker)."""
    j = (lambda a: rnd.uniform(-a, a)) if rnd else (lambda a: 0.0)
    x = x0 + j(0.012)
    return (x, 0.0, x + 0.11 + j(0.01), 0.33 + j(0.05))


def walker_box(t, t0=0.0, x0=0.15, speed=0.04):
    cx = x0 + speed * (t - t0)
    return (cx - 0.17, 0.12, cx + 0.17, 0.87)


def run(c, sim, t0, t1, feed, step=1.0):
    """Tick once per second; feed(t) returns the detections to deliver at t. Returns the list of decisions."""
    out, t, busy = [], t0, t0
    while t <= t1:
        for d in feed(t) or []:
            c.on_detection(d, t)
        if t >= busy:
            dec = c.decide(t, "live")
            out.append((t, dec))
            if dec.action in ("move", "goto", "home"):
                busy = sim.execute(dec, t)
        t += step
    return out


class BoxMovedTest(unittest.TestCase):
    def test_jitter_and_size_flicker_are_not_motion(self):
        ref = (0.04, 0.0, 0.15, 0.33)
        self.assertFalse(box_moved(ref, (0.05, 0.0, 0.16, 0.28), 0.06))     # bottom edge flicker, top glued
        self.assertFalse(box_moved(ref, (0.03, 0.0, 0.14, 0.38), 0.06))
        self.assertFalse(box_moved(ref, (0.04, 0.0, 0.19, 0.33), 0.06))     # width flicker: left edge fixed

    def test_translation_and_approach_are_motion(self):
        ref = (0.4, 0.1, 0.74, 0.85)
        self.assertTrue(box_moved(ref, (0.5, 0.1, 0.84, 0.85), 0.06))       # walks sideways
        self.assertTrue(box_moved((0.45, 0.4, 0.55, 0.6), (0.3, 0.1, 0.7, 0.9), 0.06))   # walks toward the lens


class ClothesTest(unittest.TestCase):
    def feed_clothes(self, c, t0, t1, every=7.0, rnd=None, oid="c1", score=lambda t: 0.6 + 0.2 * ((int(t) % 5) / 5)):
        c.counts["person"] = 1
        ts = []
        t = t0
        while t <= t1:
            c.on_detection(person(t, clothes_box(rnd), oid, score(t)), t + 0.3)
            ts.append(t)
            t += every
        return ts

    def test_clothes_are_never_followed(self):
        for seed in range(5):
            rnd = random.Random(seed)
            c = mk()
            sim = SimExecutor(c)
            c.counts["person"] = 1
            decs = run(c, sim, 0, 120, lambda t: [person(t, clothes_box(rnd), "c1", 0.58 + 0.25 * rnd.random())]
                       if int(t) % 7 == 0 else None)
            self.assertFalse([d for _, d in decs if d.action == "move"], f"seed {seed}")
            self.assertEqual(c.track_state("c1", 120), UNPROVEN)
            self.assertEqual(sim.log and [x for x in sim.log if x["kind"] == "track"], [])

    def test_without_the_filter_the_clothes_are_followed(self):
        """Control: the same track on a target without stationary_ignore_s moves the camera (the bug)."""
        cam = {**CAM, "targets": [{"label": "person", "priority": 5, "min_score": 0.55}]}
        # clothes box glued low on the right edge so the camera would want to pan
        c = mk(cam=cam)
        sim = SimExecutor(c)
        c.counts["person"] = 1
        decs = run(c, sim, 0, 30, lambda t: [person(t, (0.86, 0.3, 0.97, 0.63), "c1")] if int(t) % 3 == 0 else None)
        self.assertTrue([d for _, d in decs if d.action == "move"])

    def test_home_countdown_completes_with_clothes_in_view(self):
        """Frigate keeps counting the clothes as a person: the count must not hold the camera away from HOME."""
        c = mk(pose=(40.0, 14.0))
        sim = SimExecutor(c)
        c.counts["person"] = 1
        self.feed_clothes(c, 0, 0)          # one sighting
        decs = run(c, sim, 1, 200, lambda t: None)
        self.assertTrue([d for _, d in decs if d.action == "home"], "HOME countdown never completed")

    def test_home_countdown_blocked_without_the_filter(self):
        cam = {**CAM, "targets": [{"label": "person", "priority": 5, "min_score": 0.55}]}
        c = mk(pose=(40.0, 14.0), cam=cam)
        sim = SimExecutor(c)
        c.counts["person"] = 1
        c.on_detection(person(0, clothes_box(), "c1"), 0.3)
        decs = run(c, sim, 1, 200, lambda t: None)
        self.assertFalse([d for _, d in decs if d.action == "home"])

    def test_sparse_updates_with_jitter_do_not_release(self):
        rnd = random.Random(7)
        c = mk()
        c.counts["person"] = 1
        for i in range(40):                 # an update every ~9 s for 6 minutes
            c.on_detection(person(i * 9.0, clothes_box(rnd), "c1"), i * 9.0 + 0.3)
        self.assertEqual(c.track_state("c1", 400), UNPROVEN)

    def test_a_single_outlier_frame_is_not_motion(self):
        c = mk()
        c.counts["person"] = 1
        for i in range(6):
            c.on_detection(person(i * 2.0, clothes_box(), "c1"), i * 2.0 + 0.3)
        c.on_detection(person(12.0, (0.5, 0.0, 0.61, 0.33), "c1"), 12.3)           # one bad frame
        c.on_detection(person(14.0, clothes_box(), "c1"), 14.3)
        self.assertEqual(c.track_state("c1", 15), UNPROVEN)

    def test_camera_move_does_not_release_a_static_track(self):
        """The motor shifts where the clothes appear in the frame; that is not the clothes moving."""
        c = mk()
        sim = SimExecutor(c)
        c.counts["person"] = 1
        for i in range(4):
            c.on_detection(person(i * 3.0, clothes_box(), "c1"), i * 3.0 + 0.3)
        c.set_pose((44.0, 14.0), "read", at=20.0)                  # something moved the camera
        for i in range(6):
            t = 30.0 + i * 3
            c.on_detection(person(t, (0.30, 0.20, 0.41, 0.53), "c1"), t + 0.3)   # same object, new place
        self.assertEqual(c.track_state("c1", 50), UNPROVEN)
        del sim

    def test_frames_during_a_motor_command_are_no_evidence(self):
        c = mk()
        c.counts["person"] = 1
        c.on_detection(person(0, clothes_box(), "c1"), 0.3)
        c.motor_moving = True
        for i in range(1, 6):
            c.on_detection(person(i * 1.0, (0.1 * i, 0.0, 0.1 * i + 0.11, 0.33), "c1"), i + 0.3)   # smeared by the motor
        c.motor_moving = False
        self.assertEqual(c.track_state("c1", 8), UNPROVEN)

    def test_dog_is_untouched(self):
        c = mk()
        c.counts["dog"] = 1
        dec = None
        for i in range(4):
            c.on_detection(Detection("cam1", "dog", (0.78, 0.4, 0.98, 0.7), 0.8, 1.0 + i, "d1"), 1.3 + i)
            dec = c.decide(1.4 + i, "live")
        self.assertEqual(c.track_state("d1", 6), "")
        self.assertEqual(dec.action, "move")


class RealPersonTest(unittest.TestCase):
    def test_walking_person_is_followed_and_flagged_moving(self):
        c = mk()
        sim = SimExecutor(c)
        c.counts["person"] = 1
        decs = run(c, sim, 0, 25, lambda t: [person(t, walker_box(t, x0=0.7, speed=0.02), "w1")])
        self.assertEqual(c.track_state("w1", 25), MOVING)
        self.assertTrue([d for _, d in decs if d.action == "move"], "a moving person must be followed")

    def _stopper(self, action, ignore_s=20.0, **kw):
        cam = {**CAM, "targets": [{"label": "person", "priority": 5, "min_score": 0.55,
                                   "stationary_ignore_s": ignore_s, "stationary_action": action, **kw}]}
        c = mk(cam=cam)
        sim = SimExecutor(c)
        c.counts["person"] = 1
        # walks in (moves), then stands still near the right edge of the frame
        for i in range(12):
            t = float(i)
            c.on_detection(person(t, walker_box(t, x0=0.2, speed=0.05), "w1"), t + 0.3)
        return c, sim

    def test_person_who_stops_is_stopped_after_ignore_s(self):
        c, _ = self._stopper("hold")
        self.assertEqual(c.track_state("w1", 12), MOVING)
        self.assertEqual(c.track_state("w1", 12 + 25), STOPPED)

    def test_stopped_person_hold_keeps_camera_on_scene(self):
        """Policy hold (default): no more follow moves, but the person still counts as present: no HOME, no patrol."""
        c, sim = self._stopper("hold")
        decs = run(c, sim, 40, 400, lambda t: None)
        self.assertFalse([d for _, d in decs if d.action in ("home", "goto")])
        self.assertTrue(c.target_present(400))

    def test_stopped_person_ignore_lets_home_countdown_finish(self):
        c, sim = self._stopper("ignore")
        decs = run(c, sim, 40, 400, lambda t: None)
        self.assertTrue([d for _, d in decs if d.action == "home"])

    def test_stopped_person_follow_never_demotes(self):
        c, sim = self._stopper("follow")
        dec = None
        for i in range(3):
            c.on_detection(person(60.0 + i, walker_box(11, x0=0.2, speed=0.05), "w1"), 60.3 + i)
            dec = c.decide(60.4 + i, "live")
        self.assertEqual(c.track_state("w1", 63), MOVING)
        self.assertEqual(dec.action, "move")

    def test_stopped_person_that_moves_again_is_released_at_once(self):
        c, sim = self._stopper("hold")
        t = 60.0
        self.assertEqual(c.track_state("w1", t), STOPPED)
        for i in range(3):          # two frames beyond the tolerance confirm the motion
            c.on_detection(person(t + i, walker_box(11 + 8 * (i + 1), x0=0.2, speed=0.05), "w1"), t + i + 0.3)
        self.assertEqual(c.track_state("w1", t + 2.5), MOVING)
        self.assertEqual(c.decide(t + 3, "live").action in ("move", "none"), True)
        self.assertFalse(c._inert(c.pets["w1"], t + 3))

    def test_release_on_motion_false_keeps_it_stopped(self):
        c, _ = self._stopper("hold", stationary_release_on_motion=False)
        t = 60.0
        self.assertEqual(c.track_state("w1", t), STOPPED)
        for i in range(4):
            c.on_detection(person(t + i, walker_box(11 + 8 * (i + 1), x0=0.2, speed=0.05), "w1"), t + i + 0.3)
        self.assertEqual(c.track_state("w1", t + 5), STOPPED)

    def test_documented_limit_a_mid_frame_person_who_never_moved_is_unproven(self):
        """Known limit: a person first seen standing still (never moved) is not followed; the zone `watch` policy
        still alerts once (see docs/design-stationary-filter.md)."""
        c = mk()
        c.counts["person"] = 1
        for i in range(5):
            c.on_detection(person(i * 3.0, (0.4, 0.2, 0.7, 0.9), "s1"), i * 3.0 + 0.3)
        self.assertEqual(c.track_state("s1", 20), UNPROVEN)


class FilterUnitTest(unittest.TestCase):
    def test_unknown_track_is_never_hidden(self):
        f = StationaryFilter()
        spec = TargetSpec("person", stationary_ignore_s=10)
        self.assertEqual(f.state("nope", 5.0, spec), MOVING)

    def test_slow_drift_eventually_counts(self):
        f = StationaryFilter()
        spec = TargetSpec("person", stationary_ignore_s=40)
        x = 0.3
        st = None
        for i in range(30):
            x += 0.004          # 0.004 per frame: below the tolerance per frame, 0.12 in total
            d = person(float(i), (x, 0.2, x + 0.2, 0.8))
            st = f.observe(d, float(i), spec)
        self.assertEqual(st, MOVING)


class ValidationTest(unittest.TestCase):
    def test_bad_values_are_rejected(self):
        for bad in ({"aim": "face"}, {"head_fraction": 1.5}, {"stationary_action": "x"},
                    {"stationary_ignore_s": -1}, {"stationary_max_move": 0}, {"cooldown": -2},
                    {"confirm_updates": 0}, {"max_moves_per_min": 0}):
            with self.assertRaises(ValueError, msg=str(bad)):
                TargetSpec.parse({"label": "person", **bad})

    def test_defaults_do_not_change_behaviour(self):
        t = TargetSpec.parse("dog")
        self.assertEqual((t.aim, t.stationary_ignore_s, t.settle, t.cooldown, t.max_moves_per_min),
                         ("center", 0.0, None, None, None))

    def test_target_overrides_accept_the_new_keys(self):
        cfg = CameraConfig.from_dict({**CAM, "targets": [], "labels": ["dog", "person"],
                                      "target_overrides": {"person": {"aim": "head", "cooldown": 2.0}}})
        self.assertEqual(cfg.spec("person").aim, "head")
        self.assertEqual(cfg.spec("person").cooldown, 2.0)


class AimHeadTest(unittest.TestCase):
    def cam(self, **tgt):
        return {**CAM, "targets": [{"label": "person", "priority": 5, "min_score": 0.55, **tgt}], "confirm_updates": 1}

    def decide_for(self, box, **tgt):
        c = mk(cam=self.cam(**tgt))
        c.counts["person"] = 1
        c.on_detection(person(1.0, box, "p1"), 1.3)
        c.on_detection(person(2.0, box, "p1"), 2.3)
        return c.decide(2.5, "live")

    def test_default_aim_is_the_box_centre(self):
        d = self.decide_for((0.35, 0.0, 0.65, 0.5))           # head cut by the top border; centre y=0.25 inside deadzone
        self.assertEqual(d.action, "none")

    def test_head_aim_tilts_up_when_the_box_top_is_cut(self):
        d = self.decide_for((0.35, 0.0, 0.65, 0.5), aim="head")
        self.assertEqual((d.action, d.direction), ("move", "up"))

    def test_head_aim_does_not_tilt_when_the_head_is_in_frame(self):
        d = self.decide_for((0.35, 0.15, 0.65, 0.8), aim="head")
        self.assertEqual(d.action, "none")

    def test_head_aim_still_centres_horizontally(self):
        d = self.decide_for((0.70, 0.15, 0.98, 0.8), aim="head")
        self.assertEqual((d.action, d.direction), ("move", "right"))

    def test_no_oscillation_after_the_tilt(self):
        """After tilting up for a cut head the box top is inside the frame: the head aim point must not ask for
        the opposite tilt (reverse deadzone + head point well inside the deadzone)."""
        c = mk(cam=self.cam(aim="head"))
        sim = SimExecutor(c)
        c.counts["person"] = 1
        dirs = []
        # top cut at first; after the (simulated) tilt the world moves down in the image by ~0.35
        shift = {"v": 0.0}

        def feed(t):
            b = (0.35, 0.0 + shift["v"], 0.65, 0.5 + shift["v"])
            return [person(t, b, "p1")]
        for t in range(0, 60):
            for d in feed(float(t)) or []:
                c.on_detection(d, t + 0.3)
            dec = c.decide(t + 0.5, "live")
            if dec.action == "move":
                dirs.append(dec.direction)
                if dec.direction == "up":
                    shift["v"] = 0.35
                sim.execute(dec, t + 0.5)
        self.assertEqual(dirs, ["up"])

    def test_dog_aim_unchanged(self):
        c = mk()
        c.counts["dog"] = 1
        for i in range(3):
            c.on_detection(Detection("cam1", "dog", (0.4, 0.0, 0.6, 0.5), 0.8, 1.0 + i, "d1"), 1.3 + i)
        self.assertEqual(c.decide(4.0, "live").action, "none")


class PacingTest(unittest.TestCase):
    def cam(self, person_over):
        return {**CAM, "targets": [{"label": "person", "priority": 5, "min_score": 0.55, **person_over},
                                   {"label": "dog", "priority": 0}]}

    def ask(self, c, label, t, box):
        c.counts[label] = 1
        d = None
        for i in range(3):
            c.on_detection(Detection("cam1", label, box, 0.8, t + i * 0.5, label[0] + "1"), t + i * 0.5 + 0.2)
            d = c.decide(t + i * 0.5 + 0.3, "live")
        return d

    def test_person_cooldown_override_does_not_touch_dogs(self):
        for label, expect in (("person", "move"), ("dog", "none")):
            c = mk(cam=self.cam({"cooldown": 2.0, "settle": 0.5}))
            c.on_move("left", 100.0, None, virtual=True)
            c.last_move_end = 100.0
            d = self.ask(c, label, 102.0, (0.78, 0.2, 0.98, 0.9) if label == "person" else (0.8, 0.4, 0.98, 0.6))
            if label == "person":
                self.assertEqual(d.action, expect, d.reason)
            else:
                self.assertTrue(d.blocked and "cooldown" in d.reason, d.reason)

    def test_rate_limit_is_per_target_and_still_enforced(self):
        c = mk(cam=self.cam({"max_moves_per_min": 2}))
        c.move_times.extend([10.0, 20.0])
        d = self.ask(c, "person", 40.0, (0.78, 0.2, 0.98, 0.9))
        self.assertTrue(d.blocked and "limite 2 mov/min" in d.reason, d.reason)

    def test_defaults_keep_the_camera_wide_values(self):
        c = mk(cam=self.cam({}))
        self.assertEqual(c._eff("person", "cooldown"), c.cfg.cooldown)
        self.assertEqual(c._eff("person", "max_moves_per_min"), 4)


class ZoneStaticPolicyTest(unittest.TestCase):
    def engine(self, policy, **z):
        e = ZoneEngine.from_config({"zones": [{"name": "area", "camera": "cam1", "alert": "restricted", "labels": ["person"],
                                               "min_score": 0.5, "dwell_s": 2.0, "static_policy": policy, **z}]})
        self.ctl = mk()
        e.track_state_fn = lambda det, now: self.ctl.track_state(det.obj_id, now, det.label)
        return e

    def feed(self, e, t, box, oid, score=0.8):
        d = person(t, box, oid, score)
        self.ctl.on_detection(d, t)
        return e.check(d, None, 0.0, False, t)

    def test_default_policy_keeps_the_old_behaviour(self):
        e = self.engine("off")
        hits = [h for t in range(0, 6) for h in self.feed(e, float(t), clothes_box(), "c1")]
        self.assertEqual(len(hits), 1)

    def test_suppress_silences_clothes_but_not_a_walker(self):
        e = self.engine("suppress")
        hits = [h for t in range(0, 90) for h in self.feed(e, float(t), clothes_box(), "c1")]
        self.assertEqual(hits, [])
        walker = [h for t in range(0, 12) for h in self.feed(e, float(t), walker_box(t, x0=0.2, speed=0.05), "w1")]
        self.assertEqual(len(walker), 1)
        self.assertFalse(walker[0].static)

    def test_watch_alerts_a_still_object_once_late_and_flagged(self):
        e = self.engine("watch", static_delay_s=30.0, static_alert="restricted_static")
        hits = [(t, h) for t in range(0, 120) for h in self.feed(e, float(t), clothes_box(), "c1")]
        self.assertEqual(len(hits), 1)
        t, h = hits[0]
        self.assertGreaterEqual(t, 30)
        self.assertEqual(h.alert, "restricted_static")
        self.assertTrue(h.static)
        self.assertTrue(h.as_dict()["static"])

    def test_watch_without_static_alert_uses_the_zone_alert(self):
        e = self.engine("watch", static_delay_s=5.0)
        hits = [h for t in range(0, 20) for h in self.feed(e, float(t), clothes_box(), "c1")]
        self.assertEqual([h.alert for h in hits], ["restricted"])

    def test_watch_moving_person_alerts_immediately_as_normal_alert(self):
        e = self.engine("watch", static_delay_s=30.0, static_alert="restricted_static")
        hits = [(t, h) for t in range(0, 12) for h in self.feed(e, float(t), walker_box(t, x0=0.2, speed=0.05), "w1")]
        self.assertEqual(len(hits), 1)
        self.assertLess(hits[0][0], 12)
        self.assertEqual(hits[0][1].alert, "restricted")

    def test_bad_policy_is_rejected(self):
        with self.assertRaises(ValueError):
            ZoneEngine.from_config({"zones": [{"name": "a", "camera": "cam1", "static_policy": "nope"}]})


class ReplayRegressionTest(unittest.TestCase):
    """Synthetic Frigate events through tools replay (run_replay): clothes vs a real person."""

    def events(self, d):
        p = os.path.join(d, "ev.jsonl")
        evs = []
        # clothes: box 0.11 x 0.33 glued to the top border, 5 points over 60 s, x in 0.04..0.16 (centre), repeated
        for k in range(6):
            t0 = 1000.0 + k * 70
            pts = [[[round(0.10 + 0.01 * (i % 2), 3), 0.33], t0 + i * 12.0] for i in range(5)]
            evs.append({"id": f"c{k}", "label": "person", "start_time": t0, "end_time": t0 + 60, "top_score": 0.7 + 0.02 * k,
                        "data": {"box": [0.045, 0.0, 0.11, 0.33], "path_data": pts, "top_score": 0.7}})
        with open(p, "w") as f:
            for e in evs:
                f.write(json.dumps(e) + "\n")
        return p

    def person_events(self, d):
        p = os.path.join(d, "pe.jsonl")
        pts = [[[round(0.5 + 0.8 * i / 17, 3), 0.87], 1000.0 + i * 2.0] for i in range(18)]
        ev = {"id": "w1", "label": "person", "start_time": 1000.0, "end_time": 1040.0, "top_score": 0.9,
              "data": {"box": [0.33, 0.12, 0.34, 0.75], "path_data": pts, "top_score": 0.9}}
        with open(p, "w") as f:
            f.write(json.dumps(ev) + "\n")
        return p

    def test_clothes_stream_causes_no_follow_and_no_patrol(self):
        cam = {**CAM, "name": "cam1", "waypoints": [{"name": "a", "pose": [30, 14]}]}
        with tempfile.TemporaryDirectory() as d:
            res = run_replay(cam, self.events(d), start_pose=(40.0, 14.0))
            off = run_replay({**cam, "targets": [{"label": "person", "priority": 5, "min_score": 0.55}]},
                             self.events(d), start_pose=(40.0, 14.0))
        self.assertEqual(res["follow_moves"], 0)
        self.assertEqual(res["geofence_violations"], 0)
        self.assertEqual(res["decisions_by_state"].get("SEGUIR", 0), 0)
        self.assertEqual(set(res["commands"]), {"home"})            # only the walk back to HOME
        # control: the same stream without the filter reproduces the field problem (follow + patrol to the terrace)
        self.assertGreater(off["follow_moves"], 0)
        self.assertGreater(off["commands"].get("patrol", 0), 0)

    def test_real_person_is_followed_in_replay(self):
        with tempfile.TemporaryDirectory() as d:
            res = run_replay(CAM, self.person_events(d), start_pose=(50.0, 14.0))
        self.assertGreater(res["follow_moves"], 0)
        self.assertEqual(res["geofence_violations"], 0)

    def test_person_fast_profile_reduces_lag(self):
        """Report of the benchmark: the person_fast overrides centre a walking person sooner and lose less of the walk."""
        # tools/ is not copied into the Docker image (tests run there at build time): skip, do not fail.
        bench_dir = os.path.join(os.path.dirname(os.path.dirname(HERE)), "tools", "replay")
        if not os.path.isfile(os.path.join(bench_dir, "person_follow_bench.py")):
            self.skipTest("tools/replay/person_follow_bench.py is not available in this environment")
        sys.path.insert(0, bench_dir)
        import person_follow_bench as B
        slow = B.measure(B.BASE_CAM, 0.015, 60)
        fast = B.measure({**B.BASE_CAM, "targets": [{**B.BASE_CAM["targets"][0], **B.PERSON_FAST}, B.BASE_CAM["targets"][1]]},
                         0.015, 60)
        self.assertLess(fast["seconds_to_centre"], slow["seconds_to_centre"])
        self.assertLessEqual(fast["mean_offset"], slow["mean_offset"])
        self.assertEqual(fast["geofence_violations"], 0)


if __name__ == "__main__":
    unittest.main()
