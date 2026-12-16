#!/usr/bin/env python3
"""Frozen/stalled stream watchdog for Frigate + go2rtc (stdlib only, optional service).

Observed failure: the Xiaomi producer in go2rtc reconnected by itself, but
Frigate kept decoding empty/identical frames for that camera (no new events, no new detections)
until Frigate was restarted. Nothing alerted. This watchdog detects that per camera and recovers in
stages, cheapest first.

Signals (every `interval_s`):
  * frame digest of Frigate's /api/<cam>/latest.jpg: a live sensor image always has noise, so the
    SAME bytes for `frozen_after_s` = frozen; a tiny JPEG (< `min_frame_bytes`) = empty/grey frame
  * Frigate /api/stats cameras.<cam>.camera_fps < `min_fps`              = consumer not receiving
  * go2rtc /api/streams <stream> producers bytes_recv not growing         = producer stalled

Diagnosis: producer stalled -> problem upstream (camera / go2rtc); producer OK but frames frozen or
fps 0 -> consumer (Frigate) stuck = the observed case.

Recovery ladder (config `stages`, each fires once per incident, after `after_s` of continuous
trouble and only when its `when` matches the diagnosis: any | producer | consumer):
  {"action": "alert"}                                     MQTT <prefix>/watchdog/<cam> + log (always first)
  {"action": "frigate_camera_toggle"}                     MQTT frigate/<cam>/enabled/set OFF -> ON
                                                          (Frigate >= 0.16 camera toggle; por verificar en 0.18)
  {"action": "http", "method": "POST", "url": "..."}      e.g. Frigate POST /api/restart (internal port 5000)
  {"action": "command", "argv": ["docker", "restart", "frigate"]}
Global `mode`: dry_run (default: only alerts, logs what it WOULD do) | live.

Run:   python3 stream_watchdog.py --config watchdog.json      (or the "watchdog" key of tracker.json)
Env:   FRIGATE_API (default http://127.0.0.1:5000), GO2RTC_API, MQTT_HOST/PORT/USER/PASS.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

log = logging.getLogger("stream-watchdog")

DEFAULT_STAGES = [
    {"after_s": 0, "action": "alert", "when": "any"},
    {"after_s": 60, "action": "frigate_camera_toggle", "when": "consumer"},
    {"after_s": 240, "action": "http", "method": "POST", "url": "{frigate_api}/api/restart", "when": "any"},
]


@dataclass
class Sample:
    t: float
    digest: str | None = None       # hash of latest.jpg (None = could not fetch)
    frame_bytes: int | None = None
    camera_fps: float | None = None
    producer_bytes: int | None = None


@dataclass
class CamWatch:
    """Pure state machine for one camera (clock injected)."""
    name: str
    frozen_after_s: float = 90.0
    min_frame_bytes: int = 6000
    min_fps: float = 0.5
    stages: list = field(default_factory=lambda: [dict(s) for s in DEFAULT_STAGES])
    give_up_backoff_s: float = 1800.0

    def __post_init__(self):
        self.last_digest: str | None = None
        self.digest_since: float | None = None
        self.last_prod: int | None = None
        self.prod_since: float | None = None
        self.bad_since: float | None = None
        self.fired: set[int] = set()
        self.diagnosis: str | None = None
        self.gave_up_at: float | None = None

    def observe(self, s: Sample) -> tuple[str, list[dict]]:
        """Returns (status, actions_to_run). status: ok | suspect | recovering | gave_up | recovered."""
        reasons = []
        # frame digest
        if s.digest is not None:
            if s.digest != self.last_digest:
                self.last_digest, self.digest_since = s.digest, s.t
            elif self.digest_since is not None and s.t - self.digest_since >= self.frozen_after_s:
                reasons.append("frame_identico")
        if s.frame_bytes is not None and s.frame_bytes < self.min_frame_bytes:
            reasons.append("frame_vacio")
        if s.camera_fps is not None and s.camera_fps < self.min_fps:
            reasons.append("fps_0")
        producer_stalled = False
        if s.producer_bytes is not None:
            if self.last_prod is None or s.producer_bytes > self.last_prod:
                self.last_prod, self.prod_since = s.producer_bytes, s.t
            elif self.prod_since is not None and s.t - self.prod_since >= self.frozen_after_s:
                producer_stalled = True
                reasons.append("productor_sin_datos")
        if not reasons:
            was_bad = self.bad_since is not None
            self.bad_since, self.fired, self.diagnosis, self.gave_up_at = None, set(), None, None
            return ("recovered" if was_bad else "ok"), []
        if self.bad_since is None:
            self.bad_since = s.t
        self.diagnosis = "producer" if producer_stalled else "consumer"
        self.reasons = reasons
        if self.gave_up_at is not None:
            if s.t - self.gave_up_at < self.give_up_backoff_s:
                return "gave_up", []
            self.bad_since, self.fired, self.gave_up_at = s.t, set(), None   # restart the ladder
        bad_for = s.t - self.bad_since
        todo = []
        for i, st in enumerate(self.stages):
            if i in self.fired or bad_for < float(st.get("after_s", 0)):
                continue
            when = st.get("when", "any")
            if when not in ("any", self.diagnosis):
                self.fired.add(i)        # not applicable to this diagnosis: skip it for this incident
                continue
            self.fired.add(i)
            todo.append({**st, "stage": i, "bad_for": round(bad_for, 1), "reasons": reasons,
                         "diagnosis": self.diagnosis})
            break                        # one stage per observation: give each recovery time to work
        if len(self.fired) >= len(self.stages) and not todo:
            self.gave_up_at = s.t
            return "gave_up", []
        return ("recovering" if self.fired - {0} else "suspect"), todo


# --------------------------------------------------------------------------- I/O runner
def _get(url: str, timeout: float = 10.0) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read()


def sample(cam: dict, frigate: str, go2rtc: str, stats: dict | None, streams: dict | None) -> Sample:
    name = cam["name"]
    s = Sample(t=time.time())
    try:
        img = _get(f"{frigate}/api/{name}/latest.jpg?h=360")
        s.digest, s.frame_bytes = hashlib.sha1(img).hexdigest(), len(img)
    except Exception as e:  # noqa: BLE001
        log.debug("%s: latest.jpg failed: %s", name, e)
    if stats:
        c = (stats.get("cameras") or {}).get(name) or {}
        if "camera_fps" in c:
            s.camera_fps = float(c["camera_fps"])
    st = (streams or {}).get(cam.get("go2rtc_stream") or name)
    if st:
        s.producer_bytes = sum(int(p.get("bytes_recv") or 0) for p in st.get("producers") or [])
    return s


class Runner:
    def __init__(self, cfg: dict, env: dict, mqtt=None):
        self.mode = cfg.get("mode", "dry_run")
        self.interval = float(cfg.get("interval_s", 30))
        self.prefix = cfg.get("topic_prefix", "petcam")
        self.frigate = (cfg.get("frigate_api") or env.get("FRIGATE_API") or "http://127.0.0.1:5000").rstrip("/")
        self.go2rtc = (cfg.get("go2rtc_api") or env.get("GO2RTC_API") or "http://127.0.0.1:1984").rstrip("/")
        self.frigate_topic = cfg.get("frigate_topic_prefix", "frigate")
        self.cams = cfg["cameras"]
        keys = ("frozen_after_s", "min_frame_bytes", "min_fps", "stages", "give_up_backoff_s")
        base = {k: cfg[k] for k in keys if k in cfg}
        self.watch = {c["name"]: CamWatch(name=c["name"], **{**base, **{k: c[k] for k in keys if k in c}})
                      for c in self.cams}
        self.mqtt = mqtt

    def publish(self, topic: str, payload: dict) -> None:
        log.warning("%s %s", topic, payload)
        if self.mqtt:
            try:
                self.mqtt.publish(topic, json.dumps(payload, ensure_ascii=False))
            except OSError as e:
                log.warning("publish failed: %s", e)

    def act(self, cam: str, st: dict) -> None:
        kind = st.get("action")
        info = {"ts": round(time.time(), 1), "camera": cam, "stage": st.get("stage"), "action": kind,
                "diagnosis": st.get("diagnosis"), "reasons": st.get("reasons"), "bad_for": st.get("bad_for"),
                "mode": self.mode}
        self.publish(f"{self.prefix}/watchdog/{cam}", info)
        if kind == "alert" or self.mode != "live":
            return
        try:
            if kind == "frigate_camera_toggle" and self.mqtt:
                self.mqtt.publish(f"{self.frigate_topic}/{cam}/enabled/set", "OFF")
                time.sleep(5)
                self.mqtt.publish(f"{self.frigate_topic}/{cam}/enabled/set", "ON")
            elif kind == "http":
                url = st["url"].format(frigate_api=self.frigate, go2rtc_api=self.go2rtc, camera=cam)
                req = urllib.request.Request(url, method=st.get("method", "POST"), data=b"")
                urllib.request.urlopen(req, timeout=20).read()
            elif kind == "command":
                subprocess.run([a.format(camera=cam) for a in st["argv"]], timeout=120, check=False)
        except Exception as e:  # noqa: BLE001
            self.publish(f"{self.prefix}/watchdog/{cam}", {**info, "error": str(e)})

    def tick(self) -> None:
        try:
            stats = json.loads(_get(f"{self.frigate}/api/stats"))
        except Exception:  # noqa: BLE001
            stats = None
        try:
            streams = json.loads(_get(f"{self.go2rtc}/api/streams"))
        except Exception:  # noqa: BLE001
            streams = None
        for cam in self.cams:
            w = self.watch[cam["name"]]
            status, todo = w.observe(sample(cam, self.frigate, self.go2rtc, stats, streams))
            if status in ("recovered", "gave_up"):
                self.publish(f"{self.prefix}/watchdog/{cam['name']}", {"ts": round(time.time(), 1), "status": status})
            for st in todo:
                self.act(cam["name"], st)


def main(argv=None) -> int:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=os.environ.get("WATCHDOG_CONFIG") or os.environ.get("TRACKER_CONFIG", "tracker.json"))
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args(argv)
    with open(a.config, encoding="utf-8") as f:
        raw = json.load(f)
    cfg = raw.get("watchdog", raw)
    if "cameras" not in cfg:
        cfg = {**cfg, "cameras": [{"name": c["name"]} for c in raw.get("cameras", [])]}
    env = dict(os.environ)
    mqtt = None
    if env.get("MQTT_HOST"):
        from mqtt_lite import MQTTClient
        mqtt = MQTTClient(env["MQTT_HOST"], int(env.get("MQTT_PORT", "1883")), env.get("MQTT_USER", ""),
                          env.get("MQTT_PASS", ""), client_id=f"stream-watchdog-{os.getpid()}")
        mqtt.connect()
    r = Runner(cfg, env, mqtt)
    while True:
        r.tick()
        if a.once:
            return 0
        if mqtt:
            mqtt.loop(r.interval)
        else:
            time.sleep(r.interval)


if __name__ == "__main__":
    sys.exit(main())
