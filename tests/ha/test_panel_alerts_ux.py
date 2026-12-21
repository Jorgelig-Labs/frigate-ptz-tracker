"""Alerts tab UX (Node render tests, skipped without node).

* The time-window editor serialises to the exact `schedule` strings the alert player parses (`window_ok`) and the
  result passes `config_service.validate` (the code path behind `config/set` dry runs).
* Speaker checkboxes map to the `speakers` list of the alert; overrides can be removed again.
* Every disabled control states why; every new string (`au_*`) exists in ES and EN; nothing new is hard-coded.
"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
JS = os.path.join(ROOT, "custom_components", "ptz_tracker", "frontend", "ptz-tracker-panel.js")
TRACKER = os.path.join(ROOT, "tracker")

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
eval(fs.readFileSync(process.argv[2], "utf8") + "\n;Object.assign(globalThis, { schedRows, schedSerialize, schedWraps, schedMode, alertIssues, I18N });");
const FX = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const out = {};
const J = (o) => JSON.parse(JSON.stringify(o));
const click = (p, ds) => p.onClick({ target: { closest: () => ({ dataset: ds }) } });
const change = (p, el) => p.onChange({ target: { dataset: {}, ...el } });
const html = (p) => p.shadowRoot.innerHTML;
const text = (p) => html(p).replace(/<style>[^]*?<\/style>/g, " ").replace(/<[^>]+>/g, " ").replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/\s+/g, " ");
const tick = async () => { for (let i = 0; i < 6; i++) await new Promise((r) => setImmediate(r)); };
async function make(lang) {
  const p = new Panel(); p.panel = { config: { entry_id: "e1" } };
  p.hass = { language: lang || "es", states: {}, callWS: async (m) => {
    if (m.type === "ptz_tracker/overview") return J(FX.overview);
    if (m.type === "ptz_tracker/config") return { ok: true, current: J(FX.current) };
    if (m.type === "ptz_tracker/form") return { ok: true, fields: [], warnings: [] };
    if (m.type === "ptz_tracker/frigate_labels") return { available: false };
    return { ok: true };
  } };
  await tick(); return p;
}
const al = (p, n) => p.work.alerts.alerts[n];
const pick = (p, n) => { click(p, { a: "alert-pick", n }); };

(async () => {
  // ---- helpers: round trip of the schedule model
  const samples = [["08:00-22:00"], ["22:00-06:00", "12:00-13:30"], [], ["00:00-24:00"], ["junk"]];
  out.round = samples.map((l) => [l, schedSerialize(schedRows(l))]);
  out.rows = schedRows(["22:00-06:00", "00:00-24:00"]);
  out.wraps = [schedWraps({ from: "22:00", to: "06:00" }), schedWraps({ from: "08:00", to: "22:00" }), schedWraps({ raw: "x" })];
  out.modes = [schedMode({}), schedMode({ schedule: [] }), schedMode({ schedule: ["08:00-09:00"] })];

  // ---- A. ES: click through the editor
  let p = await make("es"); p.tab = "alerts"; p.render(); await tick();
  out.list_es = html(p);
  pick(p, "a1"); await tick(); p.render();
  out.editor_es_html = html(p); out.editor_es_text = text(p);
  out.sentence_a1 = p.alertSentence("a1"); out.sentence_a2 = p.alertSentence("a2");
  // schedule: inherit -> windows (seeded from the site default) -> add -> edit -> delete -> invalid -> always -> inherit
  change(p, { value: "windows", dataset: { c: "asm", n: "a1" } }); out.s_seeded = J(al(p, "a1").schedule);
  click(p, { a: "au-win-add", n: "a1" }); out.s_added = J(al(p, "a1").schedule);
  change(p, { value: "23:30", dataset: { c: "awf", n: "a1", i: "1", f: "from" } });
  change(p, { value: "06:15", dataset: { c: "awf", n: "a1", i: "1", f: "to" } }); out.s_edited = J(al(p, "a1").schedule);
  p.render(); out.win_html = html(p);
  click(p, { a: "au-win-del", n: "a1", i: "0" }); out.s_deleted = J(al(p, "a1").schedule);
  change(p, { value: "", dataset: { c: "awf", n: "a1", i: "0", f: "from" } }); out.s_invalid_kept = J(al(p, "a1").schedule); out.s_invalid_msg = Object.values(p.fieldErr);
  change(p, { value: "07:00", dataset: { c: "awf", n: "a1", i: "0", f: "from" } }); out.s_final = J(al(p, "a1").schedule);
  // speakers: checkboxes
  change(p, { checked: true, dataset: { c: "aspk", n: "a1", s: "cam1" } }); out.spk_1 = J(al(p, "a1").speakers);
  change(p, { checked: true, dataset: { c: "aspk", n: "a1", s: "cam2" } }); out.spk_2 = J(al(p, "a1").speakers);
  change(p, { checked: false, dataset: { c: "aspk", n: "a1", s: "cam1" } }); out.spk_3 = J(al(p, "a1").speakers);
  change(p, { checked: true, dataset: { c: "aspk", n: "a1", s: "cam1" } });
  // numbers
  change(p, { value: "45,5", dataset: { c: "anum", n: "a1", k: "cooldown_s" } }); out.cool_set = al(p, "a1").cooldown_s;
  change(p, { value: "-3", dataset: { c: "anum", n: "a1", k: "cooldown_s" } }); out.cool_neg_kept = al(p, "a1").cooldown_s; out.cool_neg_msg = Object.values(p.fieldErr).join("|");
  change(p, { value: "abc", dataset: { c: "anum", n: "a1", k: "cooldown_s" } }); out.cool_abc_kept = al(p, "a1").cooldown_s;
  change(p, { value: "", dataset: { c: "anum", n: "a1", k: "cooldown_s" } }); out.cool_cleared = "cooldown_s" in al(p, "a1");
  change(p, { value: "recordar", dataset: { c: "anote", n: "a1", k: "note" } }); out.note = al(p, "a1").note;
  // steps so the result is a complete alert
  click(p, { a: "st-add", n: "a1", t: "beeps" });
  out.final_alerts = J(p.work.alerts);
  p.render(); out.final_html = html(p); out.errors_after = p.clientErrors().map((x) => x.text);
  // every override can be removed
  click(p, { a: "au-inherit", n: "a1", k: "speakers" }); out.spk_removed = "speakers" in al(p, "a1");
  change(p, { value: "inherit", dataset: { c: "asm", n: "a1" } }); out.sched_removed = "schedule" in al(p, "a1");
  change(p, { value: "always", dataset: { c: "asm", n: "a1" } }); out.sched_always = J(al(p, "a1").schedule);
  // a speaker that is no longer configured stays visible
  pick(p, "a3"); p.render(); out.missing_html = html(p);
  // alert with an unused name
  pick(p, "a2"); p.render(); out.a2_html = html(p);
  // empty state
  const q0 = await make("es"); q0.tab = "alerts"; q0.work.alerts = { alerts: {}, speakers: {} }; q0.sel = {}; q0.render(); out.empty_es = text(q0);
  // duplicate name
  stubs["#alert-new"] = { value: "a1" }; click(p, { a: "alert-add" }); out.dup_err = p.err;

  // ---- B. EN render of the same editor + every disabled control states why
  const e = await make("en"); e.tab = "alerts"; e.render(); await tick(); pick(e, "a2"); e.render(); out.en_text = text(e); out.en_html = html(e);
  out.sentence_en = e.alertSentence("a2");
  out.disabled_without_title = [];
  for (const [lang, who] of [["es", p], ["en", e]]) for (const n of ["a1", "a2", "a3"]) {
    who.lang = lang; pick(who, n); who.render(); const h = html(who);
    for (const m of h.match(/<button[^>]*>/g) || []) if (/\sdisabled(\s|>|=)/.test(m) && !/title="[^"]+"/.test(m)) out.disabled_without_title.push(`${lang}:${n}:${m}`);
  }
  // ---- C. i18n dictionaries
  out.i18n = { es: {}, en: {} };
  for (const l of ["es", "en"]) for (const [k, v] of Object.entries(I18N[l])) if (k.startsWith("au_")) out.i18n[l][k] = v;
  console.log(JSON.stringify(out));
})();
"""

