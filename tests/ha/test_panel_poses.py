"""Panel: the "HOME and privacy" tab (Node render tests, skipped without node). One row per pose slot (normal HOME, each
schedule HOME, privacy pose) with its value, own / inherited origin, the modes that use it and the live pose; "use the
current pose" goes through the dry run, a confirmation naming camera and slot, and the normal save (backup); "go to" is
the manual goto; the missing privacy pose warning; destination + progress of automatic walks to HOME / privacy; and the
manual mode override with its way back. The slots and the documents they write are compared with the real tracker."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_panel_js_round2 as R2  # noqa: E402

TRACKER = os.path.join(R2.ROOT, "tracker")
BOX = {"track": [{"angle": [10, 90], "elevation": [1, 60]}]}
NIGHT = {"name": "night", "from": "22:00", "to": "08:00", "home": [20, 10]}
# every layering case of the tracker, generic numbers
TRACKER_DOC = {
    "defaults": {"step_pan": 4, "step_tilt": 10},
    "cameras": [
        {"name": "cam1", "mode": "live", "allow_live": True, "geofence": {**BOX, "home": [80, 20]}, "privacy_pose": [95, 5],
         "schedule": [NIGHT, {"name": "noon", "from": "12:00", "to": "13:00"},
                      {"name": "open", "from": "14:00", "to": "15:00", "geofence": "off"},
                      {"name": "boxed", "from": "16:00", "to": "17:00", "geofence": {**BOX, "home": [33, 11]}}]},
        {"name": "cam2", "mode": "privacy", "allow_live": True, "geofence": {**BOX}},
    ],
}
SITE_DOC = {
    "defaults": {"step_pan": 4, "step_tilt": 10, "geofence": {**BOX, "home": [50, 20]}, "schedule": [NIGHT], "privacy_pose": [12, 3]},
    "cameras": [{"name": "cam1", "mode": "live", "allow_live": True}, {"name": "cam2", "mode": "live", "allow_live": True}],
}

BODY = r"""
const row = (p, name) => { const m = html(p).split('<article class="card slot').find((x) => x.includes(`aria-label="${name}"`)); return m ? m.split("</article>")[0] : ""; };
const plain = (h) => h.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
const sentOf = (p, t) => p.sent.filter((m) => m.type === `ptz_tracker/${t}`);
const cur = (tracker, extra) => ({ ...J(FX.current), tracker: J(tracker), warnings: ["cam1: old notice"], ...(extra || {}) });
const ovw = (c1, c2, w1) => { const o = J(FX.overview);
  o.cameras.cam1 = { state: { ...o.cameras.cam1.state, profile: "base", busy: false, last: "none|x|False", override: null, range: { track: [[10, 90, 1, 60]], forbidden: [] }, ...(c1 || {}) }, window: w1 || null, manual: {}, ptz_recent: [] };
  o.cameras.cam2 = { state: { ...o.cameras.cam2.state, pose_source: "read", configured_mode: "live", profile: "base", busy: false, override: null, ...(c2 || {}) }, window: null, manual: {} }; return o; };
