#!/usr/bin/env python3
"""Alert player: turns zone hits (or any MQTT alert topic) into sound on camera speakers via go2rtc.

Stdlib only (same image as the tracker). Deterministic: no LLM, no cloud. Flow:

    tracker (zones.py)  --MQTT {tp}/{camera}/zone {"alert": "<name>", ...}-->  alert_player
    alert_player: render the alert's steps once (tones, siren, TTS via Wyoming Piper) per speaker format,
                  serve the clip on a local HTTP port, POST it to go2rtc as a backchannel source.

Config (JSON, path in $ALERTS_CONFIG, default /config/alerts.json):

    {
      "topics": ["ptz/+/zone"],                 # MQTT topics whose JSON payload has an "alert" key
      "alert_defaults": {"notify": {...}, "clip": {...}},   # optional: site-wide values under every alert (alert keys
                                                #   win; notify/clip merge one level; "notify": null opts out)
      "state_topics": ["ptz/+/state"],          # optional (default: topics with /state): tracker state; a camera in
                                                #   mode "silent" never sounds (its speaker is muted for every alert)
      "silent_notify": true,                    # optional: muted alerts still send their notification (default true)
      "go2rtc": "http://127.0.0.1:1984",
      "journal": "/data/alerts.jsonl",     # optional: one JSON line per alert played / skipped / clip
      "http": {"bind": "127.0.0.1", "port": 18791},   # go2rtc must reach it (host network)
      "tts": {"wyoming": "127.0.0.1:10200", "voice": null},   # or {"http": "http://127.0.0.1:10310/tts", "voice": "...", "rate": "+0%"}
      "notifiers": {                             # optional; secrets only through env var NAMES, never in this file
        "phone": {"type": "evolution", "url_env": "NOTIFY_EVOLUTION_URL", "token_env": "NOTIFY_EVOLUTION_TOKEN",
                  "instance_env": "NOTIFY_EVOLUTION_INSTANCE", "to_env": "NOTIFY_PHONE_TO"}
      },
      "speakers": {                              # per camera speaker format (see docs/speaker.md)
        "cam1": {"codec": "opus", "rate": 48000},
        "cam2": {"codec": "pcma", "rate": 16000, "header_rate": 8000, "input": "speaker2x"}
      },
      "alerts": {
        "counter_alert": {
          "speakers": ["cam1"], "cooldown_s": 60, "max_seconds": 8,
          "schedule": ["10:00-22:00"],      # sound only inside these local windows (hits outside are journaled)
          "clip": {"pre_s": 10, "post_s": 10, "delay_s": 60},   # Frigate export around the alarm (FRIGATE_API)
          "notify": {"to": ["phone"], "min_gap_s": 120},   # send the event snapshot + identity (see "notifiers")
          "steps": [
            {"type": "beeps", "freq": 1200, "on": 0.15, "off": 0.15, "seconds": 1.2},
            {"type": "pause", "seconds": 0.25},
            {"type": "tts", "text": "Alert, dog on the counter."},
            {"type": "pause", "seconds": 0.25},
            {"type": "siren", "low": 600, "high": 1000, "period": 1.4, "seconds": 2.8}
          ]
        }
      }
    }

Speaker format: `rate` = rate the speaker really plays at; `header_rate` (optional) = rate written in the WAV
header when go2rtc must be fooled (Xiaomi MISS models that play 16 kHz while go2rtc announces 8 kHz) and
`input` = go2rtc ffmpeg input template that compensates (e.g. `speaker2x: "-readrate 2 -i {input}"`).
Every play uses a unique URL: go2rtc rejects the same source on two cameras at the same instant (HTTP 500).

CLI:
    alert_player.py run                       # MQTT loop
    alert_player.py play <alert> [--camera C] # play now (audio test; does not touch Frigate/tracker)
    alert_player.py render <alert> --out DIR  # write the WAVs only
"""
from __future__ import annotations

import argparse
import array
import io
import json
import logging
import math
import os
import re
import socket
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mqtt_lite import MQTTClient, MQTTError  # noqa: E402

log = logging.getLogger("alert_player")
PEAK = 0.84  # -1.5 dBFS


