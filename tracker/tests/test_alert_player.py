import io
import json
import os
import sys
import time
import unittest
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import alert_player as ap  # noqa: E402

STEPS = [{"type": "beeps", "seconds": 1.0}, {"type": "pause", "seconds": 0.5}, {"type": "siren", "seconds": 1.0}]


class RenderTest(unittest.TestCase):
    def test_duration_and_rate(self):
        wav = ap.render({"steps": STEPS, "lead_s": 0.2, "tail_s": 0.5}, {"rate": 16000}, {})
        with wave.open(io.BytesIO(wav)) as w:
            self.assertEqual(w.getframerate(), 16000)
            self.assertAlmostEqual(w.getnframes() / 16000, 3.2, places=2)

    def test_header_rate_relabel(self):
        """Speaker plays 16 kHz while go2rtc announces 8 kHz: header says 8000, real duration unchanged."""
        sp = {"rate": 16000, "header_rate": 8000}
        wav = ap.render({"steps": STEPS}, sp, {})
        with wave.open(io.BytesIO(wav)) as w:
            self.assertEqual(w.getframerate(), 8000)
        self.assertAlmostEqual(ap.clip_seconds(wav, sp), 3.3, places=2)

    def test_max_seconds_cap(self):
        wav = ap.render({"steps": [{"type": "siren", "seconds": 20}], "max_seconds": 4}, {"rate": 8000}, {})
        self.assertLessEqual(ap.clip_seconds(wav, {"rate": 8000}), 4.0 + 1e-6)

    def test_peak_limit(self):
        x = ap.normalize(ap.tone_steps({"type": "tone", "seconds": 0.2}, 8000))
        self.assertLessEqual(max(abs(v) for v in x), ap.PEAK + 1e-9)

    def test_resample_length(self):
        self.assertEqual(len(ap.resample([0.0] * 22050, 22050, 16000)), 16000)

    def test_unknown_step(self):
        with self.assertRaises(ValueError):
            ap.tone_steps({"type": "kazoo"}, 8000)

    def test_speaker_must_exist(self):
        with self.assertRaises(ValueError):
            ap.Player({"speakers": {}, "alerts": {"a": {"speakers": ["x"], "steps": []}}})


class ScheduleClipTest(unittest.TestCase):
    def test_window(self):
        noon = time.mktime((2026, 1, 1, 12, 0, 0, 0, 0, -1))
        night = time.mktime((2026, 1, 1, 23, 0, 0, 0, 0, -1))
        self.assertTrue(ap.window_ok(["10:00-22:00"], noon))
        self.assertFalse(ap.window_ok(["10:00-22:00"], night))
        self.assertTrue(ap.window_ok(["22:00-06:00"], night))   # crosses midnight
        self.assertTrue(ap.window_ok(None, night))

    def test_outside_schedule_is_journaled_not_played(self):
        p = ap.Player({"speakers": {"c": {"rate": 8000}}, "alerts": {"a": {"speakers": ["c"], "steps": [],
                                                                           "schedule": ["00:00-00:00"]}}})
        notes = []
        p.note = notes.append
        self.assertEqual(p.play("a", hit={"camera": "c"}), [])
        self.assertEqual(notes[0]["reason"], "schedule")

    def test_clip_window(self):
        p = ap.Player({"speakers": {"c": {"rate": 8000}}, "alerts": {"a": {"speakers": ["c"], "steps": [],
                       "clip": {"pre_s": 10, "post_s": 10, "delay_s": 0, "retries": 1}}}})
        calls, notes = [], []

        class F:
            def export(self, cam, t0, t1, name):
                calls.append((cam, t0, t1))
                return 200, {"export_id": "x"}
        p.frigate, p.note = F(), notes.append
        orig = ap.threading.Timer

        class T:  # run immediately
            def __init__(self, _s, fn):
                self.fn = fn

            def start(self):
                self.fn()
        ap.threading.Timer = T
        try:
            p.schedule_clip("a", "c", 1000.0, None)
        finally:
            ap.threading.Timer = orig
        self.assertEqual(calls, [("c", 990.0, 1010.0)])
        # a viewer can tell "being prepared" from "lost": scheduled row first (with its deadline), then the result
        self.assertEqual([n["event"] for n in notes], ["alert_clip_scheduled", "alert_clip"])
        self.assertGreater(notes[0]["due"], notes[0]["ts"])
        self.assertEqual((notes[0]["start"], notes[0]["end"]), (990.0, 1010.0))
        self.assertEqual(notes[1]["export_id"], "x")
        self.assertIsInstance(notes[1]["ts"], float)   # every clip row is now dated (pagination / sorting)


if __name__ == "__main__":
    unittest.main()


class HttpTtsTest(unittest.TestCase):
    def test_http_backend_selected_and_decoded(self):
        import io as _io, threading as _th, wave as _wave
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        buf = _io.BytesIO()
        with _wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
            w.writeframes(b"\x00\x40" * 4800)
        body, seen = buf.getvalue(), {}

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200); self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

            def log_message(self, *a):
                pass
        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        _th.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            x, r = ap.synth("hola", {"http": f"http://127.0.0.1:{srv.server_port}/tts", "voice": "v1"})
        finally:
            srv.shutdown()
        self.assertEqual(r, 48000)
        self.assertEqual(len(x), 4800)
        self.assertAlmostEqual(x[0], 0.5, places=3)
        self.assertEqual(seen["texto"], "hola")
        self.assertEqual(seen["voz"], "v1")
        self.assertEqual(seen["formato"], "bytes")


class NotifyTest(unittest.TestCase):
    def test_notify_sends_snapshot_identity_once_per_object(self):
        import threading as _th
        sent, done = [], _th.Event()

        class FakeFrigate:
            def get(self, path):
                if path.endswith(".jpg?bbox=1&timestamp=1&quality=80"):
                    return 200, b"JPEG"
                return 200, json.dumps({"sub_label": ["alice", 0.9]}).encode()

        class FakeNotifier:
            def send(self, caption, image, name):
                sent.append((caption, image, name)); done.set()
                return 201, "MID"

        p = ap.Player({"alerts": {"a": {"speakers": [], "notify": {"to": ["phone"], "min_gap_s": 60}}},
                       "speakers": {}})
        p.frigate, p.notifiers = FakeFrigate(), {"phone": FakeNotifier()}
        hit = {"camera": "cam1", "label": "person", "score": 0.9, "obj_id": "o1"}
        p.notify("a", hit, 1000.0)
        self.assertTrue(done.wait(5))
        p.notify("a", hit, 1030.0)   # same object inside min_gap_s: no second message
        time.sleep(0.3)
        self.assertEqual(len(sent), 1)
        cap, img, name = sent[0]
        self.assertEqual(img, b"JPEG")
        self.assertIn("alice", cap)
        self.assertIn("person 90%", cap)
        self.assertEqual(name, "o1.jpg")

    def test_notifier_disabled_without_env(self):
        n = ap.EvolutionNotifier({"type": "evolution", "url_env": "X_URL", "token_env": "X_TOK",
                                  "instance_env": "X_INST", "to_env": "X_TO"}, {"X_URL": "https://h"})
        self.assertFalse(n.ok)
