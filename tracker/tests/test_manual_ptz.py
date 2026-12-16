"""Manual PTZ (`<tp>/<cam>/ptz/set`): parsing, geofence clamping, mode refusals (privacy / off / paused / dry_run),
the hold of the automatic logic (extend, expiry, resume) and the explicit stop after every motor step.
Generic: simulated motor, no site data."""
import json
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import manual_ptz as mp  # noqa: E402
import ptz_tracker as pt  # noqa: E402
from controller import CameraConfig  # noqa: E402
from geofence import from_config  # noqa: E402

BASE = {
    "name": "cam1", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 13.0, "ptz_backend": "sim",
    "ptz": {"pose": [30.0, 14.0]}, "labels": ["dog"], "privacy_labels": ["person"], "pose_margin": 0.5,
    "geofence": {"track": [{"angle": [10, 50], "elevation": [1, 60]}],
                 "forbidden": [{"angle": [40, 50], "elevation": [40, 60], "note": "no-go"}], "home": [30, 14]},
    "waypoints": [{"name": "door", "pose": [18, 14]}],
}


class ParseTest(unittest.TestCase):
    def test_plain_and_json(self):
        self.assertEqual(mp.parse_command(b"left"), {"action": "left"})
        self.assertEqual(mp.parse_command("right 5"), {"action": "right", "step": 5.0})
        self.assertEqual(mp.parse_command("goto 30, 20")["pose"], (30.0, 20.0))
        self.assertEqual(mp.parse_command("waypoint door")["waypoint"], "door")
        self.assertEqual(mp.parse_command('"home"'), {"action": "home"})
        self.assertEqual(mp.parse_command(json.dumps({"action": "UP", "step": 13, "req": "r1"})),
                         {"action": "up", "step": 13.0, "req": "r1"})
        self.assertEqual(mp.parse_command({"action": "goto", "pose": {"angle": 1, "elevation": 2}})["pose"], (1.0, 2.0))

    def test_bad_payloads(self):
        for bad in ("", "fly", "left -3", "left 500", "goto 1", "goto", "waypoint", "home 3", "{bad json", "[1, 2]",
                    json.dumps({"action": "left", "step": "x"}), json.dumps({"action": "goto", "pose": [1, "nan"]})):
            with self.assertRaises(mp.CommandError, msg=bad):
                mp.parse_command(bad)

    def test_commands_for(self):
        self.assertEqual(mp.commands_for(None, 4.0), (1, False))
        self.assertEqual(mp.commands_for(5, 4.0), (1, False))     # rounded to whole motor commands
        self.assertEqual(mp.commands_for(1, 13.0), (1, False))    # never zero
        self.assertEqual(mp.commands_for(12, 4.0), (3, False))
        self.assertEqual(mp.commands_for(100, 4.0), (mp.MAX_COMMANDS, True))


class ClampTest(unittest.TestCase):
    def setUp(self):
        self.gf = from_config(BASE["geofence"])

    def test_inside_unchanged(self):
        self.assertEqual(mp.clamp_to_track(self.gf, (20.0, 30.0))[0], (20.0, 30.0))

    def test_outside_clamped_to_nearest_edge(self):
        p, note = mp.clamp_to_track(self.gf, (90.0, 30.0), margin=0.5)
        self.assertEqual(p, (49.5, 30.0))
        self.assertIn("clamped", note)
        p, _ = mp.clamp_to_track(self.gf, (20.0, 99.0), margin=0.5)
        self.assertEqual(p, (20.0, 59.5))

    def test_forbidden_refused(self):
        p, note = mp.clamp_to_track(self.gf, (45.0, 50.0))
        self.assertIsNone(p)
        self.assertIn("forbidden", note)
        p, _ = mp.clamp_to_track(self.gf, (99.0, 99.0))     # nearest clamp lands in the forbidden corner
        self.assertIsNone(p)

    def test_no_track(self):
        p, _ = mp.clamp_to_track(from_config({"home": [1, 1]}), (5.0, 5.0))
        self.assertIsNone(p)


class ConfigTest(unittest.TestCase):
    def test_keys_and_validation(self):
        c = CameraConfig.from_dict(BASE)
        self.assertEqual((c.manual_step, c.manual_hold_s, c.allow_manual_in_privacy), (None, 180.0, False))
        with self.assertRaises(ValueError):
            CameraConfig.from_dict({**BASE, "manual_step": 0})
        with self.assertRaises(ValueError):
            CameraConfig.from_dict({**BASE, "manual_hold_s": -1})


