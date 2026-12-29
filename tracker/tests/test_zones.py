import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from controller import Detection  # noqa: E402
from zones import Calibration, ZoneEngine  # noqa: E402

CFG = {
    "calibration": {"cam1": {"pan_units_per_frame": 20.0, "tilt_units_per_frame": 100.0, "pan_sign": -1,
                             "tilt_sign": 1}},
    "defaults": {"labels": ["dog"], "min_score": 0.6, "dwell_s": 1.0, "cooldown_s": 60},
    "zones": [{"name": "counter", "camera": "cam1", "pan": [76, 101], "tilt": [1, 45], "alert": "counter_alert"}],
}


def det(box, score=0.8, obj="a", label="dog", ended=False, cam="cam1", sub_label=None):
    return Detection(camera=cam, label=label, box=box, score=score, frame_time=0, obj_id=obj, ended=ended,
                     sub_label=sub_label)


CENTER_BOTTOM = (0.45, 0.3, 0.55, 0.5)  # bottom-centre exactly at the image centre


class ProjectionTest(unittest.TestCase):
    def test_centre_is_pose(self):
        c = Calibration(20, 100)
        self.assertEqual(c.project((80, 20), 0.5, 0.5), (80, 20))

    def test_signs(self):
        c = Calibration(20, 100, pan_sign=-1, tilt_sign=1)
        self.assertAlmostEqual(c.project((80, 20), 0.0, 0.5)[0], 90)    # left edge -> larger pan
        self.assertAlmostEqual(c.project((80, 20), 0.5, 1.0)[1], -30)   # bottom edge -> lower tilt

    def test_same_spot_from_two_poses(self):
        """The point a PTZ camera sees is the same absolute spot whatever the pose: the whole idea."""
        c = Calibration(20, 100)
        a = c.project((80, 20), 0.25, 0.5)
        b = c.project((85, 20), 0.5, 0.5)
        self.assertAlmostEqual(a[0], b[0])


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.e = ZoneEngine.from_config(CFG, {"cam1"})

    def test_dwell_then_single_fire(self):
        self.assertEqual(self.e.check(det(CENTER_BOTTOM), (80, 20), 0, False, 100.0), [])
        hits = self.e.check(det(CENTER_BOTTOM), (80, 20), 0, False, 101.5)
        self.assertEqual([h.alert for h in hits], ["counter_alert"])
        self.assertEqual(self.e.check(det(CENTER_BOTTOM), (80, 20), 0, False, 103.0), [])  # same object: once

    def test_cooldown_across_objects(self):
        self.e.check(det(CENTER_BOTTOM, obj="a"), (80, 20), 0, False, 100.0)
        self.assertTrue(self.e.check(det(CENTER_BOTTOM, obj="a"), (80, 20), 0, False, 101.5))
        self.e.check(det(CENTER_BOTTOM, obj="b"), (80, 20), 0, False, 110.0)
        self.assertEqual(self.e.check(det(CENTER_BOTTOM, obj="b"), (80, 20), 0, False, 112.0), [])
        self.e.check(det(CENTER_BOTTOM, obj="c"), (80, 20), 0, False, 170.0)
        self.assertTrue(self.e.check(det(CENTER_BOTTOM, obj="c"), (80, 20), 0, False, 171.5))

    def test_outside_zone_by_pose(self):
        """Same pixel box, camera turned away: absolute point is outside the zone -> no hit."""
        self.e.check(det(CENTER_BOTTOM), (50, 20), 0, False, 100.0)
        self.assertEqual(self.e.check(det(CENTER_BOTTOM), (50, 20), 0, False, 102.0), [])

    def test_moving_or_unknown_pose_ignored(self):
        self.e.check(det(CENTER_BOTTOM), (80, 20), 0, True, 100.0)
        self.assertEqual(self.e.check(det(CENTER_BOTTOM), (80, 20), 0, True, 102.0), [])
        self.assertEqual(self.e.check(det(CENTER_BOTTOM), None, 0, False, 103.0), [])

    def test_uncertainty_label_score_filters(self):
        for d, unc in ((det(CENTER_BOTTOM, label="person"), 0), (det(CENTER_BOTTOM, score=0.3), 0), (det(CENTER_BOTTOM), 9)):
            self.e.check(d, (80, 20), unc, False, 100.0)
            self.assertEqual(self.e.check(d, (80, 20), unc, False, 102.0), [])

    def test_leaving_resets_dwell(self):
        self.e.check(det(CENTER_BOTTOM), (80, 20), 0, False, 100.0)
        self.e.check(det(CENTER_BOTTOM), (50, 20), 0, False, 100.5)     # left the zone
        self.assertEqual(self.e.check(det(CENTER_BOTTOM), (80, 20), 0, False, 101.2), [])
        self.assertTrue(self.e.check(det(CENTER_BOTTOM), (80, 20), 0, False, 102.3))

    def test_schedule(self):
        cfg = {**CFG, "zones": [{**CFG["zones"][0], "schedule": ["00:00-00:00"]}]}  # empty window
        e = ZoneEngine.from_config(cfg)
        e.check(det(CENTER_BOTTOM), (80, 20), 0, False, 100.0)
        self.assertEqual(e.check(det(CENTER_BOTTOM), (80, 20), 0, False, 102.0), [])

    def test_bad_config(self):
        with self.assertRaises(ValueError):
            ZoneEngine.from_config({**CFG, "zones": [{**CFG["zones"][0], "camera": "nope"}]})
        with self.assertRaises(ValueError):
            ZoneEngine.from_config({**CFG, "zones": [{**CFG["zones"][0], "typo": 1}]})

    def test_empty_config(self):
        self.assertEqual(ZoneEngine.from_config(None).zones, [])


