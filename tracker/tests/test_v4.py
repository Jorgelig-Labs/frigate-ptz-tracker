"""v4 tracking/search improvements: exit hints, edge-aware tilt, probe discipline, HOME tolerance,
pose outside the track boxes, episode metrics. Synthetic trajectories, injected clock, simulated motor."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from controller import CameraConfig, CameraController, Detection  # noqa: E402
from replay import SimExecutor  # noqa: E402

BASE = {
    "name": "cam1", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 13.0,
    "waypoints": [{"name": "wp_center", "pose": [38, 14]}, {"name": "wp_door", "pose": [20, 14]},
                  {"name": "outer", "pose": [7, 14]}],
    "geofence": {
        "track": [{"angle": [14, 60], "elevation": [1, 70]}, {"angle": [0, 14], "elevation": [1, 50]}],
        "forbidden": [{"angle": [61, 86], "elevation": [1, 101]}],
        "home": [57, 1]},
}
HOME = (57.0, 1.0)


def make(pose=HOME, **over):
    c = CameraController(CameraConfig.from_dict({**BASE, **over}))
    if pose:
        c.set_pose(pose, "read", at=0.0)
    return c


def det(cx, cy, t, oid="d1", w=0.1, h=0.15, score=0.8, ended=False, box=None):
    b = box or (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    return Detection("cam1", "dog", b, score, t, oid, ended=ended)


def see(c, t0, cx, cy, n=8, dt=0.7, **kw):
    c.counts["dog"] = 1
    for i in range(n):
        t = t0 + i * dt
        c.on_detection(det(cx, cy, t, **kw), t + 0.2)
        c.decide(t + 0.2, "live")
    return t0 + (n - 1) * dt + 0.2


def lose(c, t, box):
    c.on_detection(det(0, 0, t, ended=True, box=box), t)
    c.counts["dog"] = 0


def run(c, sim, t, t_end, mode="live", stop=None):
    busy, seen = t, []
    while t < t_end:
        if t >= busy:
            d = c.decide(t, mode)
            seen.append((round(t), d.state, d.action, d.direction, d.reason, d))
            if d.action in ("move", "goto", "home", "recover"):
                busy = sim.execute(d, t)
            if stop and stop(c, d):
                break
        t += 1.0
    return t, seen


TOP_BOX = (0.45, 0.0, 0.55, 0.15)      # touches the top border
LEFT_BOX = (0.0, 0.40, 0.10, 0.55)     # touches the left border
HINT_TOP = {"edge": "top", "waypoint": "wp_door"}


def lost_at_top(c, hint_pose=HOME):
    t = see(c, 1000.0, 0.5, 0.10)
    lose(c, t, TOP_BOX)
    return t


class TestExitHints(unittest.TestCase):
    def test_top_exit_goes_straight_to_hint_waypoint_and_is_refound_there(self):
        c = make(exit_hints=[HINT_TOP], side_max_steps=2)
        sim = SimExecutor(c)
        t = lost_at_top(c)
        t, seen = run(c, sim, t + 1, t + 60)
        acts = [(s[2], s[3]) for s in seen if s[2] != "none"]
        self.assertEqual(acts[0][0], "goto", acts)                       # no BUSCAR tilt step first
        self.assertIn("'wp_door'", [s for s in seen if s[2] == "goto"][0][4])
        self.assertEqual(sum(1 for s in sim.log if s["state"] == "BUSCAR"), 0)
        self.assertFalse(sim.violations)
        self.assertEqual(c.state, "PATRULLA")
        # the pet shows up at the hint waypoint: episode closes as refound with the hint recorded
        c.counts["dog"] = 1
        c.on_detection(det(0.5, 0.5, t + 0.1), t + 0.3)
        ev = c.drain_events()
        self.assertEqual(len(ev), 1)
        e = ev[0]
        self.assertEqual((e["outcome"], e["edge"], e["hint"], e["found_zone"], e["loss_zone"]),
                         ("refound", "top", "wp_door", "wp_door", "home"))
        self.assertEqual(e["search_tilt_steps"], 0)
        self.assertEqual(e["useless_tilt_steps"], 0)
        self.assertIsNotNone(e["dt_found"])
        self.assertEqual(e["learn_key"], "top|home")

    def test_without_hint_v3_repeats_tilt_steps_which_are_counted_as_useless(self):
        c = make(side_max_steps=2)
        sim = SimExecutor(c)
        t = lost_at_top(c)
        t, seen = run(c, sim, t + 1, t + 400, stop=lambda c_, d: c_.state == "HOME" and d.action == "none" and c_.parked)
        tilt_search = [s for s in sim.log if s["state"] == "BUSCAR"]
        self.assertEqual(len(tilt_search), 2)
        ev = c.drain_events()
        self.assertEqual(ev[0]["outcome"], "lost")
        self.assertEqual(ev[0]["useless_tilt_steps"], 2)
        self.assertEqual(ev[0]["hint"], None)

    def test_dwell_at_hint_waypoint_is_extended_then_rest_of_patrol(self):
        c = make(exit_hints=[HINT_TOP], hint_dwell_s=150.0, patrol_dwell=12.0)
        sim = SimExecutor(c)
        t = lost_at_top(c)
        names = []

        def stop(c_, d):
            return c_.state == "HOME" and d.action == "none" and c_.parked
        t, seen = run(c, sim, t + 1, t + 900, stop=stop)
        looks = [s for s in seen if "mirando 'wp_door'" in s[4]]
        self.assertGreater(len(looks), 120)            # ~150 s of dwell at the hint waypoint
        order = []
        for s in seen:
            if s[2] == "goto":
                order.append(s[4].split("'")[1])
        self.assertEqual(order[0], "wp_door")
        self.assertEqual(set(order), {"wp_door", "wp_center", "outer"})
        self.assertFalse(sim.violations)

    def test_old_pet_gets_normal_dwell(self):
        c = make(exit_hints=[HINT_TOP], hint_recent_s=5.0, hint_dwell_s=150.0)
        sim = SimExecutor(c)
        t = lost_at_top(c)
        t, seen = run(c, sim, t + 20, t + 60)          # lost for 20 s > hint_recent_s -> default dwell
        self.assertEqual(c.dwell_s, c.cfg.patrol_dwell)

    def test_left_exit_uses_its_own_hint_and_from_pose_filter(self):
        hints = [{"edge": "left", "from": {"angle": [50, 60], "elevation": [1, 5]}, "waypoint": "outer"},
                 {"edge": "left", "from": {"angle": [30, 40], "elevation": [1, 5]}, "waypoint": "wp_center"},
                 HINT_TOP]
        c = make(exit_hints=hints)
        self.assertEqual(c.find_hint("left", HOME)["waypoint"], "outer")
        self.assertEqual(c.find_hint("left", (35.0, 1.0))["waypoint"], "wp_center")
        self.assertIsNone(c.find_hint("left", (20.0, 30.0)))
        self.assertIsNone(c.find_hint("bottom", HOME))
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.15, 0.5)
        lose(c, t, LEFT_BOX)
        t, seen = run(c, sim, t + 1, t + 60)
        first = [s for s in seen if s[2] != "none"][0]
        self.assertEqual(first[2], "goto")
        self.assertIn("'outer'", first[4])
        self.assertFalse(sim.violations)

    def test_hint_target_outside_geofence_is_ignored(self):
        c = make(waypoints=BASE["waypoints"] + [{"name": "bad", "pose": [70, 14]}],
                 exit_hints=[{"edge": "top", "waypoint": "bad"}])
        self.assertIsNone(c.find_hint("top", HOME))          # waypoint was dropped by the geofence check
        self.assertTrue(c.config_issues)

    def test_hold_hint_one_half_step_then_wait_then_home(self):
        c = make(exit_hints=[{"edge": "top", "hold": True, "steps": 1, "dwell_s": 60, "after": "home"}],
                 tilt_edge_scale=0.5, home_tol_tilt=2.0, home_tol_pan=2.0)
        sim = SimExecutor(c)
        t = lost_at_top(c)
        t, seen = run(c, sim, t + 1, t + 400, stop=lambda c_, d: c_.parked and d.action == "none" and c_.state == "HOME")
        moves = [s for s in seen if s[2] == "move"]
        self.assertEqual(len(moves), 1)
        self.assertEqual(moves[0][3], "up")
        self.assertEqual(moves[0][5].scale, 0.5)
        self.assertEqual(moves[0][5].dest[1], 1 + 6.5)
        waits = [s for s in seen if "mirando la salida" in s[4]]
        self.assertGreater(len(waits), 40)
        self.assertEqual([s for s in seen if s[2] == "goto"], [])      # after=home: no patrol
        self.assertTrue(any(s[2] == "home" for s in seen))
        self.assertFalse(sim.violations)

    def test_hints_are_validated(self):
        for bad in ({"edge": "up", "waypoint": "wp_door"}, {"edge": "top"}, {"edge": "top", "waypoint": "nope"},
                    {"edge": "top", "waypoint": "wp_door", "hold": True}, {"edge": "top", "waypoint": "wp_door", "x": 1}):
            with self.assertRaises(ValueError):
                CameraConfig.from_dict({**BASE, "exit_hints": [bad]})

    def test_geofence_never_violated_by_hint_walk(self):
        # hint to a waypoint while the camera starts far from HOME: every step stays inside the track boxes
        c = make(pose=(30.0, 40.0), exit_hints=[{"edge": "top", "waypoint": "outer"}])
        sim = SimExecutor(c)
        t = see(c, 1000.0, 0.5, 0.10)
        lose(c, t, TOP_BOX)
        run(c, sim, t + 1, t + 120)
        self.assertFalse(sim.violations)
        self.assertTrue(sim.log)


class TestTiltEdgeScale(unittest.TestCase):
    def follow(self, scale, box):
        c = make(tilt_edge_scale=scale, confirm_updates=1)
        c.counts["dog"] = 1
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        d = None
        for i in range(4):
            t = 100 + i
            c.on_detection(Detection("cam1", "dog", box, 0.8, t, "d1"), t + 0.2)
            d = c.decide(t + 0.2, "live")
        return d

    def test_half_step_when_box_touches_top_edge(self):
        d = self.follow(0.5, (0.45, 0.0, 0.55, 0.12))
        self.assertEqual((d.action, d.direction, d.scale), ("move", "up", 0.5))
        self.assertEqual(d.dest[1], 1 + 6.5)

    def test_full_step_when_box_does_not_touch_the_edge(self):
        d = self.follow(0.5, (0.45, 0.07, 0.55, 0.15))            # y1 = 0.07 > edge_margin 0.06
        self.assertEqual(d.action, "move")
        self.assertEqual(d.scale, 1.0)

    def test_default_is_v3_full_step(self):
        d = self.follow(1.0, (0.45, 0.0, 0.55, 0.12))
        self.assertEqual(d.scale, 1.0)


class TestProbeDiscipline(unittest.TestCase):
    def cam(self, **o):
        c = make(pose=(40.0, 14.0), revalidate_s=120.0, probe_quiet_s=300.0, probe_min_interval=600.0,
                 probe_parked_s=1800.0, **o)
        return c

    def test_no_probe_with_recent_activity(self):
        c = self.cam()
        c.last_box_t = 1000.0                               # a pet was boxed at t=1000
        self.assertFalse(c.needs_revalidation(1200.0))      # pose is old enough but activity is recent
        self.assertTrue(c.needs_revalidation(1700.0))       # quiet for > 300 s and > 600 s since the read

    def test_count_activity_also_blocks(self):
        c = self.cam()
        c.on_count("dog", 1, 1500.0)
        c.on_count("dog", 0, 1501.0)
        self.assertFalse(c.needs_revalidation(1700.0))

    def test_min_interval_between_probes(self):
        c = self.cam()
        c.note_probe(2000.0)
        self.assertFalse(c.needs_revalidation(2300.0))
        self.assertTrue(c.needs_revalidation(2700.0))

    def test_parked_camera_is_probed_rarely(self):
        c = self.cam()
        c.parked = True
        self.assertFalse(c.needs_revalidation(1700.0))
        self.assertTrue(c.needs_revalidation(1900.0))

    def test_v3_defaults_unchanged(self):
        c = make(pose=(40.0, 14.0))
        self.assertTrue(c.needs_revalidation(125.0))


class TestHomeTolerance(unittest.TestCase):
    def parked_cam(self, pose, **o):
        c = make(pose=pose, **o)
        c.parked = True
        c.last_pet_seen = -1000.0
        return c

    def test_drift_after_probe_is_corrected_to_the_floor(self):
        c = self.parked_cam((57.0, 6.0), home_tol_tilt=2.0, home_tol_pan=2.0)
        self.assertTrue(c.home_drift())
        sim = SimExecutor(c)
        t, seen = run(c, sim, 0.0, 120, stop=lambda c_, d: d.action == "home")
        self.assertEqual(c.pose, HOME)
        self.assertEqual([s["dir"] for s in sim.log], ["down"])
        self.assertFalse(c.home_drift())
        self.assertFalse(sim.violations)

    def test_v3_tolerance_leaves_drift_alone(self):
        c = self.parked_cam((57.0, 6.0))
        self.assertFalse(c.home_drift())
        d = c.decide(100.0, "live")
        self.assertEqual(d.action, "none")

    def test_plan_home_within_tolerance_is_empty(self):
        c = make(pose=(57.0, 2.0), home_tol_tilt=2.0, home_tol_pan=2.0)
        self.assertEqual(c.plan_home(c.pose)[0], [])

    def test_pan_drift_walks_back_inside_tolerance(self):
        c = self.parked_cam((49.0, 1.0), home_tol_tilt=2.0, home_tol_pan=2.0)
        sim = SimExecutor(c)
        run(c, sim, 0.0, 200, stop=lambda c_, d: d.action == "home")
        self.assertLessEqual(abs(c.pose[0] - 57.0), 2.0)
        self.assertLessEqual(abs(c.pose[1] - 1.0), 2.0)


class TestOutsideTrack(unittest.TestCase):
    OUT = (30.0, 85.0)       # above every track box, not forbidden

    def test_recovers_step_by_step_into_the_nearest_track_box(self):
        c = make(pose=self.OUT, outside_track="recover")
        sim = SimExecutor(c)
        d = c.decide(10.0, "live")
        self.assertEqual(d.action, "recover", d.reason)
        self.assertEqual(d.alert, "pose_outside_track")
        self.assertFalse(d.pause)
        t, seen = run(c, sim, 10.0, 200, stop=lambda c_, dd: c_.gf.in_track(c_.pose))
        self.assertTrue(c.gf.in_track(c.pose), c.pose)
        self.assertFalse(sim.violations)
        self.assertGreater(len(sim.log), 0)
        self.assertEqual({s["dir"] for s in sim.log}, {"down"})        # straight down, no detours

    def test_policy_pause_emits_alert_and_pause_without_moving(self):
        c = make(pose=self.OUT, outside_track="pause")
        d = c.decide(10.0, "live")
        self.assertEqual((d.action, d.alert, d.pause), ("none", "pose_outside_track", True))
        d2 = c.decide(20.0, "live")
        self.assertIsNone(d2.alert)                                   # alert only once per outage
        self.assertTrue(d2.pause)

    def test_off_is_v3(self):
        c = make(pose=self.OUT)
        self.assertNotEqual(c.decide(10.0, "live").action, "recover")

    def test_dry_run_never_moves(self):
        c = make(pose=self.OUT, outside_track="recover")
        d = c.decide(10.0, "dry_run")
        self.assertEqual(d.action, "none")
        self.assertIn("pose_outside_track", d.reason)

    def test_gives_up_and_pauses_when_recovery_does_not_converge(self):
        c = make(pose=self.OUT, outside_track="recover", recover_max_steps=2)
        c.recover_steps = 2
        d = c.decide(10.0, "live")
        self.assertTrue(d.pause)
        self.assertEqual(d.alert, "pose_outside_track")

    def test_inside_track_or_tiny_overshoot_is_ignored(self):
        c = make(pose=(40.0, 14.0), outside_track="recover")
        self.assertNotEqual(c.decide(10.0, "live").action, "recover")
        c = make(pose=(60.4, 14.0), outside_track="recover")           # 0.4 outside box edge 60: within outside_tol
        self.assertNotEqual(c.decide(10.0, "live").action, "recover")

    def test_forbidden_start_walks_out_without_crossing_forbidden(self):
        c = make(pose=(65.0, 14.0), outside_track="recover")           # dropped by hand inside the forbidden zone
        sim = SimExecutor(c)
        d = c.decide(10.0, "live")
        self.assertEqual(d.action, "recover", d.reason)
        run(c, sim, 10.0, 200, stop=lambda c_, dd: c_.gf.in_track(c_.pose))
        self.assertTrue(c.gf.in_track(c.pose))
        self.assertEqual(sim.violations, [])


class TestEpisodeMetrics(unittest.TestCase):
    def test_refound_time_and_steps(self):
        c = make(side_max_steps=1)
        sim = SimExecutor(c)
        t = lost_at_top(c)
        t, seen = run(c, sim, t + 1, t + 40, stop=lambda c_, d: bool(c_.ep and c_.ep["search_steps"]))
        # the pet comes back right after the single side step
        t += 5
        c.counts["dog"] = 1
        c.on_detection(det(0.5, 0.4, t), t + 0.2)
        ev = c.drain_events()
        self.assertEqual(len(ev), 1)
        e = ev[0]
        self.assertEqual(e["outcome"], "refound")
        self.assertEqual(e["search_tilt_steps"], 1)
        self.assertEqual(e["useless_tilt_steps"], 0)         # step was followed by the pet within useful_window_s
        self.assertGreater(e["dt_found"], 0)
        self.assertEqual(e["edge"], "top")

    def test_flicker_within_grace_is_not_an_episode(self):
        c = make()
        t = lost_at_top(c)
        c.decide(t + 1, "live")
        c.counts["dog"] = 1
        c.on_detection(det(0.5, 0.5, t + 1.5), t + 1.7)
        self.assertEqual(c.drain_events(), [])

    def test_velocity_fallback_gives_an_exit_edge(self):
        c = make()
        t = 1000.0
        c.counts["dog"] = 1
        for i in range(6):                              # moving up fast, never touching the border
            c.on_detection(det(0.5, 0.45 - 0.05 * i, t + i, w=0.1, h=0.1), t + i + 0.2)
        c.counts["dog"] = 0
        c.on_detection(det(0, 0, t + 7, ended=True, box=(0.45, 0.17, 0.55, 0.27)), t + 7)
        edge, src = c._exit_edge(t + 8)
        self.assertEqual(edge, "top")
        self.assertEqual(src, "centre" if abs(0.22 - 0.5) > 0.25 else "velocity")


if __name__ == "__main__":
    unittest.main()
