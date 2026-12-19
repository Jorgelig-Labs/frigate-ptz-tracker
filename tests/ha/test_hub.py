"""Hub relay flow with Home Assistant stubbed out: discovery, preview-before-save, optimistic rev, unavailable."""
import asyncio
import importlib
import json
import os
import sys
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PKG_DIR = os.path.join(ROOT, "custom_components", "ptz_tracker")


def _stub_homeassistant():
    """Minimal stand-ins for the HA modules hub.py imports (only used when HA is not installed)."""
    try:
        import homeassistant.core  # noqa: F401  (a real install; the repo's homeassistant/ dir is not one)
        return None
    except ImportError:
        pass
    bus = {"published": [], "subs": {}, "signals": []}

    async def async_subscribe(hass, topic, cb, qos=0, encoding="utf-8"):
        bus["subs"][topic] = cb
        return lambda: bus["subs"].pop(topic, None)

    async def async_publish(hass, topic, payload, qos=0, retain=False, encoding="utf-8"):
        bus["published"].append((topic, payload))

    mods = {
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.components": types.ModuleType("homeassistant.components"),
        "homeassistant.components.mqtt": types.ModuleType("homeassistant.components.mqtt"),
        "homeassistant.core": types.ModuleType("homeassistant.core"),
        "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
        "homeassistant.helpers.dispatcher": types.ModuleType("homeassistant.helpers.dispatcher"),
        "homeassistant.util": types.ModuleType("homeassistant.util"),
        "homeassistant.util.dt": types.ModuleType("homeassistant.util.dt"),
    }
    mods["homeassistant.components.mqtt"].async_subscribe = async_subscribe
    mods["homeassistant.components.mqtt"].async_publish = async_publish
    mods["homeassistant.components"].mqtt = mods["homeassistant.components.mqtt"]
    mods["homeassistant.core"].HomeAssistant = object
    mods["homeassistant.core"].callback = lambda f: f
    mods["homeassistant.helpers.dispatcher"].async_dispatcher_send = lambda hass, sig, *a: bus["signals"].append(
        (sig, a))
    import datetime as _dt
    mods["homeassistant.util.dt"].now = lambda: _dt.datetime(2026, 12, 14, 10, 0)
    mods["homeassistant.util"].dt = mods["homeassistant.util.dt"]
    sys.modules.update(mods)
    pkg = types.ModuleType("ptz_tracker")
    pkg.__path__ = [PKG_DIR]          # package without running __init__ (which needs the full HA)
    sys.modules["ptz_tracker"] = pkg
    return bus


BUS = _stub_homeassistant()


class Msg:
    def __init__(self, topic, payload):
        self.topic, self.payload = topic, payload