FIXTURE = {
    "current": {
        "rev": 1, "allow_write": True, "errors": [], "warnings": [], "profiles": {}, "backups": [],
        "schema": {"camera": {}, "zone": {}, "alert": {}},
        "tracker": {"cameras": [{"name": "cam1"}, {"name": "cam2"}],
                    "zone_alerts": {"zones": [{"name": "z1", "camera": "cam2", "labels": ["dog"], "pan": [10, 20], "tilt": [1, 5],
                                               "alert": "a2"}], "templates": {}}},
        "alerts": {
            "speakers": {"cam1": {"codec": "opus", "rate": 48000}, "cam2": {"codec": "pcma", "rate": 16000}},
            "alert_defaults": {"schedule": ["08:00-22:00"], "cooldown_s": 30},
            "alerts": {"a1": {"speakers": [], "steps": []},
                       "a2": {"speakers": ["cam1"], "steps": [{"type": "beeps", "seconds": 0.6}], "schedule": ["22:00-06:00"]},
                       "a3": {"speakers": ["ghost"], "steps": []}},
        },
    },
    "overview": {"prefix": "p", "online": True, "config_available": True,
                 "cameras": {"cam1": {"state": {"mode": "live", "state": "HOME", "pose": [80, 20]}, "window": None, "manual": {}},
                             "cam2": {"state": {"mode": "live", "state": "HOME", "pose": [30, 1]}, "window": None, "manual": {}}}},
}


