"""Smoke test of the panel JS in Node with a tiny DOM stub: every tab renders (with and without the config service,
in Spanish and English), the input parser mirrors protocol.parse_field, and the targets editor works: follow toggle,
remove adjustment, add target, live summary, Frigate label warning, calendar preview, human diff. Skipped when node
is not installed."""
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
for (const k of ["localStorage", "sessionStorage"]) {   // Node 25+ may define these; use a plain in-memory stub
  const m = new Map(); try { Object.defineProperty(globalThis, k, { configurable: true, value: {
    getItem: (x) => (m.has(x) ? m.get(x) : null), setItem: (x, v) => m.set(x, String(v)), removeItem: (x) => m.delete(x) } }); } catch (e) {}
}
class Node0 { constructor(){ this.innerHTML = ""; this.l = {}; }
  addEventListener(t, f){ this.l[t] = f; } querySelector(){ return { value: "", checked: false }; } }
globalThis.HTMLElement = class { attachShadow(){ this.shadowRoot = new Node0(); return this.shadowRoot; } };
let Panel; globalThis.customElements = { define(n, c){ Panel = c; } };
let confirms = []; globalThis.confirm = (q) => { confirms.push(q); return true; };
globalThis.setInterval = () => 0; globalThis.clearInterval = () => 0; globalThis.setTimeout = () => 0;
eval(fs.readFileSync(process.argv[2], "utf8") + "\n;globalThis.parseInput = parseInput; globalThis.windowText = windowText; globalThis.backupInfo = backupInfo; globalThis.journalText = journalText;");
const fixture = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const out = {};
const click = (p, ds) => p.onClick({ target: { closest: () => ({ dataset: ds }) } });
const change = (p, el) => p.onChange({ target: { dataset: {}, ...el } });
const html = (p) => p.shadowRoot.innerHTML;
const text = (p) => html(p).replace(/<[^>]+>/g, " ").replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/\s+/g, " ");
async function make(withConfig, language){
  const p = new Panel();
  p.panel = { config: { entry_id: "e1" } };
  p.hass = { language, states: {}, callWS: async (m) => {
    if (m.type === "ptz_tracker/overview") return fixture.overview;
    if (m.type === "ptz_tracker/config") return withConfig ? { ok: true, current: JSON.parse(JSON.stringify(fixture.current)) } : { ok: false, unavailable: true, errors: ["no config"] };
    if (m.type === "ptz_tracker/form") return { ok: true, fields: fixture.fields, warnings: ["w"] };
    if (m.type === "ptz_tracker/frigate_labels") return { available: true, cameras: { cam1: ["dog", "person"] } };
    if (m.type === "ptz_tracker/preview") return { ok: true, diff: { cam1: { cooldown: { old: 4, new: 9 } }, cam9: { _added: true } }, local_diff: [{op: "change", path: "x", old: 1, new: 2}], base_rev: 1, fingerprint: "f" };
    if (m.type === "ptz_tracker/journal") return { items: [{ ts: 1, camera: "cam1", event: "alert_played" }] };
    if (m.type === "ptz_tracker/ptz") { out.ptzSent = m; return { ok: false, reason: "refused: mode privacy" }; }
    return { ok: true };
  } };
  for (let i = 0; i < 4; i++) await new Promise((r) => setImmediate(r));
  return p;
}
async function run(withConfig, language){
  const p = await make(withConfig, language);
  const tabs = ["overview","protocols","calendar","camera","zones","alerts","defaults","backups","journal","raw"];
  for (const t of tabs) {
    p.tab = t; p.sel = { cam: "cam1", zone: "z1", tpl: "t1", alert: "a1" };
    p.forms = { camera: fixture.fields, zone: fixture.fields, zoneWarn: ["w"], alert: fixture.fields };
    p.journal = t === "journal" ? { items: [{ ts: 1, camera: "cam1", event: "zone_hit", zone: "z1", label: "person", score: 0.8 }] } : null;
    p.render();
    out[(withConfig ? "cfg_" : "nocfg_") + language + "_" + t] = html(p).length;
  }
  return p;
}
(async () => {
  await run(false, "es"); await run(false, "en");
  await run(true, "en");
  const p = await run(true, "es");
  // ---- Spanish targets screen: summary, follow toggle, remove adjustment, Frigate warning
  p.tab = "protocols"; p.sel = { cam: "cam1" }; p.render();
  out.es_summary = (text(p).match(/Esta cámara sigue:.*?(?= No sigue| según| con tus)/) || [text(p)])[0];
  out.es_source_saved = /según la configuración guardada/.test(text(p));
  out.es_not = /No sigue: gato/.test(text(p));
  out.es_follow_buttons = /data-a="tov-follow"[^>]*data-l="cat"[^>]*data-v="0"[^>]*aria-pressed="true"/.test(html(p));
  out.es_remove_btn = (html(p).match(/data-a="tov-del"/g) || []).length;
  out.es_no_drop = !/>\s*drop\s*</i.test(html(p)) && !/Drop/.test(html(p));
  out.es_frigate_warn = /Frigate no detecta esta etiqueta en esta cámara/.test(text(p));
  out.es_placeholder = /data-l="dog" data-f="min_score"/.test(html(p)) && /placeholder="0.40"/.test(html(p));
  out.es_help = /sigue al de número MÁS ALTO/.test(text(p));
  click(p, { a: "tov-follow", cam: "cam1", l: "cat", v: "1" }); await null;
  const snap = (o) => JSON.parse(JSON.stringify(o));
  out.after_follow_cat = { ov: snap(p.camObj("cam1").target_overrides), summary: text(p).includes("gato (prioridad 0, score ≥ 0.40)") };
  click(p, { a: "tov-follow", cam: "cam1", l: "dog", v: "0" }); await null;
  out.after_nofollow_dog = p.camObj("cam1").target_overrides.dog === null && /No sigue: perro/.test(text(p));
  click(p, { a: "tov-del", cam: "cam1", l: "person" }); await null;
  out.after_remove_person = { ov: snap(p.camObj("cam1").target_overrides), summary: text(p).includes("persona (prioridad 0, score ≥ 0.70)") };
  change(p, { value: "7", dataset: { c: "tov", cam: "cam1", l: "person", f: "priority" } });
  out.after_set_priority = snap(p.camObj("cam1").target_overrides.person);
  out.draft_saved = !!sessionStorage.getItem("ptz_tracker_draft_e1");
  change(p, { value: "abc", dataset: { c: "tov", cam: "cam1", l: "person", f: "min_score" } });
  out.inline_error = /debe ser un número/.test(text(p));
  // human diff in the save bar before any preview
  out.human_diff = /cam1 · Ajustes de objetivos · persona/.test(text(p)) && /Revisar/.test(text(p));
  // add target from another protocol: enables it
  p.shadowRoot.querySelector = (sel) => ({ value: sel === "#tov-new" ? "car" : "" });
  click(p, { a: "tov-add", cam: "cam1" }); await null;
  out.add_protocol = p.camObj("cam1").profile;
  out.add_confirm = confirms.some((q) => /protocolo «vehicles»/.test(q));
  p.shadowRoot.querySelector = () => ({ value: "", checked: false });
  // calendar preview in plain words
  p.tab = "calendar"; p.render();
  out.cal_text = /Lunes 09:00–12:00: vigilancia silenciosa/.test(text(p));
  click(p, { a: "win-day", cam: "cam1", i: "0", day: "tue" }); await null;
  out.cal_days = p.camObj("cam1").mode_windows[0].days;
  // backups and journal
  p.tab = "backups"; p.render(); out.bk = /Seguimiento y zonas/.test(text(p)) && /guardado desde el panel/.test(text(p));
  p.tab = "journal"; p.journal = { items: [{ ts: Date.UTC(2026, 0, 1) / 1000, camera: "cam1", event: "alert_played", alert: "a1", hit: { zone: "z1", label: "person", score: 0.8 } }] }; p.render();
  out.journal_row = /Sonó la alerta «a1»/.test(text(p));
  // ---- English
  sessionStorage.removeItem("ptz_tracker_draft_e1");
  const e = await make(true, "en"); e.tab = "protocols"; e.sel = { cam: "cam1" }; e.render();
  out.en_summary = /This camera follows: dog \(priority 0, score ≥ 0.40\), person \(priority 5, score ≥ 0.70\)/.test(text(e));
  out.en_remove = /Remove adjustment/.test(text(e)) && /Follow/.test(text(e));
  click(e, { a: "lang" }); await null; out.toggle_to_es = /Esta cámara sigue/.test(text(e));
  // ---- manual PTZ pad (camera tab)
  p.tab = "camera"; p.sel = { cam: "cam1" }; p.forms = { camera: fixture.fields }; p.render();
  out.pad = /data-act="left"/.test(html(p)) && /Control manual \(PTZ\)/.test(text(p));
  out.padEnabled = !/data-act="left" disabled/.test(html(p));
  p.shadowRoot.querySelector = (sel) => ({ value: sel === "#ptz-step" ? "4" : "" });
  await p.doPtz("cam1", "left"); p.render(); out.ptzMsg = /No se pudo: la cámara está en modo privacidad/.test(text(p));
  p.ov.cameras.cam1.state = { ...p.ov.cameras.cam1.state, manual_allowed: false, manual_refusal: "mode privacy" };
  p.render(); out.padDisabled = /data-act="left" disabled/.test(html(p)) && /mode privacy/.test(html(p));
  p.ov.cameras.cam1.state = { ...p.ov.cameras.cam1.state, manual_allowed: true };
  // ---- review + save enabled
  p.fieldErr = {}; p.camObj("cam1").cooldown = 9; out.dirty = p.dirty; await p.doPreview(); p.render();
  out.effDiff = /cam1 · Espera entre movimientos \(s\): 4 → 9/.test(text(p)) && /cam9: cámara agregada/.test(text(p));
  out.saveEnabled = /data-a="save" class="primary"\s+title/.test(html(p));
  // ---- overview card
  p.tab = "overview"; p.render(); out.ov_card = /Normal/.test(text(p)) && /En reposo \(HOME\)/.test(text(p)) && /Pausar/.test(text(p));
  out.parse = [parseInput("pose", "1, 2"), parseInput("time_list", "10:00-22:00"), parseInput("integer", "4"), parseInput("json", "{\"a\":1}")];
  try { parseInput("time_list", "9-10"); out.bad = false; } catch (er) { out.bad = true; }
  out.win_en = windowText("en", { mode: "silent", from: "22:00", to: "06:00", days: ["sat", "sun"] });
  out.bkinfo = backupInfo("alerts.json.bak-20261215-142253-pre-manual-ptz").origin;
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
"""

FIXTURE = {
    "overview": {"prefix": "p", "online": True, "config_available": True, "rev": 1,
                 "cameras": {"cam1": {"state": {"mode": "live", "configured_mode": "live", "override": None,
                                                "state": "HOME", "pose": [1, 2], "paused": False, "pause_reason": None,
                                                "manual_allowed": True, "manual_refusal": None, "manual_until": None,
                                                "manual_hold_s": 180, "waypoints": [{"name": "w1", "pose": [3, 4]}]},
                                      "window": None}}},
    "current": {"rev": 1,
                "profiles": {"pets": {"description": "pets", "camera": {
                    "targets": [{"label": "dog", "priority": 0}, {"label": "cat", "priority": 0}], "min_score": 0.4}},
                    "people": {"camera": {"targets": [{"label": "person", "priority": 0, "min_score": 0.7}],
                                          "person_policy": "follow", "min_score": 0.7}},
                    "vehicles": {"camera": {"targets": [{"label": "car"}], "min_score": 0.6}}},
                "backups": [{"name": "b1", "ts": "t", "reason": "r"}, "b2", "tracker.json.bak-20260101-120000-panel"],
                "schema": {"camera": {"cooldown": {"default": 5.0, "description": "s"}, "min_score": {"default": 0.4}},
                           "zone": {"dwell_s": {"default": 2.0}}},
                "tracker": {"defaults": {"cooldown": 4}, "cameras": [
                    {"name": "cam1", "profile": ["pets", "people"], "allow_person_tracking": True,
                     "target_overrides": {"cat": None, "person": {"priority": 5}},
                     "mode_windows": [{"mode": "silent", "from": "09:00", "to": "12:00", "days": ["mon"]}]}],
                            "zone_alerts": {"zones": [{"name": "z1", "camera": "cam1"}], "templates": {"t1": {"dwell_s": 3}},
                                            "defaults": {}}},
                "alerts": {"alerts": {"a1": {"speakers": ["cam1"], "schedule": ["10:00-22:00"]}},
                           "alert_defaults": {"clip": {"pre_s": 10}},
                           "speakers": {"cam1": {"codec": "opus"}}}},
    "fields": [{"key": "cooldown", "widget": "number", "value": 9, "origin": "camera", "overridden": True,
                "inherited": 4, "inherited_origin": "defaults"},
               {"key": "privacy_pose", "widget": "pose", "value": None, "origin": "builtin"},
               {"key": "exempt_scope", "widget": "select", "options": ["zone", "hybrid", "person"], "value": "person"},
               {"key": "geofence", "widget": "json", "value": {"track": []}, "origin": "camera", "overridden": True}],
}


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PanelJsTest(unittest.TestCase):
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

    def test_all_tabs_render_es_en(self):
        keys = [k for k in self.out if k.startswith(("cfg_", "nocfg_"))]
        self.assertEqual(len(keys), 40)
        for k in keys:
            self.assertGreater(self.out[k], 300, k)

    def test_summary_and_follow_toggle(self):
        o = self.out
        self.assertEqual(o["es_summary"],
                         "Esta cámara sigue: perro (prioridad 0, score ≥ 0.40), persona (prioridad 5, score ≥ 0.70)")
        self.assertTrue(o["es_not"])
        self.assertTrue(o["es_source_saved"])
        self.assertTrue(o["es_follow_buttons"])
        self.assertTrue(o["es_no_drop"])
        self.assertTrue(o["es_help"])
        self.assertTrue(o["es_placeholder"])
        # Seguir: Sí on a dropped label removes the null override (back to inherited)
        self.assertEqual(o["after_follow_cat"]["ov"], {"person": {"priority": 5}})
        self.assertTrue(o["after_follow_cat"]["summary"])
        self.assertTrue(o["after_nofollow_dog"])

    def test_remove_adjustment(self):
        o = self.out
        self.assertEqual(o["es_remove_btn"], 2)          # cat (null) and person (priority 5)
        self.assertEqual(o["after_remove_person"]["ov"], {"dog": None})
        self.assertTrue(o["after_remove_person"]["summary"])
        self.assertEqual(o["after_set_priority"], {"priority": 7})
        self.assertTrue(o["inline_error"])
        self.assertTrue(o["draft_saved"])     # unsaved work survives leaving the panel

    def test_frigate_warning_and_add(self):
        self.assertTrue(self.out["es_frigate_warn"])
        self.assertEqual(self.out["add_protocol"], ["pets", "people", "vehicles"])
        self.assertTrue(self.out["add_confirm"])

    def test_i18n_en(self):
        self.assertTrue(self.out["en_summary"])
        self.assertTrue(self.out["en_remove"])
        self.assertTrue(self.out["toggle_to_es"])
        self.assertEqual(self.out["win_en"], "Saturday, Sunday 22:00–06:00 (ends the next day): Silent surveillance")

    def test_calendar_backups_journal(self):
        self.assertTrue(self.out["cal_text"])
        self.assertEqual(self.out["cal_days"], ["mon", "tue"])
        self.assertTrue(self.out["bk"])
        self.assertEqual(self.out["bkinfo"], "pre-manual-ptz")
        self.assertTrue(self.out["journal_row"])

    def test_review_save_and_diff(self):
        o = self.out
        self.assertTrue(o["human_diff"])
        self.assertTrue(o["dirty"])
        self.assertTrue(o["saveEnabled"])
        self.assertTrue(o["effDiff"])
        self.assertTrue(o["ov_card"])

    def test_parser(self):
        self.assertEqual(self.out["parse"], [[1, 2], ["10:00-22:00"], 4, {"a": 1}])
        self.assertTrue(self.out["bad"])

    def test_ptz_pad(self):
        o = self.out
        self.assertTrue(o["pad"] and o["padEnabled"] and o["padDisabled"] and o["ptzMsg"])
        self.assertEqual((o["ptzSent"]["action"], o["ptzSent"]["step"], o["ptzSent"]["camera"]), ("left", 4, "cam1"))


if __name__ == "__main__":
    unittest.main()
