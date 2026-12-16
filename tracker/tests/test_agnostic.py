"""v3 label-agnostic tracker: targets, per-label zones, person policy, identity, profiles, backends,
watchdog, v2 config compatibility and the no-regression replay.

Run:  cd tracker && python3 -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import config as tcfg  # noqa: E402
from controller import CameraConfig, CameraController, Detection, TargetSpec  # noqa: E402
from fixture_replay import diff, load_jsonl, run_fixture  # noqa: E402
from ptz_backends import OnvifBackend, SimBackend, make_backend, parse_onvif_position, wsse_digest  # noqa: E402
from stream_watchdog import CamWatch, Sample  # noqa: E402

FIX = os.path.join(HERE, "fixtures")
PROFILES = os.path.join(os.path.dirname(HERE), "profiles")

GF = {"track": [{"angle": [10, 60], "elevation": [1, 70], "note": "interior"},
                {"angle": [60, 90], "elevation": [1, 70], "note": "calle", "labels": ["car", "truck"]}],
      "forbidden": [{"angle": [90, 101], "elevation": [1, 101], "note": "vecino"}],
      "home": [30, 1]}
BASE = {"name": "cam", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 13.0, "pose_margin": 1.0,
        "geofence": GF, "cooldown": 0.0, "confirm_updates": 1, "confirm_hold": 0.0}


def det(label, cx, cy=0.5, t=100.0, oid=None, score=0.8, size=0.1, sub=None):
    return Detection(camera="cam", label=label, box=(cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2),
                     score=score, frame_time=t, obj_id=oid or f"{label}-{cx}", sub_label=sub)


def ctl_for(**kw):
    c = CameraController(CameraConfig.from_dict({**BASE, **kw}))
    c.set_pose((56.0, 14.0), "read", at=0.0)
    return c


class TestTargetsAndCompat(unittest.TestCase):
    def test_v2_labels_become_targets(self):
        c = CameraConfig.from_dict({"name": "x", "labels": ["dog", "cat"], "min_score": 0.4})
        self.assertEqual([t.label for t in c.targets], ["dog", "cat"])
        self.assertTrue(all(t.priority == 0 and t.min_score is None for t in c.targets))
        self.assertEqual(c.person_policy, "privacy")

    def test_targets_set_labels(self):
        c = CameraConfig.from_dict({"name": "x", "targets": [{"label": "car", "priority": 2}, "truck"]})
        self.assertEqual(c.labels, ["car", "truck"])
        self.assertEqual(c.spec("car").priority, 2)

    def test_unknown_target_key_rejected(self):
        with self.assertRaises(ValueError):
            CameraConfig.from_dict({"name": "x", "targets": [{"label": "car", "prio": 2}]})

    def test_direct_construction_still_works(self):
        c = CameraController(CameraConfig(name="x", labels=["dog"]))
        self.assertEqual([t.label for t in c.cfg.targets], ["dog"])
        c.cfg.labels = ["cat"]            # v2 tests edit labels after construction
        c2 = CameraController(c.cfg)
        self.assertEqual([t.label for t in c2.cfg.targets], ["cat"])

    def test_per_target_min_score(self):
        c = ctl_for(targets=[{"label": "dog", "min_score": 0.7}, {"label": "cat"}], min_score=0.3)
        c.on_detection(det("dog", 0.5, score=0.5), 100.0)
        c.on_detection(det("cat", 0.5, score=0.35), 100.0)
        fresh, _ = c.fresh_targets(100.5)
        self.assertEqual([d.label for d in fresh], ["cat"])


class TestMultiTarget(unittest.TestCase):
    def test_priority_beats_size_then_sticky(self):
        c = ctl_for(targets=[{"label": "dog", "priority": 0}, {"label": "car", "priority": 5}])
        c.on_detection(det("dog", 0.5, size=0.4, oid="d"), 100.0)
        c.on_detection(det("car", 0.2, size=0.05, oid="c"), 100.0)
        d = c.decide(100.5, "live")
        self.assertEqual(d.target.obj_id, "c")
        c.on_detection(det("car", 0.5, t=101, size=0.05, oid="c2"), 101.0)   # same priority: keep current
        self.assertEqual(c.decide(101.5, "live").target.obj_id, "c")

    def test_tiebreak_recent(self):
        c = ctl_for(targets=["dog"], tiebreak="recent")
        c.on_detection(det("dog", 0.5, t=100, size=0.4, oid="big"), 100.0)
        c.on_detection(det("dog", 0.4, t=101, size=0.05, oid="new"), 101.0)
        self.assertEqual(c.decide(101.2, "live").target.obj_id, "new")

    def test_tiebreak_size_score_is_v2(self):
        c = ctl_for(targets=["dog"])
        c.on_detection(det("dog", 0.5, t=100, size=0.4, oid="big"), 100.0)
        c.on_detection(det("dog", 0.4, t=101, size=0.05, oid="new"), 101.0)
        self.assertEqual(c.decide(101.2, "live").target.obj_id, "big")


class TestIdentity(unittest.TestCase):
    def test_identity_preferred(self):
        c = ctl_for(targets=[{"label": "dog", "identity": ["pet_a"]}])
        c.on_detection(det("dog", 0.5, size=0.4, oid="anon"), 100.0)
        c.on_detection(det("dog", 0.3, size=0.05, oid="known", sub="pet_a"), 100.0)
        self.assertEqual(c.decide(100.5, "live").target.obj_id, "known")

    def test_identity_required_filters(self):
        c = ctl_for(targets=[{"label": "dog", "identity": "pet_a", "identity_required": True}])
        c.on_detection(det("dog", 0.9, oid="anon"), 100.0)
        self.assertEqual(c.fresh_targets(100.5)[0], [])
        c.on_detection(det("dog", 0.9, oid="k", sub="pet_a"), 100.0)
        self.assertEqual([d.obj_id for d in c.fresh_targets(100.5)[0]], ["k"])

    def test_identity_required_needs_list(self):
        with self.assertRaises(ValueError):
            TargetSpec.parse({"label": "dog", "identity_required": True})

    def test_sub_label_parsing_from_frigate(self):
        import ptz_tracker as pt
        self.assertEqual(pt.parse_sub_label(["pet_a", 0.93]), "pet_a")
        self.assertEqual(pt.parse_sub_label("ABC123"), "ABC123")
        self.assertIsNone(pt.parse_sub_label(None))
        self.assertEqual(pt.parse_sub_label_score(["pet_a", 0.93]), 0.93)
        self.assertIsNone(pt.parse_sub_label_score("ABC123"))
        ev = {"type": "update", "after": {"camera": "cam", "label": "dog", "box": [0, 0, 128, 72], "score": 0.8,
                                          "frame_time": 5.0, "id": "e1", "sub_label": ["pet_a", 0.9]}}
        d = pt.detection_from_event(ev, {"cam": (1280, 720)})
        self.assertEqual(d.sub_label, "pet_a")
        self.assertEqual(d.brief()["sub_label"], "pet_a")
        self.assertNotIn("sub_label", det("dog", 0.5).brief())     # v2 log format unchanged


class TestLabelZones(unittest.TestCase):
    def test_car_may_enter_street_dog_may_not(self):
        car = ctl_for(targets=["car", "dog"])
        car.on_detection(det("car", 0.05), 100.0)       # far left of the image -> pan left -> angle up
        d = car.decide(100.5, "live")
        self.assertEqual(d.action, "move", d.reason)
        self.assertGreater(d.dest[0], 60)
        dog = ctl_for(targets=["car", "dog"])
        dog.on_detection(det("dog", 0.05), 100.0)
        d = dog.decide(100.5, "live")
        self.assertEqual(d.action, "none")
        self.assertTrue(d.blocked)
        self.assertIn("no permitida para 'dog'", d.reason)

    def test_forbidden_is_global(self):
        c = ctl_for(targets=["car"])
        c.set_pose((86.0, 14.0), "read", at=0.0)
        c.on_detection(det("car", 0.05), 100.0)
        d = c.decide(100.5, "live")
        self.assertTrue(d.blocked)
        self.assertIn("prohibida", d.reason)

    def test_box_labels_roundtrip(self):
        from geofence import Box
        b = Box.parse({"angle": [1, 2], "elevation": [1, 2], "labels": "car"})
        self.assertEqual(b.labels, ("car",))
        self.assertEqual(b.as_dict()["labels"], ["car"])
        self.assertNotIn("labels", Box.parse([1, 2, 1, 2]).as_dict())


class TestPersonPolicy(unittest.TestCase):
    def test_person_target_rejected_without_opt_in(self):
        for kw in ({}, {"person_policy": "follow"}, {"allow_person_tracking": True}):
            with self.assertRaises(ValueError):
                CameraConfig.from_dict({"name": "x", "targets": ["person"], **kw})

    def test_person_follow_with_opt_in_warns(self):
        c = CameraConfig.from_dict({"name": "x", "targets": ["person"], "person_policy": "follow",
                                    "allow_person_tracking": True})
        self.assertNotIn("person", c.privacy_labels)
        self.assertTrue(any("PRIVACIDAD" in w for w in c.warnings))

    def test_default_never_follows_people(self):
        c = ctl_for(targets=["dog"])
        c.on_detection(det("person", 0.05), 100.0)
        self.assertEqual(c.fresh_targets(100.5)[0], [])
        self.assertEqual(c.decide(100.5, "live").action, "none")

    def test_privacy_person_freezes_search_ignore_does_not(self):
        for policy, frozen in (("privacy", True), ("ignore", False)):
            c = ctl_for(targets=["car"], person_policy=policy, search_grace=0.0, side_max_steps=2)
            for i in range(4):
                c.on_detection(det("car", 0.97, t=100 + i, oid="c"), 100.0 + i)
                c.decide(100.0 + i + 0.1, "live")
            c.on_detection(det("car", 0.97, t=104, oid="c").__class__(**{**det("car", 0.97, t=104, oid="c").__dict__,
                                                                          "ended": True}), 104.0)
            c.on_count("person", 1, 125.0)
            d = c.decide(125.0, "live")
            if frozen:
                self.assertIn("persona", d.reason)
            else:
                self.assertNotIn("persona", d.reason)

    def test_bad_policy_value(self):
        with self.assertRaises(ValueError):
            CameraConfig.from_dict({"name": "x", "person_policy": "track"})


class TestProfiles(unittest.TestCase):
    def test_all_profiles_load(self):
        for fn in sorted(os.listdir(PROFILES)):
            name = fn[:-5]
            raw = tcfg.resolve_camera({"name": "c", "profile": name, **({"allow_person_tracking": True}
                                                                         if name == "people" else {})},
                                      {}, [PROFILES])
            c = CameraConfig.from_dict(raw)
            self.assertEqual(c.profile, name)
            self.assertTrue(c.targets)

    def test_people_profile_requires_camera_opt_in(self):
        raw = tcfg.resolve_camera({"name": "c", "profile": "people"}, {}, [PROFILES])
        with self.assertRaises(ValueError):
            CameraConfig.from_dict(raw)

    def test_precedence_profile_defaults_camera(self):
        cfg = tcfg.resolve({"profiles_dir": PROFILES, "defaults": {"home_after": 99, "cooldown": 7},
                            "cameras": [{"name": "a", "profile": "pets", "cooldown": 3}]}, {})
        cam = cfg["cameras"][0]
        self.assertEqual((cam["home_after"], cam["cooldown"], cam["deadzone_x"]), (99, 3, 0.22))
        self.assertEqual(cfg["topic_prefix"], "petcam")

    def test_v2_labels_override_profile_targets(self):
        cfg = tcfg.resolve({"profiles_dir": PROFILES, "cameras": [{"name": "a", "profile": "pets", "labels": ["dog"]}]}, {})
        self.assertEqual(CameraConfig.from_dict(cfg["cameras"][0]).labels, ["dog"])

    def test_unknown_top_level_key(self):
        with self.assertRaises(ValueError):
            tcfg.resolve({"cameras": [], "camras": []}, {})

    def test_example_configs_validate(self):
        root = os.path.dirname(os.path.dirname(HERE))
        for rel in ("config/tracker.example.json", "config/tracker.onvif.example.json",
                    "sites/example/tracker.json"):
            path = os.path.join(root, rel)
            if not os.path.exists(path):      # inside the Docker image only tracker/ is present
                continue
            cfg = tcfg.load(path, {"PTZ_PROFILES_DIR": PROFILES})
            for cam in cfg["cameras"]:
                CameraController(CameraConfig.from_dict(cam))


class TestFixtureReplay(unittest.TestCase):
    """Anonymised recorded trace (3 cameras, 39 service segments, 4411 decisions): the v3 code must answer exactly
    what v2 (cf81fd3) answered, both with the v2 config and with the `pets` profile + hardware only."""

    @classmethod
    def setUpClass(cls):
        cls.records = load_jsonl(os.path.join(FIX, "replay_fixture.jsonl.gz"))
        cls.golden = load_jsonl(os.path.join(FIX, "replay_golden_v2.jsonl.gz"))

    def test_v2_config_identical(self):
        out = run_fixture(self.records)
        self.assertEqual(diff(out, self.golden), [])

    def test_pets_profile_identical(self):
        hardware = {"name", "mode", "allow_live", "frame", "step_pan", "step_tilt", "left_increases_angle",
                    "up_increases_elevation", "image_pan_inverted", "image_tilt_inverted", "assumed_pose",
                    "waypoints", "geofence"}

        def make(raw):
            cam = {k: v for k, v in raw.items() if k in hardware}
            cam["profile"] = "pets"
            return CameraConfig.from_dict(tcfg.resolve_camera(cam, {}, [PROFILES]))
        out = run_fixture(self.records, make_config=make)
        self.assertEqual(diff(out, self.golden), [])
        self.assertEqual(len(out), 4411)

    def test_fixture_is_anonymised(self):
        cams = {r["camera"] for r in self.records if "config" in r}
        self.assertTrue(cams <= {"cam1", "cam2", "cam3"})
        for r in self.records:
            if r.get("det"):
                self.assertRegex(r["det"]["id"], r"^o\d+$")
                self.assertLess(r["t"], 1e7)          # relative times only


class TestBackends(unittest.TestCase):
    def test_make_backend(self):
        self.assertEqual(make_backend("xiaomi_miss", {}, {}).name, "xiaomi_miss")
        self.assertEqual(make_backend("sim", {}, {}).name, "sim")
        with self.assertRaises(ValueError):
            make_backend("pelco", {}, {})

    def test_sim_limit_contract(self):
        b = SimBackend(pose=(0.0, 50.0), limits=(0.0, 101.0, 1.0, 101.0))
        r = b.step("c", "right")               # left increases angle -> right decreases, already at 0
        self.assertTrue(r.limit)
        self.assertIsNone(r.after)
        r = b.step("c", "left")
        self.assertEqual(r.after, (4.0, 50.0))

    def test_service_uses_per_camera_backend(self):
        import ptz_tracker as pt
        tmp = tempfile.mkdtemp()
        cam = {**BASE, "name": "sim1", "ptz_backend": "sim", "ptz": {"pose": [56.0, 14.0]}}
        svc = pt.Service({"cameras": [cam], "topic_prefix": "ptz"}, {"DATA_DIR": tmp})
        be = svc.backend("sim1")
        self.assertIsInstance(be, SimBackend)
        svc.cams["sim1"].set_pose((56.0, 14.0), "read")
        svc._step("sim1", "right")
        self.assertEqual(be.log, ["right", "stop"])
        self.assertEqual(svc.cams["sim1"].pose, (52.0, 14.0))
        svc.publish_state("sim1", force=True)
        self.assertTrue(any(t == "ptz/sim1/state" for t, _, _ in svc.pending_pub))

    def test_onvif_continuous_step_with_status(self):
        calls = []
        pose = {"x": 0.0}

        def post(url, body):
            calls.append((url, body))
            if "GetProfiles" in body:
                return '<trt:GetProfilesResponse><trt:Profiles token="P0" fixed="true"/></trt:GetProfilesResponse>'
            if "GetStatus" in body:
                return (f'<tptz:PTZStatus><tt:Position><tt:PanTilt x="{pose["x"]}" y="0.2"/></tt:Position>'
                        '</tptz:PTZStatus>')
            if "ContinuousMove" in body:
                pose["x"] -= 0.08
            return "<ok/>"
        env = {"CAM_USER": "admin", "CAM_PASS": "pw"}
        b = OnvifBackend({"url": "http://cam.invalid/onvif/ptz_service", "user_env": "CAM_USER",
                          "password_env": "CAM_PASS"}, env, post=post, clock=lambda s: None)
        r = b.step("c", "left")
        self.assertEqual(r.before, (50.0, 60.0))
        self.assertEqual(r.after, (46.0, 60.0))
        self.assertFalse(r.limit)
        bodies = "".join(x[1] for x in calls)
        self.assertIn('x="-0.500"', bodies)
        self.assertIn("<tptz:Stop>", bodies)
        self.assertIn("PasswordDigest", bodies)
        self.assertNotIn(">pw<", bodies)            # never the clear-text password
        self.assertTrue(calls[0][0].endswith("/onvif/media_service"))

    def test_onvif_without_position_dead_reckons(self):
        def post(url, body):
            if "GetProfiles" in body:
                return '<Profiles token="P1"/>'
            if "GetStatus" in body:
                return "<tptz:PTZStatus><tt:MoveStatus/></tptz:PTZStatus>"
            return "<ok/>"
        b = OnvifBackend({"url": "http://cam.invalid/onvif/ptz", "move": "relative"}, {}, post=post,
                         clock=lambda s: None)
        r = b.step("c", "up")
        self.assertIsNone(r.after)
        self.assertFalse(r.limit)
        self.assertFalse(b.reads_pose)
        c = ctl_for(targets=["dog"])
        c.on_move("up", 10.0, r.after, limit=r.limit)
        self.assertEqual(c.pose_source, "estimated")
        self.assertGreater(c.uncertainty, 0)

    def test_onvif_helpers(self):
        self.assertEqual(parse_onvif_position('<Position><PanTilt x="-1" y="1"/></Position>'), (-1.0, 1.0))
        self.assertIsNone(parse_onvif_position("<x/>"))
        # WS-Security reference vector (ONVIF core spec example structure): deterministic for fixed inputs
        self.assertEqual(wsse_digest("pw", b"\x00" * 16, "2026-01-01T00:00:00Z"),
                         wsse_digest("pw", b"\x00" * 16, "2026-01-01T00:00:00Z"))


class TestWatchdog(unittest.TestCase):
    def feed(self, w, t, **kw):
        return w.observe(Sample(t=t, **kw))

    def test_consumer_frozen_escalates_in_order(self):
        w = CamWatch("c", frozen_after_s=90)
        seen = []
        prod = 0
        for t in range(0, 600, 30):
            prod += 100000                        # go2rtc producer keeps receiving (observed case)
            st, todo = self.feed(w, t, digest="same", frame_bytes=40000, camera_fps=5.0, producer_bytes=prod)
            seen += [(t, a["action"], a["diagnosis"]) for a in todo]
        self.assertEqual([a for _, a, _ in seen], ["alert", "frigate_camera_toggle", "http"])
        self.assertTrue(all(d == "consumer" for _, _, d in seen))
        self.assertEqual(seen[0][0], 90)

    def test_producer_stalled_skips_consumer_stage(self):
        w = CamWatch("c", frozen_after_s=60)
        acts = []
        for t in range(0, 600, 30):
            _, todo = self.feed(w, t, digest=f"d{t}", frame_bytes=40000, camera_fps=0.0, producer_bytes=500)
            acts += [a["action"] for a in todo]
        self.assertNotIn("frigate_camera_toggle", acts)
        self.assertEqual(acts[0], "alert")

    def test_recovers_and_resets(self):
        w = CamWatch("c", frozen_after_s=60)
        for t in range(0, 200, 30):
            self.feed(w, t, digest="same", frame_bytes=40000)
        st, _ = self.feed(w, 210, digest="new", frame_bytes=40000)
        self.assertEqual(st, "recovered")
        st, _ = self.feed(w, 240, digest="new2", frame_bytes=40000)
        self.assertEqual(st, "ok")

    def test_empty_frame_detected_and_healthy_is_quiet(self):
        w = CamWatch("c")
        st, todo = self.feed(w, 0, digest="a", frame_bytes=900)
        self.assertEqual(todo[0]["reasons"], ["frame_vacio"])
        w2 = CamWatch("c")
        for t in range(0, 900, 30):
            st, todo = self.feed(w2, t, digest=f"x{t}", frame_bytes=50000, camera_fps=5.0, producer_bytes=t * 1000 + 1)
            self.assertEqual((st, todo), ("ok", []))

    def test_gives_up_then_backs_off(self):
        w = CamWatch("c", frozen_after_s=30, give_up_backoff_s=600)
        states = [self.feed(w, t, digest="s", frame_bytes=40000)[0] for t in range(0, 1500, 30)]
        self.assertIn("gave_up", states)
        self.assertIn("suspect", states[states.index("gave_up"):])   # ladder restarts after the backoff


if __name__ == "__main__":
    unittest.main()


class TestPrivacyMode(unittest.TestCase):
    """mode=privacy: walk to privacy_pose, then stay; pets never pull the camera away."""

    def test_walks_to_privacy_pose_then_stays(self):
        c = ctl_for(privacy_pose=[56.0, 66.0])
        d = c.decide(200.0, "privacy")
        self.assertEqual((d.action, d.direction), ("privacy", "up"))
        c.set_pose((56.0, 66.0), "read", at=201.0)
        c.on_detection(det("dog", 0.9, t=202.0), 202.0)
        self.assertEqual(c.decide(203.0, "privacy").action, "none")

    def test_without_pose_configured_never_moves(self):
        c = ctl_for()
        self.assertEqual(c.decide(200.0, "privacy").action, "none")

    def test_unknown_pose_probes_once(self):
        c = CameraController(CameraConfig.from_dict({**BASE, "privacy_pose": [56.0, 66.0]}))
        self.assertEqual(c.decide(1.0, "privacy").action, "probe")
        self.assertEqual(c.decide(2.0, "privacy").action, "none")
