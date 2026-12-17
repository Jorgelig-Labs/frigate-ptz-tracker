"""Pure-Python tests of the integration core (no Home Assistant needed).

    /usr/bin/python3 -m unittest discover -s tests/ha
"""
import asyncio
import datetime as dt
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PKG = os.path.join(ROOT, "custom_components", "ptz_tracker")
sys.path.append(PKG)  # append: the package has select.py, which must not shadow the stdlib module

import protocol as P  # noqa: E402


class TopicsTest(unittest.TestCase):
    def test_prefix_and_topics(self):
        t = P.Topics(" petcam/ ")
        self.assertEqual(t.prefix, "petcam")
        self.assertEqual(t.set("cam1"), "petcam/cam1/set")
        self.assertEqual(t.pause_set("cam1"), "petcam/cam1/pause/set")
        self.assertEqual(t.config_result, "petcam/config/result")
        self.assertEqual(t.camera_of_state("petcam/cam1/state"), "cam1")
        self.assertIsNone(t.camera_of_state("petcam/tracker/state"))
        self.assertIsNone(t.camera_of_state("other/cam1/state"))
        self.assertIsNone(t.camera_of_state("petcam/cam1/zone"))
        self.assertEqual(P.Topics("site/ptz").camera_of_state("site/ptz/cam2/state"), "cam2")

    def test_bad_inputs(self):
        for p in ("", "a/+", "a b", "#"):
            with self.assertRaises(ValueError):
                P.normalize_prefix(p)
        with self.assertRaises(ValueError):
            P.Topics("p").set("a/b")
        with self.assertRaises(ValueError):
            P.mode_payload("turbo")
        self.assertEqual(P.mode_payload(" Silent "), "silent")
        self.assertEqual(P.mode_payload("default"), "default")
        self.assertEqual(P.pause_payload(True), "ON")
        self.assertEqual(P.pause_payload("off"), "OFF")


class RelayTest(unittest.TestCase):
    def run_async(self, coro):
        return asyncio.run(coro)

    def test_correlates_by_req_and_ignores_others(self):
        sent = []

        async def main():
            relay = P.RequestRelay(lambda t, p: sent.append((t, json.loads(p))), timeout=2, id_prefix="t")
            task = asyncio.create_task(relay.request("p/config/set", {"dry_run": True}))
            await asyncio.sleep(0)
            req = sent[0][1]["req"]
            self.assertFalse(relay.handle_result(json.dumps({"req": "someone-else", "ok": True})))
            self.assertFalse(relay.handle_result("not json"))
            self.assertTrue(relay.handle_result(json.dumps({"req": req, "ok": True, "rev": 7})))
            res = await task
            self.assertEqual(relay.pending, 0)
            return res

        res = self.run_async(main())
        self.assertEqual(res["rev"], 7)
        self.assertEqual(sent[0][0], "p/config/set")
        self.assertTrue(sent[0][1]["dry_run"])

    def test_timeout_and_late_answer(self):
        sent = []

        async def main():
            async def pub(t, p):
                sent.append(json.loads(p))
            relay = P.RequestRelay(pub, timeout=0.05, id_prefix="t")
            with self.assertRaises(P.RelayTimeout):
                await relay.request("p/journal/get", {"kind": "alerts"})
            self.assertEqual(relay.pending, 0)
            self.assertFalse(relay.handle_result(json.dumps({"req": sent[0]["req"], "items": []})))

        self.run_async(main())

    def test_concurrent_requests_resolve_independently(self):
        sent = []

        async def main():
            relay = P.RequestRelay(lambda t, p: sent.append(json.loads(p)), timeout=2, id_prefix="t")
            a = asyncio.create_task(relay.request("x", {"n": 1}))
            b = asyncio.create_task(relay.request("x", {"n": 2}))
            await asyncio.sleep(0)
            ids = {m["n"]: m["req"] for m in sent}
            self.assertNotEqual(ids[1], ids[2])
            relay.handle_result(json.dumps({"req": ids[2], "v": "b"}))
            relay.handle_result(json.dumps({"req": ids[1], "v": "a"}))
            return await a, await b

        ra, rb = self.run_async(main())
        self.assertEqual((ra["v"], rb["v"]), ("a", "b"))

    def test_bodies(self):
        b = P.config_set_body(3, {"cameras": []}, None, True, "")
        self.assertEqual(b, {"base_rev": 3, "dry_run": True, "reason": "home assistant", "tracker": {"cameras": []}})
        with self.assertRaises(ValueError):
            P.config_set_body(3, None, None, True, "x")
        j = P.journal_body("decisions", camera="cam1", limit=5000)
        self.assertEqual(j, {"kind": "decisions", "limit": 1000, "camera": "cam1"})
        with self.assertRaises(ValueError):
            P.journal_body("everything")
        self.assertEqual(P.fingerprint(1, {"a": 1}, None), P.fingerprint(1, {"a": 1}, None))
        self.assertNotEqual(P.fingerprint(1, {"a": 1}, None), P.fingerprint(2, {"a": 1}, None))