def _tracker_modules():
    sys.path.insert(0, TRACKER)
    try:
        import alert_player  # noqa: WPS433
        import config_service  # noqa: WPS433
    finally:
        sys.path.remove(TRACKER)
    return alert_player, config_service


def _strip(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<style>[\s\S]*?</style>", " ", h)))


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PanelAlertsUxTest(unittest.TestCase):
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
        with open(JS, encoding="utf8") as fh:
            cls.src = fh.read()

    # ---------------------------------------------------------------- time-window editor
    def test_round_trip_is_identity(self):
        for before, after in self.out["round"]:
            self.assertEqual(before, after)
        self.assertEqual(self.out["rows"], [{"from": "22:00", "to": "06:00"}, {"raw": "00:00-24:00"}])  # 24:00 kept verbatim
        self.assertEqual(self.out["wraps"], [True, False, False])
        self.assertEqual(self.out["modes"], ["inherit", "always", "windows"])

    def test_editor_steps_serialise_to_alerts_json(self):
        o = self.out
        self.assertEqual(o["s_seeded"], ["08:00-22:00"])                    # seeded from the site default
        self.assertEqual(o["s_added"], ["08:00-22:00", "08:00-22:00"])
        self.assertEqual(o["s_edited"], ["08:00-22:00", "23:30-06:15"])
        self.assertEqual(o["s_deleted"], ["23:30-06:15"])
        self.assertEqual(o["s_invalid_kept"], ["23:30-06:15"])               # an empty picker never corrupts the JSON
        self.assertTrue(o["s_invalid_msg"])
        self.assertEqual(o["s_final"], ["07:00-06:15"])
        self.assertIn("termina al día siguiente", _strip(o["win_html"]))      # 23:30 -> 06:15 crosses midnight
        self.assertFalse(o["spk_removed"])
        self.assertFalse(o["sched_removed"])                                 # back to inherited = key gone
        self.assertEqual(o["sched_always"], [])

    def test_result_passes_tracker_validation_and_alert_player_semantics(self):
        alert_player, config_service = _tracker_modules()
        acfg = copy.deepcopy(self.out["final_alerts"])
        acfg["alerts"].pop("a3")                                              # a3 is the deliberately broken fixture
        errors, _, _ = config_service.validate({"cameras": [{"name": "cam1"}, {"name": "cam2"}]}, acfg, {})
        self.assertEqual(errors, [], errors)
        self.assertEqual(self.out["errors_after"], [])
        spec = ["23:30-06:15"]                                               # what the editor wrote
        lt = time.localtime()

        def at(h, m):
            return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, h, m, 0, 0, 0, -1))
        self.assertTrue(alert_player.window_ok(spec, at(23, 45)))
        self.assertTrue(alert_player.window_ok(spec, at(2, 0)))
        self.assertFalse(alert_player.window_ok(spec, at(12, 0)))
        self.assertTrue(alert_player.window_ok([], at(12, 0)))                # "always" = empty list

    def test_bad_schedule_is_flagged_like_the_tracker(self):
        _, config_service = _tracker_modules()
        bad = {"speakers": {}, "alerts": {"x": {"steps": [], "schedule": ["8:00-22:00"]}}}
        errors, _, _ = config_service.validate({"cameras": []}, bad, {})
        self.assertTrue(any("schedule" in e for e in errors))

    # ---------------------------------------------------------------- speakers
    def test_speaker_checkboxes_map_to_list(self):
        o = self.out
        self.assertEqual((o["spk_1"], o["spk_2"], o["spk_3"]), (["cam1"], ["cam1", "cam2"], ["cam2"]))
        h = o["editor_es_html"]
        self.assertEqual(len(re.findall(r'data-c="aspk" data-n="a1"', h)), 2)  # one per configured speaker (the defaults block has its own)
        self.assertIn("ya no está configurada", _strip(o["missing_html"]))     # unknown speaker stays visible
        self.assertEqual(len(re.findall(r'data-c="aspk" data-n="a3"[^>]*checked', o["missing_html"])), 1)

    def test_numbers_apply_and_can_go_back_to_inherited(self):
        o = self.out
        self.assertEqual(o["cool_set"], 45.5)
        self.assertEqual(o["cool_neg_kept"], 45.5)
        self.assertEqual(o["cool_abc_kept"], 45.5)
        self.assertTrue(o["cool_neg_msg"])
        self.assertFalse(o["cool_cleared"])
        self.assertEqual(o["note"], "recordar")

    # ---------------------------------------------------------------- copy / structure
    def test_sentence_and_list(self):
        o = self.out
        self.assertEqual(o["sentence_a2"], "Suena en cam1, solo de 22:00 a 06:00, no manda mensaje, sin clip de video y espera 30 s antes de repetirse.")
        self.assertEqual(o["sentence_en"], "Plays on cam1, only from 22:00 to 06:00, sends no message, no video clip and waits 30 s before repeating.")
        self.assertIn('role="list"', o["list_es"])
        self.assertEqual(len(re.findall(r'class="card pick', o["list_es"])), 3)
        self.assertIn('aria-current="true"', o["editor_es_html"])
        self.assertIn("La activan las zonas: z1", _strip(o["a2_html"]))
        self.assertIn("Ninguna zona usa esta alerta", _strip(o["editor_es_html"]))
        self.assertIn("Aún no hay alertas", o["empty_es"])
        self.assertIn("Ya existe una alerta", o["dup_err"])

    def test_sections_in_the_order_people_think(self):
        t = _strip(self.out["editor_es_html"])
        order = ["1. Qué suena", "2. Dónde suena", "3. Cuándo", "4. Mensaje al teléfono", "5. Clip de video", "Opciones avanzadas", "Cómo probar esta alerta"]
        pos = [t.index(x) for x in order]
        self.assertEqual(pos, sorted(pos))
        self.assertIn("Nota (solo un recordatorio, no cambia nada)", t)
        self.assertIn("alert_played", t)                                       # how to test: no invented topic, no fake button
        self.assertNotIn('data-a="au-test', self.out["editor_es_html"])

    def test_labels_are_tied_to_inputs(self):
        h = self.out["final_html"]
        for m in re.finditer(r'<input[^>]*data-c="(aspk|asm)"', h):          # wrapped in a <label>
            before = h[:m.start()]
            self.assertGreater(before.rfind("<label"), before.rfind("</label>"), m.group(0))
        for m in re.finditer(r'<input[^>]*id="(in-au-[^"]+)"[^>]*data-c="(awf|anum|anote)"', h):
            self.assertIn(f'for="{m.group(1)}"', h, m.group(1))
        self.assertIn('role="radiogroup"', h)
        self.assertIn("<fieldset", h)
        self.assertIn('type="time"', h)
        self.assertNotIn("<code", re.sub(r"<code class=\"key\">[^<]*</code>", "", re.search(r"<h2[^>]*>.*?</h2>", h).group(0)))

    def test_every_disabled_control_states_why(self):
        self.assertEqual(self.out["disabled_without_title"], [])
        self.assertIn("Ya usa lo heredado", self.out["editor_es_html"])

    def test_informational_notes_are_not_errors(self):
        h = self.out["missing_html"]
        self.assertRegex(h, r'class="info">ℹ [^<]*ya no está configurada')
        self.assertNotRegex(h, r'class="err"[^>]*>[^<]*ya no está configurada')

    # ---------------------------------------------------------------- i18n
    def test_es_en_parity_and_no_leaks(self):
        es, en = self.out["i18n"]["es"], self.out["i18n"]["en"]
        self.assertEqual(sorted(es), sorted(en))
        self.assertGreater(len(es), 60)
        body = re.sub(r'^\s*"au_[a-z_0-9]+":.*$', "", self.src, flags=re.M)        # code only, not the dictionary entries
        used = set(re.findall(r'"(au_[a-z_0-9]+)"', body)) | {f"au_{x}_{y}" for x in ("cool", "lead", "tail", "max") for y in ("label", "help")}
        for tpl in set(re.findall(r"(au_[a-z_0-9]*\$\{[^}]*\}[a-z_0-9]*)", body)):    # keys built from a template literal: au_cat_${s}_desc
            rx = re.compile("^" + re.sub(r"\\\$\\\{[^}]*\\\}", "[a-z0-9]+", re.escape(tpl)) + "$")
            if len(tpl.split("$")[0]) > len("au_"):
                used |= {k for k in es if rx.match(k)}
        for k in used:
            self.assertIn(k, es, f"{k} used but not defined")
        unused = [k for k in es if k not in used]
        self.assertEqual(unused, [], "defined but never used")
        same = [k for k in es if es[k] == en[k] and len(es[k]) > 12]
        self.assertEqual(same, [], "untranslated strings")
        for k in es:
            self.assertEqual(sorted(re.findall(r"\{(\w+)\}", es[k])), sorted(re.findall(r"\{(\w+)\}", en[k])), k)
        t = _strip(self.out["en_html"])
        self.assertIn("1. What plays", t)
        self.assertIn("Alert list", t)
        self.assertNotIn("Qué suena", t)
        self.assertNotRegex(self.out["editor_es_text"], r"\bau_[a-z_]+\b")
        self.assertNotRegex(self.out["en_text"], r"\bau_[a-z_]+\b")

    def test_no_hard_coded_text_in_the_new_templates(self):
        a = self.src.index("  alertEff(n, k) {")
        b = self.src.index("  r_raw() {")
        region = re.sub(r'<code class="key">[^<]*</code>', "", self.src[a:b])   # config key names are secondary labels, not copy
        for m in re.finditer(r">([^<>${}\n]*[A-Za-zÁ-úñ]{3,}[^<>${}\n]*)<", region):
            self.fail(f"hard-coded text in template: {m.group(1)!r}")
        for m in re.finditer(r'(?:aria-label|title|placeholder)="([^"$]*[A-Za-z]{3,}[^"$]*)"', region):
            self.fail(f"hard-coded attribute text: {m.group(1)!r}")


if __name__ == "__main__":
    unittest.main()
