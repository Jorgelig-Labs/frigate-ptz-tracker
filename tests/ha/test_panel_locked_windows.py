"""Panel: locked calendar windows (Node render tests, skipped without node). The Calendar tab has a 'Lock' checkbox
with help text that writes `lock: true` (and removes the key when unticked); the Overview shows a lock badge,
disables the manual mode controls with the reason and keeps Pause available; ES/EN wording."""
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

BODY = r"""
(async () => {
  // ---------------------------------------------------------------- calendar: lock checkbox
  let p = await make();
  p.tab = "calendar"; p.sel = { cam: "cam1" }; p.render();
  out.lock_label = /Bloquear: no permitir cambios manuales durante esta ventana/.test(text(p))
    && /manda el calendario/.test(text(p)) && /data-f="lock"/.test(html(p));
  change(p, { type: "checkbox", checked: true, dataset: { c: "win", cam: "cam1", i: "0", f: "lock" } });
  out.lock_set = p.camObj("cam1").mode_windows[0].lock;
  p.render();
  out.lock_checked = /<input type="checkbox" checked data-c="win" data-cam="cam1" data-i="0" data-f="lock"/.test(html(p));
  out.lock_preview = /\(bloqueada\)/.test(text(p));
  change(p, { type: "checkbox", checked: false, dataset: { c: "win", cam: "cam1", i: "0", f: "lock" } });
  out.lock_removed = !("lock" in p.camObj("cam1").mode_windows[0]);
  // ---------------------------------------------------------------- overview: badge + disabled controls
  const ov = J(FX.overview);
  ov.cameras.cam1.state = { ...ov.cameras.cam1.state, mode: "silent", override_blocked: true,
    last_refusal: { requested: "live", reason: "ventana de calendario bloqueada (hasta 12:00)", ts: Date.now() / 1000 } };
  ov.cameras.cam1.window = { mode: "silent", from: "09:00", to: "12:00", locked: true, until: 0, note: "" };
  p = await make({ overview: ov }); p.tab = "overview"; await p.refreshOverview(); p.render();
  const card = html(p).split('aria-label="cam2"')[0];
  out.badge = /🔒 Bloqueado hasta 12:00/.test(card);
  out.select_disabled = /<select id="mode-cam1" disabled title="Ventana de calendario bloqueada/.test(card);
  out.apply_disabled = /data-a="mode" data-cam="cam1" disabled/.test(card);
  out.pause_enabled = /data-a="pause" data-cam="cam1" data-on="1" aria-pressed="false" >/.test(card);
  out.refused = /Último cambio rechazado: [^(]+\(ventana de calendario bloqueada \(hasta 12:00\)\)/.test(text(p));
  out.window_text = /vigilancia silenciosa \(bloqueada\)/.test(text(p));
  out.cam2_free = !/data-a="mode" data-cam="cam2" disabled/.test(html(p));
  p = await make({ overview: ov, lang: "en" }); p.tab = "overview"; await p.refreshOverview(); p.render();
  out.badge_en = /🔒 Locked until 12:00/.test(html(p)) && /\(locked\)/.test(text(p));
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
"""


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PanelLockedWindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        harness = R2.HARNESS.split("(async () => {")[0] + BODY
        fx = copy.deepcopy(R2.FIXTURE)
        with tempfile.TemporaryDirectory() as d:
            h, f = os.path.join(d, "h.js"), os.path.join(d, "f.json")
            with open(h, "w") as fh:
                fh.write(harness)
            with open(f, "w") as fh:
                json.dump(fx, fh)
            r = subprocess.run(["node", h, R2.JS, f], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise AssertionError(r.stderr)
        cls.out = json.loads(r.stdout.strip().splitlines()[-1])

    def test_calendar_lock_checkbox(self):
        o = self.out
        self.assertTrue(o["lock_label"])
        self.assertIs(o["lock_set"], True)
        self.assertTrue(o["lock_checked"])
        self.assertTrue(o["lock_preview"])
        self.assertTrue(o["lock_removed"])

    def test_overview_lock_badge(self):
        o = self.out
        for k in ("badge", "select_disabled", "apply_disabled", "pause_enabled", "refused", "window_text",
                  "cam2_free", "badge_en"):
            self.assertTrue(o[k], k)


if __name__ == "__main__":
    unittest.main()