class WindowsTest(unittest.TestCase):
    W = [{"mode": "silent", "from": "09:00", "to": "12:00", "days": ["mon"], "note": "visit"},
         {"mode": "privacy", "from": "22:00", "to": "06:00", "days": ["sat"]}]

    def test_active_window(self):
        mon = dt.datetime(2026, 12, 14, 10, 0)          # a Monday
        self.assertEqual(P.active_window(self.W, mon)["mode"], "silent")
        self.assertIsNone(P.active_window(self.W, mon.replace(hour=12)))     # `to` exclusive
        sun_early = dt.datetime(2026, 12, 20, 3, 0)    # Sunday 03:00 belongs to Saturday's window
        w = P.active_window(self.W, sun_early)
        self.assertEqual((w["mode"], w["start"]), ("privacy", "2026-12-19T22:00"))
        self.assertIsNone(P.active_window(self.W, dt.datetime(2026, 12, 21, 3, 0)))   # Monday 03:00: Sunday start
        self.assertIsNone(P.active_window(None, mon))

    def test_dates_filter(self):
        w = [{"mode": "silent", "from": "09:00", "to": "10:00", "dates": ["2026-12-15"]}]
        self.assertIsNotNone(P.active_window(w, dt.datetime(2026, 12, 15, 9, 30)))
        self.assertIsNone(P.active_window(w, dt.datetime(2026, 12, 16, 9, 30)))

    def test_validation(self):
        self.assertEqual(P.validate_mode_windows(self.W), [])
        errs = P.validate_mode_windows([{"mode": "loud", "from": "9:00", "to": "25:00", "days": ["monday"],
                                         "dates": ["2026-02-30"], "extra": 1}])
        text = " ".join(errs)
        for frag in ("mode must be", "from must be HH:MM", "to must be HH:MM", "days must be", "bad date",
                     "unknown keys"):
            self.assertIn(frag, text)
        self.assertEqual(P.validate_mode_windows("x"), ["mode_windows must be a list"])


CATALOG = {"pets": {"name": "pets", "camera": {"targets": [{"label": "dog"}, {"label": "cat"}], "min_score": 0.4,
                                               "privacy_labels": ["person"], "person_policy": "privacy"}},
           "people": {"camera": {"targets": [{"label": "person"}], "min_score": 0.7, "person_policy": "follow"}}}


