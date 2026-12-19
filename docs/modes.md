# Modes and states

Every camera has one **mode** (what the tracker is allowed to do) and, while it moves, one **state** (what the
state machine is doing right now). Both are generic: they work the same with any PTZ backend (`xiaomi`, `onvif`,
`sim`) and every value below is a key in `tracker.json`; nothing is tied to a particular house.

## Modes

| Mode | Moves the camera | Follows | Speakers | Typical use |
| --- | --- | --- | --- | --- |
| `off` | never | — | normal | maintenance, kill switch |
| `dry_run` | never (virtual moves are logged) | `targets` | normal | validate a config before going live |
| `live` | yes | `targets` (pets by default) | normal | everyday tracking |
| `privacy` | only to park at `privacy_pose`, once | nobody | normal | rooms/hours where the camera must look away |
| `silent` | yes | `targets` (same as `live`) | **muted** for every alert | silent surveillance (see below) |

`live`, `silent` and `privacy` move the camera, so they need `allow_live: true`; otherwise `live`/`silent` fall
back to `dry_run` and `privacy` to `off`. A `PAUSE` or `PAUSE.<camera>` file in the data dir forces `off`.

### Silent surveillance (`silent`)

Exactly `live`, minus the sound. Same targets, same zones, same alerts, same snapshots, WhatsApp/notifier messages and
alarm clips; the only difference is that **no alert sounds on that camera's speaker** (no beeps, no voice, no siren,
also for alerts raised by other cameras that use this speaker). Use it when the camera must keep watching without the
room "talking" (a supervised visit, a meeting, a sleeping baby).

* Zone hits from a silent camera carry `"silent": true`; the alert player also reads the retained tracker state
  (`state_topics`, default = every `.../zone` topic with `/state`) and mutes any speaker whose camera is in `silent`.
  Muted alerts are journaled as `alert_silenced`, still notify (`silent_notify`, default `true`) and still export the
  alarm clip.
* What a camera follows is decided by its protocols (profiles), never by the mode: to follow people in both modes add
  the `people` protocol to the camera (see [protocols.md](protocols.md)).
* Turn it on by hand (`silent` on `<prefix>/<camera>/set`, it stays until you publish another mode or `default`) or by
  calendar with `mode_windows` (below).

### Mode windows (`mode_windows`)

A camera can switch mode by calendar, without anyone pressing a button:

```json
"mode_windows": [
  {"mode": "silent", "from": "09:00", "to": "12:00", "dates": ["2026-01-05"], "note": "cleaning visit"},
  {"mode": "privacy", "from": "22:00", "to": "06:00", "days": ["sat", "sun"]}
]
```

* `from`/`to` are local `HH:MM`; `to` is exclusive; a range may wrap midnight (it then belongs to the day it
  started). `days` (`mon`…`sun`) and `dates` (`YYYY-MM-DD`) are optional filters; with neither the window repeats
  every day. The first active window wins.
* Precedence: `PAUSE` file > a manual `/set` made **inside** the active window > the window > an older manual
  `/set` > `mode`. A manual change during the window therefore always wins, and the window is back the next time
  it opens.
* `mode_windows` is independent from `schedule` (which only changes HOME and the geofence by time of day).

## States (while moving)

| State (logs) | Meaning |
| --- | --- |
| `SEGUIR` (follow) | a target is in view: keep it centred (deadzone, confirmation, cooldown, geofence) |
| `BUSCAR` (search) | the target was lost: wait `search_grace`, then look toward the edge it left by (`exit_hints`) |
| `PATRULLA` (patrol) | still lost: visit `waypoints` (`patrol_dwell` s each, bounded by `patrol_max_steps`) |
| `HOME` | nothing to follow: go to (and stay at) the HOME pose of the active `schedule` profile |
| `RECUPERAR` (recover) | the pose read is outside every track box: walk back inside (`outside_track: recover`, at most `recover_max_steps`), or pause (`pause`) / do nothing (`off`) per `outside_track` |
| `PRIVACY` | mode `privacy`: park at `privacy_pose` once and stay; never follows anybody. Switching back to `live`/`silent` walks HOME again. A HOME within one step of `privacy_pose` raises a warning (`config_issues`, config-service validation) |

A zone that is measuring dwell freezes the camera (`hold_camera_margin`, see [zone-alerts.md](zone-alerts.md));
that freeze also blocks periodic moves and the pose probe for the zone's `hold_camera_refresh_s`.

## Control

* MQTT: publish `off` | `dry_run` | `live` | `privacy` | `silent` | `default` on `<prefix>/<camera>/set`
  (`default` drops the manual override). The effective mode is in the retained `<prefix>/<camera>/state`.
* Home Assistant: see [home-assistant.md](home-assistant.md) (add `silent` to the select options).
