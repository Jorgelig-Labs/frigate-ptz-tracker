"""v5 door flow: interior exit through a door toward an outer sector (A) and back. Generic cam1, synthetic
trajectories, injected clock, simulated motor; every command is audited against the geofence."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from controller import CameraConfig, CameraController, Detection  # noqa: E402
from replay import SimExecutor  # noqa: E402

BASE = {
    "name": "cam1", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 13.0,
    "max_moves_per_min": 4, "cooldown": 5.0,
    "waypoints": [{"name": "wp_center", "pose": [38, 14]}, {"name": "wp_door", "pose": [20, 14]},
                  {"name": "wp_outer", "pose": [7, 14]}],
    "geofence": {
        "track": [{"angle": [14, 60], "elevation": [1, 70]}, {"angle": [0, 14], "elevation": [1, 50]}],
        "forbidden": [{"angle": [61, 86], "elevation": [1, 101]}],
        "home": [57, 1]},
}
FLOW = {
    "door_waypoint": "wp_door", "terrace_waypoint": "wp_outer", "terrace_max_pan": 14.0,
    "door_tilt": 1.0, "terrace_tilt": 1.0,                       # provisional
    "door_dwell_s": 20.0, "terrace_dwell_s": 150.0, "door_return_wait_s": 60.0,
    "exit_hints": [{"edge": "door", "flow": "door", "provisional": True},
                   {"edge": "a", "flow": "a", "provisional": True}],
    "view_aliases": [{"names": ["home", "wp_center"], "keep": None}],
}
HOME = (57.0, 1.0)
BOTTOM_BOX = (0.45, 0.85, 0.55, 1.0)
LEFT_BOX = (0.0, 0.40, 0.10, 0.55)
DOOR = (20.0, 1.0)
TERRACE = (7.0, 1.0)


def make(pose=HOME, flow=True, **over):
    cfg = {**BASE, **(FLOW if flow else {}), **over}
    c = CameraController(CameraConfig.from_dict(cfg))
    c.set_pose(pose, "read", at=0.0)
    return c


def det(cx, cy, t, oid="d1", w=0.1, h=0.15, ended=False, box=None):
    b = box or (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    return Detection("cam1", "dog", b, 0.8, t, oid, ended=ended)


def see(c, t0, cx, cy, n=8, dt=0.7, drift=(0.0, 0.0)):
    c.counts["dog"] = 1
    for i in range(n):
        t = t0 + i * dt
        c.on_detection(det(cx + drift[0] * i, cy + drift[1] * i, t), t + 0.2)
        c.decide(t + 0.2, "live")
    return t0 + (n - 1) * dt + 0.2


def lose(c, t, box):
    c.on_detection(det(0, 0, t, ended=True, box=box), t)
    c.counts["dog"] = 0


def run(c, sim, t, t_end, stop=None):
    busy, seen = t, []
    while t < t_end:
        if t >= busy:
            d = c.decide(t, "live")
            seen.append((t, d))
            if d.action in ("move", "goto", "home", "recover"):
                busy = sim.execute(d, t)
            if stop and stop(c, d, t):
                break
        t += 1.0
    return t, seen


def near(c, p, tol=2.5):
    return c.pose is not None and abs(c.pose[0] - p[0]) <= tol and abs(c.pose[1] - p[1]) <= 1.0


def gotos(seen):
    out = []
    for t, d in seen:
        if d.action == "goto" and (not out or out[-1][1] != d.dest):
            out.append((t, d.dest))
    return out


class TestDoorFlow(unittest.TestCase):
    def test_bottom_exit_at_home_goes_door_then_terrace_and_dog_is_refound_there(self):
        c = make()
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.5, 0.7, drift=(0, 0.02))
        lose(c, t, BOTTOM_BOX)
        # runs until the camera reaches the outer sector, then the dog shows up there
        t, seen = run(c, sim, t, t + 600, stop=lambda c_, d, tt: near(c_, TERRACE) and d.action == "none")
        self.assertTrue(near(c, TERRACE), c.pose)
        g = gotos(seen)
        self.assertEqual([x[1] for x in g[:2]], [DOOR, TERRACE], g)   # straight to the door (low tilt), no wp_center
        self.assertNotIn((38.0, 14.0), [x[1] for x in g])
        self.assertEqual(c.ep["flow"], "door")
        self.assertEqual(c.ep["hint"], "flow:door")
        see(c, t + 5, 0.5, 0.5)
        ev = c.drain_events()
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["outcome"], "refound")
        self.assertTrue(ev[0]["terrace_found"])
        self.assertFalse(ev[0]["door_found"])
        self.assertEqual(sim.violations, [])

    def test_door_found_metric(self):
        c = make()
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.5, 0.7, drift=(0, 0.02))
        lose(c, t, BOTTOM_BOX)
        t, _ = run(c, sim, t, t + 600, stop=lambda c_, d, tt: near(c_, DOOR) and d.action == "none")
        see(c, t + 3, 0.5, 0.5)
        ev = c.drain_events()
        self.assertTrue(ev[0]["door_found"])
        self.assertFalse(ev[0]["terrace_found"])

    def test_inferred_door_exit_without_border_touch(self):
        # lower part of the frame + moving down, box never touched the border (edge 'none'/'velocity')
        c = make()
        t = see(c, 1000.0, 0.5, 0.45, n=8, drift=(0, 0.03))      # ends at cy ~0.66, vy>0
        lose(c, t, (0.45, 0.58, 0.55, 0.73))
        c.decide(t + 10, "live")
        self.assertEqual(c.ep["vedge"], "door")
        # a resting dog in the middle that vanishes is NOT a door exit (v4 behaviour)
        c2 = make()
        t = see(c2, 1000.0, 0.5, 0.4)
        lose(c2, t, (0.45, 0.33, 0.55, 0.48))
        c2.decide(t + 10, "live")
        self.assertIsNone(c2.ep["vedge"])
        self.assertIsNone(c2.ep["flow"])

    def test_dwell_and_wait_times_then_home(self):
        c = make(terrace_dwell_s=150.0)
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.5, 0.7, drift=(0, 0.02))
        lose(c, t, BOTTOM_BOX)
        t, seen = run(c, sim, t, t + 1500, stop=lambda c_, d, tt: d.action == "home")
        self.assertEqual(seen[-1][1].action, "home")
        g = gotos(seen)
        self.assertEqual([x[1] for x in g], [DOOR, TERRACE, DOOR])
        # time spent at the terrace >= terrace_dwell_s, at the door on the way back >= 60 s
        t_terr = g[1][0]
        t_back = g[2][0]
        self.assertGreaterEqual(t_back - t_terr, 150.0)
        self.assertGreaterEqual(seen[-1][0] - t_back, 60.0)
        self.assertEqual(sim.violations, [])

    def test_dog_in_terrace_is_followed_inside_geofence_and_return_to_door(self):
        c = make(pose=TERRACE)
        sim = SimExecutor(c)
        # dog seen in A, off-centre toward the far end -> followed with small steps, never leaving A's box
        t = see(c, 1000.0, 0.15, 0.5, n=12)
        t, _ = run(c, sim, t, t + 40)
        self.assertEqual(sim.violations, [])
        self.assertTrue(c.gf.in_track(c.pose))
        # lost looking toward the door (left edge: motor 'left' increases the angle) -> door, wait >= 60 s, HOME
        c = make(pose=TERRACE)
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.5, 0.5)
        lose(c, t, LEFT_BOX)
        t, seen = run(c, sim, t, t + 900, stop=lambda c_, d, tt: d.action == "home")
        g = gotos(seen)
        self.assertEqual([x[1] for x in g], [DOOR])
        self.assertEqual(seen[-1][1].action, "home")
        self.assertGreaterEqual(seen[-1][0] - g[0][0], 60.0)
        self.assertEqual([e["flow"] for e in c.drain_events()], ["a"])
        self.assertEqual(sim.violations, [])

    def test_lost_in_a_other_edge_looks_at_terrace_then_door(self):
        c = make(pose=TERRACE)
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.5, 0.5)
        lose(c, t, (0.9, 0.40, 1.0, 0.55))          # right edge = away from the door
        t, seen = run(c, sim, t, t + 900, stop=lambda c_, d, tt: d.action == "home")
        self.assertEqual([x[1] for x in gotos(seen)], [DOOR])  # already at terrace (no goto), then door
        self.assertEqual(seen[-1][1].action, "home")

    def test_entry_from_a_is_followed_toward_interior(self):
        c = make(pose=TERRACE)
        sim = SimExecutor(c)
        c.cfg.cooldown = 1.0
        moves = []
        t = 1000.0
        for k in range(6):
            t = see(c, t + 1, 0.12, 0.5, n=4)           # dog at the image-left edge (toward the door/interior)
            _, seen = run(c, sim, t, t + 12)
            moves += [d.direction for _, d in seen if d.action == "move"]
            t += 12
        self.assertIn("left", moves)                     # left_increases_angle: toward the interior
        self.assertGreater(c.pose[0], TERRACE[0])
        self.assertEqual(sim.violations, [])

    def test_alias_skips_redundant_waypoint_in_plain_patrol(self):
        c = make(flow=False, view_aliases=FLOW["view_aliases"], exit_hints=[])
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.5, 0.4)
        lose(c, t, (0.45, 0.33, 0.55, 0.48))
        t, seen = run(c, sim, t, t + 900, stop=lambda c_, d, tt: d.action == "home")
        dests = [x[1] for x in gotos(seen)]
        self.assertNotIn((38.0, 14.0), dests)
        self.assertIn((20.0, 14.0), dests)

    def test_unseen_hold_parks_at_home_instead_of_looping(self):
        c = make(flow=False, exit_hints=[], unseen_hold_s=120.0, patrol_min_interval=30.0)
        c.census_until = 1e9
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.5, 0.4)
        lose(c, t, (0.45, 0.33, 0.55, 0.48))
        t, seen = run(c, sim, t, t + 3000)
        late = [x for x in seen if x[0] > 1000 + 700 and x[1].action in ("goto", "move")]
        self.assertEqual(late, [])
        self.assertEqual(tuple(c.pose), HOME)
        # control: without the hold the census keeps patrolling
        c = make(flow=False, exit_hints=[], patrol_min_interval=30.0)
        c.census_until = 1e9
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.5, 0.4)
        lose(c, t, (0.45, 0.33, 0.55, 0.48))
        t, seen = run(c, sim, t, t + 3000)
        self.assertTrue([x for x in seen if x[0] > 1000 + 700 and x[1].action == "goto"])

    def test_defaults_reproduce_v4(self):
        a, b = make(flow=False), make(flow=False, door_waypoint="", unseen_hold_s=0.0, view_aliases=[])
        for c in (a, b):
            t = see(c, 1000.0, 0.5, 0.7, drift=(0, 0.02))
            lose(c, t, BOTTOM_BOX)
        sa, sb = SimExecutor(a), SimExecutor(b)
        _, ra = run(a, sa, 1005.0, 1700.0)
        _, rb = run(b, sb, 1005.0, 1700.0)
        self.assertEqual([(t, d.action, d.direction, d.dest) for t, d in ra],
                         [(t, d.action, d.direction, d.dest) for t, d in rb])
        self.assertIsNone(a.ep and a.ep.get("flow"))

    def test_moves_per_minute_and_geofence_over_full_cycle(self):
        c = make()
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.5, 0.7, drift=(0, 0.02))
        lose(c, t, BOTTOM_BOX)
        t, _ = run(c, sim, t, t + 1500)
        per_min = {}
        for m in sim.log:
            if m["kind"] == "track":
                per_min[int(m["t"] // 60)] = per_min.get(int(m["t"] // 60), 0) + 1
        self.assertLessEqual(max(per_min.values(), default=0), c.cfg.max_moves_per_min)
        self.assertEqual(sim.violations, [])

    def test_external_move_during_flow_patrol_rebuilds_the_flow_order(self):
        """An external move (hand / Mi Home) resets wp_order; the flow order must be rebuilt from the
        raw order, not from the flattened dwell times (which used to raise TypeError and kill the tracker)."""
        c = make()
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.5, 0.7, drift=(0, 0.02))
        lose(c, t, BOTTOM_BOX)
        t, _ = run(c, sim, t, t + 600, stop=lambda c_, d, tt: near(c_, DOOR) and d.action == "none")
        self.assertEqual(c.flow, "door")
        order_before = list(c.wp_order)
        self.assertTrue(order_before)
        c.external_move((12.0, 10.0), now=t + 1.0)          # wp_order -> None, flow kept
        self.assertIsNone(c.wp_order)
        for dt in (60, 120, 300):                            # each call rebuilds the order
            d = c.decide(t + dt, "live")
            self.assertIsNotNone(d)
        self.assertEqual(c.wp_order, order_before)
        self.assertEqual(len(c.wp_dwells), len(order_before))
        self.assertTrue(all(isinstance(d, float) for d in c.wp_dwells))

    def test_config_validation(self):
        with self.assertRaises(ValueError):
            CameraConfig.from_dict({**BASE, "door_waypoint": "nope"})
        with self.assertRaises(ValueError):
            CameraConfig.from_dict({**BASE, "exit_hints": [{"edge": "door", "flow": "door"}]})   # no door/terrace wps
        with self.assertRaises(ValueError):
            CameraConfig.from_dict({**BASE, "view_aliases": [{"names": ["home", "ghost"], "keep": None}]})


if __name__ == "__main__":
    unittest.main()