class HysteresisTest(unittest.TestCase):
    """Real-world pattern: weak first frames, one frame jittering just outside, confirmation later."""

    def engine(self, **kw):
        cfg = {**CFG, "zones": [{**CFG["zones"][0], "dwell_s": 3.0, "min_score": 0.7, **kw}]}
        return ZoneEngine.from_config(cfg, {"cam1"})

    def feed(self, e, frames):
        hits = []
        for t, score, box in frames:
            hits += e.check(det(box, score=score), (80, 20), 0, False, t)
        return hits

    OUT = (0.45, 0.3, 0.55, 0.9)   # bottom 0.9 -> tilt -20: outside [1, 45]
    FRAMES = [(0, 0.52, CENTER_BOTTOM), (1, 0.51, CENTER_BOTTOM), (1.6, 0.51, OUT), (2.5, 0.52, CENTER_BOTTOM), (3.1, 0.79, CENTER_BOTTOM)]

    def test_strict_defaults_miss_it(self):
        self.assertEqual(self.feed(self.engine(), self.FRAMES), [])

    def test_frame_gate_grace_confirms(self):
        hits = self.feed(self.engine(frame_min_score=0.45, exit_grace_s=2.0), self.FRAMES)
        self.assertEqual(len(hits), 1)
        self.assertAlmostEqual(hits[0].score, 0.79)

    def test_never_confirmed_never_fires(self):
        frames = [(t, 0.5, CENTER_BOTTOM) for t in range(0, 10)]
        self.assertEqual(self.feed(self.engine(frame_min_score=0.45, exit_grace_s=2.0), frames), [])

    def test_long_exit_resets(self):
        frames = [(0, 0.8, CENTER_BOTTOM), (1, 0.8, self.OUT), (4, 0.8, CENTER_BOTTOM), (5, 0.8, CENTER_BOTTOM)]
        self.assertEqual(self.feed(self.engine(exit_grace_s=2.0), frames), [])