# ---------------------------------------------------------------- synthesis (float lists at `rate`)
def tone_steps(step: dict, rate: int) -> list[float]:
    t = step.get("type")
    secs = float(step.get("seconds", 1.0))
    n = int(secs * rate)
    if t == "pause":
        return [0.0] * n
    if t == "beeps":
        f, on, off = float(step.get("freq", 1200)), float(step.get("on", 0.15)), float(step.get("off", 0.15))
        per = on + off
        out = []
        for i in range(n):
            ts = i / rate
            ph = ts % per
            env = 1.0 if ph < on else 0.0
            ramp = min(1.0, ph / 0.005, max(0.0, on - ph) / 0.005) if ph < on else 0.0  # 5 ms ramps: no clicks
            out.append(env * ramp * math.sin(2 * math.pi * f * ts))
        return out
    if t == "siren":
        lo, hi, per = float(step.get("low", 600)), float(step.get("high", 1000)), float(step.get("period", 1.4))
        out, phase = [], 0.0
        for i in range(n):
            ts = i / rate
            f = lo + (hi - lo) * (0.5 - 0.5 * math.cos(2 * math.pi * ts / per))
            phase += 2 * math.pi * f / rate
            fade = min(1.0, ts / 0.05, (secs - ts) / 0.3)
            out.append(fade * math.sin(phase))
        return out
    if t == "melody":   # short jingle: notes [[freq, seconds], ...], bell-like decay (0 Hz = rest)
        out = []
        for f, d in step.get("notes") or []:
            m = int(float(d) * rate)
            dec = float(step.get("decay", 4.0))
            out += [0.0 if not f else min(1.0, i / rate / 0.005) * math.exp(-dec * i / rate)
                    * (math.sin(2 * math.pi * f * i / rate) + 0.3 * math.sin(4 * math.pi * f * i / rate))
                    for i in range(m)]
        return out
    if t == "tone":
        f = float(step.get("freq", 440))
        return [min(1.0, i / rate / 0.01, (secs - i / rate) / 0.05) * math.sin(2 * math.pi * f * i / rate)
                for i in range(n)]
    raise ValueError(f"unknown step type {t!r}")


def resample(x: list[float], src: int, dst: int) -> list[float]:
    """Linear resampling with a moving-average pre-filter when downsampling (good enough for speech/alerts)."""
    if src == dst or not x:
        return list(x)
    if dst < src:
        k = max(1, int(round(src / dst)))
        if k > 1:
            acc, out, s = [], [], 0.0
            for i, v in enumerate(x):
                s += v
                acc.append(v)
                if len(acc) > k:
                    s -= acc.pop(0)
                out.append(s / len(acc))
            x = out
    n = int(len(x) * dst / src)
    r = src / dst
    out = []
    for i in range(n):
        p = i * r
        j = int(p)
        a = x[j] if j < len(x) else 0.0
        b = x[j + 1] if j + 1 < len(x) else a
        out.append(a + (b - a) * (p - j))
    return out


def normalize(x: list[float], peak: float = PEAK) -> list[float]:
    m = max((abs(v) for v in x), default=0.0)
    return [v * peak / m for v in x] if m > 1e-9 else list(x)


def wyoming_tts(text: str, addr: str, voice: str | None = None, timeout: float = 30.0) -> tuple[list[float], int]:
    host, port = addr.rsplit(":", 1)
    data = {"text": text}
    if voice:
        data["voice"] = {"name": voice}
    body = json.dumps(data).encode()
    s = socket.create_connection((host, int(port)), timeout=timeout)
    try:
        s.sendall(json.dumps({"type": "synthesize", "data_length": len(body)}).encode() + b"\n" + body)
        f = s.makefile("rb")
        pcm, rate, width = bytearray(), 22050, 2
        while True:
            line = f.readline()
            if not line:
                break
            hdr = json.loads(line)
            d = json.loads(f.read(hdr["data_length"])) if hdr.get("data_length") else (hdr.get("data") or {})
            pay = f.read(hdr["payload_length"]) if hdr.get("payload_length") else b""
            if hdr["type"] in ("audio-start", "audio-chunk"):
                rate, width = int(d.get("rate", rate)), int(d.get("width", width))
            if hdr["type"] == "audio-chunk":
                pcm += pay
            if hdr["type"] == "audio-stop":
                break
    finally:
        s.close()
    if width != 2:
        raise ValueError(f"TTS width {width} not supported")
    a = array.array("h")
    a.frombytes(bytes(pcm))
    return [v / 32768.0 for v in a], rate


