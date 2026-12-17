"""Calendar windows rule over manual mode changes: `lock: true` refuses every manual change while the window is
active, overrides never outlive the window they were made in, and a locked silent window never sounds.
Generic: no site data."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import alert_player as ap  # noqa: E402
import ptz_tracker as pt  # noqa: E402
from controller import CameraConfig  # noqa: E402

BASE = {
    "name": "cam1", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 13.0, "ptz_backend": "sim",
    "ptz": {"pose": [30.0, 14.0]}, "labels": ["dog"], "privacy_labels": ["person"],
    "geofence": {"track": [{"angle": [0, 60], "elevation": [1, 70]}], "home": [30, 14]},
}
# 2026-12-14 is a Monday
LOCKED = [{"mode": "silent", "from": "09:00", "to": "12:00", "days": ["mon", "thu"], "lock": True, "note": "x"}]
OPEN = [{"mode": "silent", "from": "09:00", "to": "12:00", "days": ["mon", "thu"]}]


def ts(y, mo, d, h, mi):
    return dt.datetime(y, mo, d, h, mi).timestamp()


class Clock:
    def __init__(self):
        self.orig = pt.time.time

    def at(self, *a):
        pt.time.time = lambda: ts(*a)

    def restore(self):
        pt.time.time = self.orig


class Base(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.addCleanup(self.clock.restore)
        self.tmp = tempfile.mkdtemp()

    def svc(self, **over):
        s = pt.Service({"cameras": [{**BASE, **over}], "topic_prefix": "ptz"}, {"DATA_DIR": self.tmp})
        s.published = []
        s.publish = lambda t, p, retain=False: s.published.append((t, p, retain))
        return s

    def rows(self, event):
        with open(os.path.join(self.tmp, "decisions.jsonl"), encoding="utf-8") as f:
            return [r for r in map(json.loads, f) if r.get("event") == event]

    def state(self, s):
        return json.loads([p for t, p, _ in s.published if t == "ptz/cam1/state"][-1])


class ConfigTest(unittest.TestCase):
    def test_lock_must_be_bool(self):
        with self.assertRaises(ValueError):
            CameraConfig.from_dict({**BASE, "mode_windows": [{**LOCKED[0], "lock": "yes"}]})

    def test_active_window_reports_lock_and_end(self):
        c = CameraConfig.from_dict({**BASE, "mode_windows": LOCKED})
        w = c.active_window(ts(2026, 12, 14, 9, 53))
        self.assertTrue(w["locked"])
        self.assertEqual((w["start"], w["end"]), (ts(2026, 12, 14, 9, 0), ts(2026, 12, 14, 12, 0)))
        self.assertIsNone(c.active_window(ts(2026, 12, 15, 9, 53)))               # Tuesday
        night = CameraConfig.from_dict({**BASE, "mode_windows": [{"mode": "privacy", "from": "22:00", "to": "06:00"}]})
        self.assertEqual(night.active_window(ts(2026, 12, 15, 3, 0))["end"], ts(2026, 12, 15, 6, 0))
        self.assertFalse(night.active_window(ts(2026, 12, 15, 3, 0))["locked"])


class LockedWindowTest(Base):
    def test_locked_window_refuses_override_and_stores_nothing(self):
        s = self.svc(mode_windows=LOCKED)
        self.clock.at(2026, 12, 14, 9, 53)
        self.assertEqual(s.mode("cam1"), "silent")
        for m in ("live", "off", "dry_run", "privacy"):
            s.set_mode("cam1", m)
            self.assertEqual(s.mode("cam1"), "silent", m)
        self.assertNotIn("cam1", s.overrides)                     # nothing lingers after the window
        ref = self.rows("mode_refused")
        self.assertEqual(len(ref), 4)
        self.assertEqual(ref[0]["reason"], "ventana de calendario bloqueada (hasta 12:00)")
        st = self.state(s)
        self.assertEqual(st["mode"], "silent")
        self.assertTrue(st["override_blocked"])
        self.assertIsNone(st["override"])
        self.assertEqual({k: st["window"][k] for k in ("mode", "from", "to", "locked")},
                         {"mode": "silent", "from": "09:00", "to": "12:00", "locked": True})
        self.assertEqual(st["window"]["until"], round(ts(2026, 12, 14, 12, 0), 1))
        self.assertEqual(st["last_refusal"]["requested"], "privacy")
        self.clock.at(2026, 12, 14, 12, 0)
        self.assertEqual(s.mode("cam1"), "live")                  # back to the configured mode
        s.publish_state("cam1", force=True)
        self.assertIsNone(self.state(s)["window"])
        self.assertFalse(self.state(s)["override_blocked"])

    def test_pause_still_works_and_stays_silent(self):
        s = self.svc(mode_windows=LOCKED)
        self.clock.at(2026, 12, 14, 10, 0)
        s.set_pause("cam1", "ON")
        try:
            self.assertEqual(s.mode("cam1"), "off")
            self.assertTrue(s.silent_wanted("cam1"))
            st = self.state(s)
            self.assertEqual(st["mode"], "off")
            self.assertTrue(st["silent"])                         # the alert player keeps the speaker mute
        finally:
            s.set_pause("cam1", "OFF")

    def test_override_before_window_is_dropped_when_it_starts(self):
        s = self.svc(mode_windows=LOCKED)
        self.clock.at(2026, 12, 14, 8, 0)
        s.set_mode("cam1", "dry_run")
        self.assertEqual(s.mode("cam1"), "dry_run")
        self.clock.at(2026, 12, 14, 9, 0)
        self.assertEqual(s.mode("cam1"), "silent")
        s.publish_state("cam1", force=True)
        self.assertIsNone(self.state(s)["override"])
        self.assertEqual(self.rows("override_cleared")[0]["reason"], "window_start")
        self.clock.at(2026, 12, 14, 12, 30)
        self.assertEqual(s.mode("cam1"), "live")                  # the old override is gone for good

    def test_restart_during_window_keeps_window_mode(self):
        s = self.svc(mode_windows=LOCKED)
        self.clock.at(2026, 12, 14, 8, 0)
        s.set_mode("cam1", "dry_run")
        self.clock.at(2026, 12, 14, 9, 30)
        s2 = self.svc(mode_windows=LOCKED)                        # same DATA_DIR: state.json reloaded
        self.assertEqual(s2.mode("cam1"), "silent")
        s2.set_mode("cam1", "live")
        self.assertEqual(s2.mode("cam1"), "silent")
        s3 = self.svc(mode_windows=LOCKED)
        self.assertEqual(s3.mode("cam1"), "silent")
        self.assertNotIn("cam1", s3.overrides)

    def test_old_state_file_without_timestamps(self):
        with open(os.path.join(self.tmp, "state.json"), "w", encoding="utf-8") as f:
            json.dump({"overrides": {"cam1": "dry_run"}, "poses": {}}, f)
        self.clock.at(2026, 12, 14, 8, 0)
        s = self.svc(mode_windows=LOCKED)
        self.assertEqual(s.mode("cam1"), "dry_run")               # outside a window: kept as before
        self.clock.at(2026, 12, 14, 9, 1)
        self.assertEqual(s.mode("cam1"), "silent")

    def test_default_is_allowed_in_locked_window(self):
        s = self.svc(mode_windows=LOCKED)
        self.clock.at(2026, 12, 14, 9, 53)
        s.set_mode("cam1", "default")
        self.assertEqual(self.rows("mode_refused"), [])
        self.assertEqual(s.mode("cam1"), "silent")


class UnlockedWindowTest(Base):
    def test_old_precedence_inside_unlocked_window(self):
        s = self.svc(mode_windows=OPEN)
        self.clock.at(2026, 12, 14, 9, 30)
        self.assertEqual(s.mode("cam1"), "silent")
        s.set_mode("cam1", "dry_run")                             # manual change inside the window wins
        self.assertEqual(s.mode("cam1"), "dry_run")
        s.publish_state("cam1", force=True)
        self.assertEqual(self.state(s)["override"], "dry_run")
        self.assertFalse(self.state(s)["override_blocked"])

    def test_window_end_returns_to_configured_mode(self):
        s = self.svc(mode_windows=OPEN)
        self.clock.at(2026, 12, 14, 9, 30)
        s.set_mode("cam1", "silent")                              # a manual silent inside the window...
        self.clock.at(2026, 12, 14, 12, 0)
        self.assertEqual(s.mode("cam1"), "live")                  # ...ends with it
        self.assertNotIn("cam1", s.overrides)
        self.assertEqual(self.rows("override_cleared")[0]["reason"], "window_end")

    def test_override_outside_windows_is_unchanged(self):
        s = self.svc(mode_windows=OPEN)
        self.clock.at(2026, 12, 15, 9, 30)                        # Tuesday: no window
        s.set_mode("cam1", "silent")
        self.clock.at(2026, 12, 15, 18, 0)
        self.assertEqual(s.mode("cam1"), "silent")                # stays until `default` or the next window


class AlertSilentTest(Base):
    def player(self):
        p = ap.Player({"speakers": {"cam1": {"rate": 8000}},
                       "alerts": {"x": {"speakers": ["cam1"], "steps": [], "cooldown_s": 0}}})
        p.notes, p.played = [], []
        p.note = p.notes.append
        p.notify = lambda alert, hit, now: None
        p.clip = lambda alert, cam, tvars=None: p.played.append(cam) or b""
        p.go2rtc = "http://127.0.0.1:9"
        return p

    def test_locked_silent_window_never_sounds_even_if_override_attempted(self):
        s = self.svc(mode_windows=LOCKED)
        self.clock.at(2026, 12, 14, 9, 53)
        s.set_mode("cam1", "live")                                # refused
        p = self.player()
        p.on_state("ptz/cam1/state", self.state(s))
        self.assertIn("cam1", p.silent)
        p.play("x", hit={"camera": "cam1"})
        self.assertEqual(p.played, [])                            # no speaker rendered or played
        self.assertTrue(any(n["event"] == "alert_silenced" for n in p.notes))

    def test_paused_camera_in_silent_window_stays_mute(self):
        s = self.svc(mode_windows=LOCKED)
        self.clock.at(2026, 12, 14, 9, 53)
        s.set_pause("cam1", "ON")
        try:
            p = self.player()
            p.on_state("ptz/cam1/state", self.state(s))
            self.assertIn("cam1", p.silent)
        finally:
            s.set_pause("cam1", "OFF")

    def test_zone_hit_is_marked_silent(self):
        s = self.svc(mode_windows=LOCKED)
        self.clock.at(2026, 12, 14, 9, 53)
        s.set_pause("cam1", "ON")

        class Hit:
            camera = "cam1"
            zone, label, score = "z", "person", 0.9

            def as_dict(self):
                return {"camera": "cam1", "zone": "z", "label": "person", "score": 0.9, "abs": [1, 1]}
        s.zones.tick = lambda now: [Hit()]
        try:
            s._zone_check(None, pt.time.time())
            hit = json.loads([p for t, p, _ in s.published if t == "ptz/cam1/zone"][-1])
            self.assertTrue(hit["silent"])
        finally:
            s.set_pause("cam1", "OFF")

    def test_unlocked_override_inside_window_can_sound(self):
        s = self.svc(mode_windows=OPEN)
        self.clock.at(2026, 12, 14, 9, 53)
        s.set_mode("cam1", "live")                                # the owner chose it: old behaviour
        p = self.player()
        p.on_state("ptz/cam1/state", self.state(s))
        self.assertNotIn("cam1", p.silent)


if __name__ == "__main__":
    unittest.main()