class RestrictedAreaTest(unittest.TestCase):
    """Whole-view zone for people, muted by a known identity (face/sub_label), repeating while unknown."""

    CFG = {"zones": [{"name": "room", "camera": "camX", "alert": "restricted", "labels": ["person"],
                      "min_score": 0.6, "dwell_s": 2.0, "cooldown_s": 0, "repeat_s": 10,
                      "exclude_sub_labels": ["Owner"], "exclude_hold_s": 60}]}

    def e(self):
        return ZoneEngine.from_config(self.CFG, {"camX"})

    def test_whole_view_needs_no_pose_and_repeats(self):
        e, hits = self.e(), []
        for t in range(0, 25):
            hits += e.check(det(CENTER_BOTTOM, label="person", cam="camX", obj="p"), None, 99, True, float(t))
        self.assertEqual([h.ts for h in hits], [2.0, 12.0, 22.0])
        self.assertIsNone(hits[0].as_dict()["abs"])

    def test_known_identity_mutes(self):
        e, hits = self.e(), []
        for t in range(0, 30):
            sub = "owner" if t >= 5 else None   # recognised after 5 s
            hits += e.check(det(CENTER_BOTTOM, label="person", cam="camX", obj="p", sub_label=sub), None, 0, False,
                            float(t))
        self.assertEqual([h.ts for h in hits], [2.0])            # sounded once, stopped when recognised
        # a stranger while the owner is (recently) there is muted too, until exclude_hold_s expires
        self.assertEqual(e.check(det(CENTER_BOTTOM, label="person", cam="camX", obj="q"), None, 0, False, 40.0), [])
        later = [h for t in range(100, 104) for h in
                 e.check(det(CENTER_BOTTOM, label="person", cam="camX", obj="r"), None, 0, False, float(t))]
        self.assertEqual(len(later), 1)

    def test_known_identity_before_dwell_never_fires(self):
        e = self.e()
        hits = [h for t in range(0, 10) for h in
                e.check(det(CENTER_BOTTOM, label="person", cam="camX", obj="p", sub_label="Owner"), None, 0, False,
                        float(t))]
        self.assertEqual(hits, [])

    def test_tick_completes_dwell_for_a_still_object(self):
        # Frigate sends new + one update, then nothing while the person stands still
        e = self.e()
        hits = e.check(det(CENTER_BOTTOM, label="person", cam="camX", obj="p"), None, 0, False, 0.0)
        hits += e.check(det(CENTER_BOTTOM, label="person", cam="camX", obj="p"), None, 0, False, 1.0)
        for t in range(2, 25):
            hits += e.tick(float(t))
        self.assertEqual([h.ts for h in hits], [2.0, 12.0, 22.0])
        e.check(det(CENTER_BOTTOM, label="person", cam="camX", obj="p", ended=True), None, 0, False, 25.0)
        self.assertEqual(e.tick(40.0), [])

    def test_half_rectangle_rejected(self):
        with self.assertRaises(ValueError):
            ZoneEngine.from_config({"zones": [{"name": "x", "camera": "camX", "pan": [1, 2]}]}, {"camX"})


class HoldCameraTest(unittest.TestCase):
    """hold_camera_margin: do not move the camera while a zone is still measuring dwell for the object."""

    def eng(self, **extra):
        import copy
        cfg = copy.deepcopy(CFG)
        cfg["zones"][0].update({"hold_camera_margin": 5.0, "hold_camera_max_s": 10.0, **extra})
        return ZoneEngine.from_config(cfg, cameras={"cam1"})

    def test_holds_inside_and_near_zone(self):
        e = self.eng()
        self.assertTrue(e.holds_camera(det(CENTER_BOTTOM), (80, 20), 0.0, False, 0.0))   # tilt 20: inside
        e2 = self.eng()
        self.assertTrue(e2.holds_camera(det(CENTER_BOTTOM), (80, 47), 0.0, False, 0.0))  # tilt 47: 2 over, in margin

    def test_no_hold_far_outside(self):
        e = self.eng()
        self.assertFalse(e.holds_camera(det(CENTER_BOTTOM), (80, 70), 0.0, False, 0.0))

    def test_no_hold_without_option(self):
        e = ZoneEngine.from_config(CFG, cameras={"cam1"})
        self.assertFalse(e.holds_camera(det(CENTER_BOTTOM), (80, 20), 0.0, False, 0.0))

    def test_hold_expires(self):
        e = self.eng()
        self.assertTrue(e.holds_camera(det(CENTER_BOTTOM), (80, 20), 0.0, False, 0.0))
        self.assertTrue(e.holds_camera(det(CENTER_BOTTOM), (80, 20), 0.0, False, 9.0))
        self.assertFalse(e.holds_camera(det(CENTER_BOTTOM), (80, 20), 0.0, False, 11.0))

    def test_no_hold_after_alert_or_low_score_or_moving(self):
        e = self.eng()
        e.check(det(CENTER_BOTTOM), (80, 20), 0.0, False, 0.0)
        e.check(det(CENTER_BOTTOM), (80, 20), 0.0, False, 1.5)   # dwell 1.0 s reached -> fires
        self.assertFalse(e.holds_camera(det(CENTER_BOTTOM), (80, 20), 0.0, False, 1.6))
        e = self.eng()
        self.assertFalse(e.holds_camera(det(CENTER_BOTTOM, score=0.3), (80, 20), 0.0, False, 0.0))
        self.assertFalse(e.holds_camera(det(CENTER_BOTTOM), (80, 20), 0.0, True, 0.0))
        self.assertFalse(e.holds_camera(det(CENTER_BOTTOM), None, 0.0, False, 0.0))