async function open(o) { const p = await make(o); p.tab = "poses"; p.sel = { cam: o.cam || "cam1" }; p.render(); return p; }
(async () => {
  // ---------------------------------------------------------------- rows
  let ov = ovw({ pose: [80, 20] });
  let p = await open({ current: cur(FX.doc), overview: ov });
  out.tab = /data-a="tab" data-v="poses">HOME y privacidad</.test(html(p));
  out.count = (html(p).match(/<article class="card slot/g) || []).length;
  const h = plain(row(p, "HOME normal"));
  out.home_row = /80, 20/.test(h) && /propia de esta cámara/.test(h) && /en uso ahora/.test(h) && /fuera de los horarios de abajo/.test(h) && /Cámara ahora 80, 20 · está aquí/.test(h);
  const n = plain(row(p, "HOME «night»"));
  out.night_row = /Guardada 20, 10/.test(n) && /de 22:00 a 08:00/.test(n) && /a unos 16 paso\(s\)/.test(n) && !/en uso ahora/.test(n);
  out.noon_inherits = /usa la HOME normal/.test(plain(row(p, "HOME «noon»"))) && /Guardada 80, 20/.test(plain(row(p, "HOME «noon»")));
  out.open_none = /sin pose/.test(plain(row(p, "HOME «open»"))) && /se queda donde esté/.test(plain(row(p, "HOME «open»"))) && /data-a="pose-go"[^>]*disabled/.test(row(p, "HOME «open»"));
  out.priv_row = /95, 5/.test(plain(row(p, "Pose de privacidad"))) && /La usa Privacidad/.test(plain(row(p, "Pose de privacidad"))) && !/Sin pose de privacidad/.test(text(p));
  out.priv_clamp = /se queda en el borde/.test(plain(row(p, "Pose de privacidad"))) && !/se queda en el borde/.test(n);
  out.no_typing = !/<input|<textarea/.test(html(p).split('id="posesbox"')[1].split('<section class="savebar')[0]);
  out.same_disabled = /data-a="pose-use"[^>]*disabled title="Ya es la pose guardada/.test(row(p, "HOME normal"));
  // the active schedule profile lights its row
  ov.cameras.cam1.state.profile = "night"; await p.refreshOverview(); p.render();
  out.night_active = /en uso ahora/.test(row(p, "HOME «night»")) && !/en uso ahora/.test(row(p, "HOME normal"));
  ov.cameras.cam1.state.profile = "base";

  // ---------------------------------------------------------------- use the current pose: dry run -> confirm -> save
  ov.cameras.cam1.state.pose = [44.04, 12.96]; p.sent.length = 0;            // the pose changed after the last poll
  p.previewResp = { ok: true, diff: {}, warnings: ["cam1: old notice", "cam1: HOME coincide con privacy_pose"], local_diff: [], base_rev: 1, fingerprint: "f" };
  click(p, { a: "pose-use", cam: "cam1", s: "home", n: "" }); await tick();
  const pv = sentOf(p, "preview")[0];
  out.dry_first = sentOf(p, "preview").length === 1 && sentOf(p, "save").length === 0 && pv.base_rev === 1;
  out.dry_home = pv.tracker.cameras[0].geofence;
  out.dry_other = JSON.stringify(pv.tracker.cameras[1]) === JSON.stringify(FX.doc.cameras[1]) && !pv.alerts && !("zone_alerts" in pv.tracker) && p.localChanges().length === 1;
  const ask = plain(row(p, "HOME normal"));
  out.ask = /¿Guardar la pose actual como «HOME normal» de cam1\?/.test(ask) && /80, 20 → 44, 13/.test(ask) && /respaldo/.test(ask) && /Guardar en cam1/.test(ask);
  out.ask_saved_value = /Guardada 80, 20/.test(ask);
  out.ask_also = /También cambia en: HOME «noon»/.test(ask);
  out.ask_new_warning = /Aviso del tracker: cam1: HOME coincide/.test(ask) && !/old notice/.test(ask);
  out.ask_detail = /cam1 · Geocerca · HOME: 80, 20 → 44, 13/.test(ask);
  out.one_save_ui = !/class="savebar/.test(html(p));
  click(p, { a: "pose-cancel" }); await tick();
  out.cancel = !p.dirty && !p.poseAsk && /class="savebar/.test(html(p)) && sentOf(p, "save").length === 0 && !store.sessionStorage.get("ptz_tracker_draft_e1");
  click(p, { a: "pose-use", cam: "cam1", s: "sch:0", n: "night" }); await tick();
  out.night_doc = sentOf(p, "preview").pop().tracker.cameras[0].schedule;
  const saved = J(FX.doc); saved.cameras[0].schedule[0].home = [44, 13]; p.setCurrent({ ...cur(saved), rev: 2 });
  click(p, { a: "pose-save" }); await tick(); await tick();
  const sv = sentOf(p, "save");
  out.saved = sv.length === 1 && sv[0].base_rev === 1 && sv[0].fingerprint === "f" && JSON.stringify(sv[0].tracker) === JSON.stringify(sentOf(p, "preview").pop().tracker);
  out.saved_msg = /respaldo tracker.json.bak-/.test(text(p)) && /«HOME «night»» de cam1 quedó en 44, 13/.test(text(p)) && !p.dirty && !p.poseAsk;
  // refused by the dry run: nothing pending, the reason is visible
  p.previewResp = { ok: false, errors: ["camera cam1: bad pose"], warnings: [] };
  click(p, { a: "pose-use", cam: "cam1", s: "privacy", n: "" }); await tick();
  out.refused = !p.dirty && !p.poseAsk && /No se pudo guardar: camera cam1: bad pose/.test(text(p)) && sentOf(p, "save").length === 1;
  // changed elsewhere between the review and the save
  p.previewResp = null; click(p, { a: "pose-use", cam: "cam1", s: "privacy", n: "" }); await tick();
  p.saveResp = { ok: false, conflict: true, errors: ["config changed meanwhile"] }; p.setCurrent({ ...cur(saved), rev: 3 });
  click(p, { a: "pose-save" }); await tick(); await tick();
  out.conflict = !p.dirty && !p.stale && !p.poseAsk && /La configuración cambió mientras tanto/.test(text(p)) && p.cur.rev === 3;
  // leaving the tab cancels the unconfirmed pose
  click(p, { a: "pose-use", cam: "cam1", s: "privacy", n: "" }); await tick(); out.asking = !!p.poseAsk && p.dirty;
  click(p, { a: "tab", v: "calendar" }); await tick(); out.leave = !p.poseAsk && !p.dirty;
  // other unsaved edits are never swept along
  p.camObj("cam2").cooldown = 9; p.tab = "poses"; p.render(); const np = sentOf(p, "preview").length;
  out.dirty_blocked = /data-a="pose-use"[^>]*disabled title="Tienes otros cambios sin guardar/.test(html(p));
  click(p, { a: "pose-use", cam: "cam1", s: "privacy", n: "" }); await tick();
  out.dirty_kept = p.camObj("cam2").cooldown === 9 && sentOf(p, "preview").length === np;

  // a site without zones: looking at the Zones tab is not an unsaved change
  p = await open({ current: cur(FX.doc), overview: ovw({}) }); p.tab = "zones"; p.render(); out.zones_read_only = !p.dirty;
  p.wz = { step: 5, name: "z", camera: "cam1", labels: ["dog"], min_score: "", dwell_s: "", alert: "", schedule: "", area: "whole", errs: {} };
  click(p, { a: "wz-next" }); await tick(); out.zone_created = p.work.tracker.zone_alerts.zones.length === 1;
  store.sessionStorage.clear();                                            // that draft is not part of the next cases

  // ---------------------------------------------------------------- blocked reasons
  const why = async (st, extra) => { const q = await open({ current: cur(FX.doc, extra), overview: ovw(st) }); return (/data-a="pose-use"[^>]*disabled title="([^"]*)"/.exec(row(q, "Pose de privacidad")) || [])[1] || ""; };
  out.why_assumed = await why({ pose_source: "assumed" }); out.why_moving = await why({ busy: true }); out.why_ro = await why({}, { allow_write: false }); out.why_none = await why({});

  // ---------------------------------------------------------------- inherited layers: the whole key is copied, and it says so
  p = await open({ current: cur(FX.site), overview: ovw({ pose: [44, 13], pose_source: "estimated" }) });
  out.inh_row = /heredada: valores del sitio/.test(row(p, "HOME normal")) && /heredada: valores del sitio/.test(row(p, "Pose de privacidad"));
  click(p, { a: "pose-use", cam: "cam1", s: "home", n: "" }); await tick();
  out.inh_doc = sentOf(p, "preview").pop().tracker; out.inh_note = /geocerca de esta cámara es heredada \(valores del sitio\)/.test(text(p)) && /posición es estimada/.test(text(p));
  click(p, { a: "pose-cancel" }); await tick(); click(p, { a: "pose-use", cam: "cam1", s: "sch:0", n: "night" }); await tick();
  out.inh_sch = sentOf(p, "preview").pop().tracker.cameras[0]; out.inh_sch_note = /horarios de HOME son heredados/.test(text(p));

  // ---------------------------------------------------------------- go to = the existing manual goto, with its destination
  ov = ovw({ pose: [80, 20] }); p = await open({ current: cur(FX.doc), overview: ov });
  click(p, { a: "pose-go", cam: "cam1", s: "sch:0", n: "night" }); await tick();
  const g = sentOf(p, "ptz").pop(); out.go = [g.camera, g.action, g.pose, g.wait];
  out.go_status = /Yendo a: HOME «night» \(20, 10\)/.test(text(p)) && /data-act="stop"/.test(html(p));
  ov.cameras.cam1.ptz_recent = [{ req: "q1", ok: true, reason: "at target (inside the geofence)", pose: [20, 10] }];
  p.ptzRun = null; p.ptzMsg = { ...ov.cameras.cam1.ptz_recent[0], act: "goto", dest: "HOME «night» (20, 10)" }; p.render();
  out.go_done = /Yendo a: HOME «night» \(20, 10\) — Listo: en la pose pedida/.test(text(p));
  p = await open({ current: cur(FX.doc), overview: ovw({ mode: "privacy", manual_allowed: false, manual_refusal: "mode privacy: manual PTZ disabled (allow_manual_in_privacy is false)" }) });
  out.go_refused = /«Ir a» no está disponible: la cámara está en modo privacidad/.test(text(p)) && /data-a="pose-go"[^>]*disabled/.test(row(p, "HOME normal"));

  // ---------------------------------------------------------------- no privacy pose
  p = await open({ current: cur(FX.doc), overview: ovw({}, { mode: "live" }), cam: "cam2" });
  out.nopriv = /Sin pose de privacidad: al activar Privacidad la cámara deja de seguir, pero NO se mueve/.test(plain(row(p, "Pose de privacidad")));
  p.tab = "overview"; p.render(); const card = (c) => html(p).split('<article class="card cam"').find((x) => x.includes(`aria-label="${c}"`));
  out.nopriv_ov = /NO se mueve/.test(card("cam2")) && /data-a="goto-poses" data-cam="cam2"/.test(card("cam2")) && !/NO se mueve/.test(card("cam1"));
  p = await make({ current: cur(FX.doc), overview: ovw({}, { mode: "privacy" }) }); p.tab = "overview"; p.render();
  out.nopriv_now = /Privacidad está activa, pero esta cámara no tiene pose de privacidad/.test(card("cam2"));
  click(p, { a: "goto-poses", cam: "cam2" }); await tick(); out.goto_poses = p.tab === "poses" && p.sel.cam === "cam2";

  // ---------------------------------------------------------------- automatic walks: destination and progress
  ov = ovw({ mode: "privacy", pose: [75, 25], busy: true, last: "privacy|-> pose de privacidad (95.0,5.0)|False" });
  p = await make({ current: cur(FX.doc), overview: ov }); p.tab = "overview"; p.render();
  out.walk_ov = /Yendo a la pose de privacidad \(95, 5\)… faltan unos 7 paso\(s\)/.test(text(p)) && /<progress class="walk" max="7" value="0"/.test(html(p));
  ov.cameras.cam1.state.pose = [91, 5]; await p.refreshOverview(); p.render();
  out.walk_step = /faltan unos 1 paso/.test(text(p)) && /max="7" value="6"/.test(html(p));
  Object.assign(ov.cameras.cam1.state, { pose: [94.5, 5], busy: false, last: "none|en pose de privacidad|False" }); await p.refreshOverview(); p.render();
  out.walk_there = /En su pose de privacidad \(95, 5\)/.test(text(p)) && !/<progress/.test(html(p));
  Object.assign(ov.cameras.cam1.state, { pose: [40, 5], manual_until: Date.now() / 1000 + 100 }); await p.refreshOverview(); p.render();
  out.walk_held = /espera a que termine el control manual/.test(text(p)) && /data-act="resume"/.test(html(p));
  Object.assign(ov.cameras.cam1.state, { manual_until: null, last: "none|privacidad bloqueada: x|True" }); await p.refreshOverview(); p.render();
  out.walk_blocked = /no puede llevar la cámara a su pose/.test(text(p));
  Object.assign(ov.cameras.cam1.state, { mode: "live", busy: true, home: [80, 20], last: "home|60s sin perro -> HOME (80.0,20.0)|False" }); await p.refreshOverview(); p.render();
  out.walk_home = /Yendo a HOME \(80, 20\)… faltan unos 12 paso/.test(text(p));
  // followed every 2 s only while it walks
  let timers = []; const st0 = globalThis.setTimeout; globalThis.setTimeout = (f, ms) => { timers.push(ms); return 1; };
  p.scheduleWalkPoll(); out.poll_on = timers.includes(2000); timers = [];
  p.ov.cameras.cam1.state.busy = false; p.scheduleWalkPoll(); out.poll_off = timers.length === 0; globalThis.setTimeout = st0;
  // manual HOME also names its destination
  p.tab = "camera"; p.sel.cam = "cam1"; p.ptzRun = { cam: "cam1", act: "home", req: "r", started: Date.now() }; p.forms = { camera: FX.camera_fields }; p.render();
  out.home_dest = /Destino: HOME \(80, 20\)/.test(text(p));

  // ---------------------------------------------------------------- manual override vs configured mode
  p = await make({ current: cur(FX.doc), overview: ovw({ mode: "live", configured_mode: "privacy", override: "live" }, { mode: "live", override: "live" }) }); p.tab = "overview"; p.render();
  out.ovr = /Modo cambiado a mano: está en Normal; lo configurado es Privacidad/.test(card("cam1")) && /data-a="mode-back" data-cam="cam1">↩ Volver a Privacidad/.test(card("cam1")) && !/mode-back/.test(card("cam2"));
  click(p, { a: "mode-back", cam: "cam1" }); await tick(); const sm = sentOf(p, "set_mode").pop(); out.ovr_back = [sm.camera, sm.mode];
  p.tab = "poses"; p.sel.cam = "cam1"; p.render(); out.ovr_poses = /data-a="mode-back"/.test(html(p));
  p = await make({ current: cur(FX.doc), overview: ovw({ mode: "live", configured_mode: "live", override: "live" }, {}, { mode: "silent", from: "09:00", to: "12:00" }) }); p.tab = "overview"; p.render();
  out.ovr_cal = /el calendario marca Vigilancia silenciosa/.test(card("cam1"));

  // ---------------------------------------------------------------- English, key parity
  p = await open({ current: cur(FX.doc), overview: ovw({}), lang: "en" });
  out.en = /Normal HOME/.test(text(p)) && /Use the current pose/.test(text(p)) && /Go to/.test(text(p)) && !/[áéíóúñ¿«]/.test(text(p).replace("Español", ""));
  const vars = (s) => (s.match(/\{\w+\}/g) || []).sort().join();
  out.parity = Object.keys(PO_I18N.es).filter((k) => !(k in PO_I18N.en) || vars(PO_I18N.es[k]) !== vars(PO_I18N.en[k])).concat(Object.keys(PO_I18N.en).filter((k) => !(k in PO_I18N.es)));
  // ---------------------------------------------------------------- what the tracker must agree with (checked in Python)
  out.slots = {}; out.written = [];
  for (const [k, doc] of [["doc", FX.doc], ["site", FX.site]]) for (const c of doc.cameras) {
    const sl = poseSlots(doc, FX.current, c.name, {}); out.slots[`${k}.${c.name}`] = sl.map((x) => [x.id, x.value]);
    for (const x of sl) { const d = J(doc); applySlotPose(d, FX.current, c.name, x.id, [44, 13]); out.written.push({ cam: c.name, id: x.id, doc: d, before: doc }); }
  }
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
"""

# the real tracker, in its own process (its modules must not leak into this suite): HOME of every profile + validation
ORACLE = r"""
import copy, json, sys
sys.path.insert(0, sys.argv[1])
import config, config_service
from controller import CameraConfig, CameraController
def homes(doc):
    out = {}
    for raw in config.resolve(doc, {})["cameras"]:
        cc = CameraConfig.from_dict(copy.deepcopy(raw)); ctl = CameraController(cc)
        lst = lambda h: list(h) if h else None
        out[cc.name] = [["home", lst(ctl.base_gf.home)]] + [[f"sch:{i}", lst(ctl.profile_gfs[p["name"]].home)] for i, p in enumerate(cc.schedule)] + [["privacy", lst(cc.privacy_pose)]]
    return out
print(json.dumps([{"homes": homes(d), "errors": config_service.validate(d, None)[0]} for d in json.load(sys.stdin)]))
"""


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PanelPosesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # PO_I18N is a const of the eval'd panel: export it next to the names the shared harness already exports
        head = R2.HARNESS.split("(async () => {")[0]
        head = head.replace("globalThis.staleDraft = staleDraft;",
                            "globalThis.staleDraft = staleDraft; globalThis.PO_I18N = PO_I18N; "
                            "globalThis.poseSlots = poseSlots; globalThis.applySlotPose = applySlotPose;")
        fx = copy.deepcopy(R2.FIXTURE)
        fx.update(doc=TRACKER_DOC, site=SITE_DOC)
        with tempfile.TemporaryDirectory() as d:
            h, f = os.path.join(d, "h.js"), os.path.join(d, "f.json")
            with open(h, "w", encoding="utf-8") as fh:
                fh.write(head + BODY)
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(fx, fh)
            r = subprocess.run(["node", h, R2.JS, f], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise AssertionError(r.stderr)
        cls.out = json.loads(r.stdout.strip().splitlines()[-1])

    def ok(self, *keys):
        for k in keys:
            with self.subTest(k):
                self.assertIs(self.out[k], True)

    def test_one_row_per_slot(self):
        self.assertEqual(self.out["count"], 6)     # HOME + 4 schedules + privacy
        self.ok("tab", "home_row", "night_row", "noon_inherits", "open_none", "priv_row", "priv_clamp", "no_typing",
                "same_disabled", "night_active")

    def test_use_pose_reviews_then_confirms(self):
        self.ok("dry_first", "dry_other", "ask", "ask_saved_value", "ask_also", "ask_new_warning", "ask_detail",
                "one_save_ui", "cancel")
        self.assertEqual(self.out["dry_home"], {**BOX, "home": [44, 13]})     # only `home` changed
        self.assertEqual(self.out["night_doc"][0], {**NIGHT, "home": [44, 13]})
        self.assertEqual(self.out["night_doc"][1:], TRACKER_DOC["cameras"][0]["schedule"][1:])

    def test_use_pose_saves_or_leaves_nothing(self):
        self.ok("saved", "saved_msg", "refused", "conflict", "asking", "leave", "dirty_blocked", "dirty_kept",
                "zones_read_only", "zone_created")

    def test_blocked_reasons(self):
        self.assertIn("posición real", self.out["why_assumed"])
        self.assertIn("se está moviendo", self.out["why_moving"])
        self.assertIn("Solo lectura", self.out["why_ro"])
        self.assertEqual(self.out["why_none"], "")

    def test_inherited_keys_are_copied_whole(self):
        self.ok("inh_row", "inh_note", "inh_sch_note")
        doc = self.out["inh_doc"]
        self.assertEqual(doc["cameras"][0]["geofence"], {**BOX, "home": [44, 13]})
        self.assertEqual(doc["defaults"], SITE_DOC["defaults"])               # the site value is never touched
        self.assertEqual(doc["cameras"][1], SITE_DOC["cameras"][1])
        self.assertEqual(self.out["inh_sch"]["schedule"], [{**NIGHT, "home": [44, 13]}])
        self.assertNotIn("geofence", self.out["inh_sch"])

    def test_go_to(self):
        self.assertEqual(self.out["go"], ["cam1", "goto", [20, 10], False])
        self.ok("go_status", "go_done", "go_refused")

    def test_missing_privacy_pose(self):
        self.ok("nopriv", "nopriv_ov", "nopriv_now", "goto_poses")

    def test_walk_progress(self):
        self.ok("walk_ov", "walk_step", "walk_there", "walk_held", "walk_blocked", "walk_home", "poll_on", "poll_off", "home_dest")

    def test_manual_override(self):
        self.ok("ovr", "ovr_poses", "ovr_cal")
        self.assertEqual(self.out["ovr_back"], ["cam1", "default"])

    def test_languages(self):
        self.ok("en")
        self.assertEqual(self.out["parity"], [])

    @unittest.skipUnless(os.path.isdir(TRACKER), "tracker sources not present")
    def test_slots_match_the_tracker(self):
        """What the rows show is what the tracker resolves, and what they write is valid and lands in that slot only."""
        written = self.out["written"]
        docs = [TRACKER_DOC, SITE_DOC] + [w["doc"] for w in written]
        r = subprocess.run([sys.executable, "-c", ORACLE, TRACKER], input=json.dumps(docs), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        res = json.loads(r.stdout.strip().splitlines()[-1])
        base = {"doc": res[0]["homes"], "site": res[1]["homes"]}
        for key, slots in self.out["slots"].items():
            d, cam = key.split(".")
            self.assertEqual(slots, base[d][cam], key)
        self.assertGreater(len(written), 8)
        for w, got in zip(written, res[2:]):
            with self.subTest(cam=w["cam"], slot=w["id"]):
                self.assertEqual(got["errors"], [])
                before = base["doc" if w["before"] == TRACKER_DOC else "site"]
                self.assertEqual(dict(got["homes"][w["cam"]])[w["id"]], [44, 13])
                for cam, slots in before.items():
                    for sid, val in slots:
                        follows = cam == w["cam"] and w["id"] == "home" and sid == "sch:1"    # "noon" uses the normal HOME
                        if (cam, sid) != (w["cam"], w["id"]) and not follows:
                            self.assertEqual(dict(got["homes"][cam])[sid], val, f"{cam}.{sid}")


if __name__ == "__main__":
    unittest.main()
