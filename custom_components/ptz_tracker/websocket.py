"""Admin-only websocket commands used by the panel. Each relays to the tracker MQTT contract and awaits the
correlated result (request id + timeout). Without the config service they answer `unavailable` (not an error)."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant, callback

from . import protocol as P
from .const import DOMAIN, JOURNAL_KINDS, PTZ_ACTIONS, SET_PAYLOADS
from .hub import ConfigUnavailable, Hub
from . import tts_preview
from .media import ExportCache, frigate_source

ENTRY = vol.Optional("entry_id")


def _hub(hass: HomeAssistant, msg: dict) -> Hub:
    hubs = {k: v for k, v in hass.data.get(DOMAIN, {}).items() if isinstance(v, Hub)}
    if msg.get("entry_id"):
        if msg["entry_id"] not in hubs:
            raise KeyError("unknown entry_id")
        return hubs[msg["entry_id"]]
    if not hubs:
        raise KeyError("no ptz_tracker entry loaded")
    return next(iter(hubs.values()))


async def _run(hass, connection, msg, coro_factory) -> None:
    try:
        hub = _hub(hass, msg)
        connection.send_result(msg["id"], await coro_factory(hub))
    except ConfigUnavailable as e:
        connection.send_result(msg["id"], {"ok": False, "unavailable": True, "errors": [str(e)]})
    except P.RelayTimeout as e:
        connection.send_result(msg["id"], {"ok": False, "timeout": True, "errors": [str(e)]})
    except KeyError as e:
        connection.send_error(msg["id"], "not_found", str(e))
    except ValueError as e:
        connection.send_error(msg["id"], "invalid_format", str(e))


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/overview", ENTRY: str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_overview(hass, connection, msg):
    async def f(hub: Hub):
        return hub.overview()
    await _run(hass, connection, msg, f)


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/config", ENTRY: str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_config(hass, connection, msg):
    async def f(hub: Hub):
        await hub.async_get_config()
        return {"ok": True, "current": hub.view()}
    await _run(hass, connection, msg, f)


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/form", ENTRY: str,
                                  vol.Required("kind"): vol.In(["camera", "zone", "alert"]),
                                  vol.Required("name"): str, vol.Optional("tracker"): dict,
                                  vol.Optional("alerts"): dict})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_form(hass, connection, msg):
    """Fields with value, origin and inherited value, computed on the panel's working copy."""
    async def f(hub: Hub):
        await hub.async_get_config()
        view = hub.view()
        if msg["kind"] == "camera":
            return {"ok": True, "fields": P.form_for_camera(view, msg["name"], msg.get("tracker"))}
        if msg["kind"] == "zone":
            fields = P.form_for_zone(view, msg["name"], msg.get("tracker"))
            return {"ok": True, "fields": fields,
                    "warnings": P.zone_warnings({r["key"]: r for r in fields})}
        alerts = msg.get("alerts") or view.get("alerts") or {}
        al = (alerts.get("alerts") or {}).get(msg["name"])
        if al is None:
            raise KeyError(msg["name"])
        rows = P.resolve_alert(al, alerts.get("alert_defaults"))
        sch = view["schema"].get("alert") or {}
        keys = list(dict.fromkeys(list(sch) + list(rows)))
        empty = {"value": None, "origin": "unset", "inherited": None, "inherited_origin": None, "overridden": False}
        return {"ok": True, "fields": [{**P.field_for(k, sch.get(k), rows.get(k, empty)["value"], section="alert"),
                                        **rows.get(k, empty)} for k in keys]}
    await _run(hass, connection, msg, f)


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/preview", ENTRY: str,
                                  vol.Optional("tracker"): dict, vol.Optional("alerts"): dict,
                                  vol.Optional("reason", default=""): str,
                                  vol.Optional("base_rev"): vol.Any(str, int, None)})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_preview(hass, connection, msg):
    async def f(hub: Hub):
        return await hub.async_preview(msg.get("tracker"), msg.get("alerts"), msg["reason"], msg.get("base_rev"))
    await _run(hass, connection, msg, f)


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/save", ENTRY: str,
                                  vol.Optional("tracker"): dict, vol.Optional("alerts"): dict,
                                  vol.Required("base_rev"): vol.Any(str, int, None),
                                  vol.Required("fingerprint"): str, vol.Optional("reason", default=""): str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save(hass, connection, msg):
    async def f(hub: Hub):
        return await hub.async_save(msg.get("tracker"), msg.get("alerts"), msg["base_rev"], msg["fingerprint"],
                                    msg["reason"])
    await _run(hass, connection, msg, f)


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/restore", ENTRY: str,
                                  vol.Required("name"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_restore(hass, connection, msg):
    async def f(hub: Hub):
        return await hub.async_restore(msg["name"])
    await _run(hass, connection, msg, f)


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/journal", ENTRY: str,
                                  vol.Required("kind"): vol.In(list(JOURNAL_KINDS)),
                                  vol.Optional("camera"): str, vol.Optional("event"): str,
                                  vol.Optional("since"): vol.Any(str, int, float),
                                  vol.Optional("until"): vol.Any(int, float),
                                  vol.Optional("limit", default=100): int})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_journal(hass, connection, msg):
    async def f(hub: Hub):
        return await hub.async_journal(msg["kind"], msg.get("camera"), msg.get("event"), msg.get("since"),
                                       msg["limit"], msg.get("until"))
    await _run(hass, connection, msg, f)


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/set_mode", ENTRY: str,
                                  vol.Required("camera"): str, vol.Required("mode"): vol.In(list(SET_PAYLOADS))})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_mode(hass, connection, msg):
    async def f(hub: Hub):
        await hub.async_set_mode(msg["camera"], msg["mode"])
        return {"ok": True}
    await _run(hass, connection, msg, f)


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/pause", ENTRY: str,
                                  vol.Required("camera"): str, vol.Required("paused"): bool})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_pause(hass, connection, msg):
    async def f(hub: Hub):
        await hub.async_set_pause(msg["camera"], msg["paused"])
        return {"ok": True, "available": hub.config_available}
    await _run(hass, connection, msg, f)


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/ptz", ENTRY: str,
                                  vol.Required("camera"): str, vol.Required("action"): vol.In(list(PTZ_ACTIONS)),
                                  vol.Optional("step"): vol.Any(int, float, None),
                                  vol.Optional("pose"): vol.Any([vol.Any(int, float)], None),
                                  vol.Optional("waypoint"): vol.Any(str, None),
                                  vol.Optional("wait", default=True): bool})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_ptz(hass, connection, msg):
    """Manual PTZ from the panel pad. wait=True returns the tracker's ptz/result (ok, reason, pose, clamped...);
    wait=False returns at once with the request id: the panel follows the live progress on the camera state and
    picks the final result from `overview.cameras[cam].ptz_result` (a long HOME walk never blocks the UI)."""
    async def f(hub: Hub):
        return await hub.async_ptz(msg["camera"], msg["action"], msg.get("step"), msg.get("pose"),
                                   msg.get("waypoint"), wait=msg["wait"])
    await _run(hass, connection, msg, f)


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/frigate_labels", ENTRY: str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_frigate_labels(hass, connection, msg):
    """Labels Frigate tracks per camera (from the Frigate integration, if installed) for the panel's warnings."""
    async def f(hub: Hub):
        return hub.frigate_labels()
    await _run(hass, connection, msg, f)