class FrigateZonesTest(unittest.TestCase):
    """`frigate_zones`: a whole-view zone (fixed camera) that only counts objects Frigate reports inside one of its
    own zones (MQTT after.current_zones). No calibration needed."""

    def engine(self, fz):
        return ZoneEngine.from_config({"zones": [{"name": "porch", "camera": "fix1", "alert": "a", "labels": ["person"],
                                                  "min_score": 0.5, "dwell_s": 1.0, "frigate_zones": fz}]}, {"fix1"})

    def d(self, zones, obj="p"):
        return Detection(camera="fix1", label="person", box=(0.1, 0.1, 0.3, 0.6), score=0.9, frame_time=0, obj_id=obj,
                         zones=tuple(zones))

    def test_only_inside_named_frigate_zone(self):
        e = self.engine(["porch_area"])
        e.check(self.d([]), None, 0, False, 100.0)
        self.assertEqual(e.check(self.d(["street"]), None, 0, False, 102.0), [])
        e.check(self.d(["porch_area"], obj="q"), None, 0, False, 110.0)
        self.assertEqual([h.zone for h in e.check(self.d(["porch_area"], obj="q"), None, 0, False, 111.5)], ["porch"])

    def test_empty_means_whole_view_and_bad_value_rejected(self):
        e = self.engine([])
        e.check(self.d([]), None, 0, False, 100.0)
        self.assertTrue(e.check(self.d([]), None, 0, False, 101.5))
        with self.assertRaises(ValueError):
            self.engine([1])

    def test_parsed_from_mqtt_event(self):
        import ptz_tracker as pt
        ev = {"type": "update", "after": {"camera": "fix1", "label": "person", "box": [10, 10, 50, 90], "score": 0.9,
                                          "id": "x", "frame_time": 1.0, "current_zones": ["porch_area"]}}
        self.assertEqual(pt.detection_from_event(ev, {"fix1": (100, 100)}).zones, ("porch_area",))


if __name__ == "__main__":
    unittest.main()


class PersonVsLowObjectTest(unittest.TestCase):
    """min_box_h tells a standing person from a dog; min_frames/max_stale_s count real detector frames, so a
    detection re-fed by tick() (no new frame) cannot complete the dwell on its own."""

    CFG = {"zones": [{"name": "room", "camera": "camX", "alert": "restricted", "labels": ["person"],
                      "min_score": 0.6, "dwell_s": 2.0, "cooldown_s": 0, "min_box_h": 0.3,
                      "min_frames": 3, "max_stale_s": 1.5}]}

    def e(self):
        return ZoneEngine.from_config(self.CFG, {"camX"})

    @staticmethod
    def d(box, ft, obj="p"):
        x = det(box, label="person", cam="camX", obj=obj)
        return x._replace(frame_time=ft) if hasattr(x, "_replace") else type(x)(**{**x.__dict__, "frame_time": ft})

    def test_tall_person_fires(self):
        e, hits = self.e(), []
        for i in range(12):   # 4 fps, box 0.6 tall
            t = i * 0.25
            hits += e.check(self.d((0.4, 0.3, 0.6, 0.9), 100 + t), None, 0, False, t)
        self.assertEqual(len(hits), 1)
        self.assertAlmostEqual(hits[0].ts, 2.0)

    def test_low_box_dog_like_never_fires(self):
        e, hits = self.e(), []
        for i in range(40):
            t = i * 0.25
            hits += e.check(self.d((0.6, 0.78, 0.8, 1.0), 100 + t), None, 0, False, t)   # 0.22 tall
        self.assertEqual(hits, [])

    def test_tall_once_is_enough(self):
        e, hits = self.e(), []
        for i in range(12):   # crouching person: tall only in the first frame
            t = i * 0.25
            box = (0.4, 0.3, 0.6, 0.9) if i == 0 else (0.4, 0.75, 0.6, 0.95)
            hits += e.check(self.d(box, 100 + t), None, 0, False, t)
        self.assertEqual(len(hits), 1)

    def test_few_frames_then_silence_does_not_fire_via_tick(self):
        e = self.e()
        hits = []
        for i in range(3):   # 3 frames in 0.5 s, then Frigate goes quiet
            hits += e.check(self.d((0.4, 0.3, 0.6, 0.9), 100 + i * 0.25), None, 0, False, i * 0.25)
        for t in (1.0, 2.1, 3.0, 4.0):   # dwell would complete at 2.0 s, but the last real frame is >1.5 s old
            hits += e.tick(t)
        self.assertEqual(hits, [])

    def test_too_few_frames(self):
        e = self.e()
        hits = []
        for t in (0.0, 2.5):   # only 2 distinct frames
            hits += e.check(self.d((0.4, 0.3, 0.6, 0.9), 100 + t), None, 0, False, t)
        self.assertEqual(hits, [])


