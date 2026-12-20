"""JSON guidance and the real editors of the Alerts tab (Node render tests, skipped without node).

* The steps / speakers / notify / clip / names editors write the exact alerts.json shape the alert player accepts: the
  value produced by clicking through the panel is fed to the tracker's own validation (`config_service.validate`, the
  code path behind `config/set` dry runs) and to `alert_player.render`.
* Live validation names the offending key; the Review button is blocked with a reason.
* Every disabled control says why; Spanish and English both render without raw i18n keys.
"""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
JS = os.path.join(ROOT, "custom_components", "ptz_tracker", "frontend", "ptz-tracker-panel.js")

HARNESS = r"""
const fs = require("fs");
for (const k of ["localStorage", "sessionStorage"]) {
  const m = new Map(); try { Object.defineProperty(globalThis, k, { configurable: true, value: {
    getItem: (x) => (m.has(x) ? m.get(x) : null), setItem: (x, v) => m.set(x, String(v)), removeItem: (x) => m.delete(x) } }); } catch (e) {}
}
const stubs = {};
class Node0 { constructor(){ this.innerHTML = ""; this.l = {}; }
  addEventListener(t, f){ this.l[t] = f; } querySelector(s){ return stubs[s] || null; } }
globalThis.HTMLElement = class { attachShadow(){ this.shadowRoot = new Node0(); return this.shadowRoot; } };
let Panel; globalThis.customElements = { define(n, c){ Panel = c; } };
globalThis.confirm = () => true;
globalThis.setInterval = () => 0; globalThis.clearInterval = () => 0; globalThis.setTimeout = () => 0;
eval(fs.readFileSync(process.argv[2], "utf8") + "\n;Object.assign(globalThis, { fmtIssue, notesParse, notesText, stepIssues, stepSummary, stepsSummary, beepCount, checkJsonText, allAlertIssues, I18N, STEP_TYPES, STEP_CAT, stepExample });");
const FX = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const out = {};
const J = (o) => JSON.parse(JSON.stringify(o));
const click = (p, ds) => p.onClick({ target: { closest: () => ({ dataset: ds }) } });
const change = (p, el) => p.onChange({ target: { dataset: {}, ...el } });
const html = (p) => p.shadowRoot.innerHTML;
const text = (p) => html(p).replace(/<style>[^]*?<\/style>/g, " ").replace(/<[^>]+>/g, " ").replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/\s+/g, " ");
const tick = async () => { for (let i = 0; i < 6; i++) await new Promise((r) => setImmediate(r)); };
async function make(lang, cur) {
  const p = new Panel(); p.panel = { config: { entry_id: "e1" } };
  p.hass = { language: lang || "es", states: {}, callWS: async (m) => {
    if (m.type === "ptz_tracker/overview") return J(FX.overview);
    if (m.type === "ptz_tracker/config") return { ok: true, current: J(cur || FX.current) };
    if (m.type === "ptz_tracker/form") return { ok: true, fields: m.kind === "alert" ? FX.alert_fields : [], warnings: [] };
    if (m.type === "ptz_tracker/frigate_labels") return { available: false };
    return { ok: true };
  } };
  await tick(); return p;
}
const setIn = (sel, value) => { stubs[sel] = { value }; };
const stf = (p, n, i, k, value) => change(p, { value, dataset: { c: "stf", n, i: String(i), k } });
const noKeys = (t) => !/\b(?:st|kl|kd|g_e|g|sum|sp|ob|nm|al_e|rk|raw|calz|ex)_[a-z_]+\b/.test(t);

(async () => {
  // ---------------------------------------------------------------- A. click through the editors (Spanish)
  let p = await make("es");
  p.tab = "alerts"; p.render(); await tick();
  // speakers: add cam1 (Opus preset) and cam2 (Xiaomi preset)
  setIn("#spk-new", "cam1"); setIn("#spk-preset", "opus_48k"); click(p, { a: "spk-add" });
  setIn("#spk-new", "cam2"); setIn("#spk-preset", "pcma_16k"); click(p, { a: "spk-add" });
  change(p, { value: "16000", dataset: { c: "spf", cam: "cam2", k: "rate" } });
  out.speakers_after_add = J(p.work.alerts.speakers);
  setIn("#spk-new", "cam1"); click(p, { a: "spk-add" }); out.dup_err = p.err;
  setIn("#spk-new", ""); click(p, { a: "spk-add" }); out.empty_err = p.err;
  // alert + steps
  setIn("#alert-new", "a1"); click(p, { a: "alert-add" }); await tick();
  stubs["#in-alert_a1-speakers"] = { value: "cam1, cam2", type: "text" };
  click(p, { a: "set", ctx: "alert:a1", key: "speakers", w: "string_list", id: "alert_a1-speakers" });
  for (const t of ["beeps", "pause", "tts", "siren", "tone", "melody"]) { setIn("#st-new-a1", t); click(p, { a: "st-add", n: "a1" }); }
  out.steps_added = p.work.alerts.alerts.a1.steps.map((s) => s.type);
  stf(p, "a1", 0, "seconds", "0.9"); stf(p, "a1", 0, "freq", "1500");
  stf(p, "a1", 2, "text", "Hola {name}, bienvenido a {{casa}}"); stf(p, "a1", 2, "text_anon", "Hola, bienvenido");
  stf(p, "a1", 5, "notes", "880:0.2, 0:0.1, 1175:0.4");
  stf(p, "a1", 1, "seconds", "0,25");   // decimal comma
  click(p, { a: "st-up", n: "a1", i: "2" });      // tts before pause
  click(p, { a: "st-down", n: "a1", i: "0" });
  click(p, { a: "st-del", n: "a1", i: "4" });    // drop the tone
  out.steps_final = J(p.work.alerts.alerts.a1.steps);
  out.summary_es = text(p).match(/Resumen: ([^]*?) Sin contar/)?.[1] || "";
  // notify / clip / names
  change(p, { value: "custom", dataset: { c: "obmode", ctx: "alert:a1", key: "notify" } });
  change(p, { value: "notifier1", dataset: { c: "obf", ctx: "alert:a1", key: "notify", k: "to" } });
  change(p, { value: "90", dataset: { c: "obf", ctx: "alert:a1", key: "notify", k: "min_gap_s" } });
  change(p, { value: "Alerta", dataset: { c: "obf", ctx: "alert:a1", key: "notify", k: "title" } });
  change(p, { value: "custom", dataset: { c: "obmode", ctx: "alert:a1", key: "clip" } });
  change(p, { value: "12", dataset: { c: "obf", ctx: "alert:a1", key: "clip", k: "pre_s" } });
  change(p, { value: "4", dataset: { c: "obf", ctx: "alert:a1", key: "clip", k: "retries" } });
  setIn("#nm-k-a1", "person1"); setIn("#nm-v-a1", "Persona 1"); click(p, { a: "nm-add", n: "a1" });
  out.notify = J(p.work.alerts.alerts.a1.notify); out.clip = J(p.work.alerts.alerts.a1.clip); out.names = J(p.work.alerts.alerts.a1.names);
  p.work.alerts.notifiers = { notifier1: { type: "evolution", url_env: "NOTIFY_EVOLUTION_URL", token_env: "NOTIFY_EVOLUTION_TOKEN", instance_env: "NOTIFY_EVOLUTION_INSTANCE", to_env: "NOTIFY_TO" } };
  out.alerts_final = J(p.work.alerts);
  p.render();
  out.es_text = text(p); out.es_html = html(p);
  out.es_leak = noKeys(out.es_text);
  out.guide_tts = /\{name\}/.test(out.es_text) && /text_anon/.test(out.es_text);
  out.blocked_why = "";
  // each added override can be removed again
  click(p, { a: "g-obdef", ctx: "alert:a1", key: "notify" }); click(p, { a: "g-obdef", ctx: "alert:a1", key: "clip" });
  click(p, { a: "nm-clear", n: "a1" });
  out.after_remove = J(p.work.alerts.alerts.a1);
  setIn("#spk-new", ""); click(p, { a: "spk-del", cam: "cam1" }); out.del_used_kept = "cam1" in p.work.alerts.speakers;   // used by a1: refused
  p.render(); out.del_disabled_reason = /data-a="spk-del" data-cam="cam1" disabled title="No se puede quitar: la usan las alertas a1/.test(html(p));
  // ---------------------------------------------------------------- B. live validation names the key and blocks Review
  p = await make("es"); p.tab = "alerts"; p.render(); await tick();
  setIn("#alert-new", "b1"); click(p, { a: "alert-add" }); await tick();
  setIn("#st-new-b1", "beeps"); click(p, { a: "st-add", n: "b1" }); setIn("#st-new-b1", "tts"); click(p, { a: "st-add", n: "b1" });
  stf(p, "b1", 0, "seconds", "999");
  stf(p, "b1", 0, "freq", "abc");
  stf(p, "b1", 1, "text", "Hola {nombre");
  const ce = p.clientErrors().map((x) => `${x.where} | ${x.text}`);
  out.ce = ce;
  p.render(); out.b_text = text(p); out.b_html = html(p);
  out.review_blocked = /data-a="preview"[^>]*disabled/.test(out.b_html);
  out.b_leak = noKeys(out.b_text);
  p.work.alerts.alerts.b1.notify = { to: ["x"], min_gapp_s: 5, retries: 0 };
  out.notify_issues = allAlertIssues(p.work.alerts).filter((x) => x.where === "alert:b1").map((x) => `${x.path}:${x.key}`);
  // ---------------------------------------------------------------- C. unit helpers
  out.fmt = [fmtIssue("Hola {name}"), fmtIssue("{{x}}"), fmtIssue("{x"), fmtIssue("a}"), fmtIssue("{0}"), fmtIssue("{foo} {name}")].map((x) => `${x.bad}:${x.unknown.join("+")}`);
  out.notes = [notesParse("880:0.2, 0:0.1"), notesParse("")];
  out.notes_bad = (() => { try { notesParse("la:si"); return null; } catch (e) { return e.key; } })();
  out.beeps = [beepCount({ seconds: 1.2, on: 0.15, off: 0.15 }), beepCount({ seconds: 0.6 }), beepCount({ seconds: 0.15 })];
  out.sum_es = stepsSummary("es", [{ type: "beeps", seconds: 0.6, freq: 1200 }, { type: "tts", text: "Hola" }]);
  out.sum_en = stepsSummary("en", [{ type: "beeps", seconds: 0.6, freq: 1200 }, { type: "tts", text: "Hola" }]);
  out.json_check = [checkJsonText("calibration", '{"cam1": {"pan_units_per_frame": 20, "tilt_units_per_frame": 100, "pan_sing": -1}}').issues.map((x) => `${x.path}:${x.key}`),
    checkJsonText("calibration", '{"cam1": {"pan_units_per_frame": 20}').issues.map((x) => x.key),
    checkJsonText("calibration", '{"cam1": {"pan_units_per_frame": 20, "tilt_units_per_frame": 100, "tilt_sign": 2}}').issues.map((x) => `${x.path}:${x.key}`),
    checkJsonText("speakers", '{"cam1": {"codec": "opus", "rate": 10}}').issues.map((x) => `${x.path}:${x.key}`),
    checkJsonText("waypoints", '{"a": 1}', "list").issues.map((x) => x.key),
    checkJsonText("calibration", '{"cam1": {"pan_units_per_frame": 20}}').issues.map((x) => `${x.path}:${x.key}`)];
  // ---------------------------------------------------------------- D. disabled controls always say why; both languages; no raw keys
  out.disabled_without_title = [];
  out.leaks = [];
  for (const lang of ["es", "en"]) {
    const q = await make(lang);
    q.work.alerts = J(out.alerts_final);
    for (const tab of ["alerts", "zones", "raw", "defaults", "camera"]) {
      q.tab = tab; q.sel = { cam: "cam1", zone: "z1", alert: "a1", tpl: "t1" };
      q.forms = { camera: [], zone: [], alert: FX.alert_fields };
      q.render();
      const h = html(q);
      for (const m of h.matchAll(/<(button|input|select|textarea)\b[^>]*\sdisabled(?=[\s>=])[^>]*>/g)) if (!/\stitle="[^"]+"/.test(m[0])) out.disabled_without_title.push(`${lang}:${tab}:${m[0].slice(0, 90)}`);
      if (!noKeys(text(q))) out.leaks.push(`${lang}:${tab}:${(text(q).match(/\b(?:st|kl|kd|g_e|g|sum|sp|ob|nm|al_e|rk|raw|calz|ex)_[a-z_]+\b/) || [])[0]}`);
    }
    q.tab = "alerts"; q.sel = { alert: "a1" }; q.forms = { alert: FX.alert_fields }; q.render();
    out[`${lang}_alert_text`] = text(q);
    q.tab = "raw"; q.render(); out[`${lang}_raw_text`] = text(q);
    q.tab = "zones"; q.sel = {}; q.advOpen.zones_all = true; q.render(); out[`${lang}_zones_text`] = text(q); out[`${lang}_zones_html`] = html(q);
  }
  // raw tab live validation
  p = await make("es"); p.tab = "raw"; p.render();
  stubs["#rv-alerts"] = { innerHTML: "" };
  p.onInput({ target: { dataset: { raw: "alerts" }, value: '{"alerts": {"a1": {"steps": [{"type": "beeps", "seconds": 0.01}], "bogus": 1}}, "speakerz": {}}' } });
  out.raw_live = stubs["#rv-alerts"].innerHTML.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  p.onInput({ target: { dataset: { raw: "alerts" }, value: '{"alerts": {' } });
  out.raw_live_bad = stubs["#rv-alerts"].innerHTML.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  // calibration text area: live check + insert example
  p = await make("es"); p.tab = "zones"; p.advOpen.zones_all = true; p.advOpen.cal = true; p.render();
  stubs["#gv-zcal-calibration"] = { innerHTML: "" };
  p.onInput({ target: { dataset: { g: "calibration", gid: "zcal-calibration", ge: "object" }, value: '{"cam1": {"pan_units_per_frame": 20, "tilt_units_per_frame": 100, "pan_sing": -1}}' } });
  out.cal_live = stubs["#gv-zcal-calibration"].innerHTML.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  stubs["#in-zcal-calibration"] = { value: "", dataset: { g: "calibration", gid: "zcal-calibration", ge: "object" } };
  click(p, { a: "g-ins", id: "zcal-calibration", ex: '{"cam1": {"pan_units_per_frame": 21.5}}' });
  out.cal_inserted = stubs["#in-zcal-calibration"].value;
  console.log(JSON.stringify(out));
})();
"""

