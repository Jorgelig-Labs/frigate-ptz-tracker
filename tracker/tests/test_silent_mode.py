"""Silent surveillance mode: exactly `live` (same targets, zones, clips, notifications) with the camera's speakers
muted, switched on by hand or by date/day/time windows (`mode_windows`). Generic: no site data."""
import datetime as dt
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import alert_player as ap  # noqa: E402
import ptz_tracker as pt  # noqa: E402
from controller import CameraConfig, CameraController, Detection  # noqa: E402

BASE = {
    "name": "cam1", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 13.0, "ptz_backend": "sim",
    "ptz": {"pose": [30.0, 14.0]}, "labels": ["dog"], "privacy_labels": ["person"],
    "geofence": {"track": [{"angle": [0, 60], "elevation": [1, 70]}], "home": [30, 14]},
}


def ts(y, mo, d, h, mi):
    return dt.datetime(y, mo, d, h, mi).timestamp()


def person(t, cx=0.85, oid="p1"):
    return Detection("cam1", "person", (cx - 0.05, 0.3, cx + 0.05, 0.7), 0.9, t, oid)


class ConfigTest(unittest.TestCase):
    def test_window_validation(self):
        for bad in ({"mode": "loud", "from": "09:00", "to": "12:00"},
                    {"mode": "silent", "from": "9", "to": "12:00"},
                    {"mode": "silent", "from": "09:00", "to": "12:00", "days": ["monday"]},
                    {"mode": "silent", "from": "09:00", "to": "12:00", "dates": ["2026-13-01"]},
                    {"mode": "silent", "from": "09:00", "to": "12:00", "extra": 1}):
            with self.assertRaises(ValueError, msg=bad):
                CameraConfig.from_dict({**BASE, "mode_windows": [bad]})

    def test_window_mode_date_day_and_midnight(self):
        c = CameraConfig.from_dict({**BASE, "mode_windows": [
            {"mode": "silent", "from": "09:00", "to": "12:00", "dates": ["2026-12-14"]},
            {"mode": "privacy", "from": "22:00", "to": "06:00", "days": ["sat"]}]})
        self.assertEqual(c.window_mode(ts(2026, 12, 14, 9, 0))[0], "silent")
        self.assertEqual(c.window_mode(ts(2026, 12, 14, 9, 0))[1], ts(2026, 12, 14, 9, 0))
        self.assertIsNone(c.window_mode(ts(2026, 12, 14, 12, 0)))          # end is exclusive
        self.assertIsNone(c.window_mode(ts(2026, 12, 15, 10, 0)))          # other date
        self.assertEqual(c.window_mode(ts(2026, 12, 19, 23, 0))[0], "privacy")   # Saturday night
        self.assertEqual(c.window_mode(ts(2026, 12, 20, 3, 0))[0], "privacy")    # ... wraps into Sunday
        self.assertIsNone(c.window_mode(ts(2026, 12, 20, 23, 0)))          # Sunday night: no


class ControllerTest(unittest.TestCase):
    def test_silent_changes_nothing_in_tracking(self):
        c = CameraController(CameraConfig.from_dict(BASE))
        before = (list(c.cfg.labels), c.cfg.person_policy, list(c.cfg.privacy_labels))
        c.set_silent(True)
        self.assertEqual((list(c.cfg.labels), c.cfg.person_policy, list(c.cfg.privacy_labels)), before)
        self.assertTrue(c.silent)
        c.set_silent(False)
        self.assertFalse(c.silent)


