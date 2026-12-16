"""A zone hold must also stop the periodic (trigger-less) evaluate and the pose-revalidation probe.

Regression: the hold returned early only from the detection path; the 1 s tick then called evaluate()
without a trigger, decided to follow, and moved the camera 3 s into the dwell, so the zone never fired.
"""
import os
import sys
import threading
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ptz_tracker  # noqa: E402


class _Ctl:
    def __init__(self):
        self.cfg = types.SimpleNamespace(labels=["dog"])
        self.pose, self.uncertainty = (82.9, 23.3), 0.0

    def on_detection(self, det, now):
        pass


def make(holds):
    svc = types.SimpleNamespace(cams={"cam": _Ctl()}, locks={"cam": threading.Lock()}, busy={"cam": False},
                                hold_until={}, HOLD_REFRESH_S=ptz_tracker.Service.HOLD_REFRESH_S, evaluated=[])
    svc._flush_events = lambda n: None
    svc._zone_check = lambda d, now: None
    svc._zone_holds = lambda d, c, now: holds
    svc.evaluate = lambda n, now, trigger=None: svc.evaluated.append((n, now, trigger is not None))
    svc.mode = lambda n: (_ for _ in ()).throw(AssertionError("evaluate went past the hold"))
    return svc


DET = types.SimpleNamespace(camera="cam", label="dog", ended=False)


class ZoneHoldPeriodicTest(unittest.TestCase):
    def test_held_detection_sets_hold_and_skips_evaluate(self):
        svc = make(holds=True)
        ptz_tracker.Service._feed(svc, DET, 100.0)
        self.assertEqual(svc.evaluated, [])
        self.assertAlmostEqual(svc.hold_until["cam"], 100.0 + svc.HOLD_REFRESH_S)

    def test_periodic_evaluate_is_blocked_while_held(self):
        svc = make(holds=True)
        ptz_tracker.Service._feed(svc, DET, 100.0)
        # real evaluate (not the stub): must return before reading the mode, i.e. no move and no probe
        ptz_tracker.Service.evaluate(svc, "cam", 101.0)

    def test_hold_lapses(self):
        svc = make(holds=True)
        ptz_tracker.Service._feed(svc, DET, 100.0)
        with self.assertRaises(AssertionError):     # past the hold: evaluate proceeds (reaches mode())
            ptz_tracker.Service.evaluate(svc, "cam", 100.0 + svc.HOLD_REFRESH_S + 0.1)

    def test_no_hold_evaluates_normally(self):
        svc = make(holds=False)
        ptz_tracker.Service._feed(svc, DET, 100.0)
        self.assertEqual(svc.evaluated, [("cam", 100.0, True)])
        self.assertNotIn("cam", svc.hold_until)


if __name__ == "__main__":
    unittest.main()
