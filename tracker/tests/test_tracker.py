"""Unit tests for the tracker decision logic and geofence (stdlib unittest).

Run:  cd tracker && python3 -m unittest discover -s tests -v
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from controller import CameraConfig, CameraController, Detection  # noqa: E402
from geofence import Box, apply_step, from_config  # noqa: E402
from mqtt_lite import _enc_len  # noqa: E402
from petcam_ptz import detection_from_event, parse_pos, pose_from_reply  # noqa: E402

# Same shape as ptz_map/recommendations.json (numbers only)
MAP = {
    "cam1": {
        "home_privacidad": {"angle": 10, "elevation": 40},
        "rango_seguimiento_global": {"angle": [0, 56], "elevation": [1, 70]},
        "sub_modos": {"perro_dentro": {"angle": [14, 56], "elevation": [1, 70]},
                      "perro_fuera": {"angle": [0, 14], "elevation": [1, 50]}},
        "prohibidas": [
            {"angle": [56, 86], "elevation": "todas", "motivo": "zona A"},
            {"angle": [86, 101], "elevation": ">=60", "motivo": "zona B"},
            {"angle": [0, 6], "elevation": ">=60", "motivo": "zona C"},
        ],
    }
}
CAM1 = {
    "name": "cam1", "mode": "live", "allow_live": True, "step_pan": 3.38, "step_tilt": 9.0,
    "geofence": {"from_map": "map.json", "submode": "perro_dentro",
                 "transit": [{"angle": [6, 14], "elevation": [1, 50]}]},
}


def det(cx, cy, t, label="dog", oid="d1", w=0.1, h=0.15, score=0.8, ended=False):
    return Detection("cam1", label, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), score, t, oid, ended=ended)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        with open(os.path.join(cls.tmp, "map.json"), "w") as f:
            json.dump(MAP, f)

    def ctl(self, pose=(30.0, 40.0), **over):
        c = CameraController(CameraConfig.from_dict({**CAM1, **over}), map_dir=self.tmp)
        if pose:
            c.set_pose(pose, "read")
        return c


class TestGeofence(Base):
    def test_map_parsing(self):
        gf = self.ctl().gf
        self.assertEqual(gf.home, (10.0, 40.0))
        self.assertEqual(gf.track[0], Box(14, 56, 1, 70, gf.track[0].note))
        self.assertEqual(len(gf.forbidden), 3)
        self.assertEqual((gf.forbidden[1].e0, gf.forbidden[1].e1), (60.0, 101.0))
        self.assertEqual((gf.forbidden[0].e0, gf.forbidden[0].e1), (0.0, 101.0))

    def test_track_moves(self):
        gf = self.ctl().gf
        self.assertTrue(gf.check_track_move((52, 40), (55.38, 40), 0.5)[0])
        self.assertFalse(gf.check_track_move((53, 40), (56.38, 40), 0.5)[0])   # zona A
        self.assertFalse(gf.check_track_move((14.5, 40), (11.12, 40), 0.5)[0])  # leaving interior
        self.assertTrue(gf.check_track_move((10, 40), (13.38, 40), 0.5)[0])     # HOME -> interior via corridor
        self.assertFalse(gf.check_track_move((10, 40), (6.62, 40), 0.5)[0])     # exterior mode disabled
        self.assertFalse(gf.check_track_move((10, 40), (10, 50), 0.5)[0])        # not getting closer
        self.assertFalse(gf.check_track_move((30, 65), (30, 74), 0.5)[0])      # above elevation 70

    def test_no_tracking_move_ever_lands_in_forbidden_or_outside(self):
        c = self.ctl()
        gf = c.gf
        for a10 in range(0, 1011, 7):
            for e10 in range(0, 1011, 9):
                pose = (a10 / 10, e10 / 10)
                for d in ("left", "right", "up", "down"):
                    dest = apply_step(pose, d, 3.38, 9.0)
                    ok, _ = gf.check_track_move(pose, dest, 0.5)
                    if ok:
                        self.assertIsNone(gf.forbidden_hit(dest), (pose, d, dest))
                        self.assertTrue(gf.in_track(dest) or gf.in_transit(dest), (pose, d, dest))
                        self.assertTrue(dest[0] <= 56 and dest[1] <= 70, (pose, d, dest))

    def test_plan_home_avoids_forbidden(self):
        gf = self.ctl().gf
        for start in [(40, 65), (55, 5), (15, 70), (20, 20), (9, 71)]:
            plan, why = gf.plan_home(start, 3.38, 9.0)
            self.assertIsNotNone(plan, (start, why))
            p = start
            for d in plan:
                p = apply_step(p, d, 3.38, 9.0)
                self.assertIsNone(gf.forbidden_hit(p), (start, plan, p))
            self.assertLess(abs(p[0] - 10), 1.7)
            self.assertLess(abs(p[1] - 40), 4.5)

    def test_plan_home_refuses_crossing_zone(self):
        gf = self.ctl().gf
        plan, why = gf.plan_home((95, 30), 3.38, 9.0)   # other exterior side: must cross zona A
        self.assertIsNone(plan)
        self.assertIn("prohibida", why)

    def test_plan_home_escapes_when_already_inside_forbidden(self):
        gf = self.ctl().gf
        plan, _ = gf.plan_home((70, 30), 3.38, 9.0)
        self.assertIsNotNone(plan)

    def test_from_config_explicit_home_null(self):
        gf = from_config({"from_map": "map.json", "home_from_map": False, "home": None}, self.tmp, "cam1")
        self.assertIsNone(gf.home)


class TestController(Base):
    def test_person_only_never_moves(self):
        c = self.ctl()
        c.on_count("person", 1, 100)
        c.on_detection(det(0.05, 0.5, 100, label="person", oid="p1"), 100.5)
        for t in (101, 102, 103):
            d = c.decide(t, "live")
            self.assertEqual(d.action, "none")
            self.assertIn("persona", d.reason)

    def test_follow_left_after_confirmation(self):
        c = self.ctl()
        c.on_detection(det(0.1, 0.5, 100.0), 100.5)
        self.assertEqual(c.decide(100.5, "live").action, "none")  # 1/2
        c.on_detection(det(0.1, 0.5, 100.6), 101.0)
        d = c.decide(101.0, "live")
        self.assertEqual((d.action, d.direction), ("move", "left"))
        self.assertEqual(d.dest, (33.38, 40.0))

    def test_centered_no_move(self):
        c = self.ctl()
        for i in range(4):
            c.on_detection(det(0.6, 0.55, 100 + i), 100.5 + i)
            self.assertEqual(c.decide(100.5 + i, "live").action, "none")

    def test_cooldown_and_settle(self):
        c = self.ctl()
        c.on_move("left", 100.0, (33.38, 40.0))
        c.on_detection(det(0.1, 0.5, 100.5), 101.0)   # frame before move_end + settle -> ignored
        self.assertIn("esperando", c.decide(101.0, "live").reason)
        c.on_detection(det(0.1, 0.5, 102.0), 102.5)
        c.decide(102.5, "live")
        c.on_detection(det(0.1, 0.5, 102.6), 103.0)
        d = c.decide(103.0, "live")
        self.assertEqual(d.action, "none")
        self.assertIn("cooldown", d.reason)
        c.on_detection(det(0.1, 0.5, 105.2), 105.6)
        self.assertEqual(c.decide(105.6, "live").action, "move")

    def test_rate_limit(self):
        c = self.ctl(max_moves_per_min=2, cooldown=0.0, confirm_updates=1)
        c.on_move("left", 10.0, (30.0, 40.0))
        c.on_move("left", 20.0, (30.0, 40.0))
        c.on_detection(det(0.1, 0.5, 30.0), 30.5)
        d = c.decide(30.5, "live")
        self.assertIn("mov/min", d.reason)

    def test_geofence_blocks_zone_a(self):
        c = self.ctl(pose=(53.5, 40.0), confirm_updates=1)
        c.on_detection(det(0.05, 0.5, 100.0), 100.5)
        d = c.decide(100.5, "live")
        self.assertEqual(d.action, "none")
        self.assertTrue(d.blocked)
        self.assertIn("geocerca", d.reason)

    def test_reverse_hysteresis(self):
        c = self.ctl(confirm_updates=1)
        c.on_move("left", 100.0, (33.38, 40.0))
        c.on_detection(det(0.78, 0.5, 106.0), 106.5)    # dx=+0.28: > 0.22 but < reverse 0.34
        self.assertEqual(c.decide(106.5, "live").action, "none")
        c.on_detection(det(0.9, 0.5, 107.0), 107.5)     # dx=+0.40 -> reverse allowed
        d = c.decide(107.5, "live")
        self.assertEqual((d.action, d.direction), ("move", "right"))

    def test_home_after_idle(self):
        c = self.ctl(pose=(30.0, 60.0))
        c.on_detection(det(0.5, 0.5, 100.0), 100.5)
        c.on_detection(det(0.5, 0.5, 101.0, ended=True), 101.5)
        self.assertNotEqual(c.decide(130, "live").action, "home")
        d = c.decide(170, "live")
        self.assertEqual(d.action, "home")
        self.assertTrue(all(x in ("down", "right") for x in d.plan))

    def test_dry_run_unknown_pose_never_probes(self):
        c = self.ctl(pose=None, confirm_updates=1)
        c.on_detection(det(0.05, 0.5, 100.0), 100.5)
        d = c.decide(100.5, "dry_run")
        self.assertEqual(d.action, "none")
        self.assertIn("pose desconocida", d.reason)
        self.assertEqual(c.decide(1000, "dry_run").action, "none")

    def test_live_unknown_pose_probes(self):
        c = self.ctl(pose=None, confirm_updates=1)
        c.on_detection(det(0.05, 0.5, 100.0), 100.5)
        self.assertEqual(c.decide(100.5, "live").action, "probe")

    def test_limit_without_position(self):
        c = self.ctl(confirm_updates=1, cooldown=0)
        c.on_move("left", 50.0, None, limit=True)
        c.on_detection(det(0.05, 0.5, 100.0), 100.5)
        d = c.decide(100.5, "live")
        self.assertIn("tope", d.reason)

    def test_dead_reckoning_uncertainty_forces_probe(self):
        c = self.ctl(confirm_updates=1, cooldown=0, max_moves_per_min=99)
        c.on_move("left", 50.0, None)
        c.on_move("left", 51.0, None)
        self.assertEqual(c.pose_source, "estimated")
        c.on_detection(det(0.05, 0.5, 100.0), 100.5)
        self.assertEqual(c.decide(100.5, "live").action, "probe")

    def test_live_with_assumed_pose_probes_first(self):
        c = self.ctl(pose=None, confirm_updates=1, assumed_pose=[30, 40])
        self.assertEqual(c.pose_source, "assumed")
        c.on_detection(det(0.05, 0.5, 100.0), 100.5)
        self.assertEqual(c.decide(100.5, "live").action, "probe")
        c.set_pose((30, 40), "read")
        self.assertEqual(c.decide(100.6, "live").action, "move")

    def test_off_mode(self):
        c = self.ctl(confirm_updates=1)
        c.on_detection(det(0.05, 0.5, 100.0), 100.5)
        self.assertEqual(c.decide(100.5, "off").action, "none")


class TestParsing(unittest.TestCase):
    def test_parse_pos_hex_prefixed(self):
        payload = b"\x00\x00\x01\x13" + b'{"ret":0,"angle":9.5,"elevation":41}'
        self.assertEqual(parse_pos(payload.hex()), (9.5, 41.0))
        self.assertEqual(pose_from_reply({"reply": "", "hex": "", "stop": payload.hex()}), (9.5, 41.0))
        self.assertIsNone(pose_from_reply({"reply": "", "hex": "", "stop": ""}))

    def test_event_normalization(self):
        ev = {"type": "update", "after": {"camera": "cam1", "label": "dog", "box": [128, 72, 384, 288],
                                          "score": 0.8, "frame_time": 5.0, "id": "x"}}
        d = detection_from_event(ev, {"cam1": (1280, 720)})
        self.assertEqual(d.box, (0.1, 0.1, 0.3, 0.4))
        self.assertAlmostEqual(d.center[0], 0.2)
        self.assertIsNone(detection_from_event(ev, {"cam2": (1280, 720)}))

    def test_mqtt_varint(self):
        self.assertEqual(_enc_len(0), b"\x00")
        self.assertEqual(_enc_len(127), b"\x7f")
        self.assertEqual(_enc_len(128), b"\x80\x01")
        self.assertEqual(_enc_len(16383), b"\xff\x7f")


if __name__ == "__main__":
    unittest.main()
