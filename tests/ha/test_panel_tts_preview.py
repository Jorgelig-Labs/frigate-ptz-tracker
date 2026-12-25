"""Panel: "Try this voice" (Node render tests, skipped without node). Same harness as test_panel_alerts_sounds.

* Rendering never creates an AudioContext nor calls the websocket: audio only starts from a click.
* The click creates the context synchronously, asks `ptz_tracker/tts_preview` with the step's own text ({name} stays for
  the server to substitute), decodes and plays; the small-speaker checkbox adds the 3.4 kHz low-pass.
* Server unreachable / timeout / rate limited / bad config / websocket error: an informational message, the context is
  closed, nothing is left "playing".
* Cap: more than 300 characters or no text -> disabled button with its reason, no websocket call.
* Same button again = Stop; a repeat of the same text is served from the panel cache; ES/EN parity for every `tp_*` key.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_panel_alerts_sounds as base  # noqa: E402

JS = base.JS
HEAD = base.HARNESS[:base.HARNESS.index("(async () => {")]

BODY = r"""
class Ctx2 extends FakeCtx {
  decodeAudioData(buf, ok, bad) { this.decoded = buf.byteLength; if (globalThis.__decodeFail) { bad(new Error("bad")); return undefined; } ok({ duration: 1.5 }); return undefined; }
  createBufferSource() { const s = { connect() {}, started: false, onended: null, start() { this.started = true; } }; (this.sources = this.sources || []).push(s); return s; }
}
const WAV = Buffer.from("RIFF....WAVEfmt ").toString("base64");
let calls = [];
let answer = async () => ({ ok: true, wav_b64: WAV, seconds: 1.5, rate: 22050, bytes: 100, truncated: false, max_seconds: 12 });
async function mk(lang) {
  const p = await make(lang); p.tab = "alerts"; p.render(); await tick(); pick(p, "a1"); al(p, "a1").steps = [];
  p.hass = { language: lang || "es", states: {}, callWS: async (m) => {
    if (m.type === "ptz_tracker/tts_preview") { calls.push(m); return answer(m); }
    if (m.type === "ptz_tracker/overview") return J(FX.overview);
    if (m.type === "ptz_tracker/config") return { ok: true, current: J(FX.current) };
    return { ok: true };
  } };
  return p;
}
const btn = (p, k) => (html(p).match(new RegExp(`<button data-a="au-tts-try"[^>]*data-k="${k}"[^>]*>[^<]*</button>`)) || [""])[0];
const addTts = (p, extra) => { click(p, { a: "st-add", n: "a1", t: "tts" }); Object.assign(al(p, "a1").steps[0], extra || {}); p.render(); };
const tryClick = (p, k) => click(p, { a: "au-tts-try", n: "a1", i: "0", k: k || "text" });

