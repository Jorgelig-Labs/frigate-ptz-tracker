"""Config service: runtime configuration over MQTT (validation, secrets, optimistic lock, dry-run diff, backups,
restore, pause, journal, hot reload of the tracker and the alert player). Generic: no site data."""
import json
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import alert_player as ap  # noqa: E402
import config_service as cs  # noqa: E402
import ptz_tracker as pt  # noqa: E402

CAM = {"name": "cam1", "mode": "live", "allow_live": True, "step_pan": 4.0, "step_tilt": 13.0, "ptz_backend": "sim",
       "ptz": {"pose": [30.0, 14.0]}, "labels": ["dog"], "privacy_labels": ["person"],
       "geofence": {"track": [{"angle": [0, 60], "elevation": [1, 70]}], "home": [30, 14]}}
CAM2 = {**CAM, "name": "cam2", "mode": "dry_run"}
TRACKER = {"topic_prefix": "ptz", "config_service": {"enabled": True, "allow_write": True},
           "cameras": [CAM, CAM2],
           "zone_alerts": {"zones": [{"name": "z1", "camera": "cam1", "alert": "a1", "labels": ["dog"]}]}}
ALERTS = {"topics": ["ptz/+/zone"], "speakers": {"cam1": {"rate": 8000}},
          "notifiers": {"phone": {"type": "evolution", "url_env": "U", "token_env": "T", "instance_env": "I",
                                  "to_env": "P"}},
          "alerts": {"a1": {"speakers": ["cam1"], "cooldown_s": 60,
                            "steps": [{"type": "beeps", "freq": 1000, "seconds": 0.2}],
                            "notify": {"to": ["phone"]}}}}


def site(tracker=None, alerts=None):
    d = tempfile.mkdtemp()
    cfgdir, data = os.path.join(d, "config"), os.path.join(d, "data")
    os.makedirs(cfgdir)
    os.makedirs(data)
    tp, apath = os.path.join(cfgdir, "tracker.json"), os.path.join(cfgdir, "alerts.json")
    with open(tp, "w") as f:
        json.dump(tracker or TRACKER, f, indent=1)
    with open(apath, "w") as f:
        json.dump(alerts or ALERTS, f, indent=1)
    return tp, apath, data


def service(tracker=None, alerts=None):
    tp, apath, data = site(tracker, alerts)
    with open(tp) as f:
        raw = json.load(f)
    svc = pt.Service(raw, {"DATA_DIR": data}, raw=raw, config_path=tp, alerts_path=apath)
    return svc


# fake contact data built at runtime (the repository secret scanner looks for literal numbers / JIDs)
FAKE_PHONE = "52" + "1" * 11
FAKE_JID = FAKE_PHONE + "@s." + "whatsapp" + ".net"


def readb(path):
    with open(path, "rb") as f:
        return f.read()


def sent(svc, suffix):
    out = [json.loads(p) for t, p, _ in svc.pending_pub if t.endswith(suffix)]
    svc.pending_pub.clear()
    return out


def request(svc, op, msg):
    svc._last_svc_msg = (None, None, 0.0)
    svc._on_message(f"ptz/{op}", json.dumps(msg).encode(), time.time())


