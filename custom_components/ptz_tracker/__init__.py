"""PTZ tracker integration: entities per camera + an admin sidebar panel, all over the tracker MQTT contract."""
from __future__ import annotations

import logging
import os

from homeassistant.components import frontend, mqtt, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (CONF_TOPIC_PREFIX, DEFAULT_TOPIC_PREFIX, DOMAIN, PANEL_ELEMENT, PANEL_ICON, PANEL_TITLE,
                    PANEL_URL, PLATFORMS, STATIC_URL)
from .hub import Hub
from .media import MediaView
from .services import async_register_services
from .websocket import async_register_websocket

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
VERSION = "0.4.0"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    hass.data.setdefault(DOMAIN, {})
    await hass.http.async_register_static_paths([
        StaticPathConfig(STATIC_URL, os.path.join(os.path.dirname(__file__), "frontend"), cache_headers=False)])
    async_register_websocket(hass)
    async_register_services(hass)
    hass.http.register_view(MediaView())   # admin-only alert media (History tab); no new port, nothing outside HA
    return True


def _js_version() -> str:
    """Cache-buster: changes whenever the panel file changes."""
    try:
        return f"{VERSION}-{int(os.path.getmtime(os.path.join(os.path.dirname(__file__), 'frontend', 'ptz-tracker-panel.js')))}"
    except OSError:
        return VERSION


def panel_url(entry: ConfigEntry, hass: HomeAssistant) -> str:
    """First entry gets /ptz-tracker; another prefix gets /ptz-tracker-<prefix>."""
    others = [h for eid, h in hass.data.get(DOMAIN, {}).items() if eid != entry.entry_id and isinstance(h, Hub)]
    prefix = entry.data.get(CONF_TOPIC_PREFIX, DEFAULT_TOPIC_PREFIX)
    return PANEL_URL if not others else f"{PANEL_URL}-{prefix.replace('/', '-')}"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await mqtt.async_wait_for_mqtt_client(hass):
        raise ConfigEntryNotReady("MQTT integration is not available")
    hub = Hub(hass, entry.entry_id, entry.data.get(CONF_TOPIC_PREFIX, DEFAULT_TOPIC_PREFIX))
    url = panel_url(entry, hass)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = hub
    hub.panel_url = url
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await hub.async_start()
    await panel_custom.async_register_panel(
        hass, frontend_url_path=url, webcomponent_name=PANEL_ELEMENT,
        sidebar_title=PANEL_TITLE if url == PANEL_URL else f"{PANEL_TITLE} ({hub.prefix})",
        sidebar_icon=PANEL_ICON, module_url=f"{STATIC_URL}/ptz-tracker-panel.js?v={_js_version()}",
        require_admin=True, config={"entry_id": entry.entry_id, "prefix": hub.prefix})
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    hub: Hub | None = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if hub is not None:
        await hub.async_stop()
        frontend.async_remove_panel(hass, getattr(hub, "panel_url", PANEL_URL), warn_if_unknown=False)
    return ok
