"""Hub: one per config entry. Talks to the tracker only through Home Assistant's MQTT integration (no new
credentials), keeps the retained camera states / config snapshot, and relays config, restore and journal requests."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from datetime import datetime
from typing import Any

from homeassistant.components import mqtt
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from . import protocol as P
from .const import CONFIG_WAIT_S, PTZ_TIMEOUT_S, REQUEST_TIMEOUT_S

_LOGGER = logging.getLogger(__name__)
PREVIEW_TTL_S = 900.0

with open(os.path.join(os.path.dirname(__file__), "schema_fallback.json"), encoding="utf-8") as _f:
    FALLBACK_SCHEMA = json.load(_f)


class ConfigUnavailable(Exception):
    """The tracker config service has not published `<prefix>/config/current` (not deployed yet or offline)."""


class Hub:
    def __init__(self, hass: HomeAssistant, entry_id: str, prefix: str):
        self.hass = hass
        self.entry_id = entry_id
        self.topics = P.Topics(prefix)
        self.prefix = self.topics.prefix
        self.cameras: dict[str, dict] = {}
        self.ptz_results: dict[str, dict] = {}     # last <prefix>/<cam>/ptz/result per camera
        self.ptz_recent: dict[str, list] = {}      # last few results per camera (the panel matches its request id)
        self.online: bool | None = None
        self.current: dict | None = None
        self.current_at: float | None = None
        self.relay = P.RequestRelay(self._publish, timeout=REQUEST_TIMEOUT_S)
        self._previews: dict[str, float] = {}
        self._unsubs: list = []
        self._config_event = asyncio.Event()

    # ------------------------------------------------------------------ signals
    @property
    def signal_new_camera(self) -> str:
        return f"ptz_tracker_new_camera_{self.entry_id}"

    def signal_camera(self, cam: str) -> str:
        return f"ptz_tracker_update_{self.entry_id}_{cam}"

    @property
    def signal_hub(self) -> str:
        return f"ptz_tracker_hub_{self.entry_id}"

    @property
    def config_available(self) -> bool:
        return self.current is not None

    # ------------------------------------------------------------------ lifecycle
    async def async_start(self) -> None:
        t = self.topics
        sub = mqtt.async_subscribe
        self._unsubs += [
            await sub(self.hass, t.state_wildcard, self._on_state),
            await sub(self.hass, t.status, self._on_status),
            await sub(self.hass, t.config_current, self._on_config_current),
            await sub(self.hass, t.config_result, self._on_result),
            await sub(self.hass, t.journal_result, self._on_result),
            await sub(self.hass, t.ptz_result_wildcard, self._on_ptz_result),
        ]
        try:
            await self._publish(t.config_get, json.dumps({"req": self.relay.new_id()}))
        except Exception as e:  # noqa: BLE001 - startup must not fail on a publish error
            _LOGGER.debug("config/get publish failed: %s", e)

    async def async_stop(self) -> None:
        for u in self._unsubs:
            u()
        self._unsubs.clear()
        self.relay.cancel_all()

    async def _publish(self, topic: str, payload: str, retain: bool = False) -> None:
        await mqtt.async_publish(self.hass, topic, payload, qos=1, retain=retain)

    # ------------------------------------------------------------------ MQTT callbacks
    @callback
    def _on_state(self, msg) -> None:
        cam = self.topics.camera_of_state(msg.topic)
        data = P.parse_json(msg.payload)
        if cam is None or not isinstance(data, dict):
            return
        new = cam not in self.cameras
        self.cameras[cam] = data
        if new:
            async_dispatcher_send(self.hass, self.signal_new_camera, cam)
        async_dispatcher_send(self.hass, self.signal_camera(cam))

    @callback
    def _on_status(self, msg) -> None:
        v = (msg.payload or "").strip().lower() if isinstance(msg.payload, str) else ""
        self.online = v == "online"
        async_dispatcher_send(self.hass, self.signal_hub)

    @callback
    def _on_config_current(self, msg) -> None:
        data = P.parse_json(msg.payload)
        if not isinstance(data, dict):
            if not msg.payload:   # retained message cleared = service gone
                self.current = None
                async_dispatcher_send(self.hass, self.signal_hub)
            return
        self.current, self.current_at = data, time.time()
        self._config_event.set()
        async_dispatcher_send(self.hass, self.signal_hub)
        for cam in self.cameras:
            async_dispatcher_send(self.hass, self.signal_camera(cam))

    @callback
    def _on_result(self, msg) -> None:
        self.relay.handle_result(msg.payload)

    @callback
    def _on_ptz_result(self, msg) -> None:
        cam = self.topics.camera_of_ptz_result(msg.topic)
        data = P.parse_json(msg.payload)
        if cam is None or not isinstance(data, dict):
            return
        self.ptz_results[cam] = data
        self.ptz_recent[cam] = (self.ptz_recent.get(cam, []) + [data])[-10:]
        self.relay.handle_result(msg.payload)
        if cam in self.cameras:
            async_dispatcher_send(self.hass, self.signal_camera(cam))

    # ------------------------------------------------------------------ runtime control
    async def async_set_mode(self, cam: str, mode: str) -> None:
        why = P.window_refusal(self.cameras.get(cam), mode)
        if why:      # the tracker refuses it too (mode_refused); fail loudly here instead of snapping back silently
            raise ValueError(f"{cam}: {why}")
        await self._publish(self.topics.set(cam), P.mode_payload(mode))

    async def async_set_pause(self, cam: str, paused: Any) -> None:
        await self._publish(self.topics.pause_set(cam), P.pause_payload(paused))

    async def async_ptz(self, cam: str, action: str, step: Any = None, pose: Any = None, waypoint: Any = None,
                        wait: bool = True, timeout: float = PTZ_TIMEOUT_S) -> dict:
        """Manual PTZ: publish on <prefix>/<cam>/ptz/set. wait=True returns the tracker's ptz/result (ok, reason,
        pose...); wait=False only sends it (buttons: the result arrives on the camera's entities)."""
        body = P.ptz_body(action, step, pose, waypoint)
        topic = self.topics.ptz_set(cam)
        if not wait:
            req = self.relay.new_id()
            await self._publish(topic, json.dumps({**body, "req": req}))
            return {"sent": True, "req": req, **body}
        return await self.relay.request(topic, body, timeout=timeout)

    def manual(self, cam: str) -> dict:
        return P.manual_state(self.cameras.get(cam))

    def active_window(self, cam: str) -> dict | None:
        st = self.cameras.get(cam) or {}
        if "window" in st:                              # the tracker publishes it itself (None = no window)
            return st["window"] if isinstance(st["window"], dict) else None
        if not self.config_available:
            return None
        return P.active_window(P.camera_mode_windows(self.current, cam), dt_util.now().replace(tzinfo=None))

    # ------------------------------------------------------------------ config service
    async def async_get_config(self, wait: float = CONFIG_WAIT_S) -> dict:
        if self.current is None:
            self._config_event.clear()
            await self._publish(self.topics.config_get, json.dumps({"req": self.relay.new_id()}))
            try:
                await asyncio.wait_for(self._config_event.wait(), wait)
            except asyncio.TimeoutError:
                pass
        if self.current is None:
            raise ConfigUnavailable(f"no {self.topics.config_current} yet: the tracker config service is not running")
        return self.current

    def schema(self) -> dict:
        return P.merge_schema((self.current or {}).get("schema"), FALLBACK_SCHEMA)

    def view(self) -> dict:
        """config/current with the merged schema (what the panel and the form helpers use)."""
        return {**(self.current or {}), "schema": self.schema()}

    def _prune_previews(self) -> None:
        now = time.time()
        for k in [k for k, t in self._previews.items() if now - t > PREVIEW_TTL_S]:
            self._previews.pop(k, None)

    async def async_preview(self, tracker: dict | None, alerts: dict | None, reason: str = "",
                            base_rev: Any = None) -> dict:
        """Dry run of the panel's working copy. `base_rev` = the rev the panel's copy was built from: when the
        config changed elsewhere meanwhile the WHOLE-document proposal would silently undo that change, so it is
        answered as a stale draft (`conflict` + `stale`) instead of being reviewed against the new rev."""
        cur = await self.async_get_config()
        if base_rev is not None and cur.get("rev") != base_rev:
            return {"ok": False, "conflict": True, "stale": True, "current_rev": cur.get("rev"), "base_rev": base_rev,
                    "errors": [f"config changed elsewhere (rev {str(cur.get('rev'))[:10]} != {str(base_rev)[:10]}): "
                               "your draft is based on an older version"], "warnings": [], "local_diff": [],
                    "fingerprint": None, "stage": "local"}
        errors = P.validate_proposal(cur, tracker, alerts)
        local_diff = []
        if tracker is not None:
            local_diff += [{**d, "path": "tracker." + d["path"]} for d in P.json_diff(cur.get("tracker"), tracker)]
        if alerts is not None:
            local_diff += [{**d, "path": "alerts." + d["path"]} for d in P.json_diff(cur.get("alerts"), alerts)]
        base_rev = cur.get("rev")
        fp = P.fingerprint(base_rev, tracker, alerts)
        if errors:
            return {"ok": False, "errors": errors, "warnings": [], "local_diff": local_diff, "base_rev": base_rev,
                    "fingerprint": None, "stage": "local"}
        res = await self.relay.request(self.topics.config_set,
                                       P.config_set_body(base_rev, tracker, alerts, True, reason))
        ok = bool(res.get("ok"))
        self._prune_previews()
        if ok:
            self._previews[fp] = time.time()
        return {**res, "local_diff": local_diff, "base_rev": base_rev, "fingerprint": fp if ok else None,
                "stage": "dry_run"}

    async def async_save(self, tracker: dict | None, alerts: dict | None, base_rev: Any, fingerprint: str,
                         reason: str = "") -> dict:
        self._prune_previews()
        if not fingerprint or fingerprint != P.fingerprint(base_rev, tracker, alerts) or \
                fingerprint not in self._previews:
            return {"ok": False, "errors": ["preview this exact change (dry run) before saving"], "stage": "local"}
        cur = await self.async_get_config()
        if cur.get("allow_write") is False:
            return {"ok": False, "errors": ["the tracker config service is read-only (config_service.allow_write "
                                            "is false in tracker.json)"], "stage": "local", "read_only": True}
        if cur.get("rev") != base_rev:
            return {"ok": False, "errors": [f"config changed meanwhile (rev {cur.get('rev')} != {base_rev}): "
                                            "reload and preview again"], "stage": "local", "conflict": True}
        res = await self.relay.request(self.topics.config_set,
                                       P.config_set_body(base_rev, tracker, alerts, False, reason))
        self._previews.pop(fingerprint, None)
        return {**res, "stage": "apply"}

    async def async_restore(self, name: str) -> dict:
        cur = await self.async_get_config()
        if cur.get("allow_write") is False:
            return {"ok": False, "errors": ["the tracker config service is read-only (allow_write false)"],
                    "read_only": True}
        if not name or not isinstance(name, str):
            raise ValueError("backup name required")
        return await self.relay.request(self.topics.config_restore, {"name": name})

    async def async_journal(self, kind: str, camera: str | None = None, event: str | None = None,
                            since: Any = None, limit: int = 100, until: Any = None) -> dict:
        await self.async_get_config()
        return await self.relay.request(self.topics.journal_get,
                                        P.journal_body(kind, camera, event, since, limit, until))

    def frigate_labels(self) -> dict:
        """Labels Frigate tracks per camera, read from the Frigate integration (hass.data["frigate"][entry]["config"])
        when it is installed. Read-only and optional: {"available": False} when it is not there."""
        data = self.hass.data.get("frigate") if isinstance(getattr(self.hass, "data", None), dict) else None
        configs = [v.get("config") for v in (data or {}).values() if isinstance(v, dict) and isinstance(v.get("config"), dict)]
        if not configs:
            return {"available": False, "cameras": {}}
        return {"available": True, "cameras": P.merge_frigate_labels(configs), "zones": P.merge_frigate_zones(configs)}

    def overview(self) -> dict:
        cams = {}
        for name, st in sorted(self.cameras.items()):
            cams[name] = {"state": st, "window": self.active_window(name), "manual": self.manual(name),
                          "ptz_result": self.ptz_results.get(name), "ptz_recent": self.ptz_recent.get(name, [])}
        cur = self.current or {}
        return {"prefix": self.prefix, "online": self.online, "config_available": self.config_available,
                "allow_write": cur.get("allow_write"), "service_errors": cur.get("errors") or [],
                "service_warnings": cur.get("warnings") or [],
                "rev": (self.current or {}).get("rev"), "config_ts": (self.current or {}).get("ts"),
                "cameras": cams, "now": datetime.now().isoformat(timespec="seconds")}