class PersonHeadHeightTest(unittest.TestCase):
    """max_box_top: a dog close to the lens can be as tall as a far person, but its top stays low."""

    CFG = {"zones": [{"name": "room", "camera": "camX", "alert": "restricted", "labels": ["person"],
                      "min_score": 0.6, "dwell_s": 1.0, "cooldown_s": 0, "min_box_h": 0.3, "max_box_top": 0.5}]}

    def run_boxes(self, box):
        e, hits = ZoneEngine.from_config(self.CFG, {"camX"}), []
        for i in range(12):
            hits += e.check(det(box, label="person", cam="camX", obj="o"), None, 0, False, i * 0.25)
        return hits

    def test_far_person_head_high_fires(self):
        self.assertEqual(len(self.run_boxes((0.4, 0.05, 0.5, 0.65))), 1)

    def test_near_dog_tall_but_low_never_fires(self):
        self.assertEqual(self.run_boxes((0.37, 0.58, 0.52, 0.95)), [])   # 0.37 tall, top at 0.58

    def test_default_is_off(self):
        cfg = {"zones": [dict(self.CFG["zones"][0])]}
        del cfg["zones"][0]["max_box_top"]
        e, hits = ZoneEngine.from_config(cfg, {"camX"}), []
        for i in range(12):
            hits += e.check(det((0.37, 0.58, 0.52, 0.95), label="person", cam="camX", obj="o"), None, 0, False, i * 0.25)
        self.assertEqual(len(hits), 1)


class WelcomeAlertTest(unittest.TestCase):
    """welcome_alert: a recognised (excluded) identity fires a greeting once per exclude_hold_s, never the alarm."""

    CFG = {"zones": [{"name": "room", "camera": "camX", "alert": "restricted", "labels": ["person"],
                      "min_score": 0.6, "dwell_s": 1.0, "cooldown_s": 0, "exclude_sub_labels": ["alice"],
                      "exclude_hold_s": 60, "welcome_alert": "welcome"}]}

    def test_greets_once_and_mutes_alarm(self):
        e, hits = ZoneEngine.from_config(self.CFG, {"camX"}), []
        for i in range(20):
            d = det((0.4, 0.1, 0.6, 0.9), label="person", cam="camX", obj="o")
            d = det((0.4, 0.1, 0.6, 0.9), label="person", cam="camX", obj="o", sub_label="alice")
            hits += e.check(d, None, 0, False, i * 0.25)
        self.assertEqual([h.alert for h in hits], ["welcome"])
        self.assertEqual(hits[0].identity, "alice")
        self.assertEqual(hits[0].as_dict()["identity"], "alice")

    def test_unknown_still_alarms(self):
        e, hits = ZoneEngine.from_config(self.CFG, {"camX"}), []
        for i in range(20):
            hits += e.check(det((0.4, 0.1, 0.6, 0.9), label="person", cam="camX", obj="o"), None, 0, False, i * 0.25)
        self.assertEqual([h.alert for h in hits], ["restricted"])


class WelcomeConfidenceTest(unittest.TestCase):
    """welcome_named_min: high-confidence identity -> greeting by name; lower -> anonymous greeting, never alarm."""

    CFG = {"zones": [{"name": "room", "camera": "camX", "alert": "restricted", "labels": ["person"],
                      "min_score": 0.6, "dwell_s": 1.0, "cooldown_s": 0, "exclude_sub_labels": ["alice"],
                      "exclude_hold_s": 60, "welcome_alert": "welcome", "welcome_named_min": 0.9}]}

    def run_score(self, sc):
        e, hits = ZoneEngine.from_config(self.CFG, {"camX"}), []
        for i in range(20):
            d = det((0.4, 0.1, 0.6, 0.9), label="person", cam="camX", obj="o", sub_label="alice")
            d.sub_label_score = sc
            hits += e.check(d, None, 0, False, i * 0.25)
        return hits

    def test_high_confidence_named(self):
        h = self.run_score(0.95)
        self.assertEqual([(x.alert, x.identity) for x in h], [("welcome", "alice")])

    def test_mid_confidence_anonymous(self):
        h = self.run_score(0.86)
        self.assertEqual([(x.alert, x.identity, x.candidate) for x in h], [("welcome", "", "alice")])
        self.assertEqual(h[0].as_dict()["identity_score"], 0.86)

    def test_unknown_score_named(self):
        self.assertEqual(self.run_score(None)[0].identity, "alice")