FIXTURE = {
    "current": {
        "rev": 1, "allow_write": True, "errors": [], "warnings": [], "profiles": {}, "backups": [],
        "schema": {"camera": {}, "zone": {}, "alert": {
            "cooldown_s": {"default": 60, "description": "minimum seconds between two plays of this alert"},
            "speakers": {"default": [], "description": "cameras whose speaker plays this alert (keys of `speakers`)"}}},
        "tracker": {"cameras": [{"name": "cam1"}, {"name": "cam2"}],
                    "zone_alerts": {"zones": [{"name": "z1", "camera": "cam2", "labels": ["dog"], "pan": [10, 20], "tilt": [1, 5]}],
                                    "templates": {"t1": {"dwell_s": 3}}}},
        "alerts": {"alerts": {}, "speakers": {}},
    },
    "overview": {"prefix": "p", "online": True, "config_available": True,
                 "cameras": {"cam1": {"state": {"mode": "live", "state": "HOME", "pose": [80, 20]}, "window": None, "manual": {}},
                             "cam2": {"state": {"mode": "live", "state": "HOME", "pose": [30, 1]}, "window": None, "manual": {}}}},
    "alert_fields": [
        {"key": "speakers", "widget": "string_list", "value": ["cam1", "cam2"], "origin": "alert", "description": "cameras whose speaker plays this alert"},
        {"key": "cooldown_s", "widget": "number", "value": 60, "origin": "builtin", "description": "minimum seconds between two plays of this alert"}],
}