class ServiceTest(unittest.TestCase):
    def svc(self, **over):
        self.tmp = tempfile.mkdtemp()
        s = pt.Service({"cameras": [{**BASE, **over}], "topic_prefix": "ptz"}, {"DATA_DIR": self.tmp})
        s._spawn = lambda fn, *a: fn(*a)          # run the worker inline
        s.cams["cam1"].set_pose(tuple(s.backend("cam1").pose), "read")
        return s

    def results(self, s):
        return [json.loads(p) for t, p, _ in s.pending_pub if t == "ptz/cam1/ptz/result"]

    def state(self, s):
        return [json.loads(p) for t, p, _ in s.pending_pub if t == "ptz/cam1/state"][-1]

    def test_step_moves_and_always_stops(self):
        s = self.svc()
        be = s.backend("cam1")
        s._on_message("ptz/cam1/ptz/set", json.dumps({"action": "right", "step": 5, "req": "a"}).encode(), 0)
        r = self.results(s)[-1]
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["req"], "a")
        self.assertEqual(be.log, ["right", "stop"])
        self.assertEqual(s.cams["cam1"].pose, (26.0, 14.0))        # right = view right = motor right (angle down)
        s._on_message("ptz/cam1/ptz/set", b"up 26", 0)              # two tilt commands
        self.assertEqual(be.log[2:], ["up", "stop", "up", "stop"])
        self.assertEqual(be.log.count("stop"), len([x for x in be.log if x != "stop"]))
        st = self.state(s)
        self.assertTrue(st["manual_active"])
        self.assertIsNotNone(st["manual_until"])
        self.assertEqual(st["state"], "MANUAL")
        self.assertTrue(st["manual_last"]["ok"])

    def test_view_direction_follows_image_inversion(self):
        s = self.svc(image_pan_inverted=True)
        s._on_message("ptz/cam1/ptz/set", b"right", 0)
        self.assertEqual(s.backend("cam1").log, ["left", "stop"])

    def test_geofence_clamps_steps_and_refuses_outside(self):
        s = self.svc(ptz={"pose": [46.0, 14.0]})
        be = s.backend("cam1")
        s._on_message("ptz/cam1/ptz/set", b"left 20", 0)            # 5 commands asked, only 0 fit (46 -> 50 edge)
        r = self.results(s)[-1]
        self.assertFalse(r["ok"])
        self.assertIn("geofence", r["reason"])
        self.assertEqual(be.log, [])
        s._on_message("ptz/cam1/ptz/set", b"right 20", 0)           # 46 -> 42 ... 14: all 5 fit
        self.assertTrue(self.results(s)[-1]["ok"])
        s.backend("cam1").log.clear()
        s.cams["cam1"].set_pose((18.0, 14.0), "read")
        s.backend("cam1").pose = (18.0, 14.0)
        s._on_message("ptz/cam1/ptz/set", b"right 20", 0)           # one step (14) fits; 10 is the edge (margin)
        r = self.results(s)[-1]
        self.assertTrue(r["ok"] and r["clamped"], r)
        self.assertEqual(be.log, ["right", "stop"])

    def test_goto_clamped_and_forbidden_refused(self):
        s = self.svc()
        be = s.backend("cam1")
        s._on_message("ptz/cam1/ptz/set", json.dumps({"action": "goto", "pose": [99, 14]}).encode(), 0)
        r = self.results(s)[-1]
        self.assertTrue(r["clamped"])
        self.assertEqual(r["target"], [49.5, 14.0])
        self.assertTrue(r["ok"], r)
        self.assertEqual(s.cams["cam1"].pose, (46.0, 14.0))        # 50 would touch the edge: one step short
        self.assertTrue(all(be.log[i + 1] == "stop" for i in range(0, len(be.log), 2)))
        n = len(be.log)
        s._on_message("ptz/cam1/ptz/set", json.dumps({"action": "goto", "pose": [45, 50]}).encode(), 0)
        r = self.results(s)[-1]
        self.assertFalse(r["ok"])
        self.assertIn("forbidden", r["reason"])
        self.assertEqual(len(be.log), n)

    def test_waypoint_and_home(self):
        s = self.svc()
        s._on_message("ptz/cam1/ptz/set", b"waypoint door", 0)
        self.assertTrue(self.results(s)[-1]["ok"])
        self.assertEqual(s.cams["cam1"].pose, (18.0, 14.0))
        s._on_message("ptz/cam1/ptz/set", b"waypoint nowhere", 0)
        self.assertIn("unknown waypoint", self.results(s)[-1]["reason"])
        s._on_message("ptz/cam1/ptz/set", b"home", 0)
        r = self.results(s)[-1]
        self.assertTrue(r["ok"], r)
        self.assertEqual(s.cams["cam1"].pose, (30.0, 14.0))
        self.assertTrue(s.cams["cam1"].parked)

    def test_privacy_refused_without_movement(self):
        s = self.svc(mode="privacy", privacy_pose=[30, 14])
        s._on_message("ptz/cam1/ptz/set", b"left", 0)
        r = self.results(s)[-1]
        self.assertFalse(r["ok"])
        self.assertIn("privacy", r["reason"])
        self.assertEqual(s.backend("cam1").log, [])
        self.assertNotIn("cam1", s.manual_until)
        self.assertFalse(self.state(s)["manual_allowed"])

    def test_privacy_opt_in(self):
        s = self.svc(mode="privacy", privacy_pose=[30, 14], allow_manual_in_privacy=True)
        s._on_message("ptz/cam1/ptz/set", b"left", 0)
        self.assertTrue(self.results(s)[-1]["ok"])
        self.assertEqual(s.backend("cam1").log, ["left", "stop"])

    def test_dry_run_off_and_paused_refused(self):
        for over, word in (({"mode": "dry_run"}, "dry_run"), ({"mode": "off"}, "off"),
                           ({"allow_live": False}, "dry_run")):
            s = self.svc(**over)
            s._on_message("ptz/cam1/ptz/set", b"left", 0)
            r = self.results(s)[-1]
            self.assertFalse(r["ok"], over)
            self.assertIn(word, r["reason"])
            self.assertEqual(s.backend("cam1").log, [])
        s = self.svc()
        open(os.path.join(self.tmp, "PAUSE.cam1"), "w").close()
        s._on_message("ptz/cam1/ptz/set", b"home", 0)
        r = self.results(s)[-1]
        self.assertFalse(r["ok"])
        self.assertIn("paused", r["reason"])
        self.assertEqual(s.backend("cam1").log, [])

    def test_stop_and_bad_payload(self):
        s = self.svc(mode="privacy")
        s._on_message("ptz/cam1/ptz/set", b"stop", 0)              # stop never moves: accepted in any mode
        self.assertTrue(self.results(s)[-1]["ok"])
        self.assertEqual(s.backend("cam1").log, ["stop"])
        s._on_message("ptz/cam1/ptz/set", b"spin", 0)
        self.assertFalse(self.results(s)[-1]["ok"])
        s._on_message("ptz/nocam/ptz/set", b"left", 0)
        self.assertTrue(any(t == "ptz/nocam/ptz/result" for t, _, _ in s.pending_pub))

    def test_hold_blocks_automatic_logic_then_expires(self):
        s = self.svc(manual_hold_s=100, home_after=1)
        orig = pt.time.time
        try:
            now = [1000.0]
            pt.time.time = lambda: now[0]
            s._on_message("ptz/cam1/ptz/set", b"right 8", 0)       # two commands away from HOME
            self.assertEqual(s.cams["cam1"].pose, (22.0, 14.0))
            self.assertAlmostEqual(s.manual_until["cam1"], 1100.0)
            calls = []
            s._execute = lambda n, d: calls.append(d)               # what the automatic logic would do
            s.evaluate("cam1", 1050.0)
            self.assertEqual(calls, [])                             # held: no HOME walk, no probe
            now[0] = 1060.0
            s._on_message("ptz/cam1/ptz/set", b"left", 0)          # a new command extends the hold
            self.assertAlmostEqual(s.manual_until["cam1"], 1160.0)
            s.evaluate("cam1", 1150.0)
            self.assertEqual(calls, [])
            s.evaluate("cam1", 1161.0)                              # expired: the normal mode resumes -> HOME
            self.assertNotIn("cam1", s.manual_until)
            s.busy["cam1"] = False
            for t in (1162.0, 1163.0, 1170.0):
                s.evaluate("cam1", t)
                s.busy["cam1"] = False
            self.assertTrue(any(d.action == "home" for d in calls), [d.action for d in calls])
        finally:
            pt.time.time = orig

    def test_resume_ends_hold(self):
        s = self.svc()
        s._on_message("ptz/cam1/ptz/set", b"left", 0)
        self.assertIn("cam1", s.manual_until)
        s._on_message("ptz/cam1/ptz/set", json.dumps({"action": "resume", "req": "z"}).encode(), 0)
        r = self.results(s)[-1]
        self.assertTrue(r["ok"])
        self.assertIn("resumed", r["reason"])
        self.assertNotIn("cam1", s.manual_until)
        self.assertFalse(self.state(s)["manual_active"])
        s._on_message("ptz/cam1/ptz/set", b"resume", 0)
        self.assertIn("no manual hold", self.results(s)[-1]["reason"])

    def test_refusal_restores_previous_hold(self):
        s = self.svc()
        s._on_message("ptz/cam1/ptz/set", b"left", 0)
        held = s.manual_until["cam1"]
        s._on_message("ptz/cam1/ptz/set", json.dumps({"action": "goto", "pose": [45, 50]}).encode(), 0)
        self.assertEqual(s.manual_until["cam1"], held)

    def test_automatic_walk_yields_to_manual(self):
        s = self.svc()
        s.cams["cam1"].set_pose((18.0, 14.0), "read")
        s.backend("cam1").pose = (18.0, 14.0)
        s.manual_until["cam1"] = pt.time.time() + 60
        self.assertFalse(s.walk("cam1", "home"))                    # automatic HOME walk aborts at once
        self.assertEqual(s.backend("cam1").log, [])
        self.assertTrue(s.walk("cam1", "home", manual=True))

    def test_decisions_journal(self):
        s = self.svc()
        s._on_message("ptz/cam1/ptz/set", b"left", 0)
        with open(os.path.join(self.tmp, "decisions.jsonl"), encoding="utf-8") as f:
            ev = [json.loads(x)["event"] for x in f]
        self.assertIn("manual_step", ev)
        self.assertIn("manual_ptz", ev)


