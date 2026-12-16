"""Services: set_mode, pause, ptz (manual PTZ), apply_config (dry run by default; applying always runs the dry run first),
restore_backup. They return the tracker's answer (response data)."""
from __future__ import annotations

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from . import protocol as P
from .const import DOMAIN, PTZ_ACTIONS, SET_PAYLOADS
from .hub import ConfigUnavailable, Hub

ENTRY = vol.Optional("entry_id")


def _hub(hass: HomeAssistant, call: ServiceCall) -> Hub:
    hubs = {k: v for k, v in hass.data.get(DOMAIN, {}).items() if isinstance(v, Hub)}
    eid = call.data.get("entry_id")
    if eid:
        if eid not in hubs:
            raise HomeAssistantError(f"unknown entry_id {eid}")
        return hubs[eid]
    if not hubs:
        raise HomeAssistantError("ptz_tracker is not loaded")
    return next(iter(hubs.values()))


def _cams(call: ServiceCall) -> list[str]:
    c = call.data["camera"]
    return [c] if isinstance(c, str) else list(c)


async def _guard(coro):
    try:
        return await coro
    except ConfigUnavailable as e:
        raise HomeAssistantError(f"config service unavailable: {e}") from e
    except P.RelayTimeout as e:
        raise HomeAssistantError(str(e)) from e
    except ValueError as e:
        raise HomeAssistantError(str(e)) from e


@callback
def async_register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, "set_mode"):
        return

    async def set_mode(call: ServiceCall):
        hub = _hub(hass, call)
        for cam in _cams(call):
            await _guard(hub.async_set_mode(cam, call.data["mode"]))

    async def pause(call: ServiceCall):
        hub = _hub(hass, call)
        for cam in _cams(call):
            await _guard(hub.async_set_pause(cam, call.data["paused"]))

    async def ptz(call: ServiceCall):
        """Manual PTZ on one camera; waits for the tracker's answer and fails with its reason when refused."""
        hub = _hub(hass, call)
        cam = call.data["camera"]
        res = await _guard(hub.async_ptz(cam, call.data["action"], call.data.get("step"), call.data.get("pose"),
                                         call.data.get("waypoint")))
        if not res.get("ok"):
            raise HomeAssistantError(f"{cam}: {res.get('reason') or 'refused'}")
        return res

    async def apply_config(call: ServiceCall):
        hub = _hub(hass, call)
        tracker, alerts, reason = call.data.get("tracker"), call.data.get("alerts"), call.data.get("reason", "")
        prev = await _guard(hub.async_preview(tracker, alerts, reason))
        if call.data.get("dry_run", True) or not prev.get("ok"):
            return {"applied": False, "preview": prev}
        res = await _guard(hub.async_save(tracker, alerts, prev["base_rev"], prev["fingerprint"], reason))
        return {"applied": bool(res.get("ok")), "preview": prev, "result": res}

    async def restore_backup(call: ServiceCall):
        hub = _hub(hass, call)
        return await _guard(hub.async_restore(call.data["name"]))

    cam_schema = vol.Any(cv.string, [cv.string])
    hass.services.async_register(DOMAIN, "set_mode", set_mode, schema=vol.Schema(
        {vol.Required("camera"): cam_schema, vol.Required("mode"): vol.In(list(SET_PAYLOADS)), ENTRY: cv.string}))
    hass.services.async_register(DOMAIN, "pause", pause, schema=vol.Schema(
        {vol.Required("camera"): cam_schema, vol.Required("paused"): cv.boolean, ENTRY: cv.string}))
    hass.services.async_register(DOMAIN, "ptz", ptz, schema=vol.Schema(
        {vol.Required("camera"): cv.string, vol.Required("action"): vol.In(list(PTZ_ACTIONS)),
         vol.Optional("step"): vol.Coerce(float), vol.Optional("pose"): vol.Any([vol.Coerce(float)], cv.string, dict),
         vol.Optional("waypoint"): cv.string, ENTRY: cv.string}), supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "apply_config", apply_config, schema=vol.Schema(
        {vol.Optional("tracker"): dict, vol.Optional("alerts"): dict, vol.Optional("dry_run", default=True): cv.boolean,
         vol.Optional("reason", default=""): cv.string, ENTRY: cv.string}),
        supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "restore_backup", restore_backup, schema=vol.Schema(
        {vol.Required("name"): cv.string, ENTRY: cv.string}), supports_response=SupportsResponse.OPTIONAL)
