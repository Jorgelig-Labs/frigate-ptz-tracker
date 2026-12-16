"""Hub binary sensors: tracker online (LWT) and config service available (`<prefix>/config/current` seen)."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN
from .entity import hub_device


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    hub = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([OnlineSensor(hub), ConfigServiceSensor(hub)])


class _HubBinary(BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub, key):
        self.hub = hub
        self._attr_unique_id = f"{hub.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = hub_device(hub)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, self.hub.signal_hub, self.async_write_ha_state))


class OnlineSensor(_HubBinary):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, hub):
        super().__init__(hub, "tracker_online")

    @property
    def is_on(self):
        return self.hub.online


class ConfigServiceSensor(_HubBinary):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, hub):
        super().__init__(hub, "config_service")

    @property
    def is_on(self):
        return self.hub.config_available

    @property
    def extra_state_attributes(self):
        cur = self.hub.current or {}
        return {"rev": cur.get("rev"), "ts": cur.get("ts"), "backups": len(cur.get("backups") or [])}