class ValidationTest(unittest.TestCase):
    def test_good_pair_passes(self):
        errors, warnings, eff = cs.validate(TRACKER, ALERTS)
        self.assertEqual(errors, [])
        self.assertEqual(set(eff), {"cam1", "cam2"})

    def test_rejections(self):
        bad = [
            ({**TRACKER, "cameras": [{**CAM, "zoom": 2}]}, ALERTS, "unknown keys"),
            ({**TRACKER, "cameras": [{**CAM, "mode_windows": [{"mode": "loud", "from": "09:00", "to": "10:00"}]}]},
             ALERTS, "mode_windows"),
            ({**TRACKER, "bogus": 1}, ALERTS, "unknown top-level"),
            ({**TRACKER, "config_service": {"enabled": True, "x": 1}}, ALERTS, "config_service"),
            ({**TRACKER, "cameras": [CAM, {**CAM2, "name": "config"}]}, ALERTS, "reserved"),
            ({**TRACKER, "cameras": [CAM, CAM]}, ALERTS, "duplicated"),
            ({**TRACKER, "zone_alerts": {"zones": [{"name": "z", "camera": "cam1", "colour": 1}]}}, ALERTS,
             "unknown keys"),
            ({**TRACKER, "zone_alerts": {"zones": [], "extra": {}}}, ALERTS, "zone_alerts"),
            (TRACKER, {**ALERTS, "sirens": 1}, "unknown top-level"),
            (TRACKER, {**ALERTS, "alerts": {"a1": {**ALERTS["alerts"]["a1"], "volume": 3}}}, "unknown keys"),
            (TRACKER, {**ALERTS, "alerts": {"a1": {**ALERTS["alerts"]["a1"], "speakers": ["nope"]}}}, "speaker"),
            (TRACKER, {**ALERTS, "alerts": {"a1": {**ALERTS["alerts"]["a1"], "schedule": ["9-10"]}}}, "schedule"),
            (TRACKER, {**ALERTS, "alerts": {"a1": {**ALERTS["alerts"]["a1"], "steps": [{"type": "boom"}]}}}, "step"),
        ]
        for t, a, needle in bad:
            errors, _, eff = cs.validate(t, a)
            self.assertTrue(errors, (t, a))
            self.assertTrue(any(needle in e for e in errors), errors)
            self.assertIsNone(eff)

    def test_missing_alert_is_a_warning(self):
        errors, warnings, _ = cs.validate(TRACKER, {**ALERTS, "alerts": {}})
        self.assertEqual(errors, [])
        self.assertTrue(any("a1" in w for w in warnings))

    def test_schema_lists_every_camera_key_with_enums(self):
        import config_schema
        import controller
        sc = config_schema.schema()
        self.assertEqual(set(sc["camera"]), {k for k in controller.CameraConfig.__dataclass_fields__})
        self.assertEqual(sc["camera"]["mode"]["enum"], list(controller.MODES))
        self.assertIn("allow_write", sc["config_service"])


class SecretsTest(unittest.TestCase):
    def test_redact_and_preserve(self):
        doc = {"notifiers": {"n": {"token": "s3cr3t", "api_key": 42, "token_env": "NAME", "url": "u"}},
               "list": [{"password": "p"}], "auth": None}
        red = cs.redact(doc)
        self.assertEqual(red["notifiers"]["n"]["token"], cs.REDACTED)
        self.assertEqual(red["notifiers"]["n"]["api_key"], cs.REDACTED)
        self.assertEqual(red["notifiers"]["n"]["token_env"], cs.REDACTED)
        self.assertEqual(red["notifiers"]["n"]["url"], "u")
        self.assertEqual(red["list"][0]["password"], cs.REDACTED)
        self.assertIsNone(red["auth"])
        self.assertNotIn("s3cr3t", json.dumps(red))
        back, errors = cs.unredact(red, doc)
        self.assertEqual(errors, [])
        self.assertEqual(back, doc)

    def test_placeholder_without_stored_value_is_rejected(self):
        _, errors = cs.unredact({"n": {"token": cs.REDACTED}}, {"n": {}})
        self.assertTrue(errors)

    def test_contacts_redacted_but_epochs_and_event_ids_kept(self):
        row = {"ts": 1765822000.123, "to": FAKE_PHONE, "hit": {"obj_id": "1765822000.123456-abc"},
               "msg": f"sent to +{FAKE_PHONE} / {FAKE_JID}"}
        r = cs.redact_contacts(row)
        self.assertEqual(r["ts"], row["ts"])
        self.assertEqual(r["hit"]["obj_id"], row["hit"]["obj_id"])
        self.assertEqual(r["to"], cs.REDACTED)
        self.assertNotIn(FAKE_PHONE, r["msg"])