class ServiceTest(unittest.TestCase):
    def svc(self, **over):
        tmp = tempfile.mkdtemp()
        return pt.Service({"cameras": [{**BASE, **over}], "topic_prefix": "ptz"}, {"DATA_DIR": tmp})

    def test_window_sets_mode_and_manual_override_inside_wins(self):
        s = self.svc(mode_windows=[{"mode": "silent", "from": "09:00", "to": "12:00"}])
        orig = pt.time.time
        try:
            pt.time.time = lambda: ts(2026, 12, 14, 8, 0)
            s.set_mode("cam1", "privacy")                  # override made BEFORE the window
            self.assertEqual(s.mode("cam1"), "privacy")
            pt.time.time = lambda: ts(2026, 12, 14, 9, 30)
            self.assertEqual(s.mode("cam1"), "silent")     # the window wins over an older override
            s.set_mode("cam1", "dry_run")                  # manual change inside the window
            self.assertEqual(s.mode("cam1"), "dry_run")
            pt.time.time = lambda: ts(2026, 12, 14, 12, 30)
            self.assertEqual(s.mode("cam1"), "live")       # ...ends with the window: back to the configured mode
        finally:
            pt.time.time = orig

    def test_silent_needs_allow_live(self):
        s = self.svc(allow_live=False, mode="silent")
        self.assertEqual(s.mode("cam1"), "dry_run")

    def test_silent_moves_and_marks_zone_hits(self):
        s = self.svc(mode="silent")
        self.assertTrue(s.moves(s.mode("cam1")))
        self.assertEqual(s.mode("cam1"), "silent")


class PlayerTest(unittest.TestCase):
    def player(self, **cfg):
        p = ap.Player({"speakers": {"a": {"rate": 8000}, "b": {"rate": 8000}},
                       "alerts": {"x": {"speakers": ["a", "b"], "steps": [], "cooldown_s": 0}}, **cfg})
        p.notes, p.notified_calls = [], []
        p.note = p.notes.append
        p.notify = lambda alert, hit, now: p.notified_calls.append(alert)
        return p

    def test_state_topics_default(self):
        self.assertEqual(ap.state_topics({}, ["petcam/+/zone"]), ["petcam/+/state"])
        self.assertEqual(ap.state_topics({"state_topics": []}, ["petcam/+/zone"]), [])

    def test_silent_still_exports_the_clip(self):
        p = self.player()
        clips = []
        p.frigate = object()
        p.schedule_clip = lambda alert, cam, t, hit: clips.append((alert, cam))
        p.on_state("ptz/a/state", {"mode": "silent"})
        p.on_state("ptz/b/state", {"mode": "silent"})
        p.play("x", hit={"camera": "a"})
        self.assertEqual(clips, [("x", "a")])           # same clip as the normal path, only no audio
        self.assertEqual(p.notified_calls, ["x"])

    def test_silent_camera_speaker_is_muted_and_still_notifies(self):
        p = self.player()
        p.on_state("ptz/a/state", {"mode": "silent"})
        p.on_state("ptz/b/state", {"mode": "silent"})
        self.assertEqual(p.play("x", hit={"camera": "a"}), [])
        self.assertTrue(any(n["event"] == "alert_silenced" and n["muted"] == ["a", "b"] for n in p.notes))
        self.assertEqual(p.notified_calls, ["x"])
        p.on_state("ptz/a/state", {"mode": "live"})
        self.assertNotIn("a", p.silent)

    def test_silent_flag_in_hit_mutes_its_camera(self):
        p = self.player(silent_notify=False)
        p.speakers_played = []
        cams_seen = []
        wav = ap.render({"steps": []}, {"rate": 8000}, {})
        p.clip = lambda alert, cam, tvars=None: (cams_seen.append(cam), wav)[1]
        p.go2rtc = "http://127.0.0.1:9"                    # nothing listens: the POST fails fast, fine for the test
        p.play("x", hit={"camera": "a", "silent": True})
        self.assertEqual(cams_seen, ["b"])                 # only the other camera's speaker was rendered/played
        p2 = self.player(silent_notify=False)
        p2.on_state("ptz/a/state", {"mode": "silent"})
        p2.on_state("ptz/b/state", {"mode": "silent"})
        p2.play("x", hit={"camera": "a"})
        self.assertEqual(p2.notified_calls, [])            # silent_notify=false: nothing at all


if __name__ == "__main__":
    unittest.main()
