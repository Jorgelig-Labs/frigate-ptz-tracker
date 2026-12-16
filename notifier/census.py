#!/usr/bin/env python3
"""Census mode ("modo busqueda"): count simultaneous targets per camera for a limited time.

NO individual identification exists (Frigate only gives the label): the count is the number of objects with CENSUS_LABEL
Frigate reports at the same time (topic frigate/<cam>/<label>) per camera, and the sum over cameras of each
camera's maximum inside a sliding 60 s window (which may double count an object that walks between cameras).

Lifecycle (one run = one census):
  start : writes data/CENSUS {"until": epoch, "cameras": [...]} -> the tracker patrols the waypoints of those
          cameras while no target is visible (patrol_min_interval, max patrol steps and PAUSE still apply).
  found : >= TARGET objects at once (same camera) or in the 60 s window (sum of cameras) -> WhatsApp text +
          validated 20 s clip, remove CENSUS, stop.
  limit : MAX_H hours -> WhatsApp text with the maximum seen per camera, remove CENSUS, stop.
The tracker then walks every camera back to HOME and returns to its normal behaviour.
Everything is logged (no secrets) to data/census.jsonl.  Stop it early: `systemctl --user stop petcam-census`
(also removes CENSUS) or `touch data/PAUSE` (kill switch of the tracker: nothing moves).
"""
import json
import os
import signal
import sys
import tempfile
import time
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, os.environ.get("TRACKER_DIR", str(HERE.parent / "tracker")))
sys.path.insert(0, str(HERE))

TARGET = int(os.environ.get("CENSUS_TARGET", "4"))
MAX_H = float(os.environ.get("CENSUS_MAX_H", "2"))
WINDOW_S = float(os.environ.get("CENSUS_WINDOW_S", "60"))
CAMERAS = [c for c in os.environ.get("CENSUS_CAMERAS", "").split(",") if c]   # required, e.g. "cam1,cam2"
LABEL = os.environ.get("CENSUS_LABEL", "dog")
DATA = Path(os.environ.get("DATA_DIR", str(HERE / "data")))
LOG = DATA / "census.jsonl"
FLAG = DATA / "CENSUS"
NOTE = f"Aviso: Frigate solo detecta '{LABEL}'; NO hay identificación individual."


class Stats:
    """Pure counting logic (unit-tested)."""

    def __init__(self, cameras, window=WINDOW_S):
        self.window = window
        self.cur = {c: 0 for c in cameras}
        self.max_cam = {c: 0 for c in cameras}
        self.hist = {c: deque() for c in cameras}      # (t, count)
        self.max_combined = 0

    def update(self, cam, count, now):
        if cam not in self.cur:
            return
        self.cur[cam] = count
        self.max_cam[cam] = max(self.max_cam[cam], count)
        self.hist[cam].append((now, count))
        self.max_combined = max(self.max_combined, self.combined(now))

    def window_max(self, cam, now):
        h = self.hist[cam]
        while h and now - h[0][0] > self.window:
            h.popleft()
        # the count that was valid when the window opened also counts
        vals = [c for _, c in h]
        return max(vals + [self.cur[cam]]) if (h or self.cur[cam]) else 0

    def combined(self, now):
        return sum(self.window_max(c, now) for c in self.cur)

    def found(self, target, now):
        """-> (kind, camera) or None"""
        for c, n in self.cur.items():
            if n >= target:
                return "misma_camara", c
        if self.combined(now) >= target:
            best = max(self.cur, key=lambda c: self.window_max(c, now))
            return "suma_camaras", best
        return None


def log(**kw):
    kw["ts"] = time.strftime("%Y-%m-%d %H:%M:%S")
    line = json.dumps(kw, ensure_ascii=False)
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def load_env(path):
    out = {}
    for line in Path(path).read_text().splitlines():
        k, s, v = line.strip().partition("=")
        if s and not k.startswith("#"):
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _wa_env():
    env = {**(load_env(HERE / ".env") if (HERE / ".env").exists() else {}), **os.environ}
    env.setdefault("NOTIFY_TO", env.get("NOTIFY_PHONE", ""))
    return env


def wa_text(text):
    import whatsapp as wa
    return wa.send_text(text, _wa_env())


def wa_clip(path, caption):
    import whatsapp as wa
    return wa.send_media(path, caption, _wa_env())


def summary(st, now):
    return ", ".join(f"{c}: {st.max_cam[c]}" for c in st.cur) + f" | suma en ventana de {int(st.window)} s: {st.max_combined}"


def finish(reason, st, start, now, extra=None):
    try:
        FLAG.unlink()
    except FileNotFoundError:
        pass
    log(event="fin", reason=reason, minutes=round((now - start) / 60, 1), max_cam=st.max_cam,
        max_combined=st.max_combined, **(extra or {}))


