"""Sensors per camera: tracker state, pose, override, configured mode, active calendar window."""
from __future__ import annotations

from datetime import datetime, timezone

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity

from . import protocol as P
from .const import MODES, OVERRIDE_NONE, OVERRIDE_STATES, TRACKER_STATES, enum_options, enum_state
from .entity import CameraEntity, setup_camera_platform

BIG_KEYS = ("waypoints",)


class EnumSensor(CameraEntity, SensorEntity):
    """ENUM sensor with translated states (`entity.sensor.<key>.state.<value>`).

    A value the tracker publishes that is not in `KNOWN` (a newer tracker) is appended to the options at runtime,
    so the entity never errors out; it is shown raw until a translation is added.
    """
    _attr_device_class = SensorDeviceClass.ENUM
    KNOWN: tuple = ()

    def _raw(self):
        raise NotImplementedError

    @property
    def native_value(self):
        return enum_state(self._raw())

    @property
    def options(self) -> list[str]:
        return enum_options(self.KNOWN, self.native_value)


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    setup_camera_platform(hass, entry, async_add_entities, lambda hub, cam: [
        StateSensor(hub, cam), PoseSensor(hub, cam), OverrideSensor(hub, cam), ConfiguredModeSensor(hub, cam),
        WindowSensor(hub, cam), ManualUntilSensor(hub, cam)])


class StateSensor(EnumSensor):
    """Tracker state machine; the raw value (e.g. `SEGUIR`) stays in the `state` attribute."""
    _attr_icon = "mdi:state-machine"
    KNOWN = TRACKER_STATES

    def __init__(self, hub, cam):
        super().__init__(hub, cam, "state")

    def _raw(self):
        return self.st.get("state")

    @property
    def extra_state_attributes(self) -> dict:
        return {k: v for k, v in self.st.items() if k not in BIG_KEYS}


class PoseSensor(CameraEntity, SensorEntity):
    _attr_icon = "mdi:axis-arrow"

    def __init__(self, hub, cam):
        super().__init__(hub, cam, "pose")

    @property
    def native_value(self):
        p = self.st.get("pose")
        if isinstance(p, (list, tuple)) and len(p) == 2:
            return f"{p[0]:g}, {p[1]:g}"
        return None

    @property
    def extra_state_attributes(self) -> dict:
        p = self.st.get("pose") if isinstance(self.st.get("pose"), (list, tuple)) else [None, None]
        return {"angle": p[0], "elevation": p[1], "pose_source": self.st.get("pose_source"),
                "uncertainty": self.st.get("uncertainty"), "home": self.st.get("home"),
                "parked": self.st.get("parked")}


class OverrideSensor(EnumSensor):
    _attr_icon = "mdi:hand-back-right"
    KNOWN = OVERRIDE_STATES

    def __init__(self, hub, cam):
        super().__init__(hub, cam, "override")

    def _raw(self):
        return self.st.get("override") or OVERRIDE_NONE


class ConfiguredModeSensor(EnumSensor):
    _attr_icon = "mdi:cog"
    KNOWN = MODES

    def __init__(self, hub, cam):
        super().__init__(hub, cam, "configured_mode")

    def _raw(self):
        return self.st.get("configured_mode")


class WindowSensor(CameraEntity, SensorEntity):
    """Active `mode_windows` entry. Needs the config snapshot (or a `window` field in the state)."""
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, hub, cam):
        super().__init__(hub, cam, "active_window")

    @property
    def available(self) -> bool:
        return super().available and (self.hub.config_available or isinstance(self.st.get("window"), dict))

    @property
    def native_value(self):
        hass = getattr(self.hub, "hass", None)
        lang = getattr(getattr(hass, "config", None), "language", "es")
        return P.window_text(self.hub.active_window(self.cam), lang)

    @property
    def extra_state_attributes(self) -> dict:
        w = dict(self.hub.active_window(self.cam) or {})
        if w:
            w["override_blocked"] = bool(self.st.get("override_blocked"))
        return w


class ManualUntilSensor(CameraEntity, SensorEntity):
    """End of the manual PTZ hold (automatic tracking resumes then); unknown when no hold is active."""
    _attr_icon = "mdi:gesture-tap-hold"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, hub, cam):
        super().__init__(hub, cam, "manual_until")

    @property
    def native_value(self):
        u = self.hub.manual(self.cam)["until"]
        return datetime.fromtimestamp(u, tz=timezone.utc) if u else None

    @property
    def extra_state_attributes(self) -> dict:
        m = self.hub.manual(self.cam)
        return {"active": m["active"], "allowed": m["allowed"], "refusal": m["refusal"],
                "last_result": self.hub.ptz_results.get(self.cam) or m["last"],
                "hold_s": self.st.get("manual_hold_s"), "step": self.st.get("manual_step")}
