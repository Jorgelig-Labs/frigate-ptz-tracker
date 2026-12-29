"""Voice preview (`ptz_tracker/tts_preview`): the helper module against a REAL fake Wyoming server on localhost and an
injected HTTP transport (no network), the caps (text, duration, bytes), the rate limiter, errors that stay
informational, and the websocket command with Home Assistant stubbed (admin only, reads the `tts` block of the cached
alerts config, no MQTT). Standard library only."""
import asyncio
import base64
import importlib
import io
import json
import os
import sys
import types
import unittest
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PKG_DIR = os.path.join(ROOT, "custom_components", "ptz_tracker")
WS_SRC = os.path.join(PKG_DIR, "websocket.py")
sys.path.append(PKG_DIR)
import tts_preview as T  # noqa: E402


def run(coro):
    return asyncio.run(coro)


def pcm_tone(seconds, rate=22050):
    import math
    import array
    a = array.array("h", (int(8000 * math.sin(2 * math.pi * 440 * i / rate)) for i in range(int(seconds * rate))))
    return a.tobytes()


def wav_of(pcm, rate=22050, ch=1, width=2):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(pcm)
    return b.getvalue()


def decode(res):
    with wave.open(io.BytesIO(base64.b64decode(res["wav_b64"])), "rb") as w:
        return w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()


class FakeWyoming:
    """Speaks the same framing alert_player.wyoming_tts expects; records the request."""

    def __init__(self, seconds=1.0, rate=22050, width=2, hang=False, garbage=False):
        self.seconds, self.rate, self.width, self.hang, self.garbage = seconds, rate, width, hang, garbage
        self.requests = []

    async def handle(self, reader, writer):
        hdr = json.loads(await reader.readline())
        data = json.loads(await reader.readexactly(hdr["data_length"]))
        self.requests.append((hdr, data))
        if self.hang:
            await asyncio.sleep(1.5)
            writer.close()
            return
        if self.garbage:
            writer.write(b"not json\n")
            await writer.drain()
            writer.close()
            return
        pcm = pcm_tone(self.seconds, self.rate)

        def frame(t, d=None, payload=b""):
            h = {"type": t}
            body = json.dumps(d).encode() if d is not None else b""
            if body:
                h["data_length"] = len(body)
            if payload:
                h["payload_length"] = len(payload)
            return json.dumps(h).encode() + b"\n" + body + payload

        fmt = {"rate": self.rate, "width": self.width, "channels": 1}
        writer.write(frame("audio-start", fmt))
        step = 8192
        for i in range(0, len(pcm), step):
            writer.write(frame("audio-chunk", fmt, pcm[i:i + step]))
        writer.write(frame("audio-stop"))
        await writer.drain()
        writer.close()

    async def __aenter__(self):
        self.server = await asyncio.start_server(self.handle, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *a):
        self.server.close()
        await self.server.wait_closed()


