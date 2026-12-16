"""Alert media for the History tab: pure helpers (ids, closed path map, export states, headers, download names,
signed links) and the admin-only media view against a fake Frigate (aiohttp): admin check, bad ids, Range / 206,
export ready / processing / deleted, Frigate auth header injected server-side, no Frigate integration -> 503.
Also the journal `until` cursor relayed by the hub. Standard library + aiohttp (skipped without aiohttp)."""
import asyncio
import importlib
import json
import os
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PKG_DIR = os.path.join(ROOT, "custom_components", "ptz_tracker")
sys.path.append(PKG_DIR)  # append: the package has select.py, which must not shadow the stdlib module
import protocol as P  # noqa: E402

try:
    import aiohttp  # noqa: F401
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    HAVE_AIOHTTP = True
except ImportError:  # pragma: no cover
    HAVE_AIOHTTP = False


def _media_module():
    if "ptz_tracker" not in sys.modules:
        pkg = types.ModuleType("ptz_tracker")
        pkg.__path__ = [PKG_DIR]
        sys.modules["ptz_tracker"] = pkg
    return importlib.import_module("ptz_tracker.media")


class HelpersTest(unittest.TestCase):
    def test_ids(self):
        for ok in ("1797385015.544018-h7osl4", "cam1_rq2c2y", "a"):
            self.assertEqual(P.check_media_id(ok), ok)
        for bad in ("", "../x", "a/b", "a..b", ".hidden", "x" * 200, None, 5, "a b", "a?b=1", "a%2f"):
            with self.assertRaises(ValueError):
                P.check_media_id(bad)

    def test_paths_closed_map(self):
        self.assertEqual(P.media_path("thumb", "1.2-x"), "/api/ptz_tracker/media/thumb/1.2-x")
        self.assertEqual(P.frigate_event_path("snapshot", "1.2-x"), "api/events/1.2-x/snapshot.jpg?bbox=1")
        self.assertEqual(P.frigate_event_path("event_clip", "1.2-x"), "api/events/1.2-x/clip.mp4")
        with self.assertRaises(ValueError):
            P.frigate_event_path("export", "x")
        with self.assertRaises(ValueError):
            P.media_path("recording", "x")
        with self.assertRaises(ValueError):
            P.media_path("export", "x", "evil.sh")

    def test_export_states(self):
        rec = {"id": "c_1", "in_progress": False, "video_path": "/media/frigate/exports/c_20261215_1-2_1.mp4"}
        self.assertEqual(P.export_state(200, rec), "ready")
        self.assertEqual(P.export_file_path(rec), "exports/c_20261215_1-2_1.mp4")
        self.assertEqual(P.export_state(200, {**rec, "in_progress": True}), "processing")
        self.assertEqual(P.export_state(404, None), "expired")
        self.assertEqual(P.export_state(0, None), "unknown")
        self.assertEqual(P.export_state(200, {**rec, "video_path": "/etc/passwd"}), "unknown")
        self.assertIsNone(P.export_file_path({"video_path": "/x/../../a.mp4/.."}))
        self.assertEqual(P.export_states([rec], ["c_1", "c_2"]), {"c_1": "ready", "c_2": "expired"})
        self.assertEqual(P.export_states(None, ["c_1"]), {"c_1": "unknown"})

    def test_headers_and_names(self):
        self.assertEqual(P.media_headers("thumb")["Cache-Control"], "private, max-age=300")
        for k in ("snapshot", "export", "event_clip"):
            self.assertEqual(P.media_headers(k)["Cache-Control"], "private, no-store")
        self.assertEqual(P.media_headers("thumb")["X-Content-Type-Options"], "nosniff")
        n = P.download_name("cam 1/x", 1797385032.5, "mp4")
        self.assertRegex(n, r"^alerta-cam_1_x-\d{4}-\d{2}-\d{2}-\d{4}\.mp4$")
        self.assertIn(f'filename="{n}"', P.media_headers("export", n)["Content-Disposition"])
        with self.assertRaises(ValueError):
            P.media_headers("export", 'a"; x=1')
        self.assertIsNone(P.download_name("c", "nan-ish", "jpg"))

    def test_request_and_links(self):
        items, want, bad = P.media_request([{"key": "k1", "event_id": "1.2-x", "export_id": "c_1", "camera": "c", "ts": 1797385032.5},
                                             {"key": "k2", "event_id": "../etc"}, "junk"], ["thumb", "export", "nope"])
        self.assertEqual(want, ["thumb", "export"])
        self.assertEqual(bad, ["k2"])
        self.assertNotIn("event_id", items[1])
        signed = []
        links = P.media_links(items[0], want, lambda p: signed.append(p) or p + "?authSig=s")
        self.assertEqual(set(links), {"thumb", "export"})
        self.assertEqual(signed, ["/api/ptz_tracker/media/thumb/1.2-x", "/api/ptz_tracker/media/export/c_1"])
        links = P.media_links(items[0], ["snapshot_dl", "export_dl"], lambda p: p)
        self.assertTrue(links["export_dl"].startswith("/api/ptz_tracker/media/export/c_1?dl=alerta-c-"))
        self.assertEqual(P.media_links(items[1], ["thumb"], lambda p: p), {})
        self.assertEqual(len(P.media_request([{"key": str(i)} for i in range(500)], None)[0]), P.MEDIA_BATCH_MAX)

    def test_journal_until(self):
        self.assertEqual(P.journal_body("alerts", since=10, until=20.5, limit=150),
                         {"kind": "alerts", "limit": 150, "since": 10, "until": 20.5})
        self.assertNotIn("until", P.journal_body("alerts"))


