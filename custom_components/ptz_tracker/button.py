"""Manual PTZ buttons per camera: left, right, up, down, home, stop, resume (`<prefix>/<cam>/ptz/set`).

Moving buttons are unavailable while the tracker reports the camera may not move (privacy without opt-in, off,
paused, dry_run); the reason is in the `manual_refusal` attribute. stop / resume are always available. The tracker
clamps every move to the camera geofence and answers on `<prefix>/<cam>/ptz/result` (see the manual PTZ sensor).
"""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity

from .const import PTZ_ALWAYS
from .entity import CameraEntity, setup_camera_platform

BUTTONS = (("left", "mdi:arrow-left-bold"), ("right", "mdi:arrow-right-bold"), ("up", "mdi:arrow-up-bold"),
           ("down", "mdi:arrow-down-bold"), ("home", "mdi:home-import-outline"), ("stop", "mdi:stop"),
           ("resume", "mdi:play-circle-outline"))


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    setup_camera_platform(hass, entry, async_add_entities,
                          lambda hub, cam: [PtzButton(hub, cam, a, icon) for a, icon in BUTTONS])


class PtzButton(CameraEntity, ButtonEntity):
    def __init__(self, hub, cam, action: str, icon: str):
        super().__init__(hub, cam, f"ptz_{action}")
        self.action = action
        self._attr_icon = icon

    @property
    def available(self) -> bool:
        if not super().available:
            return False
        return self.action in PTZ_ALWAYS or self.hub.manual(self.cam)["allowed"]

    @property
    def extra_state_attributes(self) -> dict:
        m = self.hub.manual(self.cam)
        return {"manual_refusal": m["refusal"], "manual_until": m["until"]}

    async def async_press(self) -> None:
        await self.hub.async_ptz(self.cam, self.action, wait=False)
