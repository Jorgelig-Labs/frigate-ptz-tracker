
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from geofence import Geofence, Box  # noqa: E402


class HalfStepTie(unittest.TestCase):
    def gf(self):
        g = Geofence()
        g.track = [Box.parse({"angle": [0, 60], "elevation": [1, 70]})]
        g.forbidden = [Box.parse({"angle": [61, 86], "elevation": [1, 101]})]
        g.home = (58.0, 2.0)
        return g

    def test_home_walk_does_not_overshoot_on_half_step_tie(self):
        # (20,7) -> HOME (58,2): 38/4 = 9.5 steps; 10 steps would end at 60 (forbidden margin 1)
        plan, why = self.gf().plan_home((20.0, 7.0), 4.0, 13.0, margin=1.0)
        self.assertIsNotNone(plan, why)
        self.assertEqual(plan.count("left"), 9)

    def test_plan_walk_home_mode_same(self):
        plan, why = self.gf().plan_walk((20.0, 7.0), (58.0, 2.0), 4.0, 13.0, margin=1.0, mode="home")
        self.assertIsNotNone(plan, why)

    def test_exact_multiple_unchanged(self):
        plan, _ = self.gf().plan_home((22.0, 2.0), 4.0, 13.0, margin=1.0)
        self.assertEqual(plan.count("left"), 9)


if __name__ == "__main__":
    unittest.main()