class LayersTest(unittest.TestCase):
    def test_camera_origins(self):
        cam = {"name": "cam1", "profile": ["pets", "people"], "min_score": 0.5, "_note": "x"}
        rows = P.resolve_camera(cam, {"cooldown": 7, "min_score": 0.45}, CATALOG, {"cooldown": 5, "settle": 1.5})
        self.assertEqual(rows["settle"]["origin"], "builtin")
        self.assertEqual((rows["cooldown"]["value"], rows["cooldown"]["origin"]), (7, "defaults"))
        self.assertEqual(rows["cooldown"]["inherited_origin"], "builtin")
        ms = rows["min_score"]
        self.assertEqual((ms["value"], ms["origin"], ms["inherited"], ms["inherited_origin"]),
                         (0.5, "camera", 0.45, "defaults"))
        self.assertTrue(ms["overridden"])
        self.assertNotIn("_note", rows)
        tg = rows["targets"]["value"]
        self.assertEqual([t["label"] for t in tg], ["dog", "cat", "person"])
        self.assertEqual(tg[2]["min_score"], 0.7)                    # added protocol keeps its own filter
        self.assertEqual(rows["person_policy"]["value"], "follow")
        self.assertEqual(rows["privacy_labels"]["value"], [])
        self.assertEqual(rows["targets"]["origin"], "profile:pets+people")

    def test_profile_from_defaults(self):
        rows = P.resolve_camera({"name": "c"}, {"profile": "pets"}, CATALOG)
        self.assertEqual(rows["profile"]["origin"], "defaults")
        self.assertEqual(rows["min_score"]["origin"], "profile:pets")

    def test_zone_and_alert(self):
        z = P.resolve_zone({"name": "z", "template": "restricted", "dwell_s": 1},
                           {"dwell_s": 3, "labels": ["dog"]}, {"restricted": {"labels": ["person"],
                                                                              "exempt_scope": "person"}},
                           {"cooldown_s": 60})
        self.assertEqual(z["labels"]["origin"], "template:restricted")
        self.assertEqual(z["labels"]["inherited_origin"], "zone_defaults")
        self.assertEqual(z["dwell_s"]["inherited"], 3)
        self.assertEqual(z["cooldown_s"]["origin"], "builtin")
        warns = P.zone_warnings(z)
        self.assertTrue(any("backtest" in w for w in warns))
        a = P.resolve_alert({"notify": {"title": "T"}, "clip": None},
                            {"notify": {"to": ["phone"], "min_gap_s": 120}, "clip": {"pre_s": 10}, "cooldown_s": 30})
        self.assertEqual(a["notify"]["value"], {"to": ["phone"], "min_gap_s": 120, "title": "T"})
        self.assertIsNone(a["clip"]["value"])
        self.assertEqual(a["clip"]["inherited"], {"pre_s": 10})
        self.assertEqual(a["cooldown_s"]["origin"], "alert_defaults")

    def test_set_and_reset_override(self):
        t = {"cameras": [{"name": "c", "cooldown": 9}]}
        t2 = P.set_override(t, "c", "settle", 2.0)
        self.assertEqual(t2["cameras"][0]["settle"], 2.0)
        self.assertNotIn("settle", t["cameras"][0])                   # original untouched
        t3 = P.reset_override(t2, "c", "cooldown")
        self.assertNotIn("cooldown", t3["cameras"][0])
        with self.assertRaises(KeyError):
            P.set_override(t, "nope", "x", 1)
        with self.assertRaises(ValueError):
            P.reset_override(t, "c", "name")

    def test_camera_mode_windows_sources(self):
        cur = {"tracker": {"defaults": {"mode_windows": [{"mode": "off"}]}, "cameras": [{"name": "a"}]}}
        self.assertEqual(P.camera_mode_windows(cur, "a"), [{"mode": "off"}])
        cur["effective"] = {"cameras": [{"name": "a", "mode_windows": [{"mode": "silent"}]}]}
        self.assertEqual(P.camera_mode_windows(cur, "a"), [{"mode": "silent"}])
        cur["effective"] = {"cameras": {"a": {"mode_windows": []}}}
        self.assertEqual(P.camera_mode_windows(cur, "a"), [])
        cur["effective"] = {"a": {"mode_windows": [{"mode": "privacy"}], "protocols": "pets"}}   # service shape
        self.assertEqual(P.camera_mode_windows(cur, "a"), [{"mode": "privacy"}])


