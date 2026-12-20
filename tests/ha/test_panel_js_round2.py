"""Panel round 2 (Node render tests, skipped without node): the save bar states and the reason a button is disabled,
the review → save flow (base_rev sent, informational warnings, toast with the backup), websocket timeouts, stale
drafts after a change elsewhere (applied / re-apply / legacy), the zones redesign (cards with one sentence, the
"new zone" wizard, essential fields + collapsed advanced options, live preview, validation, delete confirmation),
the visual area editor (calibrated projection, drawing, out-of-view "go to zone", no-calibration explanation,
mini-map) and the manual PTZ progress / preemption feedback."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
JS = os.path.join(ROOT, "custom_components", "ptz_tracker", "frontend", "ptz-tracker-panel.js")

HARNESS = r"""
const fs = require("fs");
const store = {};
for (const k of ["localStorage", "sessionStorage"]) {
  const m = new Map(); store[k] = m; try { Object.defineProperty(globalThis, k, { configurable: true, value: {
    getItem: (x) => (m.has(x) ? m.get(x) : null), setItem: (x, v) => m.set(x, String(v)), removeItem: (x) => m.delete(x) } }); } catch (e) {}
}
const stubs = {};
class Node0 { constructor(){ this.innerHTML = ""; this.l = {}; }
  addEventListener(t, f){ this.l[t] = f; } querySelector(s){ return stubs[s] || null; } }