class IdentityGraceTest(unittest.TestCase):
    """identity_grace_s: an unnamed object waits for recognition before the first alarm; a late name -> welcome only."""

    CFG = {"zones": [{"name": "room", "camera": "camX", "alert": "restricted", "labels": ["person"],
                      "min_score": 0.6, "dwell_s": 1.0, "cooldown_s": 0, "exclude_sub_labels": ["alice"],
                      "exclude_hold_s": 60, "welcome_alert": "welcome", "identity_grace_s": 5.0}]}

    def feed(self, cfg, name_at=None, until=10.0, obj="o"):
        e, hits = ZoneEngine.from_config(cfg, {"camX"}), []
        t = 0.0
        while t <= until:
            sub = "alice" if name_at is not None and t >= name_at else None
            hits += [(round(t, 2), h.alert) for h in
                     e.check(det((0.4, 0.1, 0.6, 0.9), label="person", cam="camX", obj=obj, sub_label=sub),
                             None, 0, False, t)]
            t += 0.25
        return hits

    def test_unnamed_alarms_when_grace_expires(self):
        self.assertEqual(self.feed(self.CFG), [(5.0, "restricted")])

    def test_named_within_grace_never_alarms(self):
        self.assertEqual(self.feed(self.CFG, name_at=3.0), [(3.0, "welcome")])

    def test_named_after_grace_alarm_then_welcome(self):
        self.assertEqual(self.feed(self.CFG, name_at=7.0), [(5.0, "restricted"), (7.0, "welcome")])

    def test_non_excluded_name_not_delayed(self):
        e, hits = ZoneEngine.from_config(self.CFG, {"camX"}), []
        for i in range(12):
            hits += e.check(det((0.4, 0.1, 0.6, 0.9), label="person", cam="camX", obj="o", sub_label="bob"),
                            None, 0, False, i * 0.25)
        self.assertEqual([h.alert for h in hits], ["restricted"])
        self.assertEqual(hits[0].ts, 1.0)

    def test_tick_completes_grace_without_new_frames(self):
        e = ZoneEngine.from_config(self.CFG, {"camX"})
        self.assertEqual(e.check(det((0.4, 0.1, 0.6, 0.9), label="person", cam="camX", obj="o"), None, 0, False, 0.0), [])
        self.assertEqual(e.tick(4.0), [])
        self.assertEqual([h.alert for h in e.tick(5.0)], ["restricted"])

    def test_left_before_grace_no_alarm(self):
        e = ZoneEngine.from_config(self.CFG, {"camX"})
        for i in range(8):
            e.check(det((0.4, 0.1, 0.6, 0.9), label="person", cam="camX", obj="o"), None, 0, False, i * 0.5)
        e.check(det((0.4, 0.1, 0.6, 0.9), label="person", cam="camX", obj="o", ended=True), None, 0, False, 4.0)
        self.assertEqual(e.tick(6.0), [])

    def test_default_off_keeps_dwell_timing(self):
        cfg = {"zones": [dict(self.CFG["zones"][0], identity_grace_s=0)]}
        self.assertEqual(self.feed(cfg, until=3.0), [(1.0, "restricted")])
        self.assertEqual(ZoneEngine.from_config({"zones": [{"name": "z", "camera": "camX"}]}).zones[0]
                         .identity_grace_s, 0.0)