class HelpersTest(unittest.TestCase):
    def test_text_placeholders_and_caps(self):
        self.assertEqual(T.clean_text("Hola {name}, {other}bienvenido."), "Hola Maria, bienvenido.")
        self.assertEqual(T.clean_text("a\n\tb"), "a b")
        T.clean_text("x" * T.MAX_TEXT)
        for bad, code in (("x" * (T.MAX_TEXT + 1), "text_too_long"), ("   ", "empty_text"), ("{other}", "empty_text"),
                          (5, "invalid_text"), (None, "invalid_text")):
            with self.assertRaises(T.TtsError) as c:
                T.clean_text(bad)
            self.assertEqual(c.exception.code, code)

    def test_voice_and_lang_are_strict(self):
        self.assertEqual(T.clean_voice(None, "es_MX-claude-high"), "es_MX-claude-high")
        self.assertIsNone(T.clean_voice("", None))
        for bad in ("../x", "a;b", "x" * 80, "a\nb", 5):
            with self.assertRaises(T.TtsError):
                T.clean_voice(bad)
        self.assertEqual(T.clean_lang("es_MX"), "es_MX")
        with self.assertRaises(T.TtsError):
            T.clean_lang("es; rm")

    def test_backend_choice_mirrors_alert_player(self):
        self.assertEqual(T.pick_backend({"http": "http://127.0.0.1:10310/tts", "wyoming": "1.2.3.4:5"}),
                         ("http", "http://127.0.0.1:10310/tts"))
        self.assertEqual(T.pick_backend({"wyoming": "127.0.0.1:10200"}), ("wyoming", ("127.0.0.1", 10200)))
        self.assertEqual(T.pick_backend({}), ("wyoming", ("127.0.0.1", 10200)))   # the player's default
        for bad in ({"http": "file:///etc/passwd"}, {"http": "ftp://h/x"}, {"wyoming": "nohost"}, {"wyoming": "h:99999"},
                    {"wyoming": "h:abc"}):
            with self.assertRaises(T.TtsError) as c:
                T.pick_backend(bad)
            self.assertEqual(c.exception.code, "bad_tts_config")

    def test_to_wav_caps_duration(self):
        wav, secs, cut = T.to_wav(pcm_tone(2.0), 22050)
        self.assertFalse(cut)
        self.assertAlmostEqual(secs, 2.0, places=2)
        wav, secs, cut = T.to_wav(pcm_tone(T.MAX_AUDIO_S + 5), 22050)
        self.assertTrue(cut)
        self.assertAlmostEqual(secs, T.MAX_AUDIO_S, places=2)
        with wave.open(io.BytesIO(wav)) as w:   # faded out, no click at the cut
            last = w.readframes(w.getnframes())[-2:]
        self.assertLess(abs(int.from_bytes(last, "little", signed=True)), 50)
        with self.assertRaises(T.TtsError):
            T.to_wav(b"", 22050)


class LimiterTest(unittest.TestCase):
    def test_interval_per_minute_and_busy(self):
        now = [100.0]
        lim = T.PreviewLimiter(min_interval=2, per_min=3, clock=lambda: now[0])
        lim.acquire()
        with self.assertRaises(T.TtsError) as c:
            lim.acquire()
        self.assertEqual(c.exception.code, "busy")
        lim.release()
        with self.assertRaises(T.TtsError) as c:
            lim.acquire()                      # too soon
        self.assertEqual(c.exception.code, "rate_limited")
        self.assertGreaterEqual(c.exception.extra["retry_after"], 1)
        for _ in range(2):
            now[0] += 2.5
            lim.acquire()
            lim.release()
        now[0] += 2.5
        with self.assertRaises(T.TtsError) as c:
            lim.acquire()                      # 3 in the last minute
        self.assertEqual(c.exception.extra["retry_after"], 53)
        now[0] += 60
        lim.acquire()                          # window slid
        lim.release()


