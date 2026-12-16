import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ptz_backends import XiaomiMissBackend  # noqa: E402


class _H(BaseHTTPRequestHandler):
    calls: list = []

    def _reply(self):
        u = urlparse(self.path)
        if u.path.endswith("/motor"):
            body = json.dumps({"messages": []}).encode()
        else:
            _H.calls.append(parse_qs(u.query).get("dir", [""])[0])
            if self.server.fail and _H.calls[-1] != "stop":
                self.send_response(500)
                self.end_headers()
                return
            body = b"{}"
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = _reply

    def log_message(self, *a):
        pass


class StepStopsTest(unittest.TestCase):
    def run_step(self, fail):
        _H.calls = []
        srv = HTTPServer(("127.0.0.1", 0), _H)
        srv.fail = fail
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            b = XiaomiMissBackend(f"http://127.0.0.1:{srv.server_port}")
            b.step("cam1", "left")
        finally:
            srv.shutdown()
        return list(_H.calls)

    def test_stop_after_successful_step(self):
        self.assertEqual(self.run_step(False), ["left", "stop"])

    def test_stop_after_failed_step(self):
        self.assertEqual(self.run_step(True), ["left", "stop"])


if __name__ == "__main__":
    unittest.main()