def http_tts(text: str, url: str, voice: str | None = None, rate: str | None = None,
             timeout: float = 60.0) -> tuple[list[float], int]:
    """Generic HTTP TTS: POST {"texto", "voz"?, "rate"?, "formato": "bytes"} -> audio/wav (PCM s16, mono or first channel)."""
    data = {"texto": text, "formato": "bytes"}
    if voice:
        data["voz"] = voice
    if rate:
        data["rate"] = rate
    req = urllib.request.Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    with wave.open(io.BytesIO(raw), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError(f"TTS width {w.getsampwidth()} not supported")
        ch, sr, frames = w.getnchannels(), w.getframerate(), w.readframes(w.getnframes())
    a = array.array("h")
    a.frombytes(frames)
    return [v / 32768.0 for v in a[::ch]], sr


def synth(text: str, tts_cfg: dict) -> tuple[list[float], int]:
    """Pick the TTS backend: {"http": url} (preferred when set) or {"wyoming": "host:port"}."""
    if tts_cfg.get("http"):
        return http_tts(text, tts_cfg["http"], tts_cfg.get("voice"), tts_cfg.get("rate"))
    return wyoming_tts(text, tts_cfg.get("wyoming", "127.0.0.1:10200"), tts_cfg.get("voice"))


class _Vars(dict):
    def __missing__(self, k):   # unknown placeholder -> empty, never a crash at alert time
        return ""


def templated(alert: dict) -> bool:
    return any("{" in (st.get("text") or "") for st in alert.get("steps", []))


def render(alert: dict, speaker: dict, tts_cfg: dict, tvars: dict | None = None) -> bytes:
    rate = int(speaker.get("rate", 16000))
    out: list[float] = []
    for st in alert["steps"]:
        if st.get("type") == "tts":
            text = st["text"]
            if st.get("text_anon") and not (tvars or {}).get("name"):   # no confirmed name -> generic wording
                text = st["text_anon"]
            x, r = synth(text.format_map(_Vars(tvars or {})), tts_cfg)
            out += normalize(resample(x, r, rate), float(st.get("level", 1.0)) * PEAK)
        else:
            seg = tone_steps(st, rate)
            out += normalize(seg, float(st.get("level", 0.7)) * PEAK) if st.get("type") != "pause" else seg
    lead, tail = float(alert.get("lead_s", 0.2)), float(alert.get("tail_s", 0.6))
    cap = float(alert.get("max_seconds", 8.0)) - lead - tail
    n = int(cap * rate)
    if len(out) > n:  # over budget: cut and fade out (no click), and say so
        log.warning("alert clip %.2fs > budget %.2fs: truncated", len(out) / rate, cap)
        out = out[:n]
        f = int(0.2 * rate)
        for i in range(1, min(f, n) + 1):
            out[-i] *= (i - 1) / f
    out = [0.0] * int(lead * rate) + out + [0.0] * int(tail * rate)
    pcm = array.array("h", (max(-32767, min(32767, int(v * 32767))) for v in out))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(speaker.get("header_rate", rate)))
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


def clip_seconds(wav: bytes, speaker: dict) -> float:
    with wave.open(io.BytesIO(wav)) as w:
        return w.getnframes() / int(speaker.get("rate", w.getframerate()))


# ---------------------------------------------------------------- schedule / Frigate export
def window_ok(spec: list | None, t: float) -> bool:
    """Local-time windows ["HH:MM-HH:MM", ...]; end < start crosses midnight; empty/None = always."""
    if not spec:
        return True
    lt = time.localtime(t)
    m = lt.tm_hour * 60 + lt.tm_min
    for w in spec:
        a, b = w.split("-")
        a, b = int(a[:2]) * 60 + int(a[3:5]), int(b[:2]) * 60 + int(b[3:5])
        if (a <= m < b) if a <= b else (m >= a or m < b):
            return True
    return False


