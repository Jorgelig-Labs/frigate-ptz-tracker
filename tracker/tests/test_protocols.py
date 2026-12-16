"""Layered configuration: site-wide defaults < protocols (profiles, zone templates, alert defaults) < camera.
Generic: no site data."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import alert_player as ap  # noqa: E402
import config as tc  # noqa: E402
from controller import CameraConfig, Detection  # noqa: E402
from zones import ZoneEngine  # noqa: E402

GEO = {"track": [{"angle": [0, 60], "elevation": [1, 70]}], "home": [30, 14]}


def cam(**kw):
    return {"name": "c", "allow_live": True, "geofence": GEO, "ptz_backend": "sim", **kw}


class ProfileCompositionTest(unittest.TestCase):
    def resolve(self, raw, defaults=None):
        origins = {}
        r = tc.resolve_camera(raw, defaults or {}, tc.profile_dirs({}, {}), origins)
        return r, origins

    def test_second_profile_only_adds_targets_and_policy(self):
        pets = tc.load_profile("pets", tc.profile_dirs({}, {}))
        r, _ = self.resolve(cam(profile=["pets", "people"], allow_person_tracking=True))
        c = CameraConfig.from_dict(r)
        self.assertEqual(c.labels, ["dog", "cat", "person"])
        self.assertEqual(c.min_score, pets["min_score"])          # base scalars stay the first profile's
        self.assertEqual(c.deadzone_x, pets["deadzone_x"])
        self.assertEqual(c.person_policy, "follow")
        self.assertNotIn("person", c.privacy_labels)
        self.assertEqual(c.spec("person").min_score, 0.7)        # the added protocol keeps its own filters

    def test_people_protocol_still_needs_the_camera_opt_in(self):
        r, _ = self.resolve(cam(profile=["pets", "people"]))
        with self.assertRaises(ValueError):
            CameraConfig.from_dict(r)

    def test_target_overrides_drop_and_tune(self):
        r, _ = self.resolve(cam(profile=["pets", "people"], allow_person_tracking=True,
                                target_overrides={"cat": None, "person": {"priority": 5}}))
        c = CameraConfig.from_dict(r)
        self.assertEqual(c.labels, ["dog", "person"])
        self.assertEqual(c.spec("person").priority, 5)
        with self.assertRaises(ValueError):
            CameraConfig.from_dict({**r, "target_overrides": {"horse": None}})

    def test_layers_and_origins(self):
        r, o = self.resolve(cam(profile="pets", cooldown=9.0), defaults={"cooldown": 7.0, "home_after": 90})
        self.assertEqual((r["cooldown"], r["home_after"]), (9.0, 90))
        self.assertEqual((o["cooldown"], o["home_after"], o["deadzone_x"]), ("camera", "defaults", "profile:pets"))

    def test_single_profile_unchanged(self):
        r, _ = self.resolve(cam(profile="pets"))
        self.assertEqual(CameraConfig.from_dict(r).labels, ["dog", "cat"])


def det(oid, t, box=(0.4, 0.2, 0.6, 0.9), sub=None, ended=False):
    return Detection("c", "person", box, 0.9, t, oid, sub_label=sub, ended=ended)


class ZoneTemplateAndPersonScopeTest(unittest.TestCase):
    def engine(self, **over):
        return ZoneEngine.from_config({
            "templates": {"restricted": {"labels": ["person"], "min_score": 0.6, "dwell_s": 1, "cooldown_s": 0,
                                         "exclude_sub_labels": ["ana", "bob"], "exclude_hold_s": 600,
                                         "welcome_alert": "hello", "exempt_scope": "person", "reappear_s": 60}},
            "zones": [{"name": "z", "camera": "c", "template": "restricted", "alert": "alarm", **over}]}, {"c"})

    def feed(self, eng, d, n=3, pose=(10.0, 5.0)):
        out = []
        for i in range(n):
            out += eng.check(Detection(d.camera, d.label, d.box, d.score, d.frame_time + i, d.obj_id,
                                       sub_label=d.sub_label, ended=d.ended), pose, 0, False, d.frame_time + i)
        return out

    def test_template_and_unknown_template(self):
        self.assertEqual(self.engine().zones[0].exempt_scope, "person")
        with self.assertRaises(ValueError):
            ZoneEngine.from_config({"zones": [{"name": "z", "camera": "c", "template": "nope"}]}, {"c"})

    def test_known_person_does_not_mute_a_stranger(self):
        e = self.engine()
        hits = self.feed(e, det("ana1", 0, sub="ana"))
        self.assertEqual([h.alert for h in hits], ["hello"])
        hits = self.feed(e, det("x1", 10, box=(0.0, 0.2, 0.2, 0.9)))   # ana still on screen: someone else
        self.assertIn("alarm", [h.alert for h in hits])

    def test_each_identity_gets_its_own_welcome(self):
        e = self.engine()
        self.assertEqual([h.identity for h in self.feed(e, det("a", 0, sub="ana"))], ["ana"])
        self.assertEqual([h.identity for h in self.feed(e, det("b", 5, sub="bob"))], ["bob"])
        self.assertEqual(self.feed(e, det("a2", 30, sub="ana")), [])          # same identity, < exclude_hold_s

    def test_track_break_near_the_known_person_inherits(self):
        e = self.engine()
        self.feed(e, det("a", 0, sub="ana"))
        e.check(det("a", 3, sub="ana", ended=True), (10.0, 5.0), 0, False, 3)
        self.assertEqual(self.feed(e, det("n", 20, box=(0.42, 0.2, 0.62, 0.9))), [])   # same place, 17 s later

    def test_far_or_late_reappearance_alarms(self):
        e = self.engine()
        self.feed(e, det("a", 0, sub="ana"))
        e.check(det("a", 3, sub="ana", ended=True), (10.0, 5.0), 0, False, 3)
        self.assertIn("alarm", [h.alert for h in self.feed(e, det("far", 10, box=(0.0, 0.1, 0.1, 0.9)))])
        e2 = self.engine()
        self.feed(e2, det("a", 0, sub="ana"))
        e2.check(det("a", 3, sub="ana", ended=True), (10.0, 5.0), 0, False, 3)
        self.assertIn("alarm", [h.alert for h in self.feed(e2, det("late", 200))])

    def test_hybrid_greets_each_identity_but_keeps_the_zone_quiet(self):
        e = self.engine(exempt_scope="hybrid")
        self.assertEqual([h.identity for h in self.feed(e, det("a", 0, sub="ana"))], ["ana"])
        self.assertEqual([h.identity for h in self.feed(e, det("b", 5, sub="bob"))], ["bob"])   # not swallowed
        self.assertEqual(self.feed(e, det("x", 10, box=(0.0, 0.2, 0.2, 0.9))), [])         # zone still quiet

    def test_zone_scope_keeps_the_old_behaviour(self):
        e = self.engine(exempt_scope="zone")
        self.feed(e, det("a", 0, sub="ana"))
        self.assertEqual(self.feed(e, det("x", 10, box=(0.0, 0.2, 0.2, 0.9))), [])   # whole zone muted


class AlertDefaultsTest(unittest.TestCase):
    def test_merge_and_opt_out(self):
        cfg = {"alert_defaults": {"cooldown_s": 30, "notify": {"to": ["phone"], "min_gap_s": 120},
                                  "clip": {"pre_s": 10, "post_s": 10}},
               "alerts": {"a": {"notify": {"title": "A"}}, "b": {"cooldown_s": 5, "notify": None},
                          "c": {"clip": {"post_s": 20}}}}
        out = ap.apply_alert_defaults(cfg)["alerts"]
        self.assertEqual(out["a"]["notify"], {"to": ["phone"], "min_gap_s": 120, "title": "A"})
        self.assertEqual(out["a"]["cooldown_s"], 30)
        self.assertNotIn("notify", out["b"])
        self.assertEqual(out["b"]["cooldown_s"], 5)
        self.assertEqual(out["c"]["clip"], {"pre_s": 10, "post_s": 20})
        self.assertEqual(ap.apply_alert_defaults(cfg)["alerts"], out)   # idempotent


if __name__ == "__main__":
    unittest.main()