@unittest.skipIf(BUS is None, "real Home Assistant installed: stubs not used")
class HubTest(unittest.TestCase):
    def setUp(self):
        BUS["published"].clear()
        BUS["signals"].clear()
        BUS["subs"].clear()
        self.hub_mod = importlib.import_module("ptz_tracker.hub")

    def run_async(self, coro):
        return asyncio.run(coro)

    def answer(self, topic_suffix, **extra):
        """Reply to the last request published on <prefix>/<topic_suffix> through the result subscription."""
        topic, payload = [p for p in BUS["published"] if p[0].endswith(topic_suffix)][-1]
        req = json.loads(payload)
        result_topic = "p/journal/result" if "journal" in topic else "p/config/result"
        BUS["subs"][result_topic](Msg(result_topic, json.dumps({"req": req["req"], **extra})))
        return req

    async def started(self):
        hub = self.hub_mod.Hub(None, "e1", "p")
        hub.relay.timeout = 1
        await hub.async_start()
        return hub

    def test_discovery_and_unavailable(self):
        async def main():
            hub = await self.started()
            self.assertIn("p/+/state", BUS["subs"])
            self.assertEqual(BUS["published"][-1][0], "p/config/get")
            BUS["subs"]["p/+/state"](Msg("p/cam1/state", json.dumps({"mode": "live", "pose": [1, 2]})))
            BUS["subs"]["p/+/state"](Msg("p/cam1/state", json.dumps({"mode": "silent"})))
            BUS["subs"]["p/tracker/status"](Msg("p/tracker/status", "online"))
            self.assertEqual(hub.cameras["cam1"]["mode"], "silent")
            self.assertEqual([s for s, _ in BUS["signals"]].count("ptz_tracker_new_camera_e1"), 1)
            self.assertTrue(hub.online)
            self.assertIsNone(hub.active_window("cam1"))             # no config yet: unknown, not "none"
            with self.assertRaises(self.hub_mod.ConfigUnavailable):
                await hub.async_get_config(wait=0.01)
            await hub.async_set_mode("cam1", "default")
            await hub.async_set_pause("cam1", True)
            self.assertEqual(BUS["published"][-2:], [("p/cam1/set", "default"), ("p/cam1/pause/set", "ON")])
            ov = hub.overview()
            self.assertFalse(ov["config_available"])
        self.run_async(main())

    def test_locked_window_refuses_mode_change(self):
        async def main():
            hub = await self.started()
            win = {"mode": "silent", "from": "09:00", "to": "12:00", "locked": True, "until": 1.0, "note": ""}
            BUS["subs"]["p/+/state"](Msg("p/cam1/state", json.dumps(
                {"mode": "silent", "window": win, "override_blocked": True})))
            self.assertEqual(hub.active_window("cam1"), win)           # the tracker's own window wins
            n = len(BUS["published"])
            with self.assertRaises(ValueError) as cm:
                await hub.async_set_mode("cam1", "live")
            self.assertIn("ventana de calendario bloqueada (hasta 12:00)", str(cm.exception))
            self.assertEqual(len(BUS["published"]), n)                  # nothing sent
            await hub.async_set_mode("cam1", "default")                 # harmless: allowed
            self.assertEqual(BUS["published"][-1], ("p/cam1/set", "default"))
            BUS["subs"]["p/+/state"](Msg("p/cam1/state", json.dumps({"mode": "live", "window": None})))
            self.assertIsNone(hub.active_window("cam1"))                # tracker says: no window
            await hub.async_set_mode("cam1", "silent")
            self.assertEqual(BUS["published"][-1], ("p/cam1/set", "silent"))
        self.run_async(main())

    def test_preview_then_save_with_rev(self):
        current = {"rev": 4, "tracker": {"cameras": [{"name": "cam1", "mode": "live",
                                                      "mode_windows": [{"mode": "silent", "from": "09:00",
                                                                        "to": "12:00", "days": ["mon"]}]}]},
                   "alerts": {"alerts": {}, "notifiers": {"wa": {"token_env": "X", "secret": "[REDACTED]"}}},
                   "schema": {}}

        async def main():
            hub = await self.started()
            BUS["subs"]["p/+/state"](Msg("p/cam1/state", json.dumps({"mode": "silent"})))
            BUS["subs"]["p/config/current"](Msg("p/config/current", json.dumps(current)))
            self.assertEqual(hub.active_window("cam1")["mode"], "silent")   # Monday 10:00 (stubbed clock)
            new = json.loads(json.dumps(current["tracker"]))
            new["cameras"][0]["mode"] = "silent"

            # save without preview is refused locally (nothing published)
            n = len(BUS["published"])
            res = await hub.async_save(new, None, 4, "bogus", "")
            self.assertFalse(res["ok"])
            self.assertEqual(len(BUS["published"]), n)

            task = asyncio.create_task(hub.async_preview(new, None, "test"))
            await asyncio.sleep(0.01)
            body = self.answer("config/set", ok=True, diff=["mode"], warnings=[])
            self.assertTrue(body["dry_run"])
            self.assertEqual(body["base_rev"], 4)
            prev = await task
            self.assertTrue(prev["ok"])
            self.assertEqual(prev["local_diff"][0]["path"], "tracker.cameras.cam1.mode")

            # a different change than the previewed one is refused
            other = json.loads(json.dumps(new))
            other["cameras"][0]["mode"] = "off"
            self.assertFalse((await hub.async_save(other, None, 4, prev["fingerprint"], ""))["ok"])

            task = asyncio.create_task(hub.async_save(new, None, prev["base_rev"], prev["fingerprint"], "test"))
            await asyncio.sleep(0.01)
            body = self.answer("config/set", ok=True, rev=5)
            self.assertFalse(body["dry_run"])
            self.assertEqual((await task)["rev"], 5)
            # the preview token is single-use
            self.assertFalse((await hub.async_save(new, None, 4, prev["fingerprint"], ""))["ok"])

        self.run_async(main())

    def test_conflict_secret_and_timeout(self):
        current = {"rev": 1, "tracker": {"cameras": [{"name": "c"}]},
                   "alerts": {"alerts": {}, "notifiers": {"wa": {"secret": "[REDACTED]"}}}}

        async def main():
            hub = await self.started()
            BUS["subs"]["p/config/current"](Msg("p/config/current", json.dumps(current)))
            bad = {"alerts": {}, "notifiers": {"wa": {"secret": "plain"}}}
            n = len(BUS["published"])
            res = await hub.async_preview(None, bad, "")
            self.assertFalse(res["ok"])
            self.assertEqual(res["stage"], "local")
            self.assertEqual(len(BUS["published"]), n)              # never sent to the tracker

            new = {"cameras": [{"name": "c", "mode": "off"}]}
            task = asyncio.create_task(hub.async_preview(new, None, ""))
            await asyncio.sleep(0.01)
            self.answer("config/set", ok=True)
            prev = await task
            # read-only service: preview allowed, save refused locally
            BUS["subs"]["p/config/current"](Msg("p/config/current", json.dumps({**current, "allow_write": False})))
            ro = await hub.async_save(new, None, prev["base_rev"], prev["fingerprint"], "")
            self.assertTrue(ro.get("read_only"))
            self.assertTrue((await hub.async_restore("b"))["read_only"])
            BUS["subs"]["p/config/current"](Msg("p/config/current", json.dumps(current)))
            # someone else saved meanwhile -> rev 2 -> conflict, nothing applied
            BUS["subs"]["p/config/current"](Msg("p/config/current", json.dumps({**current, "rev": 2})))
            res = await hub.async_save(new, None, prev["base_rev"], prev["fingerprint"], "")
            self.assertTrue(res.get("conflict"))
            # a panel draft built on rev 1 is reviewed as STALE (never as a whole-document change on rev 2)
            n = len(BUS["published"])
            res = await hub.async_preview(new, None, "", base_rev=1)
            self.assertTrue(res["stale"] and res["conflict"])
            self.assertEqual(res["current_rev"], 2)
            self.assertEqual(len(BUS["published"]), n)              # nothing sent to the tracker

            with self.assertRaises(self.hub_mod.P.RelayTimeout):
                hub.relay.timeout = 0.05
                await hub.async_journal("alerts", camera="c")
            task = asyncio.create_task(hub.async_journal("decisions", camera="c", limit=5))
            await asyncio.sleep(0.01)
            body = self.answer("journal/get", items=[{"camera": "c"}])
            self.assertEqual((body["kind"], body["camera"], body["limit"]), ("decisions", "c", 5))
            self.assertEqual((await task)["items"], [{"camera": "c"}])
            # History pages: the `until` cursor reaches the tracker
            task = asyncio.create_task(hub.async_journal("alerts", since=100, limit=150, until=200.5))
            await asyncio.sleep(0.01)
            body = self.answer("journal/get", items=[])
            self.assertEqual((body["kind"], body["since"], body["until"], body["limit"]), ("alerts", 100, 200.5, 150))
            await task

        self.run_async(main())


    def test_manual_ptz(self):
        async def main():
            hub = await self.started()
            self.assertIn("p/+/ptz/result", BUS["subs"])
            BUS["subs"]["p/+/state"](Msg("p/cam1/state", json.dumps({"mode": "live", "manual_allowed": True})))
            task = asyncio.create_task(hub.async_ptz("cam1", "right", 5))
            await asyncio.sleep(0.01)
            topic, payload = BUS["published"][-1]
            body = json.loads(payload)
            self.assertEqual((topic, body["action"], body["step"]), ("p/cam1/ptz/set", "right", 5.0))
            BUS["subs"]["p/+/ptz/result"](Msg("p/cam1/ptz/result", json.dumps(
                {"req": body["req"], "ok": True, "reason": "moved", "pose": [26, 14]})))
            res = await task
            self.assertTrue(res["ok"])
            self.assertEqual(hub.ptz_results["cam1"]["pose"], [26, 14])
            sent = await hub.async_ptz("cam1", "resume", wait=False)            # buttons: fire and forget
            self.assertTrue(sent["sent"])
            self.assertEqual(json.loads(BUS["published"][-1][1])["action"], "resume")
            with self.assertRaises(ValueError):
                await hub.async_ptz("cam1", "goto")                               # no pose: refused locally
            with self.assertRaises(self.hub_mod.P.RelayTimeout):
                await hub.async_ptz("cam1", "left", timeout=0.05)
            self.assertTrue(hub.overview()["cameras"]["cam1"]["manual"]["allowed"])
            # the panel matches its own request id among the recent results (a preempted one may arrive later)
            for rq in ("a1", "a2"):
                BUS["subs"]["p/+/ptz/result"](Msg("p/cam1/ptz/result", json.dumps({"req": rq, "ok": rq == "a2"})))
            self.assertEqual([x["req"] for x in hub.overview()["cameras"]["cam1"]["ptz_recent"]][-2:], ["a1", "a2"])
        self.run_async(main())
    def test_frigate_labels_optional(self):
        class H:
            data = {}
        hub = self.hub_mod.Hub(H(), "e1", "p")
        self.assertEqual(hub.frigate_labels(), {"available": False, "cameras": {}})
        H.data = {"frigate": {"entry": {"config": {"cameras": {"cam1": {"objects": {"track": ["dog", "person"]}}}}},
                              "other": "not a dict"}}
        self.assertEqual(hub.frigate_labels(), {"available": True, "cameras": {"cam1": ["dog", "person"]}, "zones": {}})


if __name__ == "__main__":
    unittest.main()
