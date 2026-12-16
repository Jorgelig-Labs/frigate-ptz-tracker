"""History tab (Node render tests, skipped without node): incidents grouped from alert journal rows, identity chips
in words, clip states (ready / preparing / processing / failed / lost / expired / none), filters (camera, alert,
person, unknown only, not-sounded), empty / error / unavailable / admin states, lazy media signing (no clip request
before "Play"), detail with back + previous/next, the "N new alerts" banner and auto-paging with `until`."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
JS = os.path.join(ROOT, "custom_components", "ptz_tracker", "frontend", "ptz-tracker-panel.js")
NOW = 1797400000.0   # fixed clock (seconds)

HARNESS = r"""
const fs = require("fs");
for (const k of ["localStorage", "sessionStorage"]) {
  const m = new Map(); try { Object.defineProperty(globalThis, k, { configurable: true, value: {
    getItem: (x) => (m.has(x) ? m.get(x) : null), setItem: (x, v) => m.set(x, String(v)), removeItem: (x) => m.delete(x) } }); } catch (e) {}
}
class Node0 { constructor(){ this.innerHTML = ""; this.l = {}; } addEventListener(t, f){ this.l[t] = f; } querySelector(){ return null; } }
globalThis.HTMLElement = class { attachShadow(){ this.shadowRoot = new Node0(); return this.shadowRoot; } };
let Panel; globalThis.customElements = { define(n, c){ Panel = c; } };
globalThis.confirm = () => true; globalThis.setInterval = () => 0; globalThis.clearInterval = () => 0; globalThis.setTimeout = () => 0;
eval(fs.readFileSync(process.argv[2], "utf8") + "\n;globalThis.groupIncidents = groupIncidents; globalThis.confWord = confWord; globalThis.journalText = journalText; globalThis.buildIncidents = buildIncidents; globalThis.I18N = I18N;");
const FX = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const NOW = FX.now * 1000;
const out = {};
const J = (o) => JSON.parse(JSON.stringify(o));
const click = (p, ds) => p.onClick({ target: { closest: () => ({ dataset: ds }) } });
const change = (p, el) => p.onChange({ target: { dataset: {}, ...el } });
const html = (p) => p.shadowRoot.innerHTML;
const text = (p) => html(p).replace(/<pre>[\s\S]*?<\/pre>/g, " ").replace(/<[^>]+>/g, " ").replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/\s+/g, " ");
const cards = (p) => (html(p).match(/data-a="h-open" data-k=/g) || []).length;
const tick = async () => { for (let i = 0; i < 8; i++) await new Promise((r) => setImmediate(r)); };
async function make(o = {}) {
  const p = new Panel();
  p.panel = { config: { entry_id: "e1" } };
  p.sent = []; p.journalCalls = [];
  p.hNow = () => NOW;
  p.hass = { language: o.lang || "es", states: {}, callWS: async (m) => {
    p.sent.push(J(m));
    if (m.type === "ptz_tracker/overview") return J(FX.overview);
    if (m.type === "ptz_tracker/config") return { ok: true, current: J(FX.current) };
    if (m.type === "ptz_tracker/frigate_labels") return { available: false };
    if (m.type === "ptz_tracker/journal") { p.journalCalls.push(J(m)); return o.journal ? o.journal(m, p) : { ok: true, items: J(FX.rows) }; }
    if (m.type === "ptz_tracker/media") {
      const items = {};
      for (const it of m.items) {
        const l = {};
        for (const w of m.want) if (w !== "state") l[w] = `/api/ptz_tracker/media/${w}/${/^export/.test(w) ? it.export_id : it.event_id}?authSig=SIG`;
        if (m.want.includes("state") && it.export_id) l.export_state = FX.export_states[it.export_id] || "expired";
        items[it.key] = l;
      }
      return { ok: true, frigate: true, ttl: 300, items };
    }
    return { ok: true };
  } };
  await tick();
  p.tab = "history";
  return p;
}
(async () => {
  // ---------------------------------------------------------------- A. incidents, chips, states (Spanish)
  let p = await make();
  await p.hLoad(); await tick(); p.render();
  const t = text(p);
  out.cards = cards(p);
  out.first_journal = p.journalCalls[0];
  out.title = /Historial de alertas/.test(t);
  out.tab_names = /Historial/.test(t) && /Bitácora técnica/.test(t) && /Configurar alertas/.test(t);
  out.no_savebar = !/class="savebar/.test(html(p));
  out.one_card_full = /Desconocido/.test(t) && /Sonó · ✓ Aviso enviado/.test(t) && /Clip listo · 0:20/.test(t);
  out.repeats = /Sonó 3 veces/.test(t);
  out.failed = /No se pudo crear el clip/.test(t);
  out.pending = /Preparando clip…/.test(t);
  out.lost = /Clip no disponible/.test(t);
  out.expired = /Clip ya no disponible/.test(t);
  out.processing = /Procesando clip…/.test(t);
  out.known_very_high = /Sam · seguridad muy alta/.test(t);
  out.known_high = /Robin · seguridad alta/.test(t);
  out.candidate = /Posible Alex · sin confirmar/.test(t);
  out.silenced = /En silencio/.test(t);
  out.test_card = /Prueba/.test(t) && /Sin foto: esta alerta no tiene un evento de Frigate asociado./.test(t);
  out.skipped_hidden = !/No sonó: fuera de horario/.test(t);
  out.never_exported = !/exportado/i.test(t);
  out.no_tech_keys = !/alert_played|obj_id|export_id|"http"|\bscore\b|0\.97|0\.87/.test(t);
  const dogCard = html(p).split('<button class="hcard').find((c) => c.includes(`data-k="${FX.k.dg2}|perro_x"`)) || "";
  out.dog_no_chip = !!dogCard && !/hchip/.test(dogCard) && !/Desconocido/.test(dogCard) && /Perro · Zona b/.test(dogCard.replace(/<[^>]+>/g, " "));
  out.days = /HOY/i.test(t) && /AYER/i.test(t);
  out.time_24h = /\b\d{2}:\d{2}\b/.test(t) && !/p\.\s?m\.|a\.\s?m\./.test(t);
  out.count = (t.match(/\d+\+? alertas?/) || [""])[0];
  // media: the list only asks for states (and thumbnails via the observer), never a clip
  await p.hThumbs(p.hVisible().map((i) => i.key)); await tick(); p.render();
  out.thumb_src = /<img data-hthumb="[^"]+" src="\/api\/ptz_tracker\/media\/thumb\/[^"]+\?authSig=SIG"/.test(html(p));
  out.wants_before_play = [...new Set(p.sent.filter((m) => m.type === "ptz_tracker/media").flatMap((m) => m.want))].sort();

  // ---------------------------------------------------------------- B. detail, play on demand, prev/next, also
  const keyA = FX.k.aaa + "|alarma";
  click(p, { a: "h-open", k: keyA }); await tick(); p.render();
  out.detail = /‹ Atrás/.test(text(p)) && /Ver clip/.test(text(p)) && /20 s · se descarga al tocar/.test(text(p)) && /No coincide con ninguna persona registrada./.test(text(p));
  out.detail_photo = /data-hphoto="[^"]+" src="\/api\/ptz_tracker\/media\/snapshot\//.test(html(p));
  out.detail_downloads = /href="\/api\/ptz_tracker\/media\/snapshot_dl\/[^"]+" download/.test(html(p)) && /href="\/api\/ptz_tracker\/media\/export_dl\/[^"]+" download/.test(html(p));
  out.no_video_before_play = !/<video/.test(html(p));
  out.wants_after_open = [...new Set(p.sent.filter((m) => m.type === "ptz_tracker/media").flatMap((m) => m.want))].sort();
  out.timeline = /Qué pasó/.test(text(p)) && /Detectado/.test(text(p)) && /Sonó en: Cam1/.test(text(p)) && /Aviso enviado/.test(text(p)) && /Clip programado/.test(text(p));
  out.tech_folded = /<details><summary>Ver detalles técnicos<\/summary><pre>/.test(html(p));
  click(p, { a: "h-play" }); await tick(); p.render();
  out.video = /<video controls playsinline preload="metadata"[^>]* src="\/api\/ptz_tracker\/media\/export\/cam1_aaa\?authSig=SIG"/.test(html(p)) && !/autoplay/.test(html(p));
  out.play_signed_export = p.sent.filter((m) => m.type === "ptz_tracker/media").pop().want.includes("export");
  const vis = p.hVisible().map((i) => i.key); const ia = vis.indexOf(keyA);
  click(p, { a: "h-next" }); await tick();
  out.next = p.h.sel === vis[ia + 1];
  click(p, { a: "h-prev" }); await tick();
  out.prev = p.h.sel === keyA;
  click(p, { a: "h-open", k: FX.k.lll + "|alarma" }); await tick(); p.render();
  out.also = /También: «Saludo» \(\d{2}:\d{2}\)/.test(text(p));
  click(p, { a: "h-open", k: FX.k.ggg + "|saludo" }); await tick(); p.render();
  out.cand_long = /Parece Alex, pero el sistema no está seguro \(87 %\). Se trató como desconocido./.test(text(p));
  click(p, { a: "h-open", k: FX.k.bbb + "|alarma" }); await tick(); p.render();
  out.failed_detail = /Frigate no tenía grabación de ese momento./.test(text(p)) && /Ver grabación del evento/.test(text(p)) && !/El clip todavía no está listo./.test(text(p));
  click(p, { a: "h-event" }); await tick(); p.render();
  out.event_clip = html(p).includes(`src="/api/ptz_tracker/media/event_clip/${FX.k.bbb}?authSig=SIG"`) && /puede ser más larga o distinta/.test(text(p));
  click(p, { a: "h-open", k: FX.k.ccc + "|alarma" }); await tick(); p.render();
  out.pending_detail = /Preparando el clip. Suele tardar unos minutos./.test(text(p)) && /El clip todavía no está listo./.test(text(p)) && /data-a="h-event"/.test(html(p)) === false;
  click(p, { a: "h-open", k: FX.k.fff + "|saludo" }); await tick(); p.render();
  out.known_long = /Es Sam. Seguridad muy alta \(97 %\)./.test(text(p));
  click(p, { a: "h-back" }); await tick(); p.render();
  out.back_closes = p.h.sel === null && !/class="hist open"/.test(html(p));

  // ---------------------------------------------------------------- C. filters
  change(p, { value: "saludo", dataset: { hf: "alert" } }); await tick(); p.render();
  out.f_alert = cards(p);
  out.f_chip = /Alerta: Saludo ✕/.test(text(p)) && /Filtros \(1\)/.test(text(p));
  change(p, { value: "", dataset: { hf: "alert" } }); await tick();
  change(p, { type: "checkbox", checked: true, dataset: { hf: "unknownOnly" } }); await tick(); p.render();
  out.f_unknown = p.hVisible().every((i) => i.label === "person" && i.identity.kind !== "known") && p.hVisible().some((i) => i.identity.kind === "candidate");
  change(p, { type: "checkbox", checked: false, dataset: { hf: "unknownOnly" } }); await tick();
  change(p, { value: "sam", dataset: { hf: "person" } }); await tick(); p.render();
  out.f_person = p.hVisible().map((i) => i.identity.name);
  change(p, { value: "", dataset: { hf: "person" } }); await tick();
  change(p, { type: "checkbox", checked: true, dataset: { hf: "showSkipped" } }); await tick(); p.render();
  out.f_skipped = /No sonó: fuera de horario/.test(text(p)) && /class="hcard dim"/.test(html(p));
  change(p, { type: "checkbox", checked: false, dataset: { hf: "showSkipped" } }); await tick();
  const before = p.journalCalls.length;
  change(p, { value: "cam2", dataset: { hf: "camera" } }); await tick(); p.render();
  out.f_camera_server = p.journalCalls.length === before + 1 && p.journalCalls[before].camera === "cam2";
  change(p, { type: "checkbox", checked: true, dataset: { hf: "blur" } }); await tick(); p.render();
  out.blur = /class="hthumb blur"/.test(html(p)) && localStorage.getItem("ptz_tracker_blur") === "1";
  change(p, { type: "checkbox", checked: false, dataset: { hf: "blur" } });
  change(p, { value: "", dataset: { hf: "camera" } }); await tick();

  // ---------------------------------------------------------------- D. live update: banner vs insert
  const extra = { event: "alert_played", alert: "alarma", ts: FX.now - 5, results: [{ camera: "cam1", http: 200 }],
    hit: { camera: "cam1", zone: "zona_a", alert: "alarma", label: "person", obj_id: "1797399990.1-new", ts: FX.now - 5 } };
  p = await make({ journal: (m, pp) => ({ ok: true, items: J(pp.pollRows || FX.rows) }) });
  await p.hLoad(); await tick(); p.render();
  const n0 = cards(p);
  p.h.atTopStub = false; p.pollRows = [extra];
  await p.hPoll(); await tick(); p.render();
  out.poll_since = p.journalCalls[p.journalCalls.length - 1].since;
  out.banner = /1 alerta nueva · Ver/.test(text(p)) && cards(p) === n0;
  click(p, { a: "h-new" }); await tick(); p.render();
  out.banner_show = cards(p) === n0 + 1 && !/alerta nueva/.test(text(p));
  p.h.atTopStub = true; p.pollRows = [{ ...extra, ts: FX.now - 2, hit: { ...extra.hit, obj_id: "1797399995.1-new2", ts: FX.now - 2 } }];
  await p.hPoll(); await tick(); p.render();
  out.insert_top = cards(p) === n0 + 2 && /class="hcard hl"/.test(html(p)) && /Nueva alerta: Desconocido en Zona a./.test(text(p));

  // ---------------------------------------------------------------- E. empty / error / unavailable / admin
  p = await make({ journal: () => ({ ok: true, items: [] }) }); await p.hLoad(); p.render();
  out.empty = /Todo tranquilo/.test(text(p)) && /Ver últimos 30 días/.test(text(p));
  p.h.f.alert = "alarma"; p.render();
  out.empty_filtered = /No hay alertas con estos filtros/.test(text(p)) && /Quitar filtros/.test(text(p));
  p = await make({ journal: () => { throw new Error("The tracker did not answer in 20 s"); } }); await p.hLoad(); p.render();
  out.error = /No se pudo cargar el historial/.test(text(p)) && /Tus alertas no se perdieron/.test(text(p)) && /data-a="h-refresh"/.test(html(p)) && /Reintentar/.test(text(p));
  p = await make({ journal: () => ({ ok: false, unavailable: true, errors: ["no config"] }) }); await p.hLoad(); p.render();
  out.unavailable = /El historial no está activado/.test(text(p));
  p = await make({ journal: () => { const e = new Error("Unauthorized"); e.code = "unauthorized"; throw e; } }); await p.hLoad(); p.render();
  out.admin = /Solo administradores/.test(text(p));

  // ---------------------------------------------------------------- F. auto paging with until (filters leave < 10)
  const filler = []; for (let i = 0; i < 150; i++) filler.push({ event: "alert_skipped", reason: "schedule", alert: "perro_x", ts: FX.now - 100 - i,
    hit: { camera: "cam2", alert: "perro_x", label: "dog", obj_id: `${FX.now - 100 - i}.5-f${i}`, ts: FX.now - 100 - i } });
  p = await make({ journal: (m) => ({ ok: true, items: m.until ? J(FX.rows) : J(filler) }) }); await p.hLoad(); p.render();
  out.paging = p.journalCalls.length >= 2 && typeof p.journalCalls[1].until === "number" && p.journalCalls[1].until < FX.now - 248 && cards(p) > 5;

  // ---------------------------------------------------------------- G. English + pure helpers + technical log
  p = await make({ lang: "en" }); await p.hLoad(); p.render();
  out.en = /Alert history/.test(text(p)) && /Unknown/.test(text(p)) && /Technical log/.test(text(p)) && /Maybe Alex · not confirmed/.test(text(p));
  out.conf = [confWord(0.97), confWord(0.95), confWord(0.93), confWord(0.9), confWord(0.86), confWord(null)];
  const dup = groupIncidents([...FX.rows, ...FX.rows]).length === groupIncidents(FX.rows).length;
  out.dedupe = dup;
  out.jt_failed = journalText("es", { event: "alert_clip", alert: "x", http: 400, message: "No recordings found for time range" });
  out.jt_ok = journalText("es", { event: "alert_clip", alert: "x", http: 202, export_id: "e" });
  const esKeys = Object.keys(I18N.es).filter((k) => /^(h_|c_|tab_history)/.test(k)); const enKeys = new Set(Object.keys(I18N.en));
  out.i18n_missing_en = esKeys.filter((k) => !enKeys.has(k));
  console.log(JSON.stringify(out));
})().catch((e) => { console.log(JSON.stringify({ ...out, crash: String(e && e.stack || e) })); });
"""


def fixture():
    n = NOW
    keys = {}

    def oid(ago, suffix):   # Frigate-style object id ("<epoch>.<frac>-<suffix>") ago seconds before NOW
        keys[suffix] = f"{n - ago:.1f}-{suffix}"
        return keys[suffix]

    def hit(oid_, alert="alarma", cam="cam1", zone="zona_a", label="person", ts=None, **kw):
        return {"camera": cam, "zone": zone, "alert": alert, "label": label, "score": 0.84, "obj_id": oid_,
                "ts": ts if ts is not None else float(oid_.split("-")[0]) + 2, **kw}

    def played(h, alert="alarma", cam="cam1", dt=0.0):
        return {"event": "alert_played", "alert": alert, "ts": h["ts"] + dt, "results": [{"camera": cam, "http": 200}],
                "hit": {**h, "ts": h["ts"] + dt}}

    def sched(h, alert="alarma", due=None):
        return {"event": "alert_clip_scheduled", "alert": alert, "camera": h["camera"], "ts": h["ts"] + 0.1,
                "start": h["ts"] - 10, "end": h["ts"] + 10, "due": due if due is not None else h["ts"] + 400, "hit": h}

    def clip(h, alert="alarma", http=202, export_id=None, message="Export queued."):
        return {"event": "alert_clip", "alert": alert, "camera": h["camera"], "ts": h["ts"] + 200, "start": h["ts"] - 10,
                "end": h["ts"] + 10, "http": http, "export_id": export_id, "message": message, "hit": h}

    def notified(h, alert="alarma", http=201, identity=None):
        return {"event": "alert_notified", "alert": alert, "ts": h["ts"] + 3, "http": http, "message_id": "m" + h["obj_id"][-3:],
                "image": True, "identity": identity, "hit": h}

    rows = []
    a = hit(oid(1000, "aaa"))                                                     # (a) full: sounded, sent, clip ready
    rows += [played(a), notified(a), sched(a), clip(a, export_id="cam1_aaa")]
    b = hit(oid(4000, "bbb"))                                                     # (b) no recordings
    rows += [played(b), sched(b), clip(b, http=400, export_id=None, message="No recordings found for time range")]
    c = hit(oid(100, "ccc"), ts=n - 60)                                          # (c) recent, still preparing
    rows += [played(c), sched(c, due=n + 600)]
    d = hit(oid(6000, "ddd"))                                                     # (d) old, result never came
    rows += [played(d), sched(d, due=n - 6000 + 400)]
    e = hit(oid(2000, "dog"), alert="perro_x", cam="cam2", zone="zona_b", label="dog")   # (e) skipped by schedule
    rows += [{"event": "alert_skipped", "reason": "schedule", "alert": "perro_x", "ts": e["ts"], "hit": e}]
    f = hit(oid(3000, "fff"), alert="saludo", identity="sam", identity_score=0.97, silent=True)   # (f) silenced, known
    rows += [{"event": "alert_silenced", "alert": "saludo", "ts": f["ts"], "muted": ["cam1"], "hit": f}, sched(f, "saludo"),
             clip(f, "saludo", export_id="cam1_fff")]
    g = hit(oid(4000, "ggg"), alert="saludo", candidate="alex", identity_score=0.87)   # (g) candidate
    rows += [played(g, "saludo"), notified(g, "saludo", identity="alex? (87%)")]
    i = hit(oid(500, "dg2"), alert="perro_x", cam="cam2", zone="zona_b", label="dog")  # (i) dog that sounded
    rows += [played(i, "perro_x", "cam2")]
    j = {"camera": "cam1", "zone": "zona_a", "alert": "alarma", "label": "person", "ts": n - 7200, "test": True}   # (j)
    rows += [{"event": "alert_played", "alert": "alarma", "ts": n - 7200, "results": [{"camera": "cam1", "http": 200}], "hit": j}]
    k = hit(oid(5000, "kkk"))                                                     # (k) 3 plays, one incident
    rows += [played(k), played(k, dt=70), played(k, dt=140)]
    l1 = hit(oid(4000, "lll"))                                                    # (l) same object, two alerts
    l2 = hit(oid(4000, "lll"), alert="saludo", identity="robin", identity_score=0.91)
    rows += [played(l1), played(l2, "saludo")]
    m = hit(oid(100000, "mmm"))                                                     # (m) yesterday, export deleted
    rows += [played(m), sched(m), clip(m, export_id="cam1_mmm")]
    o = hit(oid(200, "ooo"))                                                     # (n) export still processing
    rows += [played(o), sched(o), clip(o, export_id="cam1_ooo")]
    rows.sort(key=lambda r: -(r.get("ts") or 0))
    current = {"rev": 1, "allow_write": True, "tracker": {"cameras": [{"name": "cam1"}, {"name": "cam2"}]},
               "alerts": {"alerts": {"alarma": {"notify": {"title": "Alarma zona"}}, "saludo": {"notify": {"title": "Saludo"}},
                                     "perro_x": {}},
                          "alert_defaults": {"clip": {"pre_s": 10, "post_s": 10, "delay_s": 60}, "notify": {"to": ["x"]}}},
               "schema": {}, "backups": []}
    return {"now": n, "k": keys, "rows": rows, "current": current, "overview": {"prefix": "tp", "online": True, "rev": 1, "cameras": {}},
            "export_states": {"cam1_aaa": "ready", "cam1_fff": "ready", "cam1_mmm": "expired", "cam1_ooo": "processing"}}


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PanelHistoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.mkdtemp()
        h, fx = os.path.join(d, "h.js"), os.path.join(d, "fx.json")
        with open(h, "w") as f:
            f.write(HARNESS)
        with open(fx, "w") as f:
            json.dump(fixture(), f)
        env = {**os.environ, "TZ": "America/New_York"}    # a non-UTC zone: day headers in local time
        r = subprocess.run(["node", h, JS, fx], capture_output=True, text=True, timeout=120, env=env)
        cls.out = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {"crash": r.stderr}

    def test_no_crash(self):
        self.assertNotIn("crash", self.out, self.out.get("crash"))

    def test_incidents_grouped(self):
        o = self.out
        # a, b, c, d, f, g, i(dog), j(test), k, l x2, m, n = 13 (the skipped one is hidden by default)
        self.assertEqual(o["cards"], 13)
        self.assertTrue(o["one_card_full"])
        self.assertTrue(o["repeats"])
        self.assertTrue(o["test_card"])
        self.assertTrue(o["skipped_hidden"])
        self.assertTrue(o["days"])
        self.assertTrue(o["time_24h"])
        self.assertEqual(o["count"], "13 alertas")
        self.assertTrue(o["dedupe"])
        self.assertEqual(o["first_journal"]["kind"], "alerts")
        self.assertAlmostEqual(o["first_journal"]["since"], NOW - 7 * 86400, delta=1)

    def test_identity_in_words(self):
        o = self.out
        self.assertTrue(o["known_very_high"])
        self.assertTrue(o["known_high"])
        self.assertTrue(o["candidate"])
        self.assertTrue(o["dog_no_chip"])
        self.assertTrue(o["cand_long"])
        self.assertEqual(o["conf"], ["very_high", "very_high", "high", "high", "medium", ""])
        self.assertTrue(o["no_tech_keys"])

    def test_clip_states(self):
        o = self.out
        for k in ("failed", "pending", "lost", "expired", "processing", "silenced", "never_exported", "failed_detail"):
            self.assertTrue(o[k], k)
        self.assertEqual(o["jt_failed"], "No se pudo crear el clip de «x»")
        self.assertEqual(o["jt_ok"], "Clip de «x» exportado")

    def test_media_lazy_and_on_demand(self):
        o = self.out
        self.assertTrue(o["thumb_src"])
        self.assertEqual(o["wants_before_play"], ["state", "thumb"])
        self.assertNotIn("export", o["wants_after_open"])
        self.assertNotIn("event_clip", o["wants_after_open"])
        self.assertTrue(o["no_video_before_play"])
        self.assertTrue(o["play_signed_export"])
        self.assertTrue(o["video"])
        self.assertTrue(o["event_clip"])

    def test_detail(self):
        o = self.out
        for k in ("detail", "detail_photo", "detail_downloads", "timeline", "tech_folded", "next", "prev", "also", "pending_detail", "known_long",
                  "back_closes", "no_savebar", "tab_names", "title"):
            self.assertTrue(o[k], k)

    def test_filters(self):
        o = self.out
        self.assertEqual(o["f_alert"], 3)          # f (silenced), g, l (saludo half)
        self.assertTrue(o["f_chip"])
        self.assertTrue(o["f_unknown"])
        self.assertEqual(o["f_person"], ["sam"])
        self.assertTrue(o["f_skipped"])
        self.assertTrue(o["f_camera_server"])
        self.assertTrue(o["blur"])

    def test_live_update(self):
        o = self.out
        self.assertTrue(o["banner"])
        self.assertTrue(o["banner_show"])
        self.assertTrue(o["insert_top"])
        self.assertIsInstance(o["poll_since"], (int, float))

    def test_states(self):
        o = self.out
        for k in ("empty", "empty_filtered", "error", "unavailable", "admin", "paging"):
            self.assertTrue(o[k], k)

    def test_english(self):
        self.assertTrue(self.out["en"])
        self.assertEqual(self.out["i18n_missing_en"], [])


if __name__ == "__main__":
    unittest.main()