class FormTest(unittest.TestCase):
    def test_widgets(self):
        f = P.field_for
        self.assertEqual(f("mode", {"default": "dry_run", "description": "off | dry_run | live"})["widget"],
                         "select")
        self.assertEqual(f("allow_live", {"default": False})["widget"], "boolean")
        self.assertEqual(f("patrol_max_steps", {"default": 40})["widget"], "integer")
        self.assertEqual(f("cooldown", {"default": 5.0})["widget"], "number")
        self.assertEqual(f("home_tol_pan", {"default": None, "type": "float"})["widget"], "number")
        self.assertEqual(f("privacy_pose", {"default": None})["widget"], "pose")
        self.assertEqual(f("geofence", {"default": {}})["widget"], "json")
        self.assertEqual(f("privacy_labels", {"default": ["person"]})["widget"], "string_list")
        self.assertEqual(f("schedule", {}, section="zone")["widget"], "time_list")
        self.assertEqual(f("pan", {}, section="zone")["widget"], "range")      # [min, max] motor units, not a pose
        self.assertEqual(f("schedule", {}, section="camera")["widget"], "json")
        self.assertEqual(f("exempt_scope", {"default": "zone"}, section="zone")["options"],
                         ["zone", "hybrid", "person"])
        self.assertEqual(f("x", {"type": "str", "enum": ["a", "b"]})["options"], ["a", "b"])
        self.assertEqual(f("unknown_thing", None, {"deep": [1]})["widget"], "json")

    def test_parse(self):
        p = P.parse_field
        self.assertEqual(p("integer", "4"), 4)
        self.assertEqual(p("number", " 0.5 "), 0.5)
        self.assertEqual(p("boolean", "on"), True)
        self.assertEqual(p("pose", "[12, 3.5]"), [12.0, 3.5])
        self.assertEqual(p("string_list", "a, b,,"), ["a", "b"])
        self.assertEqual(p("time_list", "10:00-22:00"), ["10:00-22:00"])
        self.assertEqual(p("json", '{"a": 1}'), {"a": 1})
        self.assertIsNone(p("number", ""))
        self.assertEqual(p("range", "86, 95"), [86.0, 95.0])
        with self.assertRaises(ValueError):
            p("range", "95, 86")
        self.assertEqual(P.merge_frigate_zones([{"cameras": {"c": {"zones": {"porch": {}}}, "d": {}}}]), {"c": ["porch"]})
        for w, v in (("integer", "x"), ("pose", "1"), ("time_list", "9-10"), ("json", "{"), ("boolean", "maybe")):
            with self.assertRaises(ValueError):
                p(w, v)
        with self.assertRaises(ValueError):
            p("text", "", nullable=False)

    def test_form_for_camera_uses_schema_and_layers(self):
        cur = {"schema": {"camera": {"cooldown": {"default": 5.0, "description": "s"},
                                     "allow_live": {"default": False}}},
               "profiles": CATALOG,
               "tracker": {"defaults": {"allow_live": True}, "cameras": [{"name": "c", "profile": "pets",
                                                                          "cooldown": 8}]}}
        rows = {r["key"]: r for r in P.form_for_camera(cur, "c")}
        self.assertEqual((rows["cooldown"]["value"], rows["cooldown"]["origin"], rows["cooldown"]["inherited"]),
                         (8, "camera", 5.0))
        self.assertEqual(rows["allow_live"]["origin"], "defaults")
        self.assertEqual(rows["allow_live"]["widget"], "boolean")
        self.assertEqual(rows["min_score"]["origin"], "profile:pets")
        with self.assertRaises(KeyError):
            P.form_for_camera(cur, "missing")

    def test_normalize_defaults_from_service_schema(self):
        n = P.normalize_default
        self.assertEqual([n('"dry_run"'), n("0.40"), n("None"), n("required"), n("[1280, 720]"), n("False"),
                          n('("dog", "cat")'), n("none (24 h)"), n("topics with /state"), n(3)],
                         ["dry_run", 0.4, None, None, [1280, 720], False, ["dog", "cat"], None,
                          "topics with /state", 3])
        merged = P.merge_schema({"camera": {"mode": {"default": '"dry_run"', "type": "str",
                                                     "enum": ["off", "live"]}}}, {})
        self.assertEqual(merged["camera"]["mode"]["default"], "dry_run")
        self.assertEqual(P.field_for("mode", merged["camera"]["mode"])["options"], ["off", "live"])

    def test_schema_section_shapes(self):
        self.assertEqual(P.schema_section({"cameras": {"a": {}}}, "camera"), {"a": {}})
        self.assertEqual(P.schema_section({"sections": {"zone": {"b": {}}}}, "zone"), {"b": {}})
        flat = {"cooldown": {"default": 5}}
        self.assertEqual(P.schema_section(flat, "camera"), flat)
        self.assertEqual(P.schema_section(None, "camera"), {})
        merged = P.merge_schema({"camera": {"x": {"default": 1}}}, {"camera": {"y": {}}, "zone": {"z": {}}})
        self.assertEqual(merged["camera"], {"x": {"default": 1}})
        self.assertEqual(merged["zone"], {"z": {}})


