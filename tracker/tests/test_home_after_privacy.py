"""HOME after privacy: a camera that was parked at HOME, walked to privacy_pose and is switched back to a moving
mode must walk HOME again instead of staying at the privacy pose while it reports itself parked at HOME."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import config_service as cs  # noqa: E402
from controller import CameraConfig, CameraController  # noqa: E402

HOME = (56.0, 82.0)
PRIVACY = (20.0, 82.0)
BASE = {
    "name": "cam1", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 18.6,
    "privacy_pose": list(PRIVACY),
    "geofence": {"limits": {"angle": [0.5, 100.5], "elevation": [0.5, 101]},
                 "track": [{"angle": [0, 35], "elevation": [0.5, 40]}], "forbidden": [], "home": list(HOME)},
}


def make(**over) -> CameraController:
    c = CameraController(CameraConfig.from_dict({**BASE, **over}))
    c.set_pose(HOME, "read", at=0.0)
    return c


def park_at_home(c: CameraController, t: float) -> None:
    c.last_pet_seen = t - 1000.0
    d = c.decide(t, "live")
    assert d.action == "none" and c.parked, (d.action, d.reason, c.parked)


def walk_to_privacy(c: CameraController, t: float) -> None:
    d = c.decide(t, "privacy")
    assert d.action == "privacy", d.reason
    c.set_pose(PRIVACY, "read", at=t + 60.0)      # the service walks there and reads the pose
    d = c.decide(t + 61.0, "privacy")
    assert d.reason == "en pose de privacidad", d.reason


class TestHomeAfterPrivacy(unittest.TestCase):
    def test_leaving_privacy_walks_home(self):
        c = make()
        park_at_home(c, 100.0)
        walk_to_privacy(c, 200.0)
        self.assertFalse(c.parked)
        d = c.decide(400.0, "live")
        self.assertEqual(d.action, "home", d.reason)
        self.assertEqual(tuple(d.dest or ()), HOME)

    def test_leaving_privacy_walks_home_with_home_tolerance(self):
        c = make(home_tol_pan=2.0, home_tol_tilt=9.3)
        park_at_home(c, 100.0)
        walk_to_privacy(c, 200.0)
        self.assertEqual(c.decide(400.0, "live").action, "home")

    def test_privacy_pose_equal_to_home_parks_again_without_moving(self):
        c = make(privacy_pose=list(HOME))
        park_at_home(c, 100.0)
        d = c.decide(200.0, "privacy")
        self.assertEqual(d.reason, "en pose de privacidad")
        d = c.decide(400.0, "live")
        self.assertEqual(d.action, "none", d.reason)
        self.assertTrue(c.parked)


class TestHomeDriftAfterPrivacy(unittest.TestCase):
    def test_privacy_clears_parked_even_without_a_new_pose_read(self):
        c = make()
        park_at_home(c, 100.0)
        c.decide(200.0, "privacy")
        self.assertFalse(c.parked)

    def test_live_without_privacy_keeps_v3_parking(self):
        c = make()
        park_at_home(c, 100.0)
        self.assertEqual(c.decide(200.0, "live").action, "none")
        self.assertTrue(c.parked)


class TestHomeEqualsPrivacyWarning(unittest.TestCase):
    """A HOME saved at (or one step from) privacy_pose makes the normal view the privacy view: warn, do not block."""

    def tracker(self, cam):
        return {"cameras": [{**BASE, **cam}]}

    def test_controller_flags_home_on_privacy_pose(self):
        c = make(privacy_pose=[HOME[0] + 3.0, HOME[1] - 10.0])         # within one step on both axes
        self.assertTrue(any("privacy_pose" in i for i in c.config_issues), c.config_issues)

    def test_distinct_poses_are_not_flagged(self):
        self.assertEqual([i for i in make().config_issues if "privacy_pose" in i], [])

    def test_schedule_home_is_checked_too(self):
        c = make(schedule=[{"name": "night", "from": "22:00", "to": "06:00", "home": list(PRIVACY)}])
        self.assertTrue(any("HOME 'night'" in i for i in c.config_issues), c.config_issues)

    def test_config_service_warns_but_accepts(self):
        errors, warnings, _ = cs.validate(self.tracker({"privacy_pose": list(HOME)}), None)
        self.assertEqual(errors, [])
        self.assertTrue(any("cam1:" in w and "privacy_pose" in w for w in warnings), warnings)
        errors, warnings, _ = cs.validate(self.tracker({}), None)
        self.assertEqual([w for w in warnings if "privacy_pose" in w], [])


if __name__ == "__main__":
    unittest.main()
