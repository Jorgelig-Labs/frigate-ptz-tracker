"""Switches per camera: silent surveillance (ON = silent, OFF = default) and pause (`<prefix>/<cam>/pause/set`)."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError

from .entity import CameraEntity, setup_camera_platform


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    setup_camera_platform(hass, entry, async_add_entities,
                          lambda hub, cam: [SilentSwitch(hub, cam), PauseSwitch(hub, cam)])


class SilentSwitch(CameraEntity, SwitchEntity):
    _attr_icon = "mdi:volume-off"

    def __init__(self, hub, cam):
        super().__init__(hub, cam, "silent")

    @property
    def is_on(self) -> bool | None:
        m = self.st.get("mode")
        return None if m is None else m == "silent"

    async def async_turn_on(self, **kwargs) -> None:
        try:
            await self.hub.async_set_mode(self.cam, "silent")
        except ValueError as e:      # locked calendar window
            raise HomeAssistantError(str(e)) from e

    async def async_turn_off(self, **kwargs) -> None:
        await self.hub.async_set_mode(self.cam, "default")


class PauseSwitch(CameraEntity, SwitchEntity):
    """Needs the tracker's pause topic (config service release): unavailable until it is detected."""
    _attr_icon = "mdi:pause-circle"

    def __init__(self, hub, cam):
        super().__init__(hub, cam, "pause")

    @property
    def available(self) -> bool:
        return super().available and (self.hub.config_available or "pause_reason" in self.st)

    @property
    def is_on(self) -> bool | None:
        p = self.st.get("paused")
        return None if p is None else bool(p)

    @property
    def extra_state_attributes(self) -> dict:
        return {"pause_reason": self.st.get("pause_reason")}

    async def async_turn_on(self, **kwargs) -> None:
        await self.hub.async_set_pause(self.cam, True)

    async def async_turn_off(self, **kwargs) -> None:
        await self.hub.async_set_pause(self.cam, False)