def main():
    import clip_validate as cv
    from mqtt_lite import MQTTClient
    if not CAMERAS:
        sys.exit("CENSUS_CAMERAS is required (comma separated Frigate camera names)")
    DATA.mkdir(exist_ok=True)
    env = {**(load_env(HERE / ".env") if (HERE / ".env").exists() else {}), **os.environ}
    now = time.time()
    start, until = now, now + MAX_H * 3600
    if FLAG.exists():   # resume after a service restart
        try:
            f = json.loads(FLAG.read_text())
            start, until = float(f.get("start", now)), float(f["until"])
        except Exception:
            pass
    FLAG.write_text(json.dumps({"start": start, "until": until, "cameras": CAMERAS, "target": TARGET}))
    st = Stats(CAMERAS)
    stop = {"v": False}
    signal.signal(signal.SIGTERM, lambda *_: stop.__setitem__("v", True))
    log(event="inicio", cameras=CAMERAS, target=TARGET, hasta=time.strftime("%H:%M", time.localtime(until)))
    try:
        wa_text(f"🔎 Modo búsqueda activo en {', '.join(CAMERAS)} hasta las {time.strftime('%H:%M', time.localtime(until))} "
                f"(tope {MAX_H:g} h). Las cámaras patrullan sus puntos cuando no ven objetivos. {NOTE}")
    except Exception as e:  # noqa: BLE001
        log(event="aviso_inicio_fallo", error=type(e).__name__)
    last_beat = 0.0
    while not stop["v"]:
        try:
            c = MQTTClient(env.get("MQTT_HOST", "127.0.0.1"), int(env.get("MQTT_PORT", "1883")),
                           env.get("MQTT_USER", ""), env.get("MQTT_PASS", ""), client_id=f"petcam-census-{os.getpid()}")
            c.connect()
            c.subscribe(f"{os.environ.get('FRIGATE_TOPIC_PREFIX', 'frigate')}/+/{LABEL}")
            while not stop["v"]:
                for topic, payload in c.loop(1.0):
                    p = topic.split("/")
                    if len(p) != 3 or p[1] not in st.cur:
                        continue
                    try:
                        n = int(payload)
                    except ValueError:
                        continue
                    before = st.max_cam[p[1]]
                    st.update(p[1], n, time.time())
                    if n > before:
                        log(event="max_camara", camera=p[1], max=n)
                now = time.time()
                if now - last_beat > 600:
                    last_beat = now
                    log(event="latido", min=round((now - start) / 60), max_cam=st.max_cam, max_combined=st.max_combined)
                hit = st.found(TARGET, now)
                if hit:
                    kind, cam = hit
                    log(event="encontrados", tipo=kind, camera=cam, counts=dict(st.cur), window=st.combined(now))
                    clip_ok, meta = False, {}
                    with tempfile.TemporaryDirectory(dir=DATA) as td:
                        out = Path(td) / f"censo-{cam}.mp4"
                        if cv.capture_live(cam, out, 20):
                            meta = cv.validate(out, 60)
                            clip_ok = meta["video_ok"]
                        txt = (f"👀 Vi {TARGET} objetos ({LABEL}) a la vez: "
                               + ("en la cámara " + cam if kind == "misma_camara"
                                  else "sumando cámaras en 60 s (puede repetir el mismo objeto si pasó de una a otra; clip de " + cam + ")")
                               + f". {NOTE} Máx por cámara: {summary(st, now)}")
                        mid = wa_text(txt)
                        cid = None
                        if clip_ok:
                            cid = wa_clip(out, f"Clip de {cam}, 20 s ({'con' if meta['audio_ok'] else 'sin'} audio) · {NOTE}")
                        log(event="aviso_enviado", wa_texto=mid, wa_clip=cid, clip_ok=clip_ok, audio_ok=meta.get("audio_ok"),
                            dur=meta.get("dur"), frames=meta.get("frames"))
                    finish("encontrados", st, start, now)
                    return 0
                if now >= until:
                    mid = wa_text(f"🔎 Búsqueda terminada (tope {MAX_H:g} h): no vi {TARGET} objetos ({LABEL}) a la vez. "
                                  f"Máximo visto: {summary(st, now)}. {NOTE} Las cámaras vuelven a HOME y a su comportamiento normal.")
                    finish("tope_tiempo", st, start, now, {"wa": mid})
                    return 0
        except Exception as e:  # noqa: BLE001
            log(event="mqtt_reconexion", error=type(e).__name__)
            time.sleep(5)
    finish("detenido", st, start, time.time())
    return 0


if __name__ == "__main__":
    sys.exit(main())
