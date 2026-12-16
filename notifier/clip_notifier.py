#!/usr/bin/env python3
"""Send Frigate clips of the configured labels to a WhatsApp chat as soon as each event ends (optional).

- Listens to MQTT frigate/events (via the tracker's stdlib mqtt_lite client).
- On type=end for a pet label with a clip, waits for the recording to flush,
  pulls the clip from Frigate's internal API (docker exec, no credentials),
  re-encodes to 720p H.264/AAC (small, plays on any phone) and sends it with
  notifier/whatsapp.py (Evolution API v2 sendMedia, or the legacy skill helper; see that file).
- Recipient/keys only from the environment (NOTIFY_TO or legacy NOTIFY_PHONE); nothing hard-coded.
- Throttle per camera (NOTIFY_GAP_S) + global hourly cap so the chat is not flooded.
- Never logs secrets; state/log in data/notifier.jsonl.
"""
import json, os, subprocess, sys, tempfile, threading, time, queue
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, os.environ.get("TRACKER_DIR", str(HERE.parent / "tracker")))
from mqtt_lite import MQTTClient  # noqa: E402
import clip_validate as cv  # noqa: E402
import whatsapp as wa  # noqa: E402


def load_env(path):
    out = {}
    for line in Path(path).read_text().splitlines():
        k, s, v = line.strip().partition("=")
        if s and not k.startswith("#"):
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


ENV = load_env(HERE / ".env") if (HERE / ".env").exists() else {}
WA_ENV = {**ENV, **os.environ}
WA_ENV.setdefault("NOTIFY_TO", WA_ENV.get("NOTIFY_PHONE", ""))
LABELS = set(os.environ.get("NOTIFY_LABELS", "dog,cat").split(","))
CAMERAS = set(filter(None, os.environ.get("NOTIFY_CAMERAS", "").split(",")))  # empty = all
GAP = float(os.environ.get("NOTIFY_GAP_S", "300"))
HOURLY_CAP = int(os.environ.get("NOTIFY_HOURLY_CAP", "12"))
MIN_DUR = float(os.environ.get("NOTIFY_MIN_DURATION_S", "3"))
MAX_CLIP_S = int(os.environ.get("NOTIFY_MAX_CLIP_S", "60"))
FLUSH_WAIT = float(os.environ.get("NOTIFY_FLUSH_WAIT_S", "12"))
FRIGATE_CT = os.environ.get("FRIGATE_CONTAINER", "frigate-stack-frigate-1")
LOG = Path(os.environ.get("DATA_DIR", str(HERE / "data"))) / "notifier.jsonl"
NAMES = {"dog": ("🐶", "Perro"), "cat": ("🐱", "Gato"), "car": ("🚗", "Auto"), "truck": ("🚚", "Camion"),
         "motorcycle": ("🏍", "Moto"), "bicycle": ("🚲", "Bici"), "bird": ("🐦", "Ave"), "package": ("📦", "Paquete"),
         "person": ("🧍", "Persona")}


def log(**kw):
    kw["ts"] = time.strftime("%Y-%m-%d %H:%M:%S")
    line = json.dumps(kw, ensure_ascii=False)
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def fetch_clip(eid: str, dest: Path) -> bool:
    r = subprocess.run(["docker", "exec", FRIGATE_CT, "curl", "-sf", "--max-time", "60",
                        f"http://127.0.0.1:5000/api/events/{eid}/clip.mp4"],
                       capture_output=True, timeout=90)
    if r.returncode or len(r.stdout) < 10_000:
        return False
    dest.write_bytes(r.stdout)
    return True


def send_video(path: Path, caption: str) -> str | None:
    return wa.send_media(path, caption, WA_ENV)


last_sent: dict[str, float] = {}
sent_times: list[float] = []
jobs: "queue.Queue[dict]" = queue.Queue()