class WyomingTest(unittest.TestCase):
    def test_roundtrip_against_fake_server(self):
        async def go():
            async with FakeWyoming(seconds=1.5) as srv:
                res = await T.preview({"wyoming": f"127.0.0.1:{srv.port}", "voice": "voz-a"}, "Hola {name}")
                return res, srv.requests
        res, reqs = run(go())
        self.assertTrue(res["ok"], res)
        self.assertEqual((res["source"], res["rate"], res["truncated"]), ("wyoming", 22050, False))
        self.assertAlmostEqual(res["seconds"], 1.5, places=1)
        rate, ch, width, n = decode(res)
        self.assertEqual((rate, ch, width), (22050, 1, 2))
        self.assertEqual(reqs[0][0]["type"], "synthesize")
        self.assertEqual(reqs[0][1], {"text": "Hola Maria", "voice": {"name": "voz-a"}})   # config voice used, name substituted

    def test_voice_and_lang_override(self):
        async def go():
            async with FakeWyoming(seconds=0.2) as srv:
                await T.preview({"wyoming": f"127.0.0.1:{srv.port}", "voice": "cfg"}, "hola", "otra", "es_MX")
                return srv.requests[0][1]
        self.assertEqual(run(go())["voice"], {"name": "otra", "language": "es_MX"})

    def test_long_audio_is_capped_and_flagged(self):
        async def go():
            async with FakeWyoming(seconds=40) as srv:
                return await T.preview({"wyoming": f"127.0.0.1:{srv.port}"}, "texto largo")
        res = run(go())
        self.assertTrue(res["ok"])
        self.assertTrue(res["truncated"])
        self.assertLessEqual(res["seconds"], T.MAX_AUDIO_S + 0.01)
        self.assertLess(res["bytes"], 1_000_000)

    def test_server_down_is_informational(self):
        async def go():
            async with FakeWyoming() as srv:
                port = srv.port
            return await T.preview({"wyoming": f"127.0.0.1:{port}"}, "hola")   # closed port
        res = run(go())
        self.assertFalse(res["ok"])
        self.assertEqual(res["error"], "tts_unreachable")
        self.assertTrue(res["unreachable"])
        self.assertNotIn("wav_b64", res)

    def test_timeout_is_informational(self):
        async def go():
            async with FakeWyoming(hang=True) as srv:
                async def slow(host, port, text, voice, lang, timeout, max_pcm):
                    return await T.wyoming_fetch(host, port, text, voice, lang, 0.3, max_pcm)
                return await T.preview({"wyoming": f"127.0.0.1:{srv.port}"}, "hola", wyoming=slow)
        res = run(go())
        self.assertEqual((res["ok"], res["error"], res["unreachable"]), (False, "tts_timeout", True))

    def test_garbage_and_wrong_width(self):
        async def go():
            out = []
            async with FakeWyoming(garbage=True) as srv:
                out.append(await T.preview({"wyoming": f"127.0.0.1:{srv.port}"}, "hola"))
            async with FakeWyoming(width=3) as srv:
                out.append(await T.preview({"wyoming": f"127.0.0.1:{srv.port}"}, "hola"))
            return out
        a, b = run(go())
        self.assertEqual((a["ok"], a["error"]), (False, "bad_audio"))
        self.assertEqual((b["ok"], b["error"]), (False, "bad_audio"))

    def test_text_cap_never_reaches_the_server(self):
        calls = []

        async def fake(*a):
            calls.append(a)
            return b"", 22050, 2, False
        res = run(T.preview({"wyoming": "127.0.0.1:1"}, "x" * 301, wyoming=fake))
        self.assertEqual((res["ok"], res["error"]), (False, "text_too_long"))
        self.assertEqual(calls, [])


class HttpTest(unittest.TestCase):
    def test_http_backend_payload_and_wav(self):
        seen = []

        async def fake(url, body, timeout):
            seen.append((url, body))
            return wav_of(pcm_tone(1.0, 16000), 16000)
        res = run(T.preview({"http": "http://127.0.0.1:10310/tts", "voice": "es-1", "rate": "+10%"}, "Hola {name}", http=fake))
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["source"], "http")
        self.assertEqual(res["rate"], 16000)
        self.assertEqual(seen, [("http://127.0.0.1:10310/tts",
                                 {"texto": "Hola Maria", "formato": "bytes", "voz": "es-1", "rate": "+10%"})])

    def test_stereo_is_downmixed_to_first_channel(self):
        import array
        mono = pcm_tone(0.5, 16000)
        st = array.array("h")
        for v in array.array("h", mono):
            st.extend([v, 0])

        async def fake(*a):
            return wav_of(st.tobytes(), 16000, ch=2)
        res = run(T.preview({"http": "http://h/tts"}, "hola", http=fake))
        self.assertEqual(decode(res)[1], 1)
        self.assertAlmostEqual(res["seconds"], 0.5, places=2)

    def test_errors_are_informational(self):
        async def not_wav(*a):
            return b"<html>nope</html>"

        async def refused(*a):
            raise ConnectionRefusedError("x")

        async def err(*a):
            raise T.TtsError("tts_http_error", "the voice server answered HTTP 500")

        async def wide(*a):
            return wav_of(b"\0\0\0" * 100, 8000, width=3)
        for fn, code in ((not_wav, "bad_audio"), (refused, "tts_unreachable"), (err, "tts_http_error"), (wide, "bad_audio")):
            res = run(T.preview({"http": "http://h/tts"}, "hola", http=fn))
            self.assertEqual((res["ok"], res["error"]), (False, code), res)

    def test_limiter_is_released_after_failure(self):
        lim = T.PreviewLimiter(min_interval=0, per_min=100)

        async def refused(*a):
            raise ConnectionRefusedError("x")
        run(T.preview({"http": "http://h/tts"}, "hola", http=refused, limiter=lim))
        self.assertFalse(lim.busy)
        res = run(T.preview({"http": "http://h/tts"}, "hola", http=refused, limiter=lim))
        self.assertEqual(res["error"], "tts_unreachable")        # not "busy"

    def test_rate_limited_answer(self):
        lim = T.PreviewLimiter(min_interval=60, per_min=100)

        async def ok(*a):
            return wav_of(pcm_tone(0.3, 16000), 16000)
        self.assertTrue(run(T.preview({"http": "http://h/tts"}, "hola", http=ok, limiter=lim))["ok"])
        res = run(T.preview({"http": "http://h/tts"}, "hola", http=ok, limiter=lim))
        self.assertEqual((res["ok"], res["error"]), (False, "rate_limited"))
        self.assertIn("retry_after", res)