class PreemptAndPrivacyTest(unittest.TestCase):
    """A new manual command replaces a running one (no 'still running' refusal), stop cancels it, the published
    state shows MANUAL + live progress, and a switch to privacy stops any walk at the next step."""

    def svc(self, **over):
        self.tmp = tempfile.mkdtemp()
        s = pt.Service({"cameras": [{**BASE, **over}], "topic_prefix": "ptz"}, {"DATA_DIR": self.tmp})
        s.cams["cam1"].set_pose(tuple(s.backend("cam1").pose), "read")
        return s

    def slow(self, s, delay=0.08, hook=None):
        be = s.backend("cam1")
        orig = be.step
        n = [0]

        def step(cam, d, scale=1.0):
            time.sleep(delay)
            n[0] += 1
            if hook:
                hook(n[0])
            return orig(cam, d, scale)
        be.step = step
        return be

    def results(self, s):
        return [json.loads(p) for t, p, _ in list(s.pending_pub) if t == "ptz/cam1/ptz/result"]

    def states(self, s):
        return [json.loads(p) for t, p, _ in list(s.pending_pub) if t == "ptz/cam1/state"]

    def wait(self, cond, timeout=10.0):
        t0 = time.time()
        while not cond():
            if time.time() - t0 > timeout:
                raise AssertionError("timeout")
            time.sleep(0.02)

    def test_second_home_preempts_the_first(self):
        s = self.svc(ptz={"pose": [10.0, 14.0]})             # 5 pan steps from HOME (30, 14)
        s.cams["cam1"].set_pose((10.0, 14.0), "read")
        be = self.slow(s)
        s._on_message("ptz/cam1/ptz/set", json.dumps({"action": "home", "req": "h1"}).encode(), 0)
        self.wait(lambda: be.log.count("stop") >= 2)          # walking
        st = self.states(s)[-1]
        self.assertEqual(st["state"], "MANUAL")
        self.assertEqual(st["manual_progress"]["action"], "home")
        self.assertTrue(st["manual_progress"]["step"] >= 1)
        s._on_message("ptz/cam1/ptz/set", json.dumps({"action": "home", "req": "h2"}).encode(), 0)
        self.wait(lambda: {r.get("req") for r in self.results(s)} >= {"h1", "h2"})
        r = {x["req"]: x for x in self.results(s)}
        self.assertFalse(r["h1"]["ok"])
        self.assertTrue(r["h1"]["preempted"], r["h1"])
        self.assertTrue(r["h2"]["ok"], r["h2"])
        self.assertEqual(r["h2"]["replaced"], "home")
        self.assertNotIn("still running", json.dumps(r))
        self.assertEqual(s.cams["cam1"].pose, (30.0, 14.0))
        moves = [x for x in be.log if x != "stop"]
        self.assertEqual(be.log, [x for m in moves for x in (m, "stop")])   # every step still ends with stop
        self.assertNotIn("cam1", s.manual_busy)
        self.assertIsNone(s.manual_progress.get("cam1"))
        with open(os.path.join(self.tmp, "decisions.jsonl"), encoding="utf-8") as f:
            ev = [json.loads(x) for x in f]
        self.assertTrue(any(e["event"] == "manual_preempt" for e in ev))
        self.assertTrue(any(e["event"] == "home_interrupted" and "newer manual" in e["reason"] for e in ev))

    def test_direction_while_walking_preempts(self):
        s = self.svc(ptz={"pose": [10.0, 14.0]})
        s.cams["cam1"].set_pose((10.0, 14.0), "read")
        be = self.slow(s)
        s._on_message("ptz/cam1/ptz/set", b'{"action": "home", "req": "h"}', 0)
        self.wait(lambda: be.log.count("stop") >= 1)
        s._on_message("ptz/cam1/ptz/set", b'{"action": "up", "req": "u"}', 0)
        self.wait(lambda: {r.get("req") for r in self.results(s)} >= {"h", "u"})
        r = {x["req"]: x for x in self.results(s)}
        self.assertTrue(r["h"]["preempted"])
        self.assertTrue(r["u"]["ok"], r["u"])

    def test_stop_cancels_running_walk(self):
        s = self.svc(ptz={"pose": [10.0, 14.0]})
        s.cams["cam1"].set_pose((10.0, 14.0), "read")
        be = self.slow(s)
        s._on_message("ptz/cam1/ptz/set", b'{"action": "home", "req": "h"}', 0)
        self.wait(lambda: be.log.count("stop") >= 1)
        s._on_message("ptz/cam1/ptz/set", b'{"action": "stop", "req": "s"}', 0)
        self.wait(lambda: "h" in {r.get("req") for r in self.results(s)})
        r = {x["req"]: x for x in self.results(s)}
        self.assertEqual(r["s"]["cancelled"], "home")
        self.assertTrue(r["h"]["preempted"])
        self.assertNotEqual(s.cams["cam1"].pose, (30.0, 14.0))      # stopped half way
        self.assertIn("cam1", s.manual_until)                       # still held: the user is in control

    def test_privacy_interrupts_patrol_walk(self):
        s = self.svc(privacy_pose=[30, 14])
        s.cams["cam1"].set_pose((30.0, 14.0), "read")
        s.backend("cam1").pose = (30.0, 14.0)
        self.slow(s, 0.0, hook=lambda n: n == 1 and s.set_mode("cam1", "privacy"))
        ok = s.walk("cam1", "patrol", (18.0, 14.0))
        self.assertFalse(ok)
        self.assertEqual(s.backend("cam1").log, ["right", "stop"])  # one step, then privacy won
        with open(os.path.join(self.tmp, "decisions.jsonl"), encoding="utf-8") as f:
            ev = [json.loads(x) for x in f]
        self.assertTrue(any(e["event"] == "patrol_interrupted" and "privacy" in e["reason"] for e in ev), ev[-3:])
        self.assertEqual(sum(e["event"] == "patrol_step" for e in ev), 1)
        calls = []
        s._execute = lambda n, d: calls.append(d)
        s.evaluate("cam1", time.time())
        self.assertEqual([d.action for d in calls], ["privacy"])     # next tick walks to the privacy pose

    def test_privacy_interrupts_manual_walk(self):
        s = self.svc(ptz={"pose": [10.0, 14.0]}, privacy_pose=[30, 14])
        s.cams["cam1"].set_pose((10.0, 14.0), "read")
        s._spawn = lambda fn, *a: fn(*a)
        self.slow(s, 0.0, hook=lambda n: n == 1 and s.set_mode("cam1", "privacy"))
        s._on_message("ptz/cam1/ptz/set", b'{"action": "home", "req": "h"}', 0)
        r = self.results(s)[-1]
        self.assertFalse(r["ok"])
        self.assertIn("privacy", r["reason"])
        self.assertEqual(s.backend("cam1").log.count("stop"), 1)

    def test_state_has_range_for_maps(self):
        s = self.svc()
        s.publish_state("cam1", force=True)
        st = self.states(s)[-1]
        self.assertEqual(st["range"]["track"], [[10.0, 50.0, 1.0, 60.0]])
        self.assertEqual(st["range"]["forbidden"], [[40.0, 50.0, 40.0, 60.0]])
        self.assertIsNone(st["manual_progress"])


if __name__ == "__main__":
    unittest.main()