class DiffAndSecretsTest(unittest.TestCase):
    def test_diff(self):
        old = {"cameras": [{"name": "a", "mode": "live"}, {"name": "b"}], "x": 1, "flag": 1}
        new = {"cameras": [{"name": "b"}, {"name": "a", "mode": "silent"}], "y": 2, "flag": True}
        d = {(r["path"], r["op"]) for r in P.json_diff(old, new)}
        self.assertEqual(d, {("cameras.a.mode", "change"), ("x", "remove"), ("y", "add"), ("flag", "change")})
        self.assertEqual(P.json_diff({"a": 1}, {"a": 1.0}), [])
        self.assertEqual(P.json_diff([1, 2], [1, 2]), [])

    def test_redactions(self):
        cur = {"notifiers": {"wa": {"type": "evolution", "token": P.REDACTED}}}
        self.assertEqual(P.check_redactions(cur, cur), [])
        changed = {"notifiers": {"wa": {"type": "evolution", "token": "abc"}}}
        self.assertEqual(len(P.check_redactions(cur, changed)), 1)
        self.assertEqual(P.check_redactions(cur, {"notifiers": {}}), [])          # deleting is fine
        injected = {"notifiers": {"wa": {"type": "evolution", "token": P.REDACTED, "url": P.REDACTED}}}
        self.assertEqual(len(P.check_redactions(cur, injected)), 1)

    def test_validate_proposal(self):
        cur = {"tracker": {"cameras": [{"name": "a"}]}, "alerts": {"alerts": {}}}
        self.assertEqual(P.validate_proposal(cur, {"cameras": [{"name": "a", "mode": "silent"}]}, None), [])
        errs = P.validate_proposal(cur, {"cameras": [{"name": "a"}, {"name": "a", "mode": "loud",
                                                                   "mode_windows": [{"mode": "x"}]}]}, None)
        text = " ".join(errs)
        self.assertIn("unique", text)
        self.assertIn("mode must be one of", text)
        self.assertIn("mode_windows[0]", text)