class ServiceConfigTest(unittest.TestCase):
    def test_current_is_published_redacted_with_schema(self):
        svc = service()
        svc.publish_config_current()
        cur = sent(svc, "/config/current")[0]
        self.assertTrue(cur["enabled"])
        self.assertEqual(cur["rev"], svc.store.rev())
        self.assertEqual(cur["alerts"]["notifiers"]["phone"]["token_env"], cs.REDACTED)
        self.assertIn("camera", cur["schema"])
        self.assertIn("cam1", cur["effective"])
        self.assertIsInstance(cur["backups"], list)

    def test_rev_conflict(self):
        svc = service()
        request(svc, "config/set", {"req": "r1", "base_rev": "0" * 64, "tracker": TRACKER})
        res = sent(svc, "/config/result")[0]
        self.assertFalse(res["ok"])
        self.assertTrue(res.get("conflict"))
        self.assertEqual(res["rev"], svc.store.rev())

    def test_dry_run_diff_only_changed_keys_and_no_write(self):
        svc = service()
        rev = svc.store.rev()
        before = readb(svc.store.tracker_path)
        new = json.loads(json.dumps(TRACKER))
        new["cameras"][1]["mode"] = "off"
        request(svc, "config/set", {"req": "d", "base_rev": rev, "tracker": new, "dry_run": True})
        res = sent(svc, "/config/result")[0]
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["diff"], {"cam2": {"mode": {"old": "dry_run", "new": "off"}}})
        self.assertEqual(readb(svc.store.tracker_path), before)
        self.assertEqual(svc.store.backups(), [])

    def test_invalid_set_is_rejected_without_write(self):
        svc = service()
        rev = svc.store.rev()
        request(svc, "config/set", {"req": "x", "base_rev": rev, "tracker": {**TRACKER, "cameras": [{**CAM, "q": 1}]}})
        res = sent(svc, "/config/result")[0]
        self.assertFalse(res["ok"])
        self.assertEqual(svc.store.rev(), rev)

    def test_write_preserves_secrets_backs_up_and_reloads(self):
        a = json.loads(json.dumps(ALERTS))
        a["notifiers"]["phone"]["token"] = "real-secret"
        svc = service(alerts=a)
        svc.publish_config_current()
        cur = sent(svc, "/config/current")[0]
        self.assertNotIn("real-secret", json.dumps(cur))
        new_a = cur["alerts"]
        new_a["alerts"]["a1"]["cooldown_s"] = 90
        request(svc, "config/set", {"req": "w", "base_rev": cur["rev"], "alerts": new_a, "reason": "test"})
        res = sent(svc, "/config/result")[0]
        self.assertTrue(res["ok"], res)
        with open(svc.store.alerts_path) as f:
            disk = json.load(f)
        self.assertEqual(disk["notifiers"]["phone"]["token"], "real-secret")
        self.assertEqual(disk["alerts"]["a1"]["cooldown_s"], 90)
        self.assertEqual(len(res["backups"]), 1)
        self.assertTrue(cs.PANEL_BACKUP_RX.match(res["backups"][0]))
        self.assertEqual(res["rev"], svc.store.rev())
        svc.pending_pub.clear()

    def test_writes_need_allow_write_but_dry_run_does_not(self):
        t = {**TRACKER, "config_service": {"enabled": True}}
        svc = service(tracker=t)
        rev = svc.store.rev()
        request(svc, "config/set", {"req": "1", "base_rev": rev, "tracker": t})
        self.assertFalse(sent(svc, "/config/result")[0]["ok"])
        request(svc, "config/set", {"req": "2", "base_rev": rev, "tracker": t, "dry_run": True})
        self.assertTrue(sent(svc, "/config/result")[0]["ok"])

    def test_disabled_service_answers_nothing_useful(self):
        t = {k: v for k, v in TRACKER.items() if k != "config_service"}
        svc = service(tracker=t)
        svc.publish_config_current()
        self.assertEqual(sent(svc, "/config/current")[0]["enabled"], False)
        request(svc, "config/set", {"req": "1", "base_rev": svc.store.rev(), "tracker": t, "dry_run": True})
        self.assertFalse(sent(svc, "/config/result")[0]["ok"])

    def test_restore_and_backup_rotation(self):
        svc = service()
        original = readb(svc.store.tracker_path)
        for i in range(cs.MAX_PANEL_BACKUPS + 5):
            new = json.loads(json.dumps(TRACKER))
            new["_comment"] = f"edit {i}"
            request(svc, "config/set", {"req": i, "base_rev": svc.store.rev(), "tracker": new})
            self.assertTrue(sent(svc, "/config/result")[0]["ok"])
        # a hand-made backup is listed but never rotated away
        with open(os.path.join(svc.store.dir, "tracker.json.bak-manual"), "wb") as f:
            f.write(original)
        panel = [n for n in os.listdir(svc.store.dir) if cs.PANEL_BACKUP_RX.match(n)]
        self.assertEqual(len(panel), cs.MAX_PANEL_BACKUPS)
        self.assertLessEqual(len(svc.store.backups()), cs.MAX_LISTED_BACKUPS)
        request(svc, "config/restore", {"req": "r", "name": "tracker.json.bak-manual"})
        res = sent(svc, "/config/result")[0]
        self.assertTrue(res["ok"], res)
        self.assertEqual(readb(svc.store.tracker_path), original)   # byte-exact
        self.assertEqual(len(res["backups"]), 1)                                # current backed up first
        self.assertNotIn("_comment", svc.raw_cfg)                               # and hot-reloaded
        request(svc, "config/restore", {"req": "r2", "name": "../etc/passwd"})
        self.assertFalse(sent(svc, "/config/result")[0]["ok"])

    def test_invalid_backup_is_not_restored(self):
        svc = service()
        with open(os.path.join(svc.store.dir, "tracker.json.bak-broken"), "w") as f:
            json.dump({**TRACKER, "cameras": [{**CAM, "nope": 1}]}, f)
        rev = svc.store.rev()
        request(svc, "config/restore", {"req": "r", "name": "tracker.json.bak-broken"})
        self.assertFalse(sent(svc, "/config/result")[0]["ok"])
        self.assertEqual(svc.store.rev(), rev)


