"""Constants of the PTZ tracker integration (no Home Assistant imports: also used by the pure-Python tests)."""
from __future__ import annotations

DOMAIN = "ptz_tracker"
CONF_TOPIC_PREFIX = "topic_prefix"
DEFAULT_TOPIC_PREFIX = "petcam"

MODES = ("off", "dry_run", "live", "privacy", "silent")
SET_PAYLOADS = MODES + ("default",)
# tracker state machine (`state` in `<prefix>/<cam>/state`), lowercased: Home Assistant state translation keys
# must be lowercase. MANUAL is set by the tracker while a manual PTZ command runs.
TRACKER_STATES = ("home", "seguir", "buscar", "patrulla", "recuperar", "privacy", "manual")
OVERRIDE_NONE = "none"
OVERRIDE_STATES = MODES + (OVERRIDE_NONE,)


def enum_state(raw) -> str | None:
    """Raw tracker value -> ENUM sensor state (lowercase translation key); missing/empty -> None (unknown)."""
    if raw is None:
        return None
    v = str(raw).strip().lower()
    return v or None


def enum_options(known: tuple, value: str | None) -> list[str]:
    """ENUM options: the known values plus an unexpected current one (newer tracker), so the entity never errors."""
    return list(known) + ([value] if value is not None and value not in known else [])
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
EXEMPT_SCOPES = ("zone", "hybrid", "person")
JOURNAL_KINDS = ("alerts", "decisions")
# manual PTZ (`<prefix>/<cam>/ptz/set`); `step` is in pose units, `pose` = [angle, elevation]
PTZ_DIRECTIONS = ("left", "right", "up", "down")
PTZ_ACTIONS = PTZ_DIRECTIONS + ("home", "goto", "waypoint", "stop", "resume")
PTZ_ALWAYS = ("stop", "resume")          # accepted even when the camera may not move (privacy/off/paused)
PTZ_TIMEOUT_S = 120.0                    # a goto walks up to 25 motor steps (~3-5 s each on Xiaomi)

REDACTED = "[REDACTED]"

# second path segments of `<prefix>/<x>/...` that are not cameras
RESERVED_SEGMENTS = frozenset({"tracker", "config", "journal", "watchdog", "+", "#"})

REQUEST_TIMEOUT_S = 15.0
CONFIG_WAIT_S = 3.0

STATIC_URL = "/ptz_tracker_static"
PANEL_URL = "ptz-tracker"
PANEL_ELEMENT = "ptz-tracker-panel"
PANEL_TITLE = "PTZ tracker"
PANEL_ICON = "mdi:cctv"

PLATFORMS = ("binary_sensor", "button", "select", "sensor", "switch")