# ------------------------------------------------------------------------------------------------ websocket command
def _load_websocket():
    """websocket.py with Home Assistant, hub and media stubbed: only the command wiring is under test."""
    class Conn:
        def __init__(self, admin):
            self.user = types.SimpleNamespace(is_admin=admin)
            self.sent = []

        def send_result(self, i, r):
            self.sent.append(("result", i, r))

        def send_error(self, i, code, msg):
            self.sent.append(("error", i, code, msg))

    def websocket_command(schema):
        def deco(fn):
            fn._schema = schema
            return fn
        return deco

    def require_admin(fn):
        async def inner(hass, connection, msg):
            if not connection.user.is_admin:
                connection.send_error(msg["id"], "unauthorized", "Unauthorized")
                return
            return await fn(hass, connection, msg)
        inner.__wrapped__ = fn
        inner._schema = getattr(fn, "_schema", None)
        return inner

    def async_response(fn):
        return fn

    registered = []
    wsapi = types.SimpleNamespace(websocket_command=websocket_command, require_admin=require_admin,
                                  async_response=async_response,
                                  async_register_command=lambda hass, h: registered.append(h))
    stubs = {k: types.ModuleType(k) for k in ("homeassistant", "homeassistant.components",
                                              "homeassistant.components.http", "homeassistant.components.http.auth",
                                              "homeassistant.core")}
    stubs["homeassistant.components"].websocket_api = wsapi
    stubs["homeassistant.components.http.auth"].async_sign_path = lambda *a, **k: ""
    stubs["homeassistant.core"].HomeAssistant = object
    stubs["homeassistant.core"].callback = lambda f: f
    try:
        import voluptuous  # noqa: F401
    except ImportError:   # not installed in the plain test environment: only the names websocket.py uses at import
        vol = types.ModuleType("voluptuous")
        vol.Required = vol.Optional = lambda k, **kw: k
        vol.All = vol.Any = lambda *a, **k: a
        vol.In = vol.Length = lambda *a, **k: a
        stubs["voluptuous"] = vol
    saved = {k: sys.modules.get(k) for k in list(stubs) + ["ptz_tracker_wstest"]}
    sys.modules.update(stubs)
    pkg = types.ModuleType("ptz_tracker_wstest")
    pkg.__path__ = [PKG_DIR]
    sys.modules["ptz_tracker_wstest"] = pkg

    class ConfigUnavailable(Exception):
        pass

    class Hub:
        pass
    hub_m = types.ModuleType("ptz_tracker_wstest.hub")
    hub_m.ConfigUnavailable, hub_m.Hub = ConfigUnavailable, Hub
    media_m = types.ModuleType("ptz_tracker_wstest.media")
    media_m.ExportCache, media_m.frigate_source = lambda: None, lambda hass: None
    sys.modules["ptz_tracker_wstest.hub"] = hub_m
    sys.modules["ptz_tracker_wstest.media"] = media_m
    try:
        mod = importlib.import_module("ptz_tracker_wstest.websocket")
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return mod, Conn, Hub, ConfigUnavailable, registered


class WebsocketTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod, cls.Conn, cls.Hub, cls.CU, cls.registered = _load_websocket()

    def setUp(self):
        self.mod._TTS_LIMITER = T.PreviewLimiter(min_interval=0, per_min=1000)

    def _hass(self, alerts, async_cfg=None):
        hub = self.Hub()
        hub.current = {"alerts": alerts} if alerts is not None else None

        async def get():
            if async_cfg is None:
                raise self.CU("no config")
            return async_cfg
        hub.async_get_config = get
        return types.SimpleNamespace(data={"ptz_tracker": {"e1": hub}})

    def _call(self, hass, conn, msg):
        run(self._acall(hass, conn, msg))

    async def _acall(self, hass, conn, msg):
        await self.mod.ws_tts_preview(hass, conn, {"id": 7, "type": "ptz_tracker/tts_preview", **msg})

    def test_non_admin_is_refused_and_nothing_is_synthesised(self):
        async def boom(*a, **k):
            raise AssertionError("must not synthesise for a non admin")
        orig = self.mod.tts_preview.preview
        self.mod.tts_preview.preview = boom
        try:
            conn = self.Conn(admin=False)
            self._call(self._hass({"tts": {}}), conn, {"text": "hola"})
        finally:
            self.mod.tts_preview.preview = orig
        self.assertEqual(conn.sent[0][:3], ("error", 7, "unauthorized"))

    def test_every_websocket_command_is_admin_only(self):
        import ast
        tree = ast.parse(open(WS_SRC, encoding="utf-8").read())
        seen = 0
        for fn in [n for n in tree.body if isinstance(n, ast.AsyncFunctionDef)]:
            decos = {ast.unparse(d.func if isinstance(d, ast.Call) else d) for d in fn.decorator_list}
            if any("websocket_command" in d for d in decos):
                seen += 1
                self.assertIn("websocket_api.require_admin", decos, fn.name)
        self.assertGreaterEqual(seen, 12)
        self.assertIn("ws_tts_preview", open(WS_SRC, encoding="utf-8").read().split("def async_register_websocket")[1])

    def test_uses_tts_block_of_the_alerts_config(self):
        async def go():
            async with FakeWyoming(seconds=0.5) as srv:
                conn = self.Conn(admin=True)
                await self._acall(self._hass({"tts": {"wyoming": f"127.0.0.1:{srv.port}", "voice": "v1"}}), conn,
                                  {"text": "Hola {name}", "lang": "es"})
                return conn.sent, srv.requests
        sent, reqs = run(go())
        self.assertEqual(sent[0][0], "result")
        self.assertTrue(sent[0][2]["ok"], sent[0][2])
        self.assertEqual(reqs[0][1]["text"], "Hola Maria")
        self.assertEqual(reqs[0][1]["voice"], {"name": "v1", "language": "es"})

    def test_unreachable_server_is_a_result_not_an_error(self):
        conn = self.Conn(admin=True)
        self._call(self._hass({"tts": {"wyoming": "127.0.0.1:1"}}), conn, {"text": "hola"})
        kind, _, res = conn.sent[0]
        self.assertEqual(kind, "result")
        self.assertEqual((res["ok"], res["error"], res["unreachable"]), (False, "tts_unreachable", True))

    def test_text_cap_and_schema_cap(self):
        conn = self.Conn(admin=True)
        self._call(self._hass({"tts": {}}), conn, {"text": "x" * 301})
        self.assertEqual(conn.sent[0][2]["error"], "text_too_long")

    def test_config_not_cached_falls_back_to_service_and_unavailable_is_reported(self):
        conn = self.Conn(admin=True)
        self._call(self._hass(None, None), conn, {"text": "hola"})
        res = conn.sent[0][2]
        self.assertEqual((res["ok"], res.get("unavailable")), (False, True))

    def test_does_not_touch_mqtt(self):
        src = open(os.path.join(PKG_DIR, "tts_preview.py"), encoding="utf-8").read()
        self.assertFalse([l for l in src.splitlines() if l.startswith(("import ", "from ")) and "mqtt" in l.lower()])
        self.assertNotIn("publish", src)
        ws = open(WS_SRC, encoding="utf-8").read()
        block = ws[ws.index("async def ws_tts_preview"):ws.index("@callback")]
        self.assertNotIn("publish", block)
        self.assertNotIn("async_request", block)


if __name__ == "__main__":
    unittest.main()