class PauseTest(unittest.TestCase):
    def test_pause_on_off_and_global(self):
        svc = service()
        path = os.path.join(svc.data_dir, "PAUSE.cam1")
        svc._on_message("ptz/cam1/pause/set", b"ON", time.time())
        self.assertTrue(os.path.exists(path))
        st = [s for s in sent(svc, "/cam1/state")][-1]
        self.assertEqual((st["paused"], st["pause_reason"], st["mode"]), (True, "manual", "off"))
        svc._auto_unpause(time.time() + 10_000)          # a manual pause is never auto-removed
        self.assertTrue(os.path.exists(path))
        svc._on_message("ptz/cam1/pause/set", b"OFF", time.time())
        self.assertFalse(os.path.exists(path))
        self.assertIsNone(svc.pause_reason("cam1"))
        gpath = os.path.join(svc.data_dir, "PAUSE")
        open(gpath, "w").close()
        svc._on_message("ptz/cam1/pause/set", b"OFF", time.time())
        self.assertTrue(os.path.exists(gpath))            # OFF never removes the global pause
        self.assertEqual(svc.pause_reason("cam1"), "global")
        open(path, "w").close()
        os.remove(gpath)
        self.assertEqual(svc.pause_reason("cam1"), "file")
        svc._on_message("ptz/nope/pause/set", b"ON", time.time())
        self.assertFalse(os.path.exists(os.path.join(svc.data_dir, "PAUSE.nope")))