_EXPORTS = ExportCache()


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/media", ENTRY: str,
                                  vol.Required("items"): [dict], vol.Optional("want"): [str]})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_media(hass, connection, msg):
    """Signed, short-lived paths (MEDIA_SIGN_TTL_S) to the admin-only media view for the incidents the panel shows,
    plus the real state of their Frigate exports (`want: ["state"]`). Only what is asked is signed: the list asks
    for thumbnails of the cards on screen, the detail for photo + clip. The links are never logged."""
    try:
        items, want, bad = P.media_request(msg["items"], msg.get("want"))
    except ValueError as e:
        connection.send_error(msg["id"], "invalid_format", str(e))
        return
    src = frigate_source(hass)
    ttl = timedelta(seconds=P.MEDIA_SIGN_TTL_S)
    sign = lambda path: async_sign_path(hass, path, ttl, refresh_token_id=connection.refresh_token_id)  # noqa: E731
    out = {it["key"]: P.media_links(it, want, sign) for it in items}
    states = {}
    if "state" in want and src is not None:
        ids = sorted({it["export_id"] for it in items if it.get("export_id")})
        states = await _EXPORTS.states(src, ids)
        for it in items:
            if it.get("export_id"):
                out[it["key"]]["export_state"] = states.get(it["export_id"], "unknown")
    connection.send_result(msg["id"], {"ok": True, "frigate": src is not None, "ttl": P.MEDIA_SIGN_TTL_S,
                                       "items": out, "invalid": bad})


_TTS_LIMITER = tts_preview.PreviewLimiter()


@websocket_api.websocket_command({vol.Required("type"): "ptz_tracker/tts_preview", ENTRY: str,
                                  vol.Required("text"): vol.All(str, vol.Length(max=2000)),
                                  vol.Optional("voice"): vol.Any(str, None), vol.Optional("lang"): vol.Any(str, None)})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_tts_preview(hass, connection, msg):
    """Short WAV (base64) of `text` said by the voice server in alerts.json `tts` (Wyoming or HTTP), so the panel can
    play it on a click. Text/duration capped and rate limited (tts_preview); an unreachable server is an answer
    (`ok: false`, `error`, `unreachable`), not a websocket error. No tracker MQTT involved."""
    async def f(hub: Hub):
        cur = hub.current
        if cur is None:
            cur = await hub.async_get_config()
        tts = ((cur or {}).get("alerts") or {}).get("tts") or {}
        return await tts_preview.preview(tts, msg["text"], msg.get("voice"), msg.get("lang"), limiter=_TTS_LIMITER)
    await _run(hass, connection, msg, f)


@callback
def async_register_websocket(hass: HomeAssistant) -> None:
    for h in (ws_overview, ws_config, ws_form, ws_preview, ws_save, ws_restore, ws_journal, ws_set_mode, ws_pause, ws_ptz,
              ws_frigate_labels, ws_media, ws_tts_preview):
        websocket_api.async_register_command(hass, h)
