"""Tests of the v2 state machine (SEGUIR / BUSCAR / PATRULLA / HOME), external moves and geofence safety.

Deterministic: injected clock, simulated motor (replay.SimExecutor), no network, no AI.
Run:  cd tracker && python3 -m unittest discover -s tests -v
"""
import json
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from controller import CameraConfig, CameraController, Detection  # noqa: E402
from replay import SimExecutor  # noqa: E402

CAM1 = {
    "name": "cam1", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 13.0,
    "waypoints": [{"name": "wp_center", "pose": [38, 14]}, {"name": "wp_door", "pose": [20, 14]},
                  {"name": "outer", "pose": [7, 14]}, {"name": "bad_forbidden_wp", "pose": [70, 14]}],
    "geofence": {
        "track": [{"angle": [14, 60], "elevation": [1, 70]}, {"angle": [0, 14], "elevation": [1, 50]}],
        "forbidden": [{"angle": [61, 86], "elevation": [1, 101]},
                      {"angle": [86, 101], "elevation": [60, 101]},
                      {"angle": [0, 6], "elevation": [60, 101]}],
        "home": [57, 1]},
}


def det(cx, cy, t, oid="d1", w=0.1, h=0.15, score=0.8, ended=False, box=None):
    b = box or (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    return Detection("cam1", "dog", b, score, t, oid, ended=ended)


def make(pose=(57.0, 1.0), **over):
    c = CameraController(CameraConfig.from_dict({**CAM1, **over}))
    if pose:
        c.set_pose(pose, "read", at=0.0)
    return c


def see_dog(c, t0, cx, cy=0.5, n=8, dt=0.7, **kw):
    """Feed n updates (distinct frame times) and keep the count topic at 1."""
    c.counts["dog"] = 1
    for i in range(n):
        t = t0 + i * dt
        c.on_detection(det(cx, cy, t, **kw), t + 0.2)
        c.decide(t + 0.2, "live")          # the service evaluates on every event
    return t0 + (n - 1) * dt + 0.2


def lose_dog(c, t, last_box):
    c.on_detection(det(0, 0, t, ended=True, box=last_box), t)
    c.counts["dog"] = 0


def run_until(c, sim, t, t_end, stop=None, mode="live"):
    """Tick the controller once per second, executing actions on the simulated motor."""
    busy_until, seen = t, []
    while t < t_end:
        if t >= busy_until:
            d = c.decide(t, mode)
            seen.append((round(t), d.state, d.action, d.direction, d.reason))
            if d.action in ("move", "goto", "home"):
                busy_until = sim.execute(d, t)
            if stop and stop(c, d):
                break
        t += 1.0
    return t, seen


class TestRootCauses(unittest.TestCase):
    def test_low_score_dog_is_used(self):
        # old min_score 0.55 discarded 175 of 197 boxes ('perro presente sin caja fresca'); Frigate scores are ~0.45-0.55
        c = make((40.0, 14.0))
        t = see_dog(c, 1000.0, 0.85, score=0.46)
        d = c.decide(t + 4, "live")
        self.assertNotIn("sin caja", d.reason)
        self.assertEqual(d.action, "move")
        self.assertEqual(d.direction, "right")

    def test_resting_box_older_than_stale_is_still_trusted_if_counted(self):
        c = make((40.0, 14.0))
        t = see_dog(c, 1000.0, 0.85)
        d = c.decide(t + 40, "live")             # Frigate silent for 40 s, count still 1, camera did not move
        self.assertNotIn("sin caja", d.reason)
        self.assertEqual((d.action, d.direction), ("move", "right"))

    def test_box_taken_before_our_own_move_is_not_reused(self):
        c = make((40.0, 14.0))
        t = see_dog(c, 1000.0, 0.85)
        c.on_move("right", t + 6, (36.0, 14.0))
        d = c.decide(t + 10, "live")
        self.assertIn("posterior al movimiento", d.reason)

    def test_tracking_possible_at_home_elevation_floor(self):
        # old margin logic blocked every move from HOME (57, 1): 600 'geocerca' blocks in the replay
        c = make((57.0, 1.0))
        t = see_dog(c, 1000.0, 0.15)             # dog on the image left... turn left = angle UP -> zone A, forbidden
        d = c.decide(t + 4, "live")
        self.assertTrue(d.blocked)
        c2 = make((57.0, 1.0))
        t = see_dog(c2, 1000.0, 0.85)            # dog right -> angle 54: allowed
        d = c2.decide(t + 4, "live")
        self.assertEqual((d.action, d.direction), ("move", "right"))
        self.assertEqual(d.dest, (53.0, 1.0))

    def test_double_step_when_far_off_center(self):
        c = make((40.0, 14.0))
        t = see_dog(c, 1000.0, 0.97)
        d = c.decide(t + 4, "live")
        self.assertEqual((d.action, d.direction, d.steps), ("move", "right", 2))
        self.assertEqual(d.dest, (32.0, 14.0))

    def test_double_step_cut_to_one_at_geofence_edge(self):
        c = make((20.0, 14.0))
        t = see_dog(c, 1000.0, 0.97)             # right -> 16 ok, 12 is outer (ok) ...
        d = c.decide(t + 4, "live")
        self.assertEqual(d.steps, 2)
        c = make((16.0, 14.0), geofence={**CAM1["geofence"], "track": [{"angle": [14, 60], "elevation": [1, 70]}]})
        t = see_dog(c, 1000.0, 0.97)
        d = c.decide(t + 4, "live")
        self.assertTrue(d.blocked or d.steps == 1)

    def test_velocity_lead(self):
        c = make((40.0, 14.0))
        c.counts["dog"] = 1
        for i, cx in enumerate((0.55, 0.62, 0.69, 0.76)):   # running right: +0.1/s, still inside deadzone 0.22
            c.on_detection(det(cx, 0.5, 1000 + i * 0.7), 1000 + i * 0.7)
        c.on_detection(det(0.76, 0.5, 1002.8), 1003.0)
        c.on_detection(det(0.78, 0.5, 1003.5), 1003.7)
        c.decide(1004.0, "live")
        d2 = c.decide(1008.0, "live")
        self.assertEqual((d2.action, d2.direction), ("move", "right"))
        self.assertIn("v=", d2.reason)


class TestSearch(unittest.TestCase):
    def search_from(self, pose, box, t0=1000.0):
        c = make(pose)
        sim = SimExecutor(c)
        see_dog(c, t0, 0.5)
        lose_dog(c, t0 + 4, box)
        return c, sim

    def test_exit_right_searches_right_first(self):
        c, sim = self.search_from((40.0, 14.0), (0.90, 0.40, 0.99, 0.60))
        t, seen = run_until(c, sim, 1005.0, 1030.0, stop=lambda c, d: d.action == "move")
        mv = [x for x in seen if x[2] == "move"]
        self.assertTrue(mv, seen)
        self.assertEqual((mv[0][1], mv[0][3]), ("BUSCAR", "right"))
        self.assertEqual(c.pose, (36.0, 14.0))

    def test_exit_left_searches_left(self):
        c, sim = self.search_from((40.0, 14.0), (0.01, 0.40, 0.10, 0.60))
        t, seen = run_until(c, sim, 1005.0, 1030.0, stop=lambda c, d: d.action == "move")
        mv = [x for x in seen if x[2] == "move"]
        self.assertEqual(mv[0][3], "left")
        self.assertEqual(c.pose, (44.0, 14.0))

    def test_exit_center_has_no_side_search_goes_to_patrol(self):
        c, sim = self.search_from((40.0, 14.0), (0.45, 0.40, 0.55, 0.60))
        t, seen = run_until(c, sim, 1005.0, 1040.0, stop=lambda c, d: d.action == "goto")
        self.assertFalse([x for x in seen if x[2] == "move"])
        self.assertTrue([x for x in seen if x[2] == "goto"])

    def test_outer_to_inner_is_recovered(self):
        # camera on the outer, dog walks into the room: leaves through the image-left edge (angle grows)
        c, sim = self.search_from((8.0, 14.0), (0.01, 0.45, 0.12, 0.70))
        entered = []

        def hook(c, d):
            entered.append(c.pose)
            return c.pose[0] >= 14 and d.state in ("BUSCAR", "PATRULLA")
        t, seen = run_until(c, sim, 1005.0, 1200.0, stop=hook)
        self.assertGreaterEqual(c.pose[0], 14.0, (c.pose, seen[:6]))
        self.assertFalse(sim.violations)
        self.assertEqual(seen[[x[2] for x in seen].index("move")][3], "left")

    def test_inner_to_outer_is_recovered(self):
        c, sim = self.search_from((20.0, 14.0), (0.88, 0.45, 0.99, 0.70))
        t, seen = run_until(c, sim, 1005.0, 1200.0, stop=lambda c, d: c.pose[0] < 14)
        self.assertLess(c.pose[0], 14.0, seen[:8])
        self.assertFalse(sim.violations)

    def test_full_cycle_side_patrol_then_home(self):
        c, sim = self.search_from((40.0, 14.0), (0.90, 0.40, 0.99, 0.60))
        t, seen = run_until(c, sim, 1005.0, 1500.0, stop=lambda c, d: c.parked)
        states = [x[1] for x in seen]
        self.assertLess(states.index("BUSCAR"), states.index("PATRULLA"))
        self.assertTrue(c.parked)
        self.assertLessEqual(abs(c.pose[0] - 57.0), 2.0)
        self.assertFalse(sim.violations)
        # the three valid waypoints were visited (dwell shown), the forbidden-zone waypoint was discarded
        names = {x[4].split("'")[1] for x in seen if x[1] == "PATRULLA" and "'" in x[4]}
        self.assertEqual(names, {"wp_center", "wp_door", "outer"})
        self.assertTrue(any("bad_forbidden_wp" in i for i in c.config_issues))
        dwell = [x for x in seen if x[1] == "PATRULLA" and "mirando 'wp_door'" in x[4]]
        self.assertGreaterEqual(len(dwell), 10)      # ~12 s each

    def test_pet_returning_cancels_search(self):
        c, sim = self.search_from((40.0, 14.0), (0.90, 0.40, 0.99, 0.60))
        t, _ = run_until(c, sim, 1005.0, 1020.0)
        see_dog(c, t + 8, 0.5)
        d = c.decide(t + 12, "live")
        self.assertEqual(d.state, "SEGUIR")
        self.assertFalse(c.patrol_done)

    def test_stray_detection_does_not_start_a_patrol(self):
        c = make((40.0, 14.0))
        c.counts["dog"] = 1
        c.on_detection(det(0.5, 0.5, 1000.0), 1000.2)
        c.on_detection(det(0, 0, 1001.0, ended=True), 1001.0)
        c.counts["dog"] = 0
        sim = SimExecutor(c)
        t, seen = run_until(c, sim, 1002.0, 1080.0)
        self.assertFalse([x for x in seen if x[1] in ("BUSCAR", "PATRULLA")])

    def test_person_in_view_blocks_search(self):
        c, sim = self.search_from((40.0, 14.0), (0.90, 0.40, 0.99, 0.60))
        c.counts["person"] = 1
        t, seen = run_until(c, sim, 1005.0, 1050.0)
        self.assertFalse([x for x in seen if x[2] in ("move", "goto")])

    def test_patrol_not_repeated_within_min_interval(self):
        c, sim = self.search_from((40.0, 14.0), (0.90, 0.40, 0.99, 0.60))
        t, _ = run_until(c, sim, 1005.0, 1500.0, stop=lambda c, d: c.parked)
        t2 = see_dog(c, t + 5, 0.9)
        lose_dog(c, t2 + 1, (0.9, 0.4, 0.99, 0.6))
        t3, seen = run_until(c, sim, t2 + 2, t2 + 200, stop=lambda c, d: c.parked)
        self.assertFalse([x for x in seen if x[1] == "PATRULLA"])


class TestExternalMotion(unittest.TestCase):
    def test_external_move_adopts_pose_and_goes_home_safely(self):
        c = make((57.0, 1.0))
        c.parked = True
        sim = SimExecutor(c)
        sus = c.external_move((69.0, 1.0), 2000.0)     # somebody put it in a forbidden zone
        self.assertFalse(sus)
        self.assertEqual(c.pose, (69.0, 1.0))
        self.assertFalse(c.parked)
        t, seen = run_until(c, sim, 2001.0, 2200.0, stop=lambda c, d: c.parked)
        self.assertLessEqual(abs(c.pose[0] - 57.0), 2.0)
        self.assertEqual(c.pose[1], 1.0)
        self.assertFalse(sim.violations)

    def test_repeated_external_moves_flag_self_motion(self):
        c = make()
        self.assertFalse(c.external_move((53.0, 1.0), 100.0))
        self.assertFalse(c.external_move((69.0, 1.0), 200.0))
        self.assertTrue(c.external_move((53.0, 1.0), 300.0))
        self.assertFalse(c.external_move((53.0, 1.0), 2000.0))   # old ones expire

    def test_revalidation_due_only_when_idle_and_old(self):
        c = make()
        self.assertFalse(c.needs_revalidation(60.0))
        self.assertTrue(c.needs_revalidation(125.0))
        c.counts["dog"] = 1
        self.assertFalse(c.needs_revalidation(500.0))
        c.counts["dog"] = 0
        c.counts["person"] = 1
        self.assertFalse(c.needs_revalidation(500.0))

    def test_service_step_detects_mismatch_and_alerts(self):
        import petcam_ptz as pp
        tmp = tempfile.mkdtemp()
        svc = pp.Service({"cameras": [{**CAM1, "geofence": CAM1["geofence"]}]}, {"DATA_DIR": tmp})
        ctl = svc.cams["cam1"]
        ctl.set_pose((57.0, 1.0), "read")

        class FakeMotor:
            cmd_window = {}

            def step(self, cam, direction):      # the camera was moved by hand: lands far from expected
                return pp.MoveResult(direction, None, (30.0, 1.0))
        svc.motor = FakeMotor()  # type: ignore[assignment]
        svc._step("cam1", "right")
        with open(os.path.join(tmp, "decisions.jsonl")) as fh:
            recs = [json.loads(x) for x in fh]
        self.assertTrue([r for r in recs if r.get("alert") == "pose_mismatch"])
        self.assertEqual(ctl.pose, (30.0, 1.0))
        self.assertTrue(any(t == "petcam/cam1/alert" for t, _, _ in svc.pending_pub))


class TestMotorMessages(unittest.TestCase):
    def test_pushed_state_with_cmd_0x1001_is_a_pose(self):
        import petcam_ptz as pp
        m = pp.Motor("http://x")
        body = json.dumps({"count": 3, "messages": [
            {"cmd": "0x1001", "text": '{"ret":0, "angle":55,"elevation":1}',
             "hex": "000001137b22726574223a302c2022616e676c65223a35352c22656c65766174696f6e223a317d00"},
            {"cmd": "0x114", "text": "{}", "hex": ""},
            {"cmd": "0x1001", "text": "", "hex": "000001137b22726574223a302c2022616e676c65223a35382c22656c65766174696f6e223a317d00"}]})
        m._http = lambda *a, **k: body.encode()      # type: ignore[method-assign]
        box = []
        m._listen("cam1", 1, box)
        self.assertEqual(pp.poses_from_box(box), [(55.0, 1.0), (58.0, 1.0)])


class TestGeofenceNeverViolated(unittest.TestCase):
    def test_fuzz_random_dogs_zero_violations(self):
        rnd = random.Random(7)
        total_cmds = 0
        for run in range(40):
            start = rnd.choice([(57.0, 1.0), (40.0, 14.0), (20.0, 27.0), (8.0, 14.0), (30.0, 40.0)])
            c = make(start, max_moves_per_min=30, cooldown=1.0)
            sim = SimExecutor(c, step_s=3.0)
            t, cx, cy, oid = 1000.0, rnd.random(), rnd.random(), 0
            busy = 0.0
            for _ in range(400):
                t += rnd.choice([0.5, 0.7, 1.0, 2.0, 6.0, 30.0])
                if rnd.random() < 0.15:     # dog disappears for a while
                    c.counts["dog"] = 0
                    c.on_detection(det(cx, cy, t, oid=str(oid), ended=True,
                                       box=(min(.95, max(0, cx - .05)), cy - .07, min(1, cx + .05), cy + .07)), t)
                    oid += 1
                    t += rnd.choice([5, 20, 60, 200])
                else:
                    cx = min(1.0, max(0.0, cx + rnd.uniform(-.3, .3)))
                    cy = min(1.0, max(0.0, cy + rnd.uniform(-.4, .4)))
                    c.counts["dog"] = 1
                    c.on_detection(det(cx, cy, t, oid=str(oid), score=rnd.uniform(.4, .95)), t)
                if rnd.random() < 0.02:
                    c.external_move((rnd.uniform(0, 100), rnd.uniform(1, 100)), t)
                for k in range(int(rnd.choice([1, 5, 40]))):
                    tt = t + k
                    if tt >= busy:
                        dec = c.decide(tt, "live")
                        if dec.action in ("move", "goto", "home"):
                            busy = sim.execute(dec, tt)
                t += 0
            total_cmds += len(sim.log)
            # an external move can drop the camera on a forbidden pose; the audit only judges OUR landings
            self.assertEqual(sim.violations, [], (run, sim.violations[:3]))
        self.assertGreater(total_cmds, 500)

    def test_every_patrol_plan_stays_in_track(self):
        c = make()
        gf = c.gf
        for name, wp in c.waypoints:
            for start in [(57.0, 1.0), (30.0, 40.0), (8.0, 14.0), (14.0, 1.0)]:
                plan, why = gf.plan_walk(start, wp, 4.0, 13.0, margin=1.0, mode="track")
                self.assertIsNotNone(plan, (name, start, why))


class TestConfig(unittest.TestCase):
    def test_home_configurable_per_camera(self):
        c = make(geofence={**CAM1["geofence"], "home": [44, 1]})
        self.assertEqual(c.gf.home, (44.0, 1.0))
        self.assertEqual(make().gf.home, (57.0, 1.0))

    def test_home_in_forbidden_is_reported(self):
        c = make(geofence={**CAM1["geofence"], "home": [70, 1]})
        self.assertTrue(any("HOME" in i for i in c.config_issues))

    def test_no_ai_dependencies(self):
        # the control loop is stdlib only
        import ast
        local = {"controller", "geofence", "mqtt_lite", "replay", "petcam_ptz", "ptz_tracker", "ptz_backends",
                 "config", "fixture_replay", "stream_watchdog", "zones", "alert_player", "config_schema", "stationary",
                 "config_service", "manual_ptz"}
        std = set(sys.stdlib_module_names) | local
        for fn in sorted(m + ".py" for m in local):
            with open(os.path.join(os.path.dirname(HERE), fn)) as fh:
                tree = ast.parse(fh.read())
            for n in ast.walk(tree):
                mods = [a.name for a in n.names] if isinstance(n, ast.Import) else \
                    [n.module or ""] if isinstance(n, ast.ImportFrom) else []
                for m in mods:
                    self.assertIn(m.split(".")[0], std, (fn, m))


if __name__ == "__main__":
    unittest.main()
