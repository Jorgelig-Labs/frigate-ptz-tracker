"""Alerts tab, second UX pass: guided controls instead of free text, sound catalogue/presets/melody editor, browser preview.

Node render tests (skipped without node), same style as test_panel_alerts_ux.py:

* Everything the editors write is the exact `alerts.json` format and passes `config_service.validate` (the code path
  behind the `config/set` dry run); every preset passes it too.
* Note names <-> Hz mapping; the WebAudio plan mirrors alert_player.tone_steps (counts, frequencies, cut at the budget).
* Nothing plays on its own: an AudioContext is only created inside a click, and Stop closes it.
* No `<input type=text>` is left in the alerts tab except an allowlist (each entry justified below); every number has
  unit + min/max; codecs/rates/templates are radios/selects; the voice text is a textarea with a duration estimate.
* ES/EN parity for the new `au_*` keys, no hard-coded strings in the new templates, every disabled control states why.
"""
import copy
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
JS = os.path.join(ROOT, "custom_components", "ptz_tracker", "frontend", "ptz-tracker-panel.js")
TRACKER = os.path.join(ROOT, "tracker")

# Every free `<input type="text">` that may exist in the alerts tab. Anything else must be a number, time, checkbox,
# radio, range or a select. Justification = why a pick list or a number cannot work.
TEXT_INPUT_ALLOWLIST = {
    "alert-name": "the name of a new alert: an identifier the user invents (zones refer to it)",
    "notify-title": "first line of the phone message: free one-line prose, with an example placeholder",
    "notify-unknown_label": "word shown when nobody is recognised: free one-line prose, with an example placeholder",
    "name-key": "an identity string exactly as Frigate registered it: not a known list on the panel side",
    "name-value": "how the voice should pronounce the name: free one-line prose",
    "speaker-input": "name of a go2rtc.yaml template when none of the listed ones fits (validated: letters, digits, - and _)",
}
ALLOWED_INPUT_TYPES = {"number", "checkbox", "radio", "time", "range", "text"}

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
// fake WebAudio: records what would be scheduled; installed only after the first renders (to prove nothing plays by itself)
const made = [];
class Param { constructor(){ this.value = 0; this.calls = []; }
  setValueAtTime(v, t){ this.calls.push(["set", v, t]); return this; } linearRampToValueAtTime(v, t){ this.calls.push(["ramp", v, t]); return this; }
  setValueCurveAtTime(c, t, d){ this.calls.push(["curve", c.length, t, d]); return this; } }
class FakeCtx { constructor(){ this.currentTime = 0; this.destination = {}; this.osc = []; this.gains = []; this.filters = []; this.closed = false; this.resumed = false; made.push(this); }
  resume(){ this.resumed = true; } close(){ this.closed = true; }
  createOscillator(){ const o = { type: "", frequency: new Param(), started: [], stopped: [], connect(){}, start(t){ this.started.push(t); }, stop(t){ this.stopped.push(t); } }; this.osc.push(o); return o; }
  createGain(){ const g = { gain: new Param(), connect(){} }; this.gains.push(g); return g; }
  createBiquadFilter(){ const f = { type: "", frequency: new Param(), connect(){} }; this.filters.push(f); return f; } }
eval(fs.readFileSync(process.argv[2], "utf8") + "\n;Object.assign(globalThis, { NOTES, noteHz, hzNote, SOUND_PRESETS, planSteps, soundPlan, ttsSeconds, stepsBudget, stepEst, I18N, AU_DEF, STEP_TYPES });");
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
const pick = (p, n) => click(p, { a: "alert-pick", n });
const disabledNoWhy = (h) => (h.match(/<(?:button|select|input|textarea)\b[^>]*>/g) || []).filter((m) => /\sdisabled(\s|>|=)/.test(m) && !/title="[^"]+"/.test(m));

