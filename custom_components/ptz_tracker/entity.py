"""Shared entity base: one device per camera (plus a hub device), updated from the hub's dispatcher signals."""
from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .hub import Hub


def hub_device(hub: Hub) -> DeviceInfo:
    return DeviceInfo(identifiers={(DOMAIN, f"{hub.entry_id}_hub")}, name=f"PTZ tracker ({hub.prefix})",
                      manufacturer="frigate-ptz", model="tracker service")


class CameraEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub: Hub, cam: str, key: str):
        self.hub, self.cam, self.key = hub, cam, key
        self._attr_unique_id = f"{hub.entry_id}_{cam}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{hub.entry_id}_{cam}")}, name=f"PTZ {cam}", manufacturer="frigate-ptz",
            model="PTZ camera (tracker)")

    @property
    def st(self) -> dict:
        return self.hub.cameras.get(self.cam) or {}

    @property
    def available(self) -> bool:
        return self.cam in self.hub.cameras and self.hub.online is not False

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, self.hub.signal_camera(self.cam),
                                                      self.async_write_ha_state))
        self.async_on_remove(async_dispatcher_connect(self.hass, self.hub.signal_hub, self.async_write_ha_state))


def setup_camera_platform(hass, entry, async_add_entities, factory) -> None:
    """Create `factory(hub, cam)` entities for known cameras now and for every camera discovered later."""
    hub: Hub = hass.data[DOMAIN][entry.entry_id]
    added: set[str] = set()

    @callback
    def add(cam: str) -> None:
        if cam in added:
            return
        added.add(cam)
        async_add_entities(factory(hub, cam))

    for cam in list(hub.cameras):
        add(cam)
    entry.async_on_unload(async_dispatcher_connect(hass, hub.signal_new_camera, add))
