
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from controller import CameraConfig, CameraController  # noqa: E402


def cfg():
    return CameraConfig.from_dict({
        "name": "x", "mode": "live", "allow_live": True, "labels": ["dog"], "frame": [1280, 720],
        "step_pan": 4.0, "step_tilt": 13.0, "patrol_min_interval": 300.0, "home_after": 60, "patrol_dwell": 1,
        "assumed_pose": [58, 2], "pose_margin": 1.0,
        "geofence": {"track": [{"angle": [14, 60], "elevation": [1, 70]}], "forbidden": [{"angle": [61, 86], "elevation": [1, 101]}],
                     "home": [58, 2]},
        "waypoints": [{"name": "a", "pose": [38, 14]}]})


class Census(unittest.TestCase):
    def test_no_patrol_without_episode_or_census(self):
        c = CameraController(cfg())
        c.set_pose((58, 2), "read", at=0)
        d = c.decide(1000.0, "live")
        self.assertNotEqual(d.action, "goto")

    def test_census_patrols_without_dog_and_respects_interval(self):
        c = CameraController(cfg())
        c.set_pose((58, 2), "read", at=0)
        c.census_until = 1e9
        c.decide(10.0, "live")          # starts the grace
        d = c.decide(20.0, "live")
        self.assertEqual(d.action, "goto", d.reason)
        self.assertEqual(c.state, "PATRULLA")
        # patrol finished and parked at HOME: no new round before patrol_min_interval
        c.patrol_done, c.wp_order, c.parked = True, None, True
        c.last_patrol_start = 20.0
        d = c.decide(200.0, "live")
        self.assertNotEqual(d.action, "goto")
        d = c.decide(330.0, "live")     # >= 300 s after the previous start
        self.assertEqual(d.action, "goto", d.reason)

    def test_census_patrol_unparks_and_returns_home(self):
        c = CameraController(cfg())
        c.set_pose((58, 2), "read", at=0)
        c.parked = True
        c.census_until = 1e9
        c.decide(10.0, "live")
        d = c.decide(20.0, "live")
        self.assertEqual(d.action, "goto")
        self.assertFalse(c.parked)
        c.set_pose((38, 14), "read", at=30)
        c.patrol_done, c.last_move_end = True, 30.0
        d = c.decide(100.0, "live")
        self.assertEqual(d.action, "home", d.reason)

    def test_census_expiry_returns_to_normal(self):
        c = CameraController(cfg())
        c.set_pose((58, 2), "read", at=0)
        c.census_until = 100.0
        self.assertTrue(c.census_active(50.0))
        self.assertFalse(c.census_active(101.0))
        d = c.decide(500.0, "live")
        self.assertNotEqual(d.action, "goto")


if __name__ == "__main__":
    unittest.main()