(async () => {
  // ---- 1. nothing happens by itself
  let p = await mk("es"); globalThis.AudioContext = Ctx2; addTts(p);
  out.r_ctx = made.length; out.r_calls = calls.length;
  out.r_btn = btn(p, "text"); out.r_anon_btn = btn(p, "text_anon"); out.r_text = text(p);

  // ---- 2. click -> context now, request, decode, play
  made.length = 0; calls = [];
  tryClick(p); out.c_ctx_sync = made.length; out.c_resumed = made[0].resumed; out.c_loading_text = text(p).includes("Generando la voz"); out.c_pressed = /aria-pressed="true"/.test(btn(p, "text"));
  await tick();
  out.c_calls = calls.map((m) => ({ type: m.type, text: m.text, keys: Object.keys(m).sort() }));
  out.c_decoded = made[0].decoded > 0; out.c_started = !!(made[0].sources && made[0].sources[0].started); out.c_filters = made[0].filters.length;
  out.c_playing_text = text(p).includes("Reproduciendo la voz (≈ 1.5 s)"); out.c_closed = made[0].closed;
  out.c_note = /8 kHz/.test(text(p)) && /Maria/.test(text(p));

  // ---- 3. stop (same button) and cache (same text, no second request)
  tryClick(p); out.s_closed = made[0].closed; out.s_state = JSON.stringify(p.ttsState); out.s_prev = p.prev;
  tryClick(p); await tick(); out.s_calls_after_repeat = calls.length; out.s_ctx = made.length;

  // ---- 4. small speaker simulation
  p.previewStop(); p.prevSim = true; made.length = 0; calls = []; p.ttsCache.clear(); p.render(); out.sim_hint = text(p).includes("simulación de bocina pequeña");
  tryClick(p); await tick(); out.sim_filter = made[0].filters.map((f) => [f.type, f.frequency.value]);
  p.previewStop(); p.prevSim = false;

  // ---- 5. errors stay informational
  out.errs = {};
  for (const [name, ans] of [
    ["unreachable", { ok: false, error: "tts_unreachable", unreachable: true, errors: ["x"] }],
    ["timeout", { ok: false, error: "tts_timeout", unreachable: true, errors: ["x"] }],
    ["rate", { ok: false, error: "rate_limited", retry_after: 7, errors: ["x"] }],
    ["busy", { ok: false, error: "busy", errors: ["x"] }],
    ["config", { ok: false, error: "bad_tts_config", errors: ["x"] }],
    ["bad_audio", { ok: false, error: "bad_audio", errors: ["x"] }],
    ["unavail", { ok: false, unavailable: true, errors: ["no config"] }],
    ["other", { ok: false, error: "weird", errors: ["boom"] }],
  ]) {
    p.ttsCache.clear(); made.length = 0; answer = async () => ans; tryClick(p); await tick();
    out.errs[name] = { text: text(p).match(/ℹ [^ℹ]*/g)?.filter((x) => !/Generando|Reproduciendo/.test(x)).join(" ") || "", closed: made[0].closed, state: p.ttsState["a1:0:text"].s, pressed: /aria-pressed="true"/.test(btn(p, "text")), prev: p.prev };
  }
  p.ttsCache.clear(); made.length = 0; answer = async () => { throw new Error("Unauthorized"); }; tryClick(p); await tick();
  out.ws_err = { text: text(p).includes("No se pudo pedir la voz: Unauthorized"), closed: made[0].closed };
  p.ttsCache.clear(); made.length = 0; answer = async () => ({ ok: true, wav_b64: WAV, seconds: 1, truncated: false, max_seconds: 12 }); globalThis.__decodeFail = true; tryClick(p); await tick();
  out.decode_err = { text: text(p).includes("no pudo reproducir el audio"), closed: made[0].closed }; globalThis.__decodeFail = false;
  answer = async () => ({ ok: true, wav_b64: WAV, seconds: 12, truncated: true, max_seconds: 12 }); p.ttsCache.clear(); tryClick(p); await tick();
  out.trunc = /se cortó a 12 s/.test(text(p)); p.previewStop();

  // ---- 6. caps and disabled states
  calls = []; made.length = 0;
  al(p, "a1").steps[0].text = "x".repeat(301); p.render(); out.long_btn = btn(p, "text"); tryClick(p); await tick(); out.long_calls = calls.length; out.long_ctx = made.length;
  al(p, "a1").steps[0].text = "x".repeat(300); p.render(); out.max_btn = btn(p, "text");
  al(p, "a1").steps[0].text = "  "; p.render(); out.empty_btn = btn(p, "text"); tryClick(p); out.empty_calls = calls.length;
  al(p, "a1").steps[0].text = "Hola"; al(p, "a1").steps[0].text_anon = ""; p.render(); out.no_anon_btn = btn(p, "text_anon");
  delete globalThis.AudioContext; p.render(); out.unsup_btn = btn(p, "text"); globalThis.AudioContext = Ctx2;

  // ---- 7. another preview stops the voice; stale answer after Stop is ignored
  al(p, "a1").steps[0].text = "Hola {name}"; al(p, "a1").steps[0].text_anon = "Hola"; p.render(); p.ttsCache.clear(); made.length = 0;
  let release; answer = () => new Promise((r) => { release = () => r({ ok: true, wav_b64: WAV, seconds: 1, max_seconds: 12 }); });
  tryClick(p); tryClick(p); release(); await tick();
  out.stale = { closed: made[0].closed, started: !!(made[0].sources && made[0].sources[0]), state: JSON.stringify(p.ttsState) };
  answer = async () => ({ ok: true, wav_b64: WAV, seconds: 1, max_seconds: 12 }); p.ttsCache.clear(); made.length = 0;
  tryClick(p, "text_anon"); await tick(); out.anon_call = calls[calls.length - 1].text;
  click(p, { a: "au-play", scope: "step", n: "a1", i: "0" }); out.other_stops_voice = made[0].closed;

  // ---- 8. English
  const q = await mk("en"); globalThis.AudioContext = Ctx2; addTts(q); out.en_btn = btn(q, "text") + " " + text(q).includes("The real speaker may sound different");
  made.length = 0; answer = async () => ({ ok: false, error: "tts_unreachable", unreachable: true, errors: ["x"] }); tryClick(q); await tick();
  out.en_err = /could not reach the voice server \(informational only\)/.test(text(q));

  out.i18n = { es: {}, en: {} };
  for (const l of ["es", "en"]) for (const [k, v] of Object.entries(I18N[l])) if (k.startsWith("tp_")) out.i18n[l][k] = v;
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PanelTtsPreviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            h, f = os.path.join(d, "h.js"), os.path.join(d, "f.json")
            with open(h, "w") as fh:
                fh.write(HEAD + BODY)
            with open(f, "w") as fh:
                json.dump(base.FIXTURE, fh)
            r = subprocess.run(["node", h, JS, f], capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            raise AssertionError(r.stderr)
        cls.out = json.loads(r.stdout.strip().splitlines()[-1])
        with open(JS, encoding="utf8") as fh:
            cls.src = fh.read()

    def test_nothing_plays_or_is_requested_by_rendering(self):
        o = self.out
        self.assertEqual((o["r_ctx"], o["r_calls"]), (0, 0))
        self.assertIn("🔊 Probar esta voz", o["r_btn"])
        self.assertNotIn("disabled", o["r_btn"])
        self.assertIn("Probar el texto sin nombre", o["r_anon_btn"])        # the example step has text_anon
        self.assertIn("La voz la genera el servidor de voz y suena en este navegador", o["r_text"])
        self.assertIn("8 kHz", o["r_text"])                                  # the real speaker may sound different
        self.assertIn("{name} se dice como «Maria»", o["r_text"])            # sample name is explained
        self.assertNotIn("autoplay", self.src.lower())

    def test_click_creates_context_synchronously_and_plays(self):
        o = self.out
        self.assertEqual(o["c_ctx_sync"], 1)                                  # inside the gesture, before any await
        self.assertTrue(o["c_resumed"])
        self.assertTrue(o["c_loading_text"])
        self.assertTrue(o["c_pressed"])
        self.assertEqual(o["c_calls"], [{"type": "ptz_tracker/tts_preview", "text": "Hola {name}, bienvenido.",
                                         "keys": ["entry_id", "text", "type"]}])   # only the step's text: no voice / path / url
        self.assertTrue(o["c_decoded"] and o["c_started"])
        self.assertEqual(o["c_filters"], 0)                                   # plain playback unless the checkbox is on
        self.assertTrue(o["c_playing_text"])
        self.assertFalse(o["c_closed"])
        self.assertTrue(o["c_note"])
        body = self.src[self.src.index("  ttsTryClick(d) {"):self.src.index("  // ---- browser preview (WebAudio).")]
        self.assertEqual(len(re.findall(r"makeAudioCtx\(\)", body)), 1)
        self.assertEqual(len(re.findall(r"new AC\(\)", self.src)), 1)

    def test_stop_and_cache(self):
        o = self.out
        self.assertTrue(o["s_closed"])
        self.assertEqual(o["s_state"], "{}")
        self.assertIsNone(o["s_prev"])
        self.assertEqual(o["s_calls_after_repeat"], 1)                        # replay of the same text: served from cache
        self.assertEqual(o["s_ctx"], 2)

    def test_small_speaker_simulation(self):
        self.assertTrue(self.out["sim_hint"])
        self.assertEqual(self.out["sim_filter"], [["lowpass", 3400]])

    def test_every_failure_is_informational_and_cleans_up(self):
        e = self.out["errs"]
        expect = {"unreachable": "solo informativo", "timeout": "no respondió a tiempo", "rate": "espera 7 s",
                  "busy": "otra prueba de voz", "config": "«tts» no es válida", "bad_audio": "no es audio válido",
                  "unavail": "no publicó su configuración", "other": "boom"}
        self.assertEqual(sorted(e), sorted(expect))
        for k, frag in expect.items():
            self.assertIn(frag, e[k]["text"], k)
            self.assertTrue(e[k]["closed"], k)                                # context closed, nothing keeps playing
            self.assertEqual(e[k]["state"], "info", k)
            self.assertFalse(e[k]["pressed"], k)
            self.assertIsNone(e[k]["prev"], k)
        self.assertIn("Home Assistant", e["unreachable"]["text"])
        self.assertTrue(self.out["ws_err"]["text"] and self.out["ws_err"]["closed"])      # e.g. a non-admin refusal
        self.assertTrue(self.out["decode_err"]["text"] and self.out["decode_err"]["closed"])
        self.assertTrue(self.out["trunc"])

    def test_caps_and_disabled_reasons(self):
        o = self.out
        self.assertRegex(o["long_btn"], r'disabled title="La prueba admite hasta 300 caracteres')
        self.assertEqual((o["long_calls"], o["long_ctx"]), (0, 0))
        self.assertNotIn("disabled", o["max_btn"])                            # exactly 300 is allowed
        self.assertRegex(o["empty_btn"], r'disabled title="Escribe un texto')
        self.assertEqual(o["empty_calls"], 0)
        self.assertEqual(o["no_anon_btn"], "")                                # no second button without text_anon
        self.assertRegex(o["unsup_btn"], r'disabled title="Este navegador')

    def test_stop_while_loading_ignores_the_late_answer(self):
        s = self.out["stale"]
        self.assertTrue(s["closed"])
        self.assertFalse(s["started"])
        self.assertEqual(s["state"], "{}")
        self.assertEqual(self.out["anon_call"], "Hola")
        self.assertTrue(self.out["other_stops_voice"])

    def test_english(self):
        self.assertIn("🔊 Try this voice", self.out["en_btn"])
        self.assertTrue(self.out["en_btn"].endswith("true"))
        self.assertTrue(self.out["en_err"])

    def test_i18n_parity(self):
        es, en = self.out["i18n"]["es"], self.out["i18n"]["en"]
        self.assertEqual(sorted(es), sorted(en))
        self.assertGreaterEqual(len(es), 25)
        for k in es:
            self.assertEqual(sorted(re.findall(r"\{(\w+)\}", es[k])), sorted(re.findall(r"\{(\w+)\}", en[k])), k)
            self.assertNotEqual(es[k], en[k], k)


if __name__ == "__main__":
    unittest.main()