class OverlapLabelTest(unittest.TestCase):
    """overlap_labels: an animal the detector labels as BOTH dog and person must not fire the person zone."""

    CFG = {"zones": [{"name": "room", "camera": "camX", "alert": "restricted", "labels": ["person"],
                      "min_score": 0.6, "dwell_s": 1.0, "cooldown_s": 0, "overlap_labels": ["dog"]}]}

    def feed(self, dog_box, person_box=(0.35, 0.2, 0.5, 0.52)):
        e, hits = ZoneEngine.from_config(self.CFG, {"camX"}), []
        for i in range(20):
            t = i * 0.25
            e.check(det(dog_box, label="dog", cam="camX", obj="d"), None, 0, False, t)
            hits += e.check(det(person_box, label="person", cam="camX", obj="p"), None, 0, False, t + 0.01)
        return hits, e

    def test_same_box_as_dog_never_fires(self):
        hits, e = self.feed((0.34, 0.22, 0.5, 0.5))
        self.assertEqual(hits, [])
        self.assertGreater(e.suppressed["room"], 0)

    def test_person_walking_a_dog_still_fires(self):   # small dog box at the feet of a tall person
        hits, _ = self.feed((0.40, 0.75, 0.48, 0.9), person_box=(0.35, 0.1, 0.5, 0.92))
        self.assertEqual(len(hits), 1)

    def test_default_off(self):
        cfg = {"zones": [dict(self.CFG["zones"][0])]}
        del cfg["zones"][0]["overlap_labels"]
        e, hits = ZoneEngine.from_config(cfg, {"camX"}), []
        for i in range(20):
            e.check(det((0.34, 0.22, 0.5, 0.5), label="dog", cam="camX", obj="d"), None, 0, False, i * 0.25)
            hits += e.check(det((0.35, 0.2, 0.5, 0.52), label="person", cam="camX", obj="p"), None, 0, False, i * 0.25)
        self.assertEqual(len(hits), 1)


class DwellOnFramesTest(unittest.TestCase):
    """Detections that arrive late in a burst: wall-clock dwell is short, camera-time dwell is real."""

    def _engine(self, on):
        import copy
        cfg = copy.deepcopy(CFG)
        cfg["zones"][0].update({"dwell_s": 3.0, "dwell_on_frames": on})
        return ZoneEngine.from_config(cfg, {"cam1"})

    def _feed(self, e, ft, now):
        d = Detection(camera="cam1", label="dog", box=CENTER_BOTTOM, score=0.8, frame_time=ft, obj_id="a")
        return e.check(d, (80, 20), 0, False, now)

    def test_burst_fires_on_camera_time(self):
        e = self._engine(True)
        self.assertEqual(self._feed(e, 1000.0, 1006.0), [])
        self.assertEqual(len(self._feed(e, 1003.7, 1007.0)), 1)   # 3.7 s apart on camera, 1 s on arrival

    def test_default_keeps_wall_clock(self):
        e = self._engine(False)
        self._feed(e, 1000.0, 1006.0)
        self.assertEqual(self._feed(e, 1003.7, 1007.0), [])

    def test_short_camera_span_does_not_fire(self):
        e = self._engine(True)
        self._feed(e, 1000.0, 1006.0)
        self.assertEqual(self._feed(e, 1001.0, 1007.0), [])


class CameraTimeDwellTest(unittest.TestCase):
    """The dwell of a zone that counts camera frames is measured on CAMERA time (frame_time), not on the
    MQTT delivery clock: a burst delivered 5 s late must neither fire nor cut a real dwell."""

    CFG = {"calibration": {"cam1": {"pan_units_per_frame": 20.0, "tilt_units_per_frame": 100.0, "pan_sign": -1,
                                    "tilt_sign": 1}},
           "defaults": {"labels": ["dog"], "min_score": 0.6, "dwell_s": 3.0, "cooldown_s": 60},
           "zones": [{"name": "counter", "camera": "cam1", "pan": [76, 101], "tilt": [1, 45], "alert": "counter_alert",
                      "dwell_on_frames": True, "exit_grace_s": 2.0}]}

    def engine(self, **kw):
        import copy
        cfg = copy.deepcopy(self.CFG)
        cfg["zones"][0].update(kw)
        return ZoneEngine.from_config(cfg, {"cam1"})

    def feed(self, e, ft, now, score=0.8, box=CENTER_BOTTOM, pose=(80, 20), obj="a"):
        d = Detection(camera="cam1", label="dog", box=box, score=score, frame_time=ft, obj_id=obj)
        return e.check(d, pose, 0, False, now)

    def test_dwell_uses_camera_time_not_delivery_clock(self):
        """Two frames 0.6 s apart on the camera but delivered 5 s apart: no alert (the delivery clock cannot fire it)."""
        e = self.engine()
        self.assertEqual(self.feed(e, 1000.0, 1005.0), [])
        self.assertEqual(self.feed(e, 1000.6, 1010.0), [])   # now - since = 5 s, but the camera span is 0.6 s

    def test_dwell_accumulates_over_camera_frames(self):
        """Six frames 0.6 s apart on the camera (3 s span) delivered 5 s apart: the alert fires."""
        e = self.engine()
        hits = []
        for i in range(6):
            hits += self.feed(e, 1000.0 + 0.6 * i, 1005.0 + 5.0 * i)
        self.assertEqual([h.alert for h in hits], ["counter_alert"])

    def test_real_exit_resets_dwell(self):
        """A frame outside the zone ends the dwell: the frames seen before do not add up to an alert."""
        e = self.engine()
        self.feed(e, 1000.0, 1000.0)
        self.feed(e, 1000.6, 1000.6)
        self.feed(e, 1020.0, 1020.0, pose=(50, 20))        # the camera left the zone (pose projects outside)
        self.assertEqual(self.feed(e, 1021.0, 1021.0), [])  # dwell restarted: one frame is not a dwell

    def test_silence_gap_resets(self):
        """More than dwell_s + exit_grace_s of camera time without a sighting restarts the dwell."""
        e = self.engine()
        self.feed(e, 1000.0, 1000.0)
        self.feed(e, 1006.0, 1001.0)          # delivered fast, but 6 s of camera time went by (> 3 + 2)
        self.assertEqual(self.feed(e, 1007.0, 1002.0), [])

    def test_gap_inside_tolerance_keeps_dwell(self):
        """A camera gap shorter than dwell_s + exit_grace_s does not restart the dwell."""
        e = self.engine()
        self.feed(e, 1000.0, 1000.0)
        self.assertEqual(len(self.feed(e, 1004.0, 1004.0)), 1)