class FrigateExport:
    """POST /api/export/{camera}/start/{t0}/end/{t1} (needs Frigate recording enabled for the camera)."""

    def __init__(self, base: str, user: str = "", password: str = ""):
        self.base, self.user, self.password = base.rstrip("/"), user, password
        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE
        self.token = None

    def _login(self) -> None:
        lb = json.dumps({"user": self.user, "password": self.password}).encode()
        rq = urllib.request.Request(f"{self.base}/api/login", data=lb, method="POST",
                                    headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(rq, timeout=10, context=self.ctx) as r:
            for h in r.headers.get_all("Set-Cookie") or []:
                m = re.search(r"frigate_token=([^;]+)", h)
                if m:
                    self.token = m.group(1)

    def export(self, camera: str, t0: float, t1: float, name: str) -> tuple[int, dict]:
        path = f"/api/export/{urllib.parse.quote(camera)}/start/{t0:.3f}/end/{t1:.3f}"
        for attempt in (1, 2):
            if self.user and not self.token:
                self._login()
            rq = urllib.request.Request(f"{self.base}{path}", data=json.dumps({"name": name[:250]}).encode(),
                                        method="POST", headers={"Content-Type": "application/json"})
            if self.token:
                rq.add_header("Cookie", f"frigate_token={self.token}")
            try:
                with urllib.request.urlopen(rq, timeout=20, context=self.ctx) as r:
                    return r.status, json.loads(r.read().decode() or "{}")
            except urllib.error.HTTPError as e:
                if e.code in (401, 403) and attempt == 1 and self.user:
                    self.token = None
                    continue
                try:
                    return e.code, json.loads(e.read().decode() or "{}")
                except ValueError:
                    return e.code, {}
        return 0, {}

    def get(self, path: str) -> tuple[int, bytes]:
        """Authenticated GET of /api/... (event JSON, snapshot.jpg)."""
        for attempt in (1, 2):
            if self.user and not self.token:
                self._login()
            rq = urllib.request.Request(f"{self.base}{path}")
            if self.token:
                rq.add_header("Cookie", f"frigate_token={self.token}")
            try:
                with urllib.request.urlopen(rq, timeout=20, context=self.ctx) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                if e.code in (401, 403) and attempt == 1 and self.user:
                    self.token = None
                    continue
                return e.code, b""
        return 0, b""


# ---------------------------------------------------------------- notifiers
class EvolutionNotifier:
    """WhatsApp through an Evolution API v2 instance: image + caption (text if there is no image).
    Every value comes from env vars named in the config, so no number/token lives in the config file."""

    def __init__(self, spec: dict, env: dict):
        get = lambda k: (env.get(spec.get(k + "_env", "")) or "").strip()  # noqa: E731
        self.url, self.token, self.instance, self.to = get("url").rstrip("/"), get("token"), get("instance"), get("to")
        self.ok = bool(self.url and self.token and self.instance and self.to)

    def _post(self, route: str, body: dict) -> tuple[int, dict]:
        rq = urllib.request.Request(f"{self.url}{route}/{urllib.parse.quote(self.instance)}",
                                    data=json.dumps(body).encode(), method="POST",
                                    headers={"Content-Type": "application/json", "apikey": self.token,
                                             "User-Agent": "frigate-ptz-alert-player/1"})  # WAFs reject urllib UA
        try:
            with urllib.request.urlopen(rq, timeout=30) as r:
                return r.status, json.loads(r.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            return e.code, {}

    def send(self, caption: str, image: bytes | None, name: str) -> tuple[int, str | None]:
        if image:
            import base64
            code, res = self._post("/message/sendMedia", {
                "number": self.to, "mediatype": "image", "mimetype": "image/jpeg", "fileName": name,
                "media": base64.b64encode(image).decode(), "caption": caption})
        else:
            code, res = self._post("/message/sendText", {"number": self.to, "text": caption})
        return code, (res.get("key") or {}).get("id")


NOTIFIERS = {"evolution": EvolutionNotifier}


def caption_for(alert: str, hit: dict, ts: float, who: str | None) -> str:
    return (f"*{alert}*\n- camera: {hit.get('camera')}\n- time: {time.strftime('%H:%M:%S', time.localtime(ts))}"
            f"\n- detected: {hit.get('label')} {100 * float(hit.get('score') or 0):.0f}%"
            f"\n- identity: {who or 'unknown'}\n- event: {hit.get('obj_id')}")


# ---------------------------------------------------------------- player
def state_topics(cfg: dict, topics: list) -> list:
    """Tracker state topics to follow for silent surveillance: `state_topics` or, by default, each `.../zone`
    topic with `/state` instead (the tracker publishes both under the same prefix)."""
    if "state_topics" in cfg:
        return list(cfg.get("state_topics") or [])
    return [t[:-len("/zone")] + "/state" for t in topics if t.endswith("/zone")]


ALERT_MERGE_DICTS = ("notify", "clip")


def apply_alert_defaults(cfg: dict) -> dict:
    """`alert_defaults` (site-wide) under every alert: alert keys win; `notify`/`clip` dicts merge one level deep;
    an alert opts out of a default dict with `"notify": null`. Returns cfg (alerts resolved in place, idempotent)."""
    d = cfg.get("alert_defaults") or {}
    if not d:
        return cfg
    out = {}
    for name, a in (cfg.get("alerts") or {}).items():
        m = {**{k: v for k, v in d.items() if k not in ALERT_MERGE_DICTS}, **a}
        for k in ALERT_MERGE_DICTS:
            if k in a and a[k] is None:
                m.pop(k, None)              # explicit opt-out
            elif isinstance(d.get(k), dict):
                m[k] = {**d[k], **(a.get(k) or {})}
        out[name] = m
    cfg["alerts"] = out
    cfg["alert_defaults"] = {}
    return cfg


class Player:
    def __init__(self, cfg: dict):
        self.cfg = apply_alert_defaults(cfg)
        self.go2rtc = cfg.get("go2rtc", "http://127.0.0.1:1984").rstrip("/")
        h = cfg.get("http") or {}
        self.bind, self.port = h.get("bind", "127.0.0.1"), int(h.get("port", 18791))
        self.clips: dict[tuple, bytes] = {}       # (alert, camera) -> wav
        self.serving: dict[str, bytes] = {}       # one-shot token -> wav
        self.last: dict[str, float] = {}
        self.lock = threading.Lock()
        self.frigate: FrigateExport | None = None
        self.notifiers: dict = {}                 # name -> notifier (see NOTIFIERS)
        self.notified: dict[str, float] = {}      # obj_id -> last notification time
        self.journal = cfg.get("journal")  # JSONL of every alert (played / skipped / clip) for later analysis
        self.silent: set[str] = set()              # cameras in tracker mode "silent": their speakers stay mute
        self.silent_notify = bool(cfg.get("silent_notify", True))   # still send notifications for muted alerts
        self.config_path: str | None = None        # set by main(): reloaded on <tp>/config/reload or mtime change
        self._mtime: float | None = None
        self._env: dict = {}
        for name, a in (cfg.get("alerts") or {}).items():
            for cam in a.get("speakers", []):
                if cam not in (cfg.get("speakers") or {}):
                    raise ValueError(f"alert {name}: speaker {cam!r} not in speakers")

    def on_state(self, topic: str, msg: dict) -> None:
        """Tracker state (retained): remember which cameras are in silent surveillance."""
        cam = topic.split("/")[-2]
        was = cam in self.silent
        # `silent` (tracker >= locked windows) is the wanted mode before pause/allow_live: a paused camera inside a
        # silent calendar window stays mute. Older trackers only publish the effective `mode`.
        if msg.get("silent") is True or msg.get("mode") == "silent":
            self.silent.add(cam)
        else:
            self.silent.discard(cam)
        if was != (cam in self.silent):
            log.info("%s: silent surveillance %s", cam, "ON" if cam in self.silent else "OFF")
            self.note({"event": "silent_on" if cam in self.silent else "silent_off", "camera": cam,
                       "ts": round(time.time(), 3)})

    def clip(self, alert: str, cam: str, tvars: dict | None = None) -> bytes:
        key = (alert, cam, tuple(sorted((tvars or {}).items())))
        if key not in self.clips:
            self.clips[key] = render(self.cfg["alerts"][alert], self.cfg["speakers"][cam], self.cfg.get("tts") or {},
                                     tvars)
        return self.clips[key]

    def tvars(self, alert: str, hit: dict | None) -> dict:
        """Template variables for TTS text: {name} = display name of the recognised identity."""
        ident = (hit or {}).get("identity") or ""
        names = self.cfg["alerts"][alert].get("names") or {}
        return {"name": names.get(ident, ident.capitalize())} if ident else {}

    def start_http(self) -> None:
        player = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                tok = self.path.strip("/").split("/")[-1].removesuffix(".wav")
                with player.lock:
                    body = player.serving.get(tok)
                if body is None:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                log.info("served %s (%d bytes)", self.path, len(body))

            def log_message(self, *a):
                pass

        srv = ThreadingHTTPServer((self.bind, self.port), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()

    def note(self, rec: dict) -> None:
        log.warning("%s", json.dumps(rec))
        if self.journal:
            try:
                with open(self.journal, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec) + "\n")
            except OSError as e:
                log.error("journal: %s", e)

    def schedule_clip(self, alert: str, camera: str, t_alarm: float, hit: dict | None) -> None:
        """Export [t_alarm - pre_s, t_alarm + post_s] from Frigate recordings once the segments are on disk
        (after post_s + delay_s): what happened before and while the alarm sounded."""
        c = self.cfg["alerts"][alert].get("clip")
        if not c or not self.frigate:
            return
        t0, t1 = t_alarm - float(c.get("pre_s", 10)), t_alarm + float(c.get("post_s", 10))
        name = f"{alert} {camera} {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t_alarm))}"
        wait = float(c.get("delay_s", 60)) + float(c.get("post_s", 10))
        # `due` = the latest time the alert_clip row can appear (all retries used): a viewer can tell "still being
        # prepared" from "lost" (the Timer lives in memory, a restart drops it) without guessing from the config
        self.note({"event": "alert_clip_scheduled", "alert": alert, "camera": camera, "ts": round(time.time(), 3),
                   "start": round(t0, 3), "end": round(t1, 3),
                   "due": round(time.time() + wait + int(c.get("retries", 3)) * (float(c.get("retry_s", 30)) + 20), 3),
                   "hit": hit})

        def run() -> None:
            code, res = 0, {}
            for _ in range(int(c.get("retries", 3))):
                try:
                    code, res = self.frigate.export(camera, t0, t1, name)
                except Exception as e:  # noqa: BLE001
                    code, res = 0, {"message": str(e)}
                if code in (200, 202):
                    break
                time.sleep(float(c.get("retry_s", 30)))
            self.note({"event": "alert_clip", "alert": alert, "camera": camera, "ts": round(time.time(), 3),
                       "start": round(t0, 3),
                       "end": round(t1, 3), "http": code, "export_id": res.get("export_id"),
                       "message": res.get("message"), "hit": hit})

        threading.Timer(wait, run).start()

    def notify(self, alert: str, hit: dict | None, ts: float) -> None:
        """Send the Frigate snapshot (with box) + sub_label identity to the alert's notifiers, in a thread
        (never delays the sound). One message per object every min_gap_s."""
        n = self.cfg["alerts"][alert].get("notify")
        if not n or not hit:
            return
        oid = hit.get("obj_id") or ""
        gap_key = (alert, oid)   # per alert: a later greeting must not be swallowed by an earlier alarm message
        if ts - self.notified.get(gap_key, -1e18) < float(n.get("min_gap_s", 120)):
            return
        self.notified[gap_key] = ts
        targets = [self.notifiers[t] for t in n.get("to", []) if t in self.notifiers]
        if not targets:
            return

        def run() -> None:
            who, img = None, None
            if self.frigate and oid:
                for _ in range(int(n.get("retries", 5))):   # the event row can lag the first detection
                    code, raw = self.frigate.get(f"/api/events/{urllib.parse.quote(oid)}")
                    if code == 200:
                        try:
                            sl = json.loads(raw.decode()).get("sub_label")
                            who = (sl[0] if isinstance(sl, list) else sl) or None
                        except ValueError:
                            pass
                        code, img = self.frigate.get(f"/api/events/{urllib.parse.quote(oid)}/snapshot.jpg"
                                                     "?bbox=1&timestamp=1&quality=80")
                        if code == 200 and img:
                            break
                    img = None
                    time.sleep(float(n.get("retry_s", 2)))
            if hit.get("identity"):
                who = hit["identity"]
            elif hit.get("candidate"):   # greeted anonymously: tell the owner who it probably was
                sc = hit.get("identity_score")
                who = f"{hit['candidate']}?" + (f" ({round(sc * 100)}%)" if sc is not None else "")
            cap = caption_for(n.get("title") or alert, hit, ts, who or n.get("unknown_label"))
            for t in targets:
                try:
                    code, mid = t.send(cap, img, f"{oid or alert}.jpg")
                except Exception as e:  # noqa: BLE001
                    code, mid = str(e)[:120], None
                self.note({"event": "alert_notified", "alert": alert, "ts": round(time.time(), 3), "http": code,
                           "message_id": mid, "image": bool(img), "identity": who, "hit": hit})

        threading.Thread(target=run, daemon=True).start()

    def play(self, alert: str, cameras: list[str] | None = None, force: bool = False,
             hit: dict | None = None) -> list[dict]:
        a = self.cfg["alerts"][alert]
        now = time.time()
        if not force and not window_ok(a.get("schedule"), now):
            self.note({"event": "alert_skipped", "reason": "schedule", "alert": alert, "ts": round(now, 3),
                       "hit": hit})
            return []
        if not force and now - self.last.get(alert, -1e18) < float(a.get("cooldown_s", 60)):
            log.info("%s: cooldown", alert)
            return []
        self.last[alert] = now
        cams = cameras or a.get("speakers", [])
        if not force:
            mute = set(self.silent)
            if (hit or {}).get("silent") and (hit or {}).get("camera"):
                mute.add(hit["camera"])
            muted = [c for c in cams if c in mute]
            cams = [c for c in cams if c not in mute]
            if muted:
                self.note({"event": "alert_silenced", "alert": alert, "ts": round(now, 3), "muted": muted,
                           "hit": hit})
                log.info("%s: silent surveillance, speakers muted %s", alert, muted)
            if not cams:   # silent surveillance: everything the normal path does, except the audio
                if self.silent_notify:
                    self.notify(alert, hit, now)
                cam = (hit or {}).get("camera") or muted[0]
                if cam and self.frigate:
                    self.schedule_clip(alert, cam, now, hit)
                return []
        results, threads = [], []

        def one(cam: str) -> None:
            sp = self.cfg["speakers"][cam]
            wav = self.clip(alert, cam, self.tvars(alert, hit))
            tok = uuid.uuid4().hex
            with self.lock:
                self.serving[tok] = wav
            url = f"http://{self.bind}:{self.port}/{alert}/{cam}/{tok}.wav"
            src = f"ffmpeg:{url}#audio={sp.get('codec', 'opus')}#input={sp.get('input', 'file')}"
            q = f"{self.go2rtc}/api/streams?dst={urllib.parse.quote(cam)}&src={urllib.parse.quote(src, safe='')}"
            t0 = time.time()
            try:
                with urllib.request.urlopen(urllib.request.Request(q, method="POST"), timeout=15) as r:
                    code = r.status
            except Exception as e:  # noqa: BLE001
                code = getattr(e, "code", None) or str(e)
            results.append({"camera": cam, "http": code, "seconds": round(clip_seconds(wav, sp), 2),
                            "t": round(t0, 3)})
            # keep the clip downloadable for its duration (+ margin), then forget the token
            threading.Timer(clip_seconds(wav, sp) + 10, lambda: self.serving.pop(tok, None)).start()

        for cam in cams:
            th = threading.Thread(target=one, args=(cam,))
            th.start()
            threads.append(th)
        for th in threads:
            th.join()
        self.note({"event": "alert_played", "alert": alert, "ts": round(now, 3), "results": results, "hit": hit})
        self.notify(alert, hit, now)
        cam = (hit or {}).get("camera") or (cams[0] if cams else None)
        if cam and self.frigate:
            self.schedule_clip(alert, cam, min((r["t"] for r in results), default=now), hit)
        return results

    def _build_notifiers(self, env: dict) -> dict:
        out = {}
        for name, spec in (self.cfg.get("notifiers") or {}).items():
            cls = NOTIFIERS.get(spec.get("type", ""))
            nt = cls(spec, env) if cls else None
            if nt and nt.ok:
                out[name] = nt
            else:
                log.warning("notifier %s: disabled (unknown type or missing env)", name)
        return out

    def _prerender(self) -> None:
        for name, a in (self.cfg.get("alerts") or {}).items():   # pre-render: no TTS latency at alert time
            for cam in a.get("speakers", []) if not templated(a) else []:
                try:
                    self.clip(name, cam)
                except Exception as e:  # noqa: BLE001
                    log.error("pre-render %s/%s failed: %s (will retry on demand)", name, cam, e)

    def topics(self) -> list:
        topics = list(self.cfg.get("topics") or ["petcam/+/zone"])
        topics = topics + state_topics(self.cfg, topics)
        # the tracker's config service announces every write on <prefix>/config/reload
        for t in list(topics):
            if t.endswith("/zone"):
                r = t.split("/")[0] + "/config/reload"
                if r not in topics:
                    topics.append(r)
        return topics

    def reload(self, cfg: dict, env: dict | None = None) -> bool:
        """Swap in a new alerts config without restarting. Validates first (a bad file keeps the old config).
        Cooldowns, per-object notification gaps and the silent-camera set survive. Returns True when the MQTT
        topics changed (the caller resubscribes). `http` bind/port changes need a restart."""
        env = env if env is not None else self._env
        new = Player(cfg)                         # raises on a bad config
        old_topics = self.topics()
        if (new.bind, new.port) != (self.bind, self.port):
            log.warning("alerts reload: http bind/port change needs a restart (kept %s:%s)", self.bind, self.port)
        self.cfg, self.go2rtc, self.journal = new.cfg, new.go2rtc, new.journal
        self.silent_notify = new.silent_notify
        with self.lock:
            self.clips = {}
        self.notifiers = self._build_notifiers(env)
        threading.Thread(target=self._prerender, daemon=True).start()
        self.note({"event": "config_reload", "ts": round(time.time(), 3), "alerts": sorted(self.cfg.get("alerts") or {})})
        return self.topics() != old_topics

    @staticmethod
    def reload_wanted(payload: bytes) -> bool:
        """A <tp>/config/reload announcement forces a reload when it names alerts.json (or names nothing);
        a tracker-only write is left to the mtime check, so clips are not re-rendered for nothing."""
        try:
            files = json.loads(payload).get("files")
        except (ValueError, AttributeError):
            return True
        return not isinstance(files, list) or "alerts" in files

    def reload_from_disk(self, force: bool = False) -> bool:
        """Reload when the file changed (mtime) or when forced. Returns True when the topics changed."""
        if not self.config_path:
            return False
        try:
            mt = os.stat(self.config_path).st_mtime
        except OSError:
            return False
        if not force and mt == self._mtime:
            return False
        self._mtime = mt
        try:
            with open(self.config_path, encoding="utf-8") as f:
                cfg = json.load(f)
            return self.reload(cfg)
        except Exception as e:  # noqa: BLE001  keep playing with the old config
            log.error("alerts reload failed, keeping the previous config: %s", e)
            return False

    def run(self, env: dict) -> None:
        self._env = env
        if self.config_path and self._mtime is None:
            try:
                self._mtime = os.stat(self.config_path).st_mtime
            except OSError:
                pass
        if env.get("FRIGATE_API"):
            self.frigate = FrigateExport(env["FRIGATE_API"], env.get("FRIGATE_USER", ""), env.get("FRIGATE_PASSWORD", ""))
        self.notifiers = self._build_notifiers(env)
        self.start_http()
        self._prerender()
        while True:
            try:
                topics = self.topics()
                c = MQTTClient(env.get("MQTT_HOST", "127.0.0.1"), int(env.get("MQTT_PORT", "1883")),
                               env.get("MQTT_USER", ""), env.get("MQTT_PASS", ""), client_id=f"alert-player-{os.getpid()}")
                c.connect()
                c.subscribe(*topics)
                log.info("listening on %s", topics)
                resub = False
                last_check = time.time()
                while not resub:
                    for topic, payload in c.loop(1.0):
                        if topic.endswith("/config/reload"):
                            resub = self.reload_from_disk(force=self.reload_wanted(payload)) or resub
                            continue
                        try:
                            msg = json.loads(payload)
                        except ValueError:
                            continue
                        if not isinstance(msg, dict):
                            continue
                        if topic.endswith("/state") and "mode" in msg:
                            self.on_state(topic, msg)
                            continue
                        name = msg.get("alert")
                        if name in (self.cfg.get("alerts") or {}):
                            threading.Thread(target=self.play, args=(name,), kwargs={"hit": msg},
                                             daemon=True).start()
                    if time.time() - last_check >= 5:
                        last_check = time.time()
                        resub = self.reload_from_disk() or resub
                c.close()
            except (OSError, MQTTError) as e:
                log.warning("MQTT: %s; reconnecting in 5 s", e)
                time.sleep(5)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["run", "play", "render"])
    ap.add_argument("alert", nargs="?")
    ap.add_argument("--camera", action="append")
    ap.add_argument("--out")
    ap.add_argument("--config", default=os.environ.get("ALERTS_CONFIG", "/config/alerts.json"))
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with open(a.config, encoding="utf-8") as f:
        cfg = json.load(f)
    p = Player(cfg)
    p.config_path = a.config
    if a.cmd == "run":
        p.run(dict(os.environ))
        return 0
    if not a.alert or a.alert not in cfg.get("alerts", {}):
        ap.error(f"alert must be one of {sorted(cfg.get('alerts', {}))}")
    cams = a.camera or cfg["alerts"][a.alert].get("speakers", [])
    if a.cmd == "render":
        os.makedirs(a.out or ".", exist_ok=True)
        for cam in cams:
            wav = p.clip(a.alert, cam)
            path = os.path.join(a.out or ".", f"{a.alert}_{cam}.wav")
            with open(path, "wb") as f:
                f.write(wav)
            print(path, round(clip_seconds(wav, cfg["speakers"][cam]), 2), "s")
        return 0
    p.start_http()
    res = p.play(a.alert, cams, force=True)
    print(json.dumps(res))
    time.sleep(max(r["seconds"] for r in res) + 1 if res else 0)
    return 0 if all(r["http"] == 200 for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
