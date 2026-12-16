import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import whatsapp as wa  # noqa: E402


class FakeResp:
    def __init__(self, body): self.body = body
    def read(self): return self.body
    def __enter__(self): return self
    def __exit__(self, *a): return False


class TestWhatsApp(unittest.TestCase):
    def test_default_is_stdout_without_config(self):
        self.assertEqual(wa._backend({}), "stdout")
        self.assertIsNone(wa.send_text("hola", {}))

    def test_evolution_send_media_payload(self):
        seen = {}

        def fake(req, timeout=0):
            seen["url"], seen["headers"], seen["body"] = req.full_url, dict(req.headers), json.loads(req.data)
            return FakeResp(b'{"key": {"id": "MSG1", "fromMe": true}}')
        env = {"EVOLUTION_URL": "http://evo.invalid", "EVOLUTION_API_KEY": "k", "EVOLUTION_INSTANCE": "inst",
               "NOTIFY_TO": "+52 000 000 0000"}  # secret-scan: allow (placeholder)
        with tempfile.NamedTemporaryFile(suffix=".mp4") as f:
            f.write(b"\x00" * 10)
            f.flush()
            with mock.patch("urllib.request.urlopen", fake):
                mid = wa.send_media(f.name, "cap", env)
        self.assertEqual(mid, "MSG1")
        self.assertEqual(seen["url"], "http://evo.invalid/message/sendMedia/inst")
        self.assertEqual(seen["body"]["mediatype"], "video")
        self.assertEqual(seen["body"]["number"], "520000000000")  # secret-scan: allow (placeholder)
        self.assertEqual(seen["headers"].get("Apikey"), "k")


if __name__ == "__main__":
    unittest.main()