def worker():
    while True:
        a = jobs.get()
        eid, cam, label = a["id"], a["camera"], a["label"]
        try:
            time.sleep(FLUSH_WAIT)
            with tempfile.TemporaryDirectory(dir=LOG.parent) as td:
                raw, out = Path(td) / "raw.mp4", Path(td) / f"{label}-{cam}.mp4"
                ok = False
                for _ in range(4):
                    if fetch_clip(eid, raw):
                        ok = True
                        break
                    time.sleep(10)
                if not ok:
                    log(event=eid, camera=cam, result="clip_no_disponible")
                    continue
                expected = (a.get("end_time") or 0) - (a.get("start_time") or 0)
                out, meta = cv.make_valid_clip(raw, td, f"{label}-{cam}", MAX_CLIP_S, expected or None)
                vlog = dict(audio_ok=meta.get("audio_ok"), dur=meta.get("dur"), frames=meta.get("frames"),
                            metodo=meta.get("metodo"), motivos=meta.get("reasons"))
                if out is None:
                    # El clip del evento no sirve: respaldo directo de go2rtc (20 s con audio)
                    live = Path(td) / f"vivo-{cam}.mp4"
                    if cv.capture_live(cam, live, 20):
                        lv = cv.validate(live, MAX_CLIP_S)
                        if lv["video_ok"]:
                            out, meta = live, {**lv, "metodo": "respaldo_vivo"}
                            vlog = dict(audio_ok=lv["audio_ok"], dur=lv["dur"], frames=lv["frames"],
                                        metodo="respaldo_vivo", motivos=lv["reasons"])
                    if out is None:
                        log(event=eid, camera=cam, result="validacion_fallo", **vlog)
                        continue
                start = time.strftime("%H:%M", time.localtime(a.get("start_time") or time.time()))
                dur = int((a.get("end_time") or time.time()) - (a.get("start_time") or time.time()))
                score = a.get("top_score") or a.get("score") or 0
                emoji, noun = NAMES.get(label, ("📷", label))
                who = f" ({a['sub_label'][0] if isinstance(a.get('sub_label'), list) else a['sub_label']})" \
                    if a.get("sub_label") else ""
                cap = f"{emoji} {noun}{who} en {cam} · {start} ({dur} s, {score:.0%})"
                if meta["metodo"] == "respaldo_vivo":
                    cap += " (clip en vivo de respaldo; el del evento no era válido)"
                elif not meta.get("audio_ok"):
                    cap += " (sin audio)"
                mid = send_video(out, cap)
                log(event=eid, camera=cam, label=label, result="enviado" if mid else "envio_sin_ack",
                    wa_id=mid, bytes=out.stat().st_size, **vlog)
        except Exception as e:  # keep running
            log(event=eid, camera=cam, result="error", error=type(e).__name__ + ": " + str(e)[:200])


def accept(a: dict) -> str | None:
    if a.get("label") not in LABELS:
        return "label"
    if CAMERAS and a.get("camera") not in CAMERAS:
        return "camara"
    if a.get("false_positive"):
        return "falso_positivo"
    if not a.get("has_clip", True):
        return "sin_clip"
    dur = (a.get("end_time") or 0) - (a.get("start_time") or 0)
    if dur < MIN_DUR:
        return "muy_corto"
    now = time.time()
    if now - last_sent.get(a["camera"], 0) < GAP:
        return "throttle_camara"
    while sent_times and now - sent_times[0] > 3600:
        sent_times.pop(0)
    if len(sent_times) >= HOURLY_CAP:
        return "tope_hora"
    return None


def main():
    LOG.parent.mkdir(exist_ok=True)
    threading.Thread(target=worker, daemon=True).start()
    prefix = os.environ.get("FRIGATE_TOPIC_PREFIX", "frigate")
    log(result="inicio", backend=wa._backend(WA_ENV), gap=GAP, hourly_cap=HOURLY_CAP, labels=sorted(LABELS))
    while True:
        try:
            c = MQTTClient(ENV.get("MQTT_HOST", "127.0.0.1"), int(ENV.get("MQTT_PORT", "1883")),
                           ENV.get("MQTT_USER", ""), ENV.get("MQTT_PASS", ""),
                           client_id=f"petcam-notifier-{os.getpid()}")
            c.connect()
            c.subscribe(f"{prefix}/events")
            while True:
                for topic, payload in c.loop(1.0):
                    try:
                        m = json.loads(payload)
                    except ValueError:
                        continue
                    if m.get("type") != "end":
                        continue
                    a = m.get("after") or {}
                    why = accept(a)
                    if why:
                        if a.get("label") in LABELS:
                            log(event=a.get("id"), camera=a.get("camera"), result="omitido", motivo=why)
                        continue
                    last_sent[a["camera"]] = time.time()
                    sent_times.append(time.time())
                    jobs.put(a)
                    log(event=a.get("id"), camera=a.get("camera"), label=a.get("label"), result="en_cola")
        except Exception as e:
            log(result="mqtt_reconexion", error=type(e).__name__)
            time.sleep(5)


if __name__ == "__main__":
    main()