class ManualPtzTest(unittest.TestCase):
    def test_topics(self):
        t = P.Topics("petcam")
        self.assertEqual(t.ptz_set("cam1"), "petcam/cam1/ptz/set")
        self.assertEqual(t.ptz_result_wildcard, "petcam/+/ptz/result")
        self.assertEqual(t.camera_of_ptz_result("petcam/cam1/ptz/result"), "cam1")
        self.assertIsNone(t.camera_of_ptz_result("petcam/cam1/state"))
        self.assertIsNone(t.camera_of_state("petcam/cam1/ptz/result"))
        with self.assertRaises(ValueError):
            t.ptz_set("a/b")

    def test_bodies(self):
        self.assertEqual(P.ptz_body("Left"), {"action": "left"})
        self.assertEqual(P.ptz_body("right", 5), {"action": "right", "step": 5.0})
        self.assertEqual(P.ptz_body("home", 5), {"action": "home"})               # step only for directions
        self.assertEqual(P.ptz_body("goto", pose="40, 20")["pose"], [40.0, 20.0])
        self.assertEqual(P.ptz_body("goto", pose={"angle": 1, "elevation": 2})["pose"], [1.0, 2.0])
        self.assertEqual(P.ptz_body("waypoint", waypoint=" door ")["waypoint"], "door")
        for bad in (("spin",), ("left", -1), ("left", 200), ("left", "x"), ("goto",), ("goto", None, [1]),
                    ("goto", None, "a, b"), ("waypoint",)):
            with self.assertRaises(ValueError, msg=bad):
                P.ptz_body(*bad)

    def test_manual_state(self):
        st = {"manual_allowed": True, "manual_refusal": None, "manual_until": 200.0, "manual_last": {"ok": True}}
        m = P.manual_state(st, now=100.0)
        self.assertEqual((m["allowed"], m["active"], m["until"], m["supported"]), (True, True, 200.0, True))
        m = P.manual_state({**st, "manual_until": 50.0}, now=100.0)
        self.assertEqual((m["active"], m["until"]), (False, None))
        m = P.manual_state({"manual_allowed": False, "manual_refusal": "mode privacy: ..."}, now=1)
        self.assertEqual(m["refusal"], "mode privacy: ...")
        m = P.manual_state({"mode": "privacy"}, now=1)                       # older tracker: never allowed
        self.assertFalse(m["allowed"] or m["supported"])
        self.assertIn("privacy", m["refusal"])


class FrigateLabelsTest(unittest.TestCase):
    def test_tracked_labels(self):
        cfg = {"objects": {"track": ["person", "dog"]},
               "cameras": {"cam1": {}, "cam2": {"objects": {"track": ["dog"]}}, "bad": "x"}}
        self.assertEqual(P.frigate_tracked_labels(cfg), {"cam1": ["dog", "person"], "cam2": ["dog"]})
        self.assertEqual(P.frigate_tracked_labels({"cameras": {"c": {}}}), {"c": ["person"]})   # Frigate default
        self.assertEqual(P.frigate_tracked_labels(None), {})
        merged = P.merge_frigate_labels([cfg, {"cameras": {"cam2": {"objects": {"track": ["cat"]}}}}])
        self.assertEqual(merged["cam2"], ["cat", "dog"])


class LockedWindowTest(unittest.TestCase):
    W = [{"mode": "silent", "from": "09:00", "to": "12:00", "days": ["mon", "thu"], "lock": True}]

    def test_validate_lock(self):
        self.assertEqual(P.validate_mode_windows(self.W), [])
        self.assertTrue(any("lock" in e for e in P.validate_mode_windows([{**self.W[0], "lock": "yes"}])))

    def test_active_window_reports_locked(self):
        w = P.active_window(self.W, dt.datetime(2026, 12, 17, 9, 53))     # Thursday
        self.assertTrue(w["locked"])
        self.assertFalse(P.active_window([{**self.W[0], "lock": False}], dt.datetime(2026, 12, 17, 9, 53))["locked"])

    def test_window_text(self):
        w = {"mode": "silent", "from": "09:00", "to": "12:00", "locked": True}
        self.assertEqual(P.window_text(w, "es"), "Vigilancia silenciosa hasta 12:00 (bloqueada)")
        self.assertEqual(P.window_text(w, "en-GB"), "Silent surveillance until 12:00 (locked)")
        self.assertEqual(P.window_text({**w, "locked": False}, None), "Vigilancia silenciosa hasta 12:00")
        self.assertEqual(P.window_text(None, "es"), "none")

    def test_window_refusal(self):
        st = {"window": {"mode": "silent", "to": "12:00", "locked": True}, "override_blocked": True}
        self.assertEqual(P.window_refusal(st, "live"), "ventana de calendario bloqueada (hasta 12:00)")
        self.assertIsNone(P.window_refusal(st, "default"))
        self.assertIsNone(P.window_refusal({**st, "override_blocked": False}, "live"))
        self.assertIsNone(P.window_refusal({}, "live"))


if __name__ == "__main__":
    unittest.main()
