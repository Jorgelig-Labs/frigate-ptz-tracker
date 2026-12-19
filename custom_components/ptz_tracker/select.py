"""Mode select per camera. `default` drops the manual override (back to the configured mode / calendar)."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity

from homeassistant.exceptions import HomeAssistantError

from .const import SET_PAYLOADS
from .entity import CameraEntity, setup_camera_platform


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    setup_camera_platform(hass, entry, async_add_entities, lambda hub, cam: [ModeSelect(hub, cam)])


class ModeSelect(CameraEntity, SelectEntity):
    _attr_options = list(SET_PAYLOADS)
    _attr_icon = "mdi:cctv"

    def __init__(self, hub, cam):
        super().__init__(hub, cam, "mode")

    @property
    def current_option(self) -> str | None:
        m = self.st.get("mode")
        return m if m in SET_PAYLOADS else None

    @property
    def extra_state_attributes(self) -> dict:
        return {"configured_mode": self.st.get("configured_mode"), "override": self.st.get("override"),
                "allow_live": self.st.get("allow_live"), "window": self.st.get("window"),
                "override_blocked": bool(self.st.get("override_blocked")),
                "note": "`default` returns to the configured mode / calendar window"}

    async def async_select_option(self, option: str) -> None:
        try:
            await self.hub.async_set_mode(self.cam, option)
        except ValueError as e:      # locked calendar window: say why instead of silently snapping back
            raise HomeAssistantError(str(e)) from e
