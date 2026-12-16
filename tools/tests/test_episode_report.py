import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import episode_report as er  # noqa: E402


def rec(t, event, **kw):
    return {"ts": t, "camera": "cam1", "pose": kw.pop("pose", [57.0, 1.0]), "event": event, **kw}


class TestEpisodeReport(unittest.TestCase):
    def test_v4_log(self):
        recs = [
            rec(0, "search_episode", outcome="refound", dt_found=20.0, steps=2, search_tilt_steps=1,
                useless_tilt_steps=0, edge="top", hint="hold"),
            rec(100, "search_episode", outcome="lost", dt_found=None, steps=9, search_tilt_steps=2,
                useless_tilt_steps=2, edge="top", hint=None),
            rec(110, "probe", results=[{"dir": "up"}, {"dir": "down"}]),
            rec(120, "home_reached", pose=[57.0, 6.0]),
            rec(130, "home_reached", pose=[57.0, 1.0]),
            rec(140, "alert", alert="pose_outside_track"),
        ]
        r = er.report(recs, home=(57.0, 1.0))
        self.assertEqual((r["episodes"], r["refound"], r["refound_pct"], r["refound_median_s"]), (2, 1, 50.0, 20.0))
        self.assertEqual((r["search_tilt_steps"], r["useless_tilt_steps"]), (3, 2))
        self.assertEqual(r["probes"], 1)
        self.assertEqual((r["home_outside_tol"], r["home_elev_drift_max"]), (1, 5.0))
        self.assertEqual(r["alerts"], {"pose_outside_track": 1})
        self.assertEqual(r["log_format"], "v4")

    def test_door_flow_metrics(self):
        recs = [
            rec(0, "search_episode", outcome="refound", dt_found=40.0, steps=9, edge="bottom", hint="flow:door",
                flow="door", door_found=False, terrace_found=True),
            rec(100, "search_episode", outcome="refound", dt_found=30.0, steps=8, edge="bottom", hint="flow:door",
                flow="door", door_found=True, terrace_found=False),
            rec(200, "search_episode", outcome="lost", steps=9, edge="none", hold_unseen=True),
        ]
        r = er.report(recs)
        self.assertEqual((r["door_found"], r["terrace_found"], r["unseen_hold_episodes"]), (1, 1, 1))
        self.assertEqual(r["flows"], {"door": 2, "none": 1})

    def test_legacy_reconstruction(self):
        det = {"label": "dog", "cx": 0.5, "cy": 0.1}
        recs = [
            rec(0, "decision", decision={"state": "SEGUIR", "target": {"id": "a"}}, trigger=det),
            rec(10, "decision", decision={"state": "BUSCAR", "target": None}),
            rec(11, "executed", action="move", result={"dir": "up"}),
            rec(40, "decision", decision={"state": "SEGUIR", "target": {"id": "a"}}, trigger=det),
        ]
        r = er.report(recs)
        self.assertEqual(r["log_format"], "reconstructed")
        self.assertEqual((r["episodes"], r["refound"]), (1, 1))
        self.assertEqual(r["refound_median_s"], 40.0)
        self.assertEqual(r["useless_tilt_steps"], 1)     # step ended 29 s before the pet was seen: > useful window

    def test_empty(self):
        self.assertEqual(er.report([]), {"records": 0})


if __name__ == "__main__":
    unittest.main()
