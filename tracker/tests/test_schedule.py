"""Day/night schedule: each profile may carry its own HOME and geofence (or `"off"` = unrestricted)."""
import datetime
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from controller import CameraConfig, CameraController  # noqa: E402

DAY_HOME, NIGHT_HOME = (46.0, 1.0), (1.0, 55.0)
CFG = {
    "name": "cam1", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 13.0,
    "home_tol_pan": 2.0, "home_tol_tilt": 2.0, "outside_track": "recover",
    "geofence": {"track": [{"angle": [14, 60], "elevation": [1, 70]}, {"angle": [0, 14], "elevation": [1, 50]}],
                 "forbidden": [{"angle": [61, 86], "elevation": [1, 101]}], "home": list(DAY_HOME)},
    "schedule": [{"name": "day", "from": "08:00", "to": "22:00", "home": list(DAY_HOME)},
                 {"name": "night", "from": "22:00", "to": "08:00", "home": list(NIGHT_HOME), "geofence": "off"}],
}


def at(h, m=0):
    return datetime.datetime(2026, 1, 15, h, m).timestamp()


def make(pose, **over):
    c = CameraController(CameraConfig.from_dict({**CFG, **over}))
    c.set_pose(pose, "read", at=0.0)
    return c


class ScheduleTest(unittest.TestCase):
    def test_profile_by_clock_including_wrap(self):
        c = make(DAY_HOME)
        for h, m, want in [(8, 0, "day"), (12, 0, "day"), (21, 59, "day"), (22, 0, "night"),
                           (2, 0, "night"), (7, 59, "night")]:
            self.assertEqual(c._profile_for(at(h, m)), want, (h, m))

    def test_night_has_no_geofence_and_own_home(self):
        c = make(NIGHT_HOME)
        c.apply_schedule(at(23))
        self.assertEqual(c.profile, "night")
        self.assertEqual(c.gf.home, NIGHT_HOME)
        self.assertFalse(c.gf.forbidden)
        for pose in [(1, 55), (70, 5), (101, 101)]:
            self.assertTrue(c.gf.in_track(pose), pose)

    def test_day_keeps_geofence_and_home(self):
        c = make(DAY_HOME)
        c.apply_schedule(at(12))
        self.assertEqual(c.gf.home, DAY_HOME)
        self.assertTrue(c.gf.forbidden)
        self.assertFalse(c.gf.in_track((1, 55)))    # the night HOME is outside the daytime track boxes
        self.assertFalse(c.gf.in_track((70, 5)))

    def test_switch_is_reported_once(self):
        c = make(DAY_HOME)
        self.assertEqual(c.apply_schedule(at(12)), "day")
        self.assertIsNone(c.apply_schedule(at(13)))
        self.assertEqual(c.apply_schedule(at(22, 5)), "night")
        self.assertIsNone(c.apply_schedule(at(23)))
        self.assertEqual(c.apply_schedule(at(8, 1)), "day")

    def test_night_pose_is_not_outside_track(self):
        c = make(NIGHT_HOME)
        d = c.decide(at(23), "live")
        self.assertNotIn("recuper", d.reason.lower())
        self.assertNotEqual(d.action, "move")

    def test_night_home_pose_at_day_is_recovered(self):
        c = make(NIGHT_HOME)
        d = c.decide(at(12), "live")        # day: (1,55) is outside the track boxes -> recover/walk, not idle
        self.assertEqual(d.action, "recover", d)

    def test_parked_at_day_home_walks_to_night_home(self):
        c = make(DAY_HOME)
        c.parked, c.state = True, "HOME"
        d = c.decide(at(22, 1), "live")
        self.assertEqual(c.profile, "night")
        self.assertEqual(d.action, "home", d)
        self.assertEqual(d.dest, NIGHT_HOME)

    def test_no_schedule_is_unchanged(self):
        raw = {k: v for k, v in CFG.items() if k != "schedule"}
        c = CameraController(CameraConfig.from_dict(raw))
        self.assertIsNone(c.apply_schedule(at(23)))
        self.assertEqual(c.profile, "base")


if __name__ == "__main__":
    unittest.main()