TRACKER = os.path.join(ROOT, "tracker")


def _tracker_modules():
    sys.path.insert(0, TRACKER)
    try:
        import alert_player  # noqa: WPS433
        import config_service  # noqa: WPS433
    finally:
        sys.path.remove(TRACKER)
    return alert_player, config_service


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PanelGuidanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            h, f = os.path.join(d, "h.js"), os.path.join(d, "f.json")
            with open(h, "w") as fh:
                fh.write(HARNESS)
            with open(f, "w") as fh:
                json.dump(FIXTURE, fh)
            r = subprocess.run(["node", h, JS, f], capture_output=True, text=True, timeout=90)
        if r.returncode != 0:
            raise AssertionError(r.stderr)
        cls.out = json.loads(r.stdout.strip().splitlines()[-1])

    # ---------------------------------------------------------------- serialisation round trip -> tracker
    def test_steps_editor_shape(self):
        steps = self.out["steps_final"]
        self.assertEqual([s["type"] for s in steps], ["tts", "beeps", "pause", "siren", "melody"])
        beeps = steps[1]
        self.assertEqual((beeps["freq"], beeps["seconds"]), (1500, 0.9))
        self.assertEqual(steps[0]["text"], "Hola {name}, bienvenido a {{casa}}")
        self.assertEqual(steps[0]["text_anon"], "Hola, bienvenido")
        self.assertEqual(steps[2]["seconds"], 0.25)                        # decimal comma accepted
        self.assertEqual(steps[4]["notes"], [[880, 0.2], [0, 0.1], [1175, 0.4]])

    def test_editor_output_passes_tracker_validation_and_renders(self):
        alert_player, config_service = _tracker_modules()
        acfg = copy.deepcopy(self.out["alerts_final"])
        tcfg = {"cameras": [{"name": "cam1"}, {"name": "cam2"}]}
        errors, warnings, _ = config_service.validate(tcfg, acfg, {})
        self.assertEqual(errors, [], errors)
        player = alert_player.Player(copy.deepcopy(acfg))          # the same constructor the alert player runs
        a = player.cfg["alerts"]["a1"]
        orig = alert_player.synth
        alert_player.synth = lambda text, cfg: ([0.0] * 1600, 16000)   # no TTS server in tests
        try:
            wav = alert_player.render(a, player.cfg["speakers"]["cam2"], {}, {"name": "Persona 1"})
        finally:
            alert_player.synth = orig
        self.assertGreater(len(wav), 1000)
        # {{casa}} stays a literal brace pair for str.format_map; the panel's check agrees
        self.assertEqual(a["steps"][0]["text"].format_map({"name": "x"}), "Hola x, bienvenido a {casa}")

    def test_speaker_editor(self):
        sp = self.out["speakers_after_add"]
        self.assertEqual(sp["cam1"], {"codec": "opus", "rate": 48000})
        self.assertEqual(sp["cam2"], {"codec": "pcma", "rate": 16000, "header_rate": 8000, "input": "speaker2x"})
        self.assertIn("ya existe", self.out["dup_err"])
        self.assertIn("nombre de la cámara", self.out["empty_err"])
        self.assertTrue(self.out["del_used_kept"])                      # in use: the editor refuses to remove it
        self.assertTrue(self.out["del_disabled_reason"])
        alert_player, config_service = _tracker_modules()
        bad = copy.deepcopy(self.out["alerts_final"])
        del bad["speakers"]["cam1"]                                     # what removing a used speaker would produce
        errors, _, _ = config_service.validate({"cameras": [{"name": "cam1"}, {"name": "cam2"}]}, bad, {})
        self.assertTrue(errors, "the tracker itself rejects an alert whose speaker is missing")

    def test_notify_clip_names_forms_and_removal(self):
        self.assertEqual(self.out["notify"], {"to": ["notifier1"], "min_gap_s": 90, "title": "Alerta"})
        self.assertEqual(self.out["clip"], {"pre_s": 12, "retries": 4})
        self.assertEqual(self.out["names"], {"person1": "Persona 1"})
        self.assertNotIn("notify", self.out["after_remove"])            # every override can go back to inherited
        self.assertNotIn("clip", self.out["after_remove"])
        self.assertNotIn("names", self.out["after_remove"])

    # ---------------------------------------------------------------- live validation
    def test_live_validation_names_the_key(self):
        ce = " ".join(self.out["ce"])
        self.assertIn("seconds", ce)
        self.assertIn("{name}", self.out["b_text"])                     # brace hint
        self.assertTrue(any("Llaves mal cerradas" in x for x in self.out["ce"]))
        self.assertIn("freq", self.out["b_text"])                       # non numeric text names the field
        self.assertTrue(self.out["review_blocked"])
        self.assertIn("notify.min_gapp_s:g_e_unknown", self.out["notify_issues"])
        self.assertIn("notify.retries:g_e_range", self.out["notify_issues"])
        self.assertIn("bogus", self.out["raw_live"])
        self.assertIn("speakerz", self.out["raw_live"])
        self.assertIn("seconds", self.out["raw_live"])
        self.assertIn("JSON inválido", self.out["raw_live_bad"])
        self.assertIn("pan_sing", self.out["cal_live"])
        self.assertIn("tilt_units_per_frame", self.out["cal_live"])    # missing required key is named
        self.assertIn("cam1.pan_sing:g_e_unknown", self.out["json_check"][0])
        self.assertIn("cam1.tilt_units_per_frame:g_e_req", self.out["json_check"][5])
        self.assertEqual(self.out["json_check"][1], ["err_json"])
        self.assertIn("cam1.tilt_sign:g_e_sign", self.out["json_check"][2])
        self.assertIn("cam1.rate:g_e_range", self.out["json_check"][3])
        self.assertEqual(self.out["json_check"][4], ["g_e_type"])
        self.assertEqual(self.out["cal_inserted"], '{"cam1": {"pan_units_per_frame": 21.5}}')

    def test_helpers(self):
        self.assertEqual(self.out["fmt"], ["false:", "false:", "true:", "true:", "true:", "false:foo"])
        self.assertEqual(self.out["notes"], [[[880, 0.2], [0, 0.1]], None])
        self.assertEqual(self.out["notes_bad"], "st_e_notes_fmt")
        self.assertEqual(self.out["beeps"], [4, 2, 1])
        self.assertEqual(self.out["sum_es"], "2 pitidos (1200 Hz), luego dice «Hola»")
        self.assertEqual(self.out["sum_en"], "2 beeps (1200 Hz), then says “Hola”")
        self.assertIn("Resumen", self.out["es_text"])
        self.assertTrue(self.out["summary_es"].startswith("dice «Hola {name}"), self.out["summary_es"])

    # ---------------------------------------------------------------- UI contract
    def test_guidance_texts_and_no_raw_keys(self):
        self.assertTrue(self.out["guide_tts"])
        for lang in ("es", "en"):
            t = self.out[f"{lang}_alert_text"]
            for w in (("Agregar paso", "Insertar ejemplo", "Restaurar valor por defecto", "Significado", "Formato y valores permitidos")
                      if lang == "es" else ("Add step", "Insert example", "Restore default", "Meaning", "Format and allowed values")):
                self.assertIn(w, t, f"{lang}: {w}")
            self.assertIn("text_anon", t)
            self.assertIn("{name}", t)
        self.assertEqual(self.out["leaks"], [], "i18n keys leaked into the UI")
        self.assertTrue(self.out["es_leak"])
        self.assertTrue(self.out["b_leak"])
        self.assertNotIn("usa «JSON avanzado»", self.out["es_alert_text"])
        self.assertNotIn("in “Advanced JSON”", self.out["en_alert_text"])

    def test_every_disabled_control_states_why(self):
        self.assertEqual(self.out["disabled_without_title"], [])
        self.assertIn("Ya es el primer paso", self.out["es_html"])

    def test_raw_tab_and_calibration_guidance(self):
        for lang, w in (("es", "Qué claves existen en cada archivo"), ("en", "Which keys each file has")):
            self.assertIn(w, self.out[f"{lang}_raw_text"])
        self.assertIn("silent_notify", self.out["es_raw_text"])
        zt = self.out["es_zones_text"]
        self.assertIn("Calibración por cámara", zt)
        self.assertIn("pan_units_per_frame", zt)
        self.assertIn("tools/ptz_panorama.py", zt)
        self.assertIn("Insertar ejemplo", zt)
        self.assertIn("Restore default", self.out["en_zones_text"])

    def test_no_real_site_data_in_examples(self):
        import re
        with open(JS, encoding="utf-8") as f:
            src = f.read()
        self.assertEqual(re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", src), [])


if __name__ == "__main__":
    unittest.main()
