"""Constants of the PTZ tracker integration (no Home Assistant imports: also used by the pure-Python tests)."""
from __future__ import annotations

DOMAIN = "ptz_tracker"
CONF_TOPIC_PREFIX = "topic_prefix"
DEFAULT_TOPIC_PREFIX = "petcam"

MODES = ("off", "dry_run", "live", "privacy", "silent")
SET_PAYLOADS = MODES + ("default",)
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