class HistoricBurstCaseTest(unittest.TestCase):
    """Replay of a real incident (kitchen camera, spot zone): the two frames of the pet on the
    counter were delivered in a burst ~3 s late, so the alert never fired. The camera-time gap
    between the frames is under 5 s, so the dwell must survive it."""

    CAM = "kitchen"

    CFG = {"calibration": {CAM: {"pan_units_per_frame": 21.47, "tilt_units_per_frame": 104.2,
                                 "pan_sign": -1, "tilt_sign": 1}},
           "defaults": {"labels": ["dog"], "min_score": 0.6, "dwell_s": 3, "cooldown_s": 60,
                        "anchor": "bottom", "max_uncertainty": 4},
           "zones": [{"name": "counter", "camera": CAM, "pan": [103, 111], "tilt": [-7, 25.5],
                      "alert": "dog_counter", "min_score": 0.45, "frame_min_score": 0.3, "dwell_s": 3,
                      "dwell_on_frames": True, "exit_grace_s": 2, "min_box_h": 0.19, "hold_margin": 1,
                      "hold_camera_margin": 5, "hold_camera_max_s": 12}]}

    # (frame_time, delivery time, box, score): camera gap 4.79 s, delivery gap 5.01 s
    FRAMES = [(1798411886.923, 1798411890.004, (0.153, 0.126, 0.24, 0.343), 0.80),
              (1798411891.713, 1798411895.013, (0.075, 0.185, 0.176, 0.464), 0.67)]

    def test_case_historico(self):
        e = ZoneEngine.from_config(self.CFG, {self.CAM})
        hits = []
        for ft, now, box, score in self.FRAMES:
            d = Detection(camera=self.CAM, label="dog", box=box, score=score, frame_time=ft,
                          obj_id="historic-burst-case")
            hits += e.check(d, (100.5, 6.72), 0.0, False, now)
        self.assertEqual([(h.zone, h.alert) for h in hits], [("counter", "dog_counter")])
        self.assertAlmostEqual(hits[0].score, 0.80)


class MaxRepeatsTest(unittest.TestCase):
    def _engine(self, cap):
        import copy
        cfg = copy.deepcopy(CFG)
        cfg["zones"][0].update({"repeat_s": 10, "cooldown_s": 0, "max_repeats": cap})
        return ZoneEngine.from_config(cfg, {"cam1"})

    def _fires(self, e, until):
        n = 0
        for t in range(0, until):
            n += len(e.check(det(CENTER_BOTTOM), (80, 20), 0, False, 100.0 + t))
        return n

    def test_cap(self):
        self.assertEqual(self._fires(self._engine(3), 200), 4)   # first alert + 3 repeats

    def test_no_cap_by_default(self):
        self.assertGreater(self._fires(self._engine(-1), 200), 10)

    def test_new_object_resets(self):
        e = self._engine(0)
        self.assertEqual(self._fires(e, 50), 1)
        e.check(det(CENTER_BOTTOM, ended=True), (80, 20), 0, False, 160.0)
        self.assertEqual(len(e.check(det(CENTER_BOTTOM), (80, 20), 0, False, 170.0)), 0)  # dwell restarts
        self.assertEqual(len(e.check(det(CENTER_BOTTOM), (80, 20), 0, False, 172.0)), 1)
