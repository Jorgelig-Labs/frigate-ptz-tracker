import os
import sys
import tempfile
import threading
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ptz_tracker  # noqa: E402


class _Ctl:
    def __init__(self, in_track=False):
        self.pose, self.pose_source, self._in = (58.0, 101.0), "read", in_track
        self.gf = types.SimpleNamespace(in_track=lambda p: self._in)

    def set_pose(self, pose, source="read", at=None):
        self.pose, self.pose_source = tuple(pose), source


def make(d, ctl):
    svc = types.SimpleNamespace(data_dir=d, cams={"cam": ctl}, locks={"cam": threading.Lock()}, auto_retry_s=10.0,
                                auto_retry_max=2, auto_next={}, auto_tries={}, auto_gave_up=set(), last_probe={},
                                notes=[], msgs=[])
    svc._record = lambda n, e: svc.notes.append(e["event"])
    svc._notify_owner = lambda t: svc.msgs.append(t)
    return svc


def tick(svc, now):
    ptz_tracker.Service._auto_unpause(svc, now) if hasattr(ptz_tracker, "Service") else \
        ptz_tracker.PTZTracker._auto_unpause(svc, now)


class AutoUnpauseTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.f = os.path.join(self.d, "PAUSE.cam")

    def pause(self, text="auto\n"):
        with open(self.f, "w") as fh:
            fh.write(text)

    def test_manual_pause_is_never_removed(self):
        svc = make(self.d, _Ctl())
        self.pause("")
        for t in (0, 50, 500):
            tick(svc, t)
        self.assertTrue(os.path.exists(self.f))

    def test_auto_pause_retries_then_gives_up_and_notifies_once(self):
        svc = make(self.d, _Ctl())
        self.pause()
        tick(svc, 0)
        self.assertTrue(os.path.exists(self.f))          # waits retry_s first
        tick(svc, 11)                                      # try 1
        self.assertFalse(os.path.exists(self.f))
        self.assertEqual(svc.cams["cam"].pose_source, "assumed")   # forces a fresh read
        self.pause(); tick(svc, 12); tick(svc, 23)         # try 2
        self.assertFalse(os.path.exists(self.f))
        self.pause(); tick(svc, 24); tick(svc, 35)         # exhausted
        self.assertTrue(os.path.exists(self.f))
        tick(svc, 100); tick(svc, 200)
        self.assertEqual(len(svc.msgs), 1)
        self.assertIn("auto_unpause_gave_up", svc.notes)

    def test_counter_resets_once_pose_is_back_in_track(self):
        ctl = _Ctl()
        svc = make(self.d, ctl)
        svc.auto_tries["cam"] = 2
        ctl._in = True
        self.pause()
        tick(svc, 0)
        self.assertEqual(svc.auto_tries["cam"], 0)


if __name__ == "__main__":
    unittest.main()