class JournalTest(unittest.TestCase):
    def test_query_filters_and_redacts(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "alerts.jsonl")
        with open(path, "w") as f:
            for i in range(3000):
                f.write(json.dumps({"ts": 1000 + i, "event": "alert_played" if i % 2 else "alert_notified",
                                    "hit": {"camera": "cam1" if i % 3 else "cam2", "obj_id": f"{1000 + i}.5-x"},
                                    "to": FAKE_PHONE}) + "\n")
            f.write("not json\n")
        items = cs.query_journal(path, camera="cam1", event="alert_played", since=3000, limit=5)
        self.assertEqual(len(items), 5)
        self.assertEqual(items[0]["ts"], 3999 if 2999 % 3 else 3997)
        self.assertTrue(all(it["ts"] >= 3000 and it["event"] == "alert_played" for it in items))
        self.assertTrue(all(it["to"] == cs.REDACTED for it in items))
        self.assertEqual(len(cs.query_journal(path, since=3990)), 10)
        self.assertEqual(len(cs.query_journal(path, limit=10_000)), cs.JOURNAL_MAX)
        self.assertEqual(cs.query_journal(path, event="1500.5-x")[0]["ts"], 1500)
        self.assertEqual(cs.query_journal(os.path.join(d, "missing.jsonl")), [])

    def test_until_pages_backwards(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "alerts.jsonl")
        with open(path, "w") as f:
            for i in range(50):
                f.write(json.dumps({"ts": 1000 + i, "event": "alert_played"}) + "\n")
            f.write(json.dumps({"event": "alert_clip", "export_id": "e1"}) + "\n")   # legacy row without ts
        p1 = cs.query_journal(path, limit=10)
        self.assertEqual(p1[0]["event"], "alert_clip")
        oldest = min(r["ts"] for r in p1 if "ts" in r)
        p2 = cs.query_journal(path, limit=10, until=oldest - 0.001)
        self.assertEqual([r.get("ts") for r in p2 if "ts" in r], list(range(oldest - 1, oldest - 10, -1)))
        self.assertEqual(sum(r["event"] == "alert_clip" for r in p2), 1)   # undated rows can repeat: dedupe
        self.assertEqual([r["ts"] for r in cs.query_journal(path, since=1040, until=1042) if "ts" in r], [1042, 1041, 1040])

    def test_journal_over_mqtt(self):
        svc = service()
        with open(os.path.join(svc.data_dir, "decisions.jsonl"), "w") as f:
            f.write(json.dumps({"ts": 1, "camera": "cam1", "event": "decision"}) + "\n")
        request(svc, "journal/get", {"req": "j", "kind": "decisions", "camera": "cam1"})
        deadline = time.time() + 5
        res = []
        while time.time() < deadline and not res:
            time.sleep(0.05)
            with svc.pub_lock:
                res = [json.loads(p) for t, p, _ in svc.pending_pub if t.endswith("/journal/result")]
        self.assertEqual(res[0]["req"], "j")
        self.assertEqual(len(res[0]["items"]), 1)


class HotReloadTest(unittest.TestCase):
    def _parked(self, svc, name="cam1"):
        ctl = svc.cams[name]
        ctl.set_pose((30.0, 14.0), "read", at=time.time())
        ctl.parked, ctl.state, ctl.last_pet_seen = True, "HOME", time.time()
        return ctl

    def test_reload_keeps_pose_and_never_moves(self):
        svc = service()
        ctl = self._parked(svc)
        be = svc.backend("cam1")
        cam2 = svc.cams["cam2"]
        now = time.time()
        svc.evaluate("cam1", now)
        log_before = list(be.log)
        new = json.loads(json.dumps(TRACKER))
        new["cameras"][0]["cooldown"] = 9.0                       # change cam1 only
        new["cameras"][0]["mode_windows"] = [{"mode": "silent", "from": "00:00", "to": "00:01",
                                              "dates": ["2000-01-01"]}]   # a window in the past
        summary = svc.reload_config(new)
        self.assertEqual(summary["rebuilt"], ["cam1"])
        self.assertEqual(summary["kept"], ["cam2"])
        self.assertIs(svc.cams["cam2"], cam2)                    # untouched object
        new_ctl = svc.cams["cam1"]
        self.assertIsNot(new_ctl, ctl)
        self.assertEqual(new_ctl.cfg.cooldown, 9.0)
        self.assertEqual((new_ctl.pose, new_ctl.pose_source, new_ctl.parked), ((30.0, 14.0), "read", True))
        self.assertIs(svc.backend("cam1"), be)                   # same motor backend
        for i in range(5):
            svc.evaluate("cam1", now + 1 + i)
        time.sleep(0.2)
        self.assertEqual(be.log, log_before)                     # no command because of the reload
        self.assertEqual(svc.mode("cam1"), "live")

    def test_reload_add_remove_and_bad_config(self):
        svc = service()
        new = json.loads(json.dumps(TRACKER))
        new["cameras"] = [CAM, {**CAM2, "name": "cam3"}]
        summary = svc.reload_config(new)
        self.assertEqual((summary["added"], summary["removed"]), (["cam3"], ["cam2"]))
        self.assertEqual(set(svc.cams), {"cam1", "cam3"})
        self.assertIn("cam3", svc.frames)
        with self.assertRaises(ValueError):
            svc.reload_config({**TRACKER, "cameras": [{**CAM, "bad": 1}]})
        self.assertEqual(set(svc.cams), {"cam1", "cam3"})          # untouched after the failure

    def test_busy_camera_is_swapped_after_its_walk(self):
        svc = service()
        self._parked(svc)
        svc.busy["cam1"] = True
        new = json.loads(json.dumps(TRACKER))
        new["cameras"][0]["cooldown"] = 7.0
        summary = svc.reload_config(new)
        self.assertEqual(summary["deferred"], ["cam1"])
        self.assertNotEqual(svc.cams["cam1"].cfg.cooldown, 7.0)
        svc.busy["cam1"] = False
        svc._apply_pending_swaps()
        self.assertEqual(svc.cams["cam1"].cfg.cooldown, 7.0)
        self.assertEqual(svc.cams["cam1"].pose, (30.0, 14.0))

    def test_zone_cooldowns_survive_a_zone_change(self):
        svc = service()
        svc.zones._last_fire["z1"] = 123.0
        new = json.loads(json.dumps(TRACKER))
        new["zone_alerts"]["zones"][0]["dwell_s"] = 5.0
        self.assertEqual(svc.reload_config(new)["zones"], "rebuilt")
        self.assertEqual(svc.zones._last_fire.get("z1"), 123.0)
        self.assertEqual(svc.zones.zones[0].dwell_s, 5.0)