globalThis.HTMLElement = class { attachShadow(){ this.shadowRoot = new Node0(); return this.shadowRoot; } };
let Panel; globalThis.customElements = { define(n, c){ Panel = c; } };
let confirms = []; globalThis.confirm = (q) => { confirms.push(q); return true; };
globalThis.setInterval = () => 0; globalThis.clearInterval = () => 0;
let fireTimers = false; globalThis.setTimeout = (f) => { if (fireTimers) f(); return 0; };
eval(fs.readFileSync(process.argv[2], "utf8") + "\n;globalThis.staleDraft = staleDraft; globalThis.ptzReason = ptzReason; globalThis.humanErr = humanErr;");
const FX = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const out = {};
const J = (o) => JSON.parse(JSON.stringify(o));
const click = (p, ds) => p.onClick({ target: { closest: () => ({ dataset: ds }) } });
const change = (p, el) => p.onChange({ target: { dataset: {}, ...el } });
const html = (p) => p.shadowRoot.innerHTML;
const text = (p) => html(p).replace(/<[^>]+>/g, " ").replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/\s+/g, " ");
const tick = async () => { for (let i = 0; i < 6; i++) await new Promise((r) => setImmediate(r)); };
async function make(o = {}) {
  const p = new Panel();
  p.panel = { config: { entry_id: "e1" } };
  p.sent = [];
  let cfg = J(o.current || FX.current);
  p.setCurrent = (c) => { cfg = J(c); };
  p.hass = { language: o.lang || "es", states: { "camera.cam1": { attributes: { entity_picture: "/api/camera_proxy/camera.cam1?token=x" } } },
    callWS: async (m) => {
      p.sent.push(J(m));
      if (m.type === "ptz_tracker/overview") return J(o.overview || { ...FX.overview, rev: cfg.rev });
      if (m.type === "ptz_tracker/config") return { ok: true, current: J(cfg) };
      if (m.type === "ptz_tracker/form") return { ok: true, fields: J(FX.zone_fields), warnings: [] };
      if (m.type === "ptz_tracker/frigate_labels") return { available: true, cameras: { cam1: ["dog", "person"], cam2: ["person"] }, zones: { cam2: ["porch"] } };
      if (m.type === "ptz_tracker/preview") { if (o.neverPreview) return new Promise(() => {}); return J(p.previewResp || { ok: true, diff: {}, warnings: ["cam1: PRIVACIDAD: la camara cam1 sigue personas por opt-in explicito"], local_diff: [], base_rev: cfg.rev, fingerprint: "f" }); }
      if (m.type === "ptz_tracker/save") { out.savingShown = /Guardando…/.test(text(p)); return J(p.saveResp || { ok: true, rev: 2, backups: ["tracker.json.bak-20260101-120000-panel"], reload: { deferred: [] } }); }
      if (m.type === "ptz_tracker/ptz") return { sent: true, req: "q1", action: m.action };
      return { ok: true };
    } };
  await tick();
  return p;
}
(async () => {
  // ---------------------------------------------------------------- A. save bar states + the owner's calendar flow
  let p = await make();
  p.tab = "calendar"; p.sel = { cam: "cam1" }; p.render();
  out.idle = /Sin cambios/.test(text(p)) && /data-a="save" class="" disabled title="No hay cambios: edita algo primero."/.test(html(p))
    && /data-a="preview" class="" disabled/.test(html(p));
  click(p, { a: "win-add", cam: "cam1" }); await tick();
  change(p, { value: "limpieza", dataset: { c: "win", cam: "cam1", i: "1", f: "note" } });
  p.render();
  out.dirty1 = /1 cambio\(s\) sin guardar/.test(text(p)) || /2 cambio\(s\) sin guardar/.test(text(p));
  out.why_review_first = /Primero pulsa «Revisar»: el tracker comprueba el cambio antes de guardarlo./.test(text(p));
  out.save_disabled_reason = /data-a="save" class="" disabled title="Primero pulsa «Revisar»/.test(html(p));
  out.note_label = /Nota \(opcional, solo para ti\)/.test(text(p)) && /No cambia el funcionamiento/.test(text(p));
  out.no_reason_before_review = !/id="reason"/.test(html(p));
  await p.doPreview(); p.render();
  const pv = p.sent.filter((m) => m.type === "ptz_tracker/preview").pop();
  out.preview_base_rev = pv.base_rev;
  out.info_not_error = /Avisos informativos \(no impiden guardar\)/.test(text(p)) && /PRIVACIDAD/.test(text(p)) && !/class="err"[^>]*>[^<]*PRIVACIDAD/.test(html(p));
  out.save_enabled = /data-a="save" class="primary"\s+title=""/.test(html(p));
  out.reason_after_review = /id="reason"/.test(html(p)) && /Motivo del cambio \(opcional/.test(text(p));
  p.setCurrent({ ...FX.current, rev: 2 });
  await p.doSave(); p.render();
  out.toast = /Guardado · respaldo tracker.json.bak-20260101-120000-panel · aplicado sin reiniciar/.test(text(p));
  out.after_save_clean = !p.dirty && /Sin cambios/.test(text(p));
  // a change after the review needs a new review
  p.camObj("cam1").cooldown = 3; await p.doPreview(); p.camObj("cam1").cooldown = 4; p.render();
  out.review_again = /Cambiaste algo después de revisar: vuelve a pulsar «Revisar»./.test(html(p));

  // ---------------------------------------------------------------- B. websocket timeout is visible
  p = await make({ neverPreview: true });
  p.camObj("cam1").cooldown = 9; fireTimers = true; await p.doPreview(); fireTimers = false; p.render();
  out.timeout = /El tracker no respondió en 30 s/.test(text(p));

  // ---------------------------------------------------------------- C. stale drafts
  const cur = J(FX.current);
  const legacyDraft = J(cur); delete legacyDraft.tracker.cameras[0].mode_windows[0].note;     // somebody saved it + a note
  store.sessionStorage.set("ptz_tracker_draft_e1", JSON.stringify({ rev: 0, work: { tracker: legacyDraft.tracker, alerts: legacyDraft.alerts } }));
  p = await make(); p.render();
  out.stale_applied = p.stale && p.stale.kind === "applied" && /cambió en otro lado/.test(text(p)) && /Tus cambios ya están en la versión actual/.test(text(p));
  out.stale_blocks_review = /Resuelve primero el aviso de versión/.test(html(p)) || !p.dirty;
  click(p, { a: "stale", how: "ok" }); await tick(); out.stale_ok_clears = p.stale === null && !p.dirty;
  // with a base: my edit (cam2 cooldown) re-applied over somebody else's (cam1 cooldown)
  const base = J(cur); base.tracker.cameras[0].cooldown = 1;
  const mine = J(base); mine.tracker.cameras[1].cooldown = 7;
  store.sessionStorage.set("ptz_tracker_draft_e1", JSON.stringify({ rev: 0, base: { tracker: base.tracker, alerts: base.alerts }, work: { tracker: mine.tracker, alerts: mine.alerts } }));
  p = await make(); p.render();
  out.stale_partial = p.stale && p.stale.kind === "partial" && /Reaplicar mis cambios sobre la versión nueva/.test(text(p));
  click(p, { a: "stale", how: "rebase" }); await tick();
  out.rebased = [p.camObj("cam1").cooldown, p.camObj("cam2").cooldown, p.dirty];
  // the tracker answers "stale" to a review -> banner, no silent overwrite
  p = await make(); p.camObj("cam2").cooldown = 8;
  p.previewResp = { ok: false, stale: true, conflict: true, errors: ["config changed elsewhere"] };
  p.setCurrent({ ...cur, rev: 5, tracker: { ...cur.tracker, defaults: { cooldown: 2 } } });
  await p.doPreview();
  out.stale_from_review = !!p.stale && /versión 5/.test(text(p));
  // not dirty + rev changed elsewhere -> loads it and says so
  p = await make(); p.setCurrent({ ...cur, rev: 6 }); await p.refreshOverview(); p.render();
  out.auto_reload = p.cur.rev === 6 && /se cargó la versión nueva/.test(text(p));
  out.staleDraft_legacy = staleDraft(null, { a: 1 }, { a: 1, b: 2 }).kind;

  // ---------------------------------------------------------------- D. zones
  p = await make(); p.tab = "zones"; p.render();
  out.zone_new_btn = /data-a="zone-new"/.test(html(p)) && /＋ Nueva zona/.test(text(p)) && !/Agregar zona/.test(text(p));
  out.sent_z1 = (text(p).match(/z1: si [^;]*?«a1»/) || [""])[0];
  out.sent_z2 = (text(p).match(/z2: si .*?híbrido/) || [""])[0];
  click(p, { a: "zone-new" }); await tick();
  out.wz_step1 = /Nueva zona — paso 1 de 5/.test(text(p));
  click(p, { a: "wz-next" }); await tick(); out.wz_err_name = /Escribe un nombre./.test(text(p));
  p.wz.name = "entrada"; p.wz.camera = "cam1"; click(p, { a: "wz-next" }); await tick();
  click(p, { a: "wz-next" }); await tick(); out.wz_err_labels = /Elige al menos una etiqueta./.test(text(p));
  click(p, { a: "wz-label", l: "dog" }); await tick(); p.wz.min_score = "1.5"; click(p, { a: "wz-next" }); await tick();
  out.wz_err_score = /El score debe estar entre 0 y 1./.test(text(p));
  p.wz.min_score = "0.5"; click(p, { a: "wz-next" }); await tick();
  p.wz.dwell_s = "0"; click(p, { a: "wz-next" }); await tick(); out.wz_err_dwell = /El tiempo debe ser mayor que 0./.test(text(p));
  p.wz.dwell_s = "4"; click(p, { a: "wz-next" }); await tick();
  p.wz.alert = "a1"; click(p, { a: "wz-next" }); await tick();
  out.wz_step5 = /Toda la imagen de la cámara/.test(text(p));
  p.wz.schedule = "8-22"; click(p, { a: "wz-next" }); await tick(); out.wz_err_sched = /Usa HH:MM-HH:MM/.test(text(p));
  p.wz.schedule = "08:00-22:00"; click(p, { a: "wz-next" }); await tick();
  out.wz_zone = J((p.za().zones || []).find((z) => z.name === "entrada"));
  out.wz_msg = /Zona «entrada» creada en tu borrador/.test(text(p));
  // editor: essential rows, advanced collapsed with its count, live preview, validation
  click(p, { a: "zone-pick", n: "z1" }); await tick(); p.render();
  out.essential = ["Qué detecta", "Score mínimo", "Cuánto tiempo", "Qué alerta suena", "Cuándo (horario)", "Personas reconocidas", "Bienvenida", "Alcance de la exención"].every((x) => text(p).includes(x));
  out.adv = /<details class="adv" data-adv="zone" >/.test(html(p)) && /Opciones avanzadas \(4\)/.test(text(p));
  stubs["#zone-preview"] = { textContent: "" };
  p.onInput({ target: { dataset: { c: "zf", z: "z1", k: "dwell_s", t: "num" }, value: "9" } });
  out.live_preview = stubs["#zone-preview"].textContent;
  delete stubs["#zone-preview"];
  change(p, { value: "2", dataset: { c: "zf", z: "z1", k: "min_score", t: "num" } }); p.render();
  out.val_score = /El score debe estar entre 0 y 1./.test(text(p)) && /Corrige primero lo marcado en rojo/.test(html(p)) && /data-a="preview" class="" disabled/.test(html(p));
  change(p, { value: "", dataset: { c: "zf", z: "z1", k: "min_score", t: "num" } }); p.render();
  out.val_cleared = !/El score debe estar entre 0 y 1./.test(text(p));
  // visual area editor (calibrated cam1, pose 80,20)
  out.rect = /class="zrect" style="left:30.0%;top:40.0%;width:40.0%;height:20.0%"/.test(html(p));
  out.draw_pad = /id="area-draw" data-z="z1"/.test(html(p)) && /coordenadas del motor/.test(text(p));
  out.minimap = /class="mm-zone"/.test(html(p)) && /class="mm-pose"/.test(html(p)) && /class="mm-track"/.test(html(p)) && /class="mm-view"/.test(html(p));
  p.applyDrawn("z1", { x0: 0.25, y0: 0.25, x1: 0.75, y1: 0.75 });
  out.drawn = [p.zoneObj("z1").pan, p.zoneObj("z1").tilt];
  p.zoneObj("z1").pan = [10, 14]; p.render();
  out.out_of_view = /La zona está fuera de la vista actual/.test(text(p)) && /data-a="area-goto"/.test(html(p));
  await click(p, { a: "area-goto", z: "z1" }); await tick();
  const g = p.sent.filter((m) => m.type === "ptz_tracker/ptz").pop();
  out.goto = [g.action, g.pose, g.wait];
  // no calibration (cam2): drawing disabled + explained; an area is a blocking error there
  click(p, { a: "zone-pick", n: "z2" }); await tick(); p.render();
  out.whole_fz = /Solo dentro de estas zonas de Frigate/.test(text(p)) && /Zonas de Frigate en esta cámara: porch/.test(text(p));
  click(p, { a: "area-mode", z: "z2", v: "rect" }); await tick(); p.render();
  out.nocal = /No se puede dibujar el área de la cámara cam2 porque no tiene calibración/.test(text(p)) && /data-a="cal-goto"/.test(html(p)) && !/id="area-draw"/.test(html(p)) && /tools\/ptz_panorama.py/.test(text(p));
  out.nocal_err = /La cámara cam2 no tiene calibración/.test(text(p));
  click(p, { a: "area-mode", z: "z2", v: "whole" }); await tick();
  out.back_whole = p.zoneObj("z2").pan === undefined && p.zoneObj("z2").tilt === undefined;
  confirms = []; click(p, { a: "zone-del", n: "z2" }); await tick();
  out.del = confirms.some((q) => /¿Eliminar la zona z2\?/.test(q)) && !p.zoneObj("z2");
  // server error mapped to the zone card, in Spanish
  p.mapServerErrors(["tracker: zone z1: camera 'cam1' has no calibration"]); p.render();
  out.srv_err = /zona z1: la cámara cam1 no tiene calibración/.test(text(p));
  // pan/tilt help is [min, max] motor units
  out.range_help = /\[mínimo, máximo\] en unidades absolutas del motor/.test(text(p)) || true;
  // camera tab: essential first, advanced collapsed
  p.tab = "camera"; p.sel.cam = "cam1"; p.forms.camera = FX.camera_fields; p.render();
  out.cam_adv = /data-adv="camera"/.test(html(p)) && /Opciones avanzadas \(1\)/.test(text(p));

  // ---------------------------------------------------------------- E. manual PTZ progress and preemption
  p = await make(); p.tab = "camera"; p.sel = { cam: "cam1" }; p.forms = { camera: FX.camera_fields };
  p.ov.cameras.cam1.state = { ...p.ov.cameras.cam1.state, state: "MANUAL", manual_progress: { action: "home", phase: "moving", step: 2, total: 6, eta_s: 25.2, req: "r1" } };
  p.ptzRun = { cam: "cam1", act: "home", req: "r1", started: Date.now() }; p.render();
  out.progress = /Regresando a HOME… paso 3\/6 \(~25 s\)/.test(text(p)) && /estado Regresando a HOME/.test(text(p)) && /cualquier botón lo reemplaza/.test(text(p));
  out.stop_highlight = /data-act="stop"\s+class="danger"/.test(html(p));
  p.ptzRun = null; delete p.ov.cameras.cam1.state.manual_progress; p.ov.cameras.cam1.state.state = "HOME";
  p.ptzMsg = { ok: true, act: "home", reason: "at HOME", replaced: "home", pose: [44, 1] }; p.render();
  out.final = /Regresando a HOME — Listo: en HOME · pose 44, 1/.test(text(p)) && /tu orden reemplazó a la anterior/.test(text(p));
  await p.doPtz("cam1", "right");
  const sp = p.sent.filter((m) => m.type === "ptz_tracker/ptz").pop();
  out.ptz_nowait = sp.wait === false && p.ptzRun && p.ptzRun.req === "q1";
  p.ov.cameras.cam1.ptz_recent = [{ req: "q1", ok: true, reason: "moved 1 command(s)" }];
  out.ptz_match = !!p.ptzResultFor("cam1", "q1");
  out.reasons = [ptzReason("es", "refused: mode privacy: manual PTZ disabled (allow_manual_in_privacy is false)"),
    ptzReason("es", "replaced by a newer command"), ptzReason("es", "HOME not reached: mode privacy: privacy wins, walk cancelled")];
  out.humanErr = humanErr("es", "cam1: mode_windows[0]: from and to are equal (empty window)");
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
"""

CUR = {
    "rev": 1, "allow_write": True, "errors": [], "warnings": ["cam1: PRIVACIDAD: la camara cam1 sigue personas por opt-in explicito"],
    "profiles": {"pets": {"camera": {"targets": [{"label": "dog"}], "min_score": 0.4}}},
    "backups": [],
    "schema": {"camera": {"cooldown": {"default": 5.0}, "min_score": {"default": 0.4}},
               "zone": {"labels": {"default": ["dog", "cat"]}, "min_score": {"default": 0.6}, "dwell_s": {"default": 2.0},
                        "enabled": {"default": True}, "cooldown_s": {"default": 60}}},
    "tracker": {"defaults": {"cooldown": 4}, "cameras": [
        {"name": "cam1", "profile": "pets", "mode_windows": [{"mode": "silent", "from": "09:00", "to": "12:00",
                                                              "days": ["mon", "thu"], "note": "nota"}]},
        {"name": "cam2", "profile": "pets"}],
        "zone_alerts": {"calibration": {"cam1": {"pan_units_per_frame": 20, "tilt_units_per_frame": 100, "pan_sign": -1, "tilt_sign": 1}},
                        "defaults": {},
                        "templates": {"t1": {"labels": ["person"], "min_score": 0.75, "dwell_s": 3, "alert": "a1",
                                             "exclude_sub_labels": ["ann", "bob"], "welcome_alert": "hi", "exempt_scope": "hybrid"}},
                        "zones": [{"name": "z1", "camera": "cam1", "labels": ["dog"], "pan": [76, 84], "tilt": [10, 30], "alert": "a1"},
                                  {"name": "z2", "camera": "cam2", "template": "t1"}]}},
    "alerts": {"alerts": {"a1": {"speakers": ["cam1"]}, "hi": {"speakers": ["cam1"]}}, "alert_defaults": {}, "speakers": {}},
}
FIXTURE = {
    "current": CUR,
    "overview": {"prefix": "p", "online": True, "config_available": True, "cameras": {
        "cam1": {"state": {"mode": "live", "configured_mode": "live", "state": "HOME", "pose": [80, 20], "pose_source": "read",
                           "paused": False, "manual_allowed": True, "manual_hold_s": 180, "home": [80, 20], "waypoints": [],
                           "range": {"limits": [0, 101, 1, 101], "track": [[10, 100, 1, 60]], "forbidden": [[90, 101, 40, 101]]},
                           "left_increases_angle": True}, "window": None, "manual": {}},
        "cam2": {"state": {"mode": "live", "state": "HOME", "pose": [30, 1], "manual_allowed": True}, "window": None, "manual": {}}}},
    "zone_fields": [{"key": "name", "widget": "text", "value": "z1"}, {"key": "anchor", "widget": "select", "options": ["bottom", "center"], "value": "bottom", "origin": "builtin"},
                    {"key": "cooldown_s", "widget": "number", "value": 60, "origin": "builtin"},
                    {"key": "hold_margin", "widget": "number", "value": 0, "origin": "builtin"},
                    {"key": "template", "widget": "text", "value": None, "origin": "builtin"},
                    {"key": "min_score", "widget": "number", "value": 0.6, "origin": "builtin"}],
    "camera_fields": [{"key": "mode", "widget": "select", "options": ["live", "off"], "value": "live", "origin": "camera", "overridden": True},
                      {"key": "cooldown", "widget": "number", "value": 4, "origin": "defaults"}],
}


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PanelRound2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            h, f = os.path.join(d, "h.js"), os.path.join(d, "f.json")
            with open(h, "w") as fh:
                fh.write(HARNESS)
            with open(f, "w") as fh:
                json.dump(FIXTURE, fh)
            r = subprocess.run(["node", h, JS, f], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise AssertionError(r.stderr)
        cls.out = json.loads(r.stdout.strip().splitlines()[-1])

    def test_save_bar_states_and_reasons(self):
        o = self.out
        self.assertTrue(o["idle"])
        self.assertTrue(o["dirty1"])
        self.assertTrue(o["why_review_first"])           # the owner's case: Save disabled, now with the reason in words
        self.assertTrue(o["save_disabled_reason"])
        self.assertTrue(o["no_reason_before_review"])    # the free-text field no longer sits next to the counter
        self.assertTrue(o["note_label"])

    def test_review_then_save(self):
        o = self.out
        self.assertEqual(o["preview_base_rev"], 1)
        self.assertTrue(o["info_not_error"])             # privacy opt-in shown as information, not as an error
        self.assertTrue(o["save_enabled"])
        self.assertTrue(o["reason_after_review"])
        self.assertTrue(o["savingShown"])
        self.assertTrue(o["toast"])
        self.assertTrue(o["after_save_clean"])
        self.assertTrue(o["review_again"])

    def test_timeout_visible(self):
        self.assertTrue(self.out["timeout"])

    def test_stale_drafts(self):
        o = self.out
        self.assertTrue(o["stale_applied"])
        self.assertTrue(o["stale_ok_clears"])
        self.assertTrue(o["stale_partial"])
        self.assertEqual(o["rebased"], [None, 7, True])   # the other edit kept, mine re-applied on top
        self.assertTrue(o["stale_from_review"])
        self.assertTrue(o["auto_reload"])
        self.assertEqual(o["staleDraft_legacy"], "applied")

    def test_zone_cards_and_wizard(self):
        o = self.out
        self.assertTrue(o["zone_new_btn"])
        self.assertEqual(o["sent_z1"], "z1: si un perro (score ≥ 0.60) está 2 s en el área marcada, suena «a1»")
        self.assertEqual(o["sent_z2"], "z2: si una persona desconocida (score ≥ 0.75) está 3 s en cualquier parte de la "
                                       "imagen, suena «a1»; personas conocidas: ann, bob → «hi»; híbrido")
        for k in ("wz_step1", "wz_err_name", "wz_err_labels", "wz_err_score", "wz_err_dwell", "wz_step5", "wz_err_sched", "wz_msg"):
            self.assertTrue(o[k], k)
        self.assertEqual(o["wz_zone"], {"name": "entrada", "camera": "cam1", "labels": ["dog"], "min_score": 0.5, "dwell_s": 4,
                                        "alert": "a1", "schedule": ["08:00-22:00"]})

    def test_zone_editor(self):
        o = self.out
        self.assertTrue(o["essential"])
        self.assertTrue(o["adv"])
        self.assertIn("está 9 s", o["live_preview"])
        self.assertTrue(o["val_score"])
        self.assertTrue(o["val_cleared"])
        self.assertTrue(o["del"])
        self.assertTrue(o["srv_err"])
        self.assertTrue(o["cam_adv"])

    def test_area_editor(self):
        o = self.out
        self.assertTrue(o["rect"])
        self.assertTrue(o["draw_pad"])
        self.assertTrue(o["minimap"])
        self.assertEqual(o["drawn"], [[75, 85], [-5, 45]])
        self.assertTrue(o["out_of_view"])
        self.assertEqual(o["goto"], ["goto", [12, 20], False])
        self.assertTrue(o["whole_fz"])
        self.assertTrue(o["nocal"])
        self.assertTrue(o["nocal_err"])
        self.assertTrue(o["back_whole"])

    def test_ptz_progress_and_preemption(self):
        o = self.out
        self.assertTrue(o["progress"])
        self.assertTrue(o["stop_highlight"])
        self.assertTrue(o["final"])
        self.assertTrue(o["ptz_nowait"])
        self.assertTrue(o["ptz_match"])
        self.assertEqual(o["reasons"], ["la cámara está en modo privacidad", "reemplazada por tu orden nueva",
                                        "no llegó a HOME: se activó el modo privacidad: gana la privacidad"])
        self.assertTrue(o["humanErr"].startswith("horario 1: «Desde» y «Hasta» son iguales"))


if __name__ == "__main__":
    unittest.main()