class User:
    def __init__(self, admin):
        self.is_admin = admin


class Client:
    def __init__(self):
        self.calls = 0

    async def get_auth_headers(self):
        self.calls += 1
        return {"Authorization": "Bearer frigate-session"}


@unittest.skipUnless(HAVE_AIOHTTP, "aiohttp not installed")
class MediaViewTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.media = _media_module()
        self.seen = []
        d = tempfile.mkdtemp()
        self.video = bytes(range(256)) * 400            # 102400 bytes
        with open(os.path.join(d, "c_1.mp4"), "wb") as f:
            f.write(self.video)

        def auth(rq):
            self.seen.append((rq.path, rq.headers.get("Authorization"), rq.query_string))
            return rq.headers.get("Authorization") == "Bearer frigate-session"

        async def thumb(rq):
            if not auth(rq):
                return web.Response(status=401)
            if rq.match_info["id"] == "gone":
                return web.Response(status=404)
            return web.Response(body=b"\xff\xd8jpeg", content_type="image/jpeg")

        async def snap(rq):
            auth(rq)
            return web.Response(body=b"\xff\xd8snap" + rq.query_string.encode(), content_type="image/jpeg")

        async def export(rq):
            auth(rq)
            i = rq.match_info["id"]
            if i == "c_1":
                return web.json_response({"id": i, "in_progress": False, "video_path": "/media/frigate/exports/c_1.mp4"})
            if i == "c_2":
                return web.json_response({"id": i, "in_progress": True, "video_path": "/media/frigate/exports/c_2.mp4"})
            return web.json_response({"message": "not found"}, status=404)

        async def exports(rq):
            auth(rq)
            return web.json_response([{"id": "c_1", "in_progress": False, "video_path": "/m/exports/c_1.mp4"},
                                      {"id": "c_2", "in_progress": True, "video_path": "/m/exports/c_2.mp4"}])

        async def file(rq):
            auth(rq)
            return web.FileResponse(os.path.join(d, rq.match_info["name"]))

        fr = web.Application()
        fr.router.add_get("/api/events/{id}/thumbnail.jpg", thumb)
        fr.router.add_get("/api/events/{id}/snapshot.jpg", snap)
        fr.router.add_get("/api/exports/{id}", export)
        fr.router.add_get("/api/exports", exports)
        fr.router.add_get("/exports/{name}", file)
        self.frigate = TestServer(fr)
        await self.frigate.start_server()
        self.session = aiohttp.ClientSession()
        self.client_obj = Client()
        self.src = self.media.FrigateSource(str(self.frigate.make_url("")), self.client_obj, True, self.session)
        media, src_ref = self.media, self

        @web.middleware
        async def fake_auth(rq, handler):   # what HA's auth middleware does (token or valid authSig)
            u = rq.headers.get("X-User")
            if u:
                rq[media.KEY_HASS_USER] = User(u == "admin")
            return await handler(rq)

        async def view(rq):
            return await media.serve_media(rq, src_ref.src if not rq.headers.get("X-No-Frigate") else None,
                                           rq.match_info["kind"], rq.match_info["ident"])

        app = web.Application(middlewares=[fake_auth])
        app.router.add_get(P.MEDIA_URL + "/{kind}/{ident}", view)
        self.http = TestClient(TestServer(app))
        await self.http.start_server()

    async def asyncTearDown(self):
        await self.http.close()
        await self.session.close()
        await self.frigate.close()

    async def get(self, path, user="admin", **headers):
        h = {**headers}
        if user:
            h["X-User"] = user
        r = await self.http.get(path, headers=h)
        return r, await r.read()

    async def test_admin_only(self):
        r, _ = await self.get(P.MEDIA_URL + "/thumb/1.2-x", user=None)
        self.assertEqual(r.status, 403)
        r, _ = await self.get(P.MEDIA_URL + "/thumb/1.2-x", user="family")
        self.assertEqual(r.status, 403)
        self.assertEqual(self.seen, [])        # nothing reached Frigate

    async def test_thumb_and_snapshot(self):
        r, body = await self.get(P.MEDIA_URL + "/thumb/1.2-x")
        self.assertEqual((r.status, r.headers["Content-Type"], body), (200, "image/jpeg", b"\xff\xd8jpeg"))
        self.assertEqual(r.headers["Cache-Control"], "private, max-age=300")
        self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.seen[-1][:2], ("/api/events/1.2-x/thumbnail.jpg", "Bearer frigate-session"))
        r, body = await self.get(P.MEDIA_URL + "/snapshot/1.2-x")
        self.assertEqual(r.headers["Cache-Control"], "private, no-store")
        self.assertTrue(body.endswith(b"bbox=1"))
        r, _ = await self.get(P.MEDIA_URL + "/thumb/gone")
        self.assertEqual(r.status, 404)       # Frigate already deleted it: the panel shows "photo not available"

    async def test_bad_requests(self):
        for path in ("/thumb/..%2Fx", "/thumb/a..b", "/recording/1.2-x", "/export/c_1?dl=x.sh"):
            r, _ = await self.get(P.MEDIA_URL + path)
            self.assertIn(r.status, (400, 404), path)
        self.assertEqual(self.seen, [])

    async def test_export_ready_with_range(self):
        r, body = await self.get(P.MEDIA_URL + "/export/c_1")
        self.assertEqual((r.status, r.headers["Content-Type"], len(body)), (200, "video/mp4", len(self.video)))
        self.assertEqual(r.headers["Cache-Control"], "private, no-store")
        self.assertEqual(r.headers.get("Accept-Ranges"), "bytes")
        r, body = await self.get(P.MEDIA_URL + "/export/c_1", Range="bytes=100-199")
        self.assertEqual(r.status, 206)
        self.assertEqual(body, self.video[100:200])
        self.assertEqual(r.headers["Content-Range"], f"bytes 100-199/{len(self.video)}")
        n = P.download_name("cam1", 1797385032.5, "mp4")
        r, _ = await self.get(P.MEDIA_URL + f"/export/c_1?dl={n}")
        self.assertEqual(r.headers["Content-Disposition"], f'attachment; filename="{n}"')
        self.assertTrue(all(a == "Bearer frigate-session" for _, a, _ in self.seen))

    async def test_export_not_ready(self):
        r, body = await self.get(P.MEDIA_URL + "/export/c_2")
        self.assertEqual((r.status, json.loads(body)), (409, {"state": "processing"}))
        r, body = await self.get(P.MEDIA_URL + "/export/c_9")
        self.assertEqual((r.status, json.loads(body)), (410, {"state": "expired"}))

    async def test_no_frigate_integration(self):
        r, _ = await self.get(P.MEDIA_URL + "/thumb/1.2-x", **{"X-No-Frigate": "1"})
        self.assertEqual(r.status, 503)

    async def test_export_cache_states(self):
        cache = self.media.ExportCache()
        self.assertEqual(await cache.states(self.src, ["c_1", "c_2", "c_3"]),
                         {"c_1": "ready", "c_2": "processing", "c_3": "expired"})
        n = len(self.seen)
        await cache.states(self.src, ["c_1"])
        self.assertEqual(len(self.seen), n)    # cached: one /api/exports call for a burst of panel requests


if __name__ == "__main__":
    unittest.main()