(async () => {
  // ---- helpers (pure)
  out.notes_table = J(NOTES);
  out.hz_to_note = [262, 440, 523, 880, 1175, 1174, 1180, 0, -3, 3000].map((h) => [h, hzNote(h)]);
  out.note_to_hz = [["C4", noteHz("C4")], ["A5", noteHz("A5")], ["B6", noteHz("B6")], ["H9", noteHz("H9")]];
  out.tts_secs = [ttsSeconds(""), ttsSeconds("Hola {name}, bienvenido."), ttsSeconds("x".repeat(140))];
  out.plan_beeps = (() => { const p = planSteps([{ type: "beeps", freq: 1000, on: 0.15, off: 0.15, seconds: 0.9 }], 0); return { n: p.ev.length, total: p.total, f: [...new Set(p.ev.map((e) => e.f))], starts: p.ev.map((e) => Math.round(e.t * 1000) / 1000) }; })();
  out.plan_cut = (() => { const p = planSteps([{ type: "tone", freq: 440, seconds: 3 }, { type: "tone", freq: 880, seconds: 3 }], 4); return { cut: p.cut, total: p.total, n: p.ev.length, last: p.ev[p.ev.length - 1].d, full: p.full }; })();
  out.plan_voice = (() => { const p = planSteps([{ type: "tts", text: "Hola, bienvenido" }, { type: "pause", seconds: 0.5 }], 0); return { ev: p.ev.length, total: p.total, voice: p.items[0].voice }; })();
  out.plan_melody = planSteps([{ type: "melody", notes: [[523, 0.2], [0, 0.1], [784, 0.4]] }], 0).ev.map((e) => [e.f, Math.round(e.t * 100) / 100, e.d]);

  // ---- A. nothing plays by itself; the catalogue renders
  let p = await make("es"); p.tab = "alerts"; p.render(); await tick(); pick(p, "a1"); p.render();
  out.a_unsupported_html = html(p);
  globalThis.AudioContext = FakeCtx; p.render();
  out.a_ctx_after_render = made.length;
  out.a_html = html(p); out.a_text = text(p);
  out.a_ctx_after_render_supported = made.length;

  // ---- B. catalogue: add each type, presets, round trips
  for (const t of STEP_TYPES) click(p, { a: "st-add", n: "a1", t });
  out.b_cat_steps = J(al(p, "a1").steps);
  out.presets = {};
  for (const lang of ["es", "en"]) {
    const q = await make(lang); q.tab = "alerts"; q.render(); await tick(); pick(q, "a1"); al(q, "a1").steps = [];
    out.presets[lang] = {};
    for (const pr of SOUND_PRESETS) { al(q, "a1").steps = []; click(q, { a: "st-preset", n: "a1", p: pr.id }); out.presets[lang][pr.id] = J(al(q, "a1").steps); }
  }

  // ---- C. melody editor on a fresh alert
  p = await make("es"); p.tab = "alerts"; p.render(); await tick(); pick(p, "a1"); al(p, "a1").steps = [];
  click(p, { a: "st-add", n: "a1", t: "melody" });
  out.c_start = J(al(p, "a1").steps[0].notes);
  change(p, { value: "659", dataset: { c: "stnote", n: "a1", i: "0", j: "0" } });           // E5
  change(p, { value: "0.4", dataset: { c: "stndur", n: "a1", i: "0", j: "0" } });
  click(p, { a: "st-note-add", n: "a1", i: "0" });                                           // copies the last note
  change(p, { value: "0", dataset: { c: "stnote", n: "a1", i: "0", j: "3" } });             // rest
  click(p, { a: "st-note-del", n: "a1", i: "0", j: "1" });
  out.c_after = J(al(p, "a1").steps[0].notes);
  p.render(); out.c_html = html(p);
  change(p, { value: "[[523, 0.2], [0, 0.1], [784, 0.4]]", dataset: { c: "stnj", n: "a1", i: "0" } });
  out.c_raw_ok = J(al(p, "a1").steps[0].notes);
  change(p, { value: "[[523, 0.2]", dataset: { c: "stnj", n: "a1", i: "0" } });
  out.c_raw_bad_kept = J(al(p, "a1").steps[0].notes); out.c_raw_bad_msg = Object.values(p.fieldErr).join("|");
  al(p, "a1").steps[0].notes[1][0] = 1180;                                                   // a Hz value that is not a note
  p.render(); out.c_custom_html = html(p);
  al(p, "a1").steps[0].notes[1][0] = 0; al(p, "a1").steps[0].notes = [[523, 0.2], [0, 0.1], [784, 0.4]];

  // ---- D. preview: only inside a click, per step / whole alert / catalogue, stop, voice never plays
  const before = made.length;
  click(p, { a: "au-play", scope: "cat", t: "beeps" });
  const c1 = made[made.length - 1];
  out.d_created = made.length - before; out.d_resumed = c1.resumed; out.d_osc = c1.osc.length; out.d_freqs = [...new Set(c1.osc.map((o) => o.frequency.value))];
  out.d_playing_key = p.prev && p.prev.key; p.render(); out.d_playing_html = html(p);
  click(p, { a: "au-play", scope: "cat", t: "beeps" });                                       // same button again = stop
  out.d_closed_by_second_click = c1.closed; out.d_prev_after_stop = p.prev;
  click(p, { a: "au-play", scope: "alert", n: "a1" }); const c2 = made[made.length - 1];
  out.d_all_osc = c2.osc.length; out.d_all_freq = c2.osc.map((o) => o.frequency.value);
  click(p, { a: "au-play", scope: "step", n: "a1", i: "0" }); out.d_switch_closed_previous = c2.closed;
  p.previewStop(); out.d_closed_last = made[made.length - 1].closed;
  p.prevSim = true; click(p, { a: "au-play", scope: "alert", n: "a1" }); out.d_sim_filter = made[made.length - 1].filters.map((f) => [f.type, f.frequency.value]); p.previewStop(); p.prevSim = false;
  const n0 = made.length; click(p, { a: "au-play", scope: "cat", t: "tts" }); out.d_tts_ctx = made.length - n0; out.d_tts_msg = p.prevMsg;
  click(p, { a: "au-play", scope: "cat", t: "siren" }); const c3 = made[made.length - 1]; out.d_siren = c3.osc.map((o) => [o.frequency.calls.map((c) => c[0]), o.frequency.value]); p.previewStop();
  click(p, { a: "au-play", scope: "note", n: "a1", i: "0", j: "2" }); out.d_note_osc = made[made.length - 1].osc.map((o) => o.frequency.value); p.previewStop();
  click(p, { a: "au-play", scope: "preset", p: "voice" }); out.d_preset_voice_osc = made[made.length - 1].osc.length; p.previewStop();
  // cut at the budget: 12 s of tone in an alert that allows 7.2 s -> master fade-out scheduled, nothing after the cap
  al(p, "a1").steps = [{ type: "tone", freq: 440, seconds: 12 }]; click(p, { a: "au-play", scope: "alert", n: "a1" }); const c4 = made[made.length - 1];
  out.d_cut = { master_ramp: c4.gains[0].gain.calls.map((c) => c[0]), stop: Math.max(...c4.osc.flatMap((o) => o.stopped)) }; p.previewStop();
  // unsupported browser: buttons disabled with the reason, no crash
  const AC = globalThis.AudioContext; delete globalThis.AudioContext; p.render(); out.d_unsup_disabled = disabledNoWhy(html(p)); out.d_unsup_has_reason = /disabled title="Este navegador no puede reproducir/.test(html(p));
  globalThis.AudioContext = AC;
  p.work.alerts.alerts.a1.steps = []; p.render(); out.d_empty_all_btn = (html(p).match(/<button disabled title="[^"]*">▶ Escuchar toda la alerta<\/button>/) || [""])[0];
  p.work.alerts.alerts.a1.steps = [{ type: "tts", text: "Hola {name}, bienvenido." }, { type: "pause", seconds: 0.5 }]; p.render();
  out.d_voice_only_btn = (html(p).match(/<button disabled title="[^"]*">▶ Escuchar toda la alerta<\/button>/) || [""])[0];
  out.d_voice_card = text(p).match(/La voz no se puede previsualizar aquí\. Dirá:[^]*?s\./)?.[0] || "";

  // ---- E. meter
  al(p, "a1").steps = [{ type: "siren", seconds: 5 }, { type: "tts", text: "Atención, hay alguien en la mesa, por favor retírese ahora" }]; p.render();
  out.e_over_html = html(p); out.e_bud = stepsBudget(al(p, "a1"), p.work.alerts.alert_defaults);
  al(p, "a1").steps = [{ type: "beeps", seconds: 1.2 }]; p.render(); out.e_ok_html = html(p);

  // ---- F. the full editor in every state: scan controls
  p = await make("es"); p.tab = "alerts"; p.render(); await tick(); pick(p, "a1");
  const a1 = al(p, "a1"); a1.steps = []; for (const t of STEP_TYPES) click(p, { a: "st-add", n: "a1", t });
  for (const k of ["notify", "clip"]) change(p, { value: "custom", dataset: { c: "obmode", ctx: "alert:a1", key: k } });
  change(p, { checked: true, dataset: { c: "obto", ctx: "alert:a1", key: "notify", s: "notifier1" } });
  click(p, { a: "nm-example", n: "a1" });
  p.work.alerts.speakers.cam2.input = "otra_plantilla";
  p.advOpen.adef = true; p.advOpen.auadv = true;
  change(p, { value: "custom", dataset: { c: "obmode", ctx: "adefaults", key: "notify" } });
  p.render(); out.f_es_html = html(p); out.f_es_text = text(p);
  out.f_disabled_es = disabledNoWhy(out.f_es_html);
  const sp0 = J(p.work.alerts.speakers); out.f_speakers_before = sp0;
  p.lang = "en"; p.render(); out.f_en_html = html(p); out.f_en_text = text(p); out.f_disabled_en = disabledNoWhy(out.f_en_html);
  p.lang = "es";

  // ---- G. notify / clip numbers, recipients as checkboxes
  change(p, { value: "90", dataset: { c: "obf", ctx: "alert:a1", key: "notify", k: "min_gap_s" } });
  change(p, { value: "99999", dataset: { c: "obf", ctx: "alert:a1", key: "notify", k: "min_gap_s" } }); out.g_gap_after_bad = al(p, "a1").notify.min_gap_s; out.g_gap_msg = Object.values(p.fieldErr).join("|");
  change(p, { value: "Perro en la mesa", dataset: { c: "obf", ctx: "alert:a1", key: "notify", k: "title" } });
  change(p, { value: "4", dataset: { c: "obf", ctx: "alert:a1", key: "clip", k: "retries" } });
  change(p, { value: "2.5", dataset: { c: "obf", ctx: "alert:a1", key: "clip", k: "retries" } }); out.g_retries_after_float = al(p, "a1").clip.retries;
  change(p, { value: "12", dataset: { c: "obf", ctx: "alert:a1", key: "clip", k: "pre_s" } });
  change(p, { checked: true, dataset: { c: "obto", ctx: "alert:a1", key: "notify", s: "notifier2" } });
  change(p, { checked: false, dataset: { c: "obto", ctx: "alert:a1", key: "notify", s: "notifier1" } }); out.g_to = J(al(p, "a1").notify.to);
  change(p, { checked: false, dataset: { c: "obto", ctx: "alert:a1", key: "notify", s: "notifier2" } }); out.g_to_empty = "to" in al(p, "a1").notify;
  change(p, { checked: true, dataset: { c: "obto", ctx: "alert:a1", key: "notify", s: "notifier1" } });

  // ---- H. speakers: radio / selects / template
  const spk = (cam, k, value, free) => change(p, { value, dataset: { c: "spf", cam, k, ...(free ? { free: "speaker-input" } : {}) } });
  spk("cam1", "codec", "pcma"); spk("cam1", "rate", "8000"); spk("cam1", "header_rate", "8000"); spk("cam1", "input", "speaker2x");
  out.h_cam1 = J(p.work.alerts.speakers.cam1);
  spk("cam1", "input", "__other"); out.h_other_flag = p.spkOther.cam1; p.render(); out.h_other_html = html(p);
  spk("cam1", "input", "bad name!", true); out.h_bad_msg = Object.values(p.fieldErr).join("|"); out.h_bad_kept = p.work.alerts.speakers.cam1.input;
  spk("cam1", "input", "mi-plantilla_2", true); out.h_tpl = p.work.alerts.speakers.cam1.input;
  spk("cam1", "input", "file"); out.h_file_removed = "input" in p.work.alerts.speakers.cam1;
  spk("cam1", "header_rate", ""); spk("cam1", "rate", ""); out.h_cleared = J(p.work.alerts.speakers.cam1);
  spk("cam1", "rate", "99999999"); out.h_rate_range_msg = Object.values(p.fieldErr).join("|");
  spk("cam1", "codec", "opus"); spk("cam1", "rate", "48000");
  p.render(); out.h_html = html(p);
  // no free camera -> the add controls are disabled with the reason
  out.h_no_free_html = html(p);

  // ---- I. alert-level numbers, note textarea, defaults editor
  change(p, { value: "120", dataset: { c: "anum", n: "a1", k: "cooldown_s" } });
  change(p, { value: "500", dataset: { c: "anum", n: "a1", k: "max_seconds" } }); out.i_max_msg = Object.values(p.fieldErr).join("|"); out.i_max_kept = "max_seconds" in al(p, "a1");
  change(p, { value: "12", dataset: { c: "anum", n: "a1", k: "max_seconds" } });
  change(p, { value: "0.5", dataset: { c: "anum", n: "a1", k: "lead_s" } });
  change(p, { value: "Para el perro del mostrador", dataset: { c: "anote", n: "a1", k: "note" } });
  const D = "@defaults";
  out.i_defaults_before = "alert_defaults" in p.work.alerts;
  const q = await make("es"); q.tab = "alerts"; q.render(); await tick();
  q.work.alerts.alert_defaults = undefined; delete q.work.alerts.alert_defaults; q.cur.alerts = J(q.cur.alerts); delete q.cur.alerts.alert_defaults;
  change(q, { checked: true, dataset: { c: "aspk", n: D, s: "cam1" } }); change(q, { checked: true, dataset: { c: "aspk", n: D, s: "cam2" } });
  change(q, { value: "windows", dataset: { c: "asm", n: D } });
  change(q, { value: "20:00", dataset: { c: "awf", n: D, i: "0", f: "from" } }); change(q, { value: "07:00", dataset: { c: "awf", n: D, i: "0", f: "to" } });
  change(q, { value: "45", dataset: { c: "anum", n: D, k: "cooldown_s" } }); change(q, { value: "10", dataset: { c: "anum", n: D, k: "max_seconds" } });
  change(q, { value: "custom", dataset: { c: "obmode", ctx: "adefaults", key: "notify" } });
  out.i_def_filled = J(q.work.alerts.alert_defaults);
  q.render(); out.i_def_html = html(q);
  click(q, { a: "au-inherit", n: D, k: "speakers" }); change(q, { value: "always", dataset: { c: "asm", n: D } });
  click(q, { a: "au-inherit", n: D, k: "cooldown_s" }); click(q, { a: "au-inherit", n: D, k: "max_seconds" }); change(q, { value: "inherit", dataset: { c: "obmode", ctx: "adefaults", key: "notify" } });
  out.i_def_after_clear = "alert_defaults" in q.work.alerts;
  out.final_alerts = J(p.work.alerts); out.def_alerts = J(q.work.alerts);
  out.final_a1_html = (p.render(), html(p));

  // ---- J. i18n dictionaries (new keys: those the old tests do not know)
  out.i18n = { es: {}, en: {} };
  for (const l of ["es", "en"]) for (const [k, v] of Object.entries(I18N[l])) if (k.startsWith("au_")) out.i18n[l][k] = v;
  console.log(JSON.stringify(out));
})();
"""

FIXTURE = {
    "current": {
        "rev": 1, "allow_write": True, "errors": [], "warnings": [], "profiles": {}, "backups": [],
        "schema": {"camera": {}, "zone": {}, "alert": {}},
        "tracker": {"cameras": [{"name": "cam1"}, {"name": "cam2"}], "zone_alerts": {"zones": [], "templates": {}}},
        "alerts": {
            "speakers": {"cam1": {"codec": "opus", "rate": 48000}, "cam2": {"codec": "pcma", "rate": 16000, "header_rate": 8000, "input": "speaker2x"}},
            "notifiers": {"notifier1": {"type": "evolution", "url_env": "NOTIFY_URL", "token_env": "NOTIFY_TOKEN", "instance_env": "NOTIFY_INSTANCE", "to_env": "NOTIFY_TO"}},
            "alerts": {"a1": {"speakers": ["cam1"], "steps": []}},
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


def _validate(acfg, cams=("cam1", "cam2")):
    _, cs = _tracker_modules()
    return cs.validate({"cameras": [{"name": c} for c in cams]}, copy.deepcopy(acfg), {})


def _inputs(h):
    return re.findall(r"<input\b[^>]*>", h)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PanelAlertsSoundsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            h, f = os.path.join(d, "h.js"), os.path.join(d, "f.json")
            with open(h, "w") as fh:
                fh.write(HARNESS)
            with open(f, "w") as fh:
                json.dump(FIXTURE, fh)
            r = subprocess.run(["node", h, JS, f], capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            raise AssertionError(r.stderr)
        cls.out = json.loads(r.stdout.strip().splitlines()[-1])
        with open(JS, encoding="utf8") as fh:
            cls.src = fh.read()

    # ---------------------------------------------------------------- note <-> Hz
    def test_note_table_matches_equal_temperament(self):
        notes = self.out["notes_table"]
        self.assertEqual(len(notes), 36)                                                  # C4..B6
        self.assertEqual((notes[0]["name"], notes[-1]["name"]), ("C4", "B6"))
        names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
        for n in notes:
            m = re.fullmatch(r"([A-G]#?)(\d)", n["name"])
            midi = 12 * (int(m.group(2)) + 1) + names.index(m.group(1))
            self.assertEqual(n["hz"], round(440 * 2 ** ((midi - 69) / 12)), n)
        self.assertEqual(len({n["hz"] for n in notes}), 36)                               # unambiguous both ways
        self.assertEqual(self.out["note_to_hz"], [["C4", 262], ["A5", 880], ["B6", 1976], ["H9", None]])
        self.assertEqual(self.out["hz_to_note"], [[262, "C4"], [440, "A4"], [523, "C5"], [880, "A5"], [1175, "D6"], [1174, "D6"], [1180, None], [0, None], [-3, None], [3000, None]])
        for n in notes:                                                                    # name -> Hz -> name
            self.assertEqual(next(x["name"] for x in notes if abs(x["hz"] - n["hz"]) <= 1), n["name"])

    def test_the_documented_example_melody_is_expressible(self):
        # tracker docs use 880 / 1175 Hz: both map to a name, so the picker never loses the existing example
        self.assertIn(["A5", 880], self.out["note_to_hz"])
        self.assertEqual(dict(map(tuple, self.out["hz_to_note"]))[1175], "D6")

    # ---------------------------------------------------------------- melody editor serialisation
    def test_melody_editor_writes_valid_notes(self):
        o = self.out
        self.assertEqual(o["c_start"], [[880, 0.2], [0, 0.1], [1175, 0.4]])
        # E5 (659) for 0.4 s, then a copy of the last note appended and made a rest, then note 2 (the 0 Hz one) removed
        self.assertEqual(o["c_after"], [[659, 0.4], [1175, 0.4], [0, 0.4]])
        self.assertEqual(o["c_raw_ok"], [[523, 0.2], [0, 0.1], [784, 0.4]])
        self.assertEqual(o["c_raw_bad_kept"], [[523, 0.2], [0, 0.1], [784, 0.4]])         # broken JSON never corrupts the working copy
        self.assertIn("No se guardó ningún cambio", o["c_raw_bad_msg"])
        h = o["c_html"]
        self.assertEqual(len(re.findall(r'data-c="stnote"', h)), 3)
        self.assertIn('<optgroup label="Octava 5">', h)
        self.assertIn("C5 · 523 Hz", h)
        self.assertEqual(len(re.findall(r'data-c="stndur"[^>]*checked', h)), 3)           # one selected chip per note
        self.assertIn('role="radiogroup" aria-label="Duración de la nota 1"', h)
        self.assertIn("≈ 1180 Hz (valor propio)", _strip(o["c_custom_html"]))             # a Hz that is not a note stays visible and is kept
        self.assertIn("Avanzado: notas como JSON", h)

    # ---------------------------------------------------------------- catalogue + presets pass the tracker's validator
    def test_catalogue_steps_pass_validation(self):
        steps = self.out["b_cat_steps"]
        self.assertEqual([s["type"] for s in steps], ["beeps", "siren", "tone", "melody", "pause", "tts"])
        errors, _, _ = _validate({"speakers": {"cam1": {"codec": "opus", "rate": 48000}}, "alerts": {"a1": {"speakers": ["cam1"], "steps": steps}}})
        self.assertEqual(errors, [], errors)

    def test_every_preset_is_valid_and_audible(self):
        alert_player, _ = _tracker_modules()
        for lang in ("es", "en"):
            self.assertEqual(sorted(self.out["presets"][lang]), ["bell", "short", "siren", "voice"])
            for pid, steps in self.out["presets"][lang].items():
                errors, _, _ = _validate({"speakers": {"cam1": {"codec": "opus", "rate": 48000}}, "alerts": {"x": {"speakers": ["cam1"], "steps": steps}}})
                self.assertEqual(errors, [], f"{lang}/{pid}: {errors}")
                # the alert player itself can render everything but the voice
                for st in steps:
                    if st["type"] != "tts":
                        self.assertGreater(len(alert_player.tone_steps(st, 16000)), 0, (pid, st))
                    else:
                        self.assertTrue(st["text"].strip())
        self.assertEqual(self.out["presets"]["es"]["short"], [{"type": "beeps", "freq": 1000, "on": 0.15, "off": 0.15, "seconds": 0.9}])
        self.assertEqual(self.out["presets"]["es"]["bell"][0]["notes"], [[523, 0.15], [659, 0.15], [784, 0.15], [1047, 0.6]])
        self.assertNotEqual(self.out["presets"]["es"]["voice"][2]["text"], self.out["presets"]["en"]["voice"][2]["text"])

    def test_catalogue_and_presets_are_described(self):
        t = _strip(self.out["a_html"])
        for w in ("Agregar un sonido", "Sonidos listos para usar", "Alerta corta", "Sirena", "Campanita", "Aviso con voz",
                  "Suena como: 4 pitidos cortos a 1200 Hz (≈ 1.2 s)", "una sirena que sube y baja entre 600 y 1000 Hz",
                  "notas tipo campanita", "silencio", "Solo se oye en la bocina real"):
            self.assertIn(w, t, w)
        h = self.out["a_html"]
        for ty in ("beeps", "siren", "tone", "melody", "pause", "tts"):
            self.assertRegex(h, rf'data-a="st-add" data-n="a1" data-t="{ty}"')
        for pid in ("short", "siren", "bell", "voice"):
            self.assertRegex(h, rf'data-a="st-preset" data-n="a1" data-p="{pid}"')

    # ---------------------------------------------------------------- preview
    def test_preview_plan_mirrors_alert_player(self):
        o = self.out
        self.assertEqual(o["plan_beeps"], {"n": 3, "total": 0.9, "f": [1000], "starts": [0, 0.3, 0.6]})
        alert_player, _ = _tracker_modules()
        rate = 8000
        x = alert_player.tone_steps({"type": "beeps", "freq": 1000, "on": 0.15, "off": 0.15, "seconds": 0.9}, rate)
        on = [i for i in range(1, len(x)) if x[i - 1] == 0 and x[i] != 0]
        self.assertEqual(len(on), 3)                                                       # same number of beeps as the plan
        self.assertEqual(o["plan_cut"], {"cut": True, "total": 4, "n": 2, "last": 1.0, "full": 6})
        self.assertEqual(o["plan_voice"], {"ev": 0, "total": 2, "voice": True})          # voice = estimated silence, never a sound
        self.assertEqual(o["plan_melody"], [[523, 0, 0.2], [784, 0.3, 0.4]])
        self.assertEqual(o["tts_secs"][0], 0)
        for txt, got in ((("Hola Maria, bienvenido."), o["tts_secs"][1]), (("x" * 140), o["tts_secs"][2])):
            self.assertEqual(got, round((len(txt) / 14 + 0.4) * 10) / 10)

    def test_nothing_plays_by_itself_and_a_click_is_required(self):
        o = self.out
        self.assertEqual(o["a_ctx_after_render"], 0)                                       # render never creates an AudioContext
        self.assertEqual(o["d_created"], 1)                                                # the click creates exactly one
        self.assertTrue(o["d_resumed"])
        self.assertEqual(o["d_osc"], 4)                                                    # 1.2 s of 0.15/0.15 beeps = 4
        self.assertEqual(o["d_freqs"], [1200])
        self.assertTrue(o["d_closed_by_second_click"])                                     # same button again = Stop
        self.assertIsNone(o["d_prev_after_stop"])
        self.assertTrue(o["d_switch_closed_previous"])                                     # starting another sound stops the previous one
        self.assertTrue(o["d_closed_last"])
        self.assertRegex(o["d_playing_html"], r'aria-pressed="true"[^>]*>■ Detener')
        self.assertNotIn("autoplay", self.src.lower())
        body = self.src[self.src.index("  previewPlay(key, steps, cap) {"):self.src.index("  auPlay(d) {")]
        self.assertNotIn("await", body)                                                    # context created synchronously inside the gesture
        self.assertEqual(len(re.findall(r"new AC\(\)", self.src)), 1)

    def test_preview_scopes(self):
        o = self.out
        self.assertEqual(sorted(o["d_all_freq"]), [523, 784, 1046, 1568])                  # two notes (the rest is silent): fundamental + octave harmonic
        self.assertEqual(o["d_note_osc"], [784, 1568])
        self.assertEqual(o["d_sim_filter"], [["lowpass", 3400]])                           # "small speaker" = low-pass
        self.assertEqual(o["d_tts_ctx"], 0)                                                # the voice is never rendered in the browser
        self.assertIn("No hay sonido que reproducir", o["d_tts_msg"])
        self.assertEqual(o["d_preset_voice_osc"], 2)                                       # two beeps; pause and voice are silent
        self.assertEqual(o["d_siren"][0][0], ["curve"])                                    # frequency swept with a curve, not 100 timers
        self.assertEqual(o["d_cut"]["master_ramp"], ["set", "ramp"])                       # over budget: fade-out like alert_player
        self.assertLessEqual(o["d_cut"]["stop"], 7.2 + 0.05 + 0.1)                         # nothing scheduled past max - lead - tail

    def test_voice_is_explained_not_faked(self):
        o = self.out
        self.assertIn("La voz no se puede previsualizar aquí. Dirá: «Hola {name}, bienvenido.» · ≈ 2 s.", o["d_voice_card"])
        self.assertIn("title=\"Esta alerta solo tiene voz y silencios", o["d_voice_only_btn"])
        self.assertIn("title=\"Agrega un sonido primero", o["d_empty_all_btn"])
        t = _strip(self.out["a_html"])
        self.assertIn("solo es aproximada", t)
        self.assertIn("8 kHz", t)
        self.assertIn("Simular una bocina pequeña", t)
        self.assertIn("ℹ", o["a_html"])
        self.assertNotRegex(o["a_html"], r'class="err"[^>]*>[^<]*(aproximada|previsualiz)')   # informational, never styled as an error

    def test_unsupported_browser_disables_with_reason(self):
        self.assertEqual(self.out["d_unsup_disabled"], [])
        self.assertTrue(self.out["d_unsup_has_reason"])
        self.assertIn("disabled title=\"Este navegador no puede reproducir", self.out["a_unsupported_html"])

    def test_reduced_motion_and_no_hover_only(self):
        self.assertRegex(self.src, r"@media \(prefers-reduced-motion:reduce\)\{\.au \*\{transition:none !important;animation:none !important\}\}")
        css = self.src[self.src.index(".au .aucat{"):]
        css = css[:css.index("`;")]
        self.assertNotIn(":hover", css)
        self.assertNotIn("@keyframes", css)

    # ---------------------------------------------------------------- budget meter
    def test_meter_is_informational_and_estimates_the_voice(self):
        o = self.out
        h = o["e_over_html"]
        self.assertIn('role="meter"', h)
        self.assertRegex(h, r'class="aumeter over"')
        self.assertRegex(h, r'<div class="info">ℹ El sonido dura ≈ [\d.]+ s y caben 7\.2 s: el final se cortará')
        self.assertNotRegex(h, r'class="(err|warn)"[^>]*>[^<]*se cortará')
        self.assertEqual(o["e_bud"]["cap"], 7.2)
        self.assertTrue(o["e_bud"]["overEst"])
        self.assertTrue(o["e_bud"]["hasVoice"])
        self.assertNotIn("aumeter over", o["e_ok_html"])
        self.assertIn("≈ 1.2 s de 7.2 s disponibles", _strip(o["e_ok_html"]))

    # ---------------------------------------------------------------- controls: no free text where a choice or number exists
    def test_no_text_input_outside_the_allowlist(self):
        for key in ("f_es_html", "f_en_html", "h_other_html", "i_def_html", "final_a1_html", "a_html"):
            found = set()
            for tag in _inputs(self.out[key]):
                m = re.search(r'\stype="([a-z]+)"', tag)
                self.assertIsNotNone(m, f"{key}: <input> without an explicit type: {tag}")
                self.assertIn(m.group(1), ALLOWED_INPUT_TYPES, tag)
                if m.group(1) == "text":
                    f = re.search(r'\sdata-free="([^"]+)"', tag)
                    self.assertIsNotNone(f, f"{key}: free text input without data-free: {tag}")
                    self.assertIn(f.group(1), TEXT_INPUT_ALLOWLIST, tag)
                    self.assertRegex(tag, r'placeholder="[^"]+"', f"{key}: text input without an example placeholder: {tag}")
                    found.add(f.group(1))
            self.assertTrue(found <= set(TEXT_INPUT_ALLOWLIST))
        es = self.out["f_es_html"]
        self.assertTrue({"alert-name", "notify-title", "notify-unknown_label", "name-key", "name-value", "speaker-input"} <= {
            re.search(r'data-free="([^"]+)"', t).group(1) for t in _inputs(es) if 'data-free="' in t})   # the allowlist is real, not dead
        self.assertEqual(len(TEXT_INPUT_ALLOWLIST), 6)

    def test_source_has_no_untyped_inputs_in_the_alerts_templates(self):
        for a, b in (("  numInput(o) {", "  // ---- JSON advanced tab"), ("  alertEff(n, k) {", "  r_raw() {")):
            region = self.src[self.src.index(a):self.src.index(b)]
            for m in re.finditer(r"<input\b(?![^>]*\stype=)", region):
                self.fail(f"untyped <input> in template: {region[m.start():m.start() + 90]!r}")
            for m in re.finditer(r'<input\b[^>]*\stype="text"[^>]*>', region):
                self.assertIn("data-free=", m.group(0))

    def test_numbers_have_unit_min_max_and_inherited_hint(self):
        h = self.out["f_es_html"]
        nums = re.findall(r'<input type="number"[^>]*>', h)
        self.assertGreater(len(nums), 18)
        for tag in nums:
            for attr in ("min=", "max=", "step=", "id="):
                self.assertIn(attr, tag, tag)
        for k in ("cooldown_s", "max_seconds", "lead_s", "tail_s"):
            self.assertRegex(h, rf'type="number"[^>]*data-c="anum"[^>]*data-k="{k}"')
        t = _strip(h)
        self.assertIn("Entre 0 y 86400 s. Vacío = usa 60 s (valor de fábrica).", t)
        self.assertIn("Entre 1 y 120 s. Vacío = usa 8 s", t)
        self.assertIn("Vacío = usa 120 s.", t)                                                # notify.min_gap_s default
        self.assertRegex(h, r'<input type="number"[^>]*data-k="retries"[^>]*step="1"')        # integer fields step by 1
        self.assertIn("heredado: 8", h)                                                       # inherited value as placeholder

    def test_notify_recipients_are_checkboxes_and_free_text_has_examples(self):
        h = self.out["f_es_html"]
        self.assertRegex(h, r'data-c="obto" data-ctx="alert:a1" data-key="notify" data-s="notifier1"')
        self.assertIn('placeholder="Ejemplo: Perro en la mesa"', h)
        self.assertIn('placeholder="Ejemplo: desconocido"', h)
        t = _strip(h)
        self.assertIn("Primera línea del mensaje, en negrita. Texto simple de una línea", t)
        self.assertIn("Marca a quién llega el mensaje", t)
        o = self.out
        self.assertEqual(o["g_to"], ["notifier2"])                                            # a recipient not defined any more is kept, visible and removable
        self.assertFalse(o["g_to_empty"])                                                     # none ticked = inherit (key removed)
        self.assertEqual(o["g_gap_after_bad"], 90)                                            # out of range never stored
        self.assertIn("Pon un valor entre 0 y 86400 s", o["g_gap_msg"])
        self.assertEqual(o["g_retries_after_float"], 4)

    def test_tts_text_is_a_textarea_with_example_and_estimate(self):
        h = self.out["f_es_html"]
        m = re.search(r'<textarea id="in-st-a1-5-text"[^>]*>', h)
        self.assertIsNotNone(m)
        self.assertIn('placeholder="Ejemplo: Hola {name}, bienvenido."', m.group(0))
        self.assertRegex(h, r'id="c-st-a1-5-text">\d+ caracteres · ≈ [\d.]+ s de voz</div>')
        t = _strip(h)
        self.assertIn("Lo que dirá la voz, escrito como se habla", t)
        self.assertIn("No uses {name} aquí", t)
        self.assertRegex(self.out["a_html"], r'<textarea id="in-au-note-a1"[^>]*placeholder="Ejemplo: Para el perro')   # note = prose = textarea

    def test_speaker_fields_are_radios_and_selects(self):
        h = self.out["f_es_html"]
        self.assertRegex(h, r'<input type="radio" name="spc-cam1" value="opus" data-c="spf" data-cam="cam1" data-k="codec" checked>')
        self.assertRegex(h, r'<input type="radio" name="spc-cam2" value="pcma"[^>]*checked>')
        self.assertRegex(h, r'<select id="in-spk-cam1-rate" data-c="spf" data-cam="cam1" data-k="rate"')
        self.assertIn("opus — la mayoría de las cámaras", _strip(h))
        self.assertRegex(h, r'<option value="48000" selected>48000 Hz</option>')
        # a template that is not in the list shows the "another name" field with its example
        self.assertRegex(h, r'<option value="__other" selected>Otro nombre…</option>')
        self.assertRegex(h, r'data-free="speaker-input"[^>]*value="otra_plantilla"[^>]*placeholder="Ejemplo: speaker2x"')
        self.assertRegex(h, r'<select id="spk-new"')
        o = self.out
        self.assertEqual(o["h_cam1"], {"codec": "pcma", "rate": 8000, "header_rate": 8000, "input": "speaker2x"})
        self.assertTrue(o["h_other_flag"])
        self.assertRegex(o["h_other_html"], r'<input type="text" id="in-spk-cam1-input-name"')
        self.assertIn("Usa solo letras", o["h_bad_msg"])
        self.assertEqual(o["h_bad_kept"], "speaker2x")
        self.assertEqual(o["h_tpl"], "mi-plantilla_2")
        self.assertFalse(o["h_file_removed"])                                                # choosing "file" removes the key (it is the default)
        self.assertEqual(o["h_cleared"], {"codec": "pcma"})
        self.assertIn("Pon un valor entre 8000 y 48000 Hz", o["h_rate_range_msg"])

    # ---------------------------------------------------------------- round trip -> alerts.json -> validator
    def test_everything_written_by_the_editors_validates(self):
        acfg = copy.deepcopy(self.out["final_alerts"])
        a1 = acfg["alerts"]["a1"]
        self.assertEqual(a1["cooldown_s"], 120)
        self.assertEqual(a1["max_seconds"], 12)
        self.assertEqual(a1["lead_s"], 0.5)
        self.assertEqual(a1["note"], "Para el perro del mostrador")
        self.assertEqual(a1["notify"]["to"], ["notifier1"])
        self.assertEqual(a1["notify"]["min_gap_s"], 90)
        self.assertEqual(a1["notify"]["title"], "Perro en la mesa")
        self.assertEqual(a1["clip"], {"pre_s": 12, "retries": 4})
        self.assertEqual(a1["names"], {"person1": "Person 1"})            # the "insert example" of the names editor
        errors, warnings, eff = _validate(acfg)
        self.assertEqual(errors, [], errors)
        alert_player, _ = _tracker_modules()
        player = alert_player.Player(copy.deepcopy(acfg))                                  # the real player accepts the file
        self.assertEqual(player.cfg["alerts"]["a1"]["steps"][0]["type"], "beeps")

    def test_defaults_editor_writes_alert_defaults(self):
        o = self.out
        d = o["i_def_filled"]
        self.assertEqual(d["speakers"], ["cam1", "cam2"])
        self.assertEqual(d["schedule"], ["20:00-07:00"])
        self.assertEqual((d["cooldown_s"], d["max_seconds"]), (45, 10))
        self.assertEqual(d["notify"], {})
        errors, _, _ = _validate({**o["def_alerts"], "alert_defaults": d, "alerts": {"a1": {"steps": [{"type": "beeps"}]}}})
        self.assertEqual(errors, [], errors)
        self.assertFalse(o["i_def_after_clear"])                                           # emptied defaults are not left behind as `{}`
        t = _strip(o["i_def_html"])
        self.assertIn("Estos valores los usan todas las alertas", t)
        self.assertIn("Siempre (sin horario)", t)
        self.assertIn("Quitar este valor", t)
        self.assertNotRegex(o["i_def_html"], r'id="in-alert_defaults')                    # the old generic key table (text inputs + Set/Reset) is gone

    # ---------------------------------------------------------------- copy / structure / i18n
    def test_every_disabled_control_states_why(self):
        self.assertEqual(self.out["f_disabled_es"], [])
        self.assertEqual(self.out["f_disabled_en"], [])
        self.assertIn("No hay valor puesto aquí: ya se usa el de fábrica", self.out["f_es_html"])

    def test_lead_and_tail_are_audio_settings_not_video(self):
        h = self.out["f_es_html"]
        clip = h[h.index("5. Clip de video"):h.index("Opciones avanzadas")]
        self.assertNotIn("lead_s", clip)
        adv = h[h.index("Opciones avanzadas"):h.index("Cómo probar esta alerta")]
        self.assertIn("lead_s", adv)
        self.assertIn("Vacío = 0.2 s", _strip(adv))

    def test_new_keys_es_en_parity(self):
        es, en = self.out["i18n"]["es"], self.out["i18n"]["en"]
        self.assertEqual(sorted(es), sorted(en))
        new = [k for k in es if re.match(r"au_(cat|pre|prev|step|meter|tts|level|mel|def|num_(range|inh)|e_range|obj|to|title|unknown|sp|new|note_(ph|count)|nm|lead|tail|max_help)", k)]
        self.assertGreater(len(new), 120)
        for k in new:
            self.assertTrue(es[k].strip() and en[k].strip(), k)
            self.assertEqual(sorted(re.findall(r"\{(\w+)\}", es[k])), sorted(re.findall(r"\{(\w+)\}", en[k])), k)
        same = [k for k in new if es[k] == en[k] and len(es[k]) > 12]
        self.assertEqual(same, [], "untranslated new strings")
        body = re.sub(r'^\s*"au_[a-z_0-9]+":.*$', "", self.src, flags=re.M)
        used = set(re.findall(r'"(au_[a-z_0-9]+)"', body)) | {f"au_{x}_{y}" for x in ("cool", "lead", "tail", "max") for y in ("label", "help")}
        for tpl in set(re.findall(r"(au_[a-z_0-9]*\$\{[^}]*\}[a-z_0-9]*)", body)):
            if len(tpl.split("$")[0]) > 3:
                rx = re.compile("^" + re.sub(r"\\\$\\\{[^}]*\\\}", "[a-z0-9]+", re.escape(tpl)) + "$")
                used |= {k for k in es if rx.match(k)}
        self.assertEqual([k for k in new if k not in used], [], "new keys never used")
        self.assertEqual([k for k in used if k not in es], [], "keys used but not defined")

    def test_language_switch_translates_the_new_ui(self):
        en = _strip(self.out["f_en_html"])
        for w in ("Add a sound", "Ready-made sounds", "Little bell", "Sounds like: 4 short beeps at 1200 Hz", "Simulate a small speaker",
                  "The preview is made by this browser and is only approximate", "Between 0 and 86400 s.", "Tick who receives the message"):
            self.assertIn(w, en, w)
        for w in ("Agregar un sonido", "Escuchar", "Sonidos listos"):
            self.assertNotIn(w, en, w)
        for k in ("f_es_text", "f_en_text"):
            self.assertNotRegex(self.out[k], r"\bau_[a-z_]+\b")

    def test_no_hard_coded_text_in_the_new_templates(self):
        for a, b in (("  numInput(o) {", "  previewStop() {"), ("  rObjForm(kind, ctx) {", "  objChange(d, el) {"), ("  spkField(cam, sp, f, issues) {", "  speakerClick(a, d) {")):
            region = re.sub(r'<code class="key">[^<]*</code>', "", self.src[self.src.index(a):self.src.index(b)])
            for m in re.finditer(r">([^<>${}\n]*[A-Za-zÁ-úñ]{3,}[^<>${}\n]*)<", region):
                self.fail(f"hard-coded text in template: {m.group(1)!r}")
            for m in re.finditer(r'(?:aria-label|title|placeholder)="([^"$]*[A-Za-z]{3,}[^"$]*)"', region):
                self.fail(f"hard-coded attribute text: {m.group(1)!r}")

    def test_informational_notes_are_not_errors(self):
        h = self.out["f_es_html"]
        self.assertNotRegex(h, r'class="(err|warn)"[^>]*>[^<]*(≈|aproximad|voz)')
        self.assertRegex(h, r'class="info">ℹ [^<]*(8 kHz|aproximada)')

    def test_labels_are_tied_to_controls(self):
        h = self.out["f_es_html"]
        for m in re.finditer(r'<(?:input|select|textarea)\b[^>]*\sid="(in-[^"]+)"', h):
            tag = re.search(r"<[^>]*\sid=\"%s\"[^>]*>" % re.escape(m.group(1)), h).group(0)
            self.assertTrue(f'for="{m.group(1)}"' in h or "aria-label=" in tag, m.group(1))   # every id'd control has its <label for> (or an aria-label)
        for m in re.finditer(r'<input type="radio"[^>]*data-c="(stndur|spf|asm)"', h):
            before = h[:m.start()]
            self.assertGreater(before.rfind("<label"), before.rfind("</label>"), m.group(0))   # radios live inside their <label>


if __name__ == "__main__":
    unittest.main()
