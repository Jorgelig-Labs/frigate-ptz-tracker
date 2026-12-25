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
  {"mode": "silent", "from": "09:00", "to": "12:00", "days": ["mon", "thu"], "lock": true, "note": "cleaning visit"},
  {"mode": "silent", "from": "15:00", "to": "17:00", "dates": ["2026-01-05"]},
  {"mode": "privacy", "from": "22:00", "to": "06:00", "days": ["sat", "sun"]}
]
```

* `from`/`to` are local `HH:MM`; `to` is exclusive; a range may wrap midnight (it then belongs to the day it
  started). `days` (`mon`…`sun`) and `dates` (`YYYY-MM-DD`) are optional filters; with neither the window repeats
  every day. The first active window wins.
* Precedence: `PAUSE` file > a **locked** window (`"lock": true`) > a manual `/set` made **inside** the active
  (unlocked) window > the window > a manual `/set` made outside any window > `mode`.
* **The calendar rules.** When a window starts, a manual override made before it is dropped (the state shows
  `override: null`). A manual override made inside an unlocked window ends with that window: at `to` the camera goes
  back to its configured `mode` (it no longer stays in the manual mode indefinitely). Only an override made outside
  every window stays until `default` or until the next window starts.
* **Locked windows** (`"lock": true`): while the window is active every manual mode change (`<prefix>/<camera>/set`,
  the Home Assistant select / silent switch / panel) is refused and **not stored**, so nothing lingers after the
  window. The tracker journals `mode_refused` with `reason: "ventana de calendario bloqueada (hasta HH:MM)"` and
  republishes the state; Home Assistant raises the same reason instead of sending the command. `default` is still
  accepted (it is a no-op). **Pause keeps working** (`<prefix>/<camera>/pause/set`, `PAUSE` file): it stops the
  motor for safety, and the speakers of a camera inside a silent window stay mute while it is paused, because the
  alert player follows the state's `silent` flag (the wanted mode before pause / `allow_live`), not only the
  effective `mode`. Use a locked silent window when nobody must be able to make the alarm sound by mistake, e.g.
  while a cleaning visit is in the house.
* The retained `<prefix>/<camera>/state` carries `window` (`{mode, from, to, locked, until, note, index, start}`,
  `until` = end as epoch seconds, `null` outside a window), `override_blocked` (true inside a locked window),
  `override` (only the override that is in force), `silent` and `last_refusal` (`{requested, reason, ts}`).
* Restarts keep all of this: the window is recomputed from the clock, and the override with its timestamps is in
  `data/state.json` (an override from an older state file without timestamps is dropped when the next window starts).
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

A target may opt in to the **stationary filter** (`stationary_ignore_s`): a track that never really moves (clothes on a
line detected as `person`) is inert for SEGUIR / BUSCAR / PATRULLA / the HOME countdown, and a person who walked in and
stopped is handled by `stationary_action`. See [design-stationary-filter.md](design-stationary-filter.md). Face-seeking
aim (`aim: head`) and per-target pacing for people are in [person-follow.md](person-follow.md).

A zone that is measuring dwell freezes the camera (`hold_camera_margin`, see [zone-alerts.md](zone-alerts.md));
that freeze also blocks periodic moves and the pose probe for the zone's `hold_camera_refresh_s`.

## Control

* MQTT: publish `off` | `dry_run` | `live` | `privacy` | `silent` | `default` on `<prefix>/<camera>/set`
  (`default` drops the manual override). The effective mode is in the retained `<prefix>/<camera>/state`.
* Home Assistant: see [home-assistant.md](home-assistant.md) (add `silent` to the select options).