class AlertPlayerReloadTest(unittest.TestCase):
    def test_reload_keeps_cooldowns_and_rejects_bad_files(self):
        p = ap.Player(json.loads(json.dumps(ALERTS)))
        p._prerender = lambda: None     # reload() re-renders in a thread; on a fast runner it refilled the cache
        notes = []
        p.note = notes.append
        p.last["a1"] = 999.0
        p.notified[("a1", "o")] = 5.0
        p.clips[("a1", "cam1", ())] = b"old"
        new = json.loads(json.dumps(ALERTS))
        new["alerts"]["a1"]["cooldown_s"] = 5
        self.assertFalse(p.reload(new, {}))
        self.assertEqual(p.cfg["alerts"]["a1"]["cooldown_s"], 5)
        self.assertEqual(p.last["a1"], 999.0)
        self.assertEqual(p.notified[("a1", "o")], 5.0)
        self.assertNotIn(("a1", "cam1", ()), p.clips)
        with self.assertRaises(ValueError):
            p.reload({**ALERTS, "alerts": {"a1": {"speakers": ["ghost"], "steps": []}}}, {})
        self.assertEqual(p.cfg["alerts"]["a1"]["cooldown_s"], 5)

    def test_reload_from_disk_on_mtime_and_topics(self):
        _, apath, _ = site()
        with open(apath) as f:
            p = ap.Player(json.load(f))
        p.note = lambda rec: None
        p.config_path = apath
        p._mtime = os.stat(apath).st_mtime
        self.assertIn("ptz/config/reload", p.topics())
        self.assertTrue(p.reload_wanted(b'{"files": ["tracker", "alerts"]}'))
        self.assertFalse(p.reload_wanted(b'{"files": ["tracker"]}'))   # left to the mtime check
        self.assertTrue(p.reload_wanted(b"garbage"))
        self.assertFalse(p.reload_from_disk())                    # unchanged file: nothing
        new = json.loads(json.dumps(ALERTS))
        new["alerts"]["a1"]["cooldown_s"] = 7
        with open(apath, "w") as f:
            json.dump(new, f)
        os.utime(apath, (time.time() + 5, time.time() + 5))
        p.reload_from_disk()
        self.assertEqual(p.cfg["alerts"]["a1"]["cooldown_s"], 7)
        with open(apath, "w") as f:
            f.write("{broken")
        os.utime(apath, (time.time() + 10, time.time() + 10))
        p.reload_from_disk()                                      # logged, old config kept
        self.assertEqual(p.cfg["alerts"]["a1"]["cooldown_s"], 7)


if __name__ == "__main__":
    unittest.main()
