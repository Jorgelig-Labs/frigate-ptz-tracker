# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Stationary filter for people (opt-in per target, `stationary_ignore_s`): a Frigate track that never shows real
  motion (clothes on a line detected as `person`) is not followed, does not freeze search/patrol, does not hold
  the HOME countdown (Frigate's count of it is discounted) and, per zone, `static_policy: suppress | watch` mutes
  or demotes its alerts (one flagged `static` alert after `static_delay_s`, optional `static_alert`). A person who
  moved and then stopped follows `stationary_action: hold | ignore | follow`. Robust to jitter and box flicker,
  to camera moves and to a single outlier frame. Default off. Design note: `docs/design-stationary-filter.md`.
- Face-seeking framing: target `aim: head` (+ `head_fraction`) aims at the head region and tilts toward a cut-off
  head, still under the existing deadzones, confirmation and rate limits. Default `center` (unchanged).
- Per-target pacing overrides: `settle`, `cooldown`, `confirm_updates`, `max_moves_per_min`, `double_step_x`
  (default: the camera values). `tools/replay/person_follow_bench.py` measures the lag of a synthetic walking
  person in the replay simulator; `run_replay(trace=...)` returns the visible-position trace. Not verified on
  hardware. See `docs/person-follow.md`.
- Journal event `track_state` when a track becomes unproven / moving / stopped.

- Locked calendar windows: `mode_windows[].lock: true` refuses every manual mode change (MQTT `/set`, Home
  Assistant select / silent switch / panel) while the window is active; the refusal is journaled as `mode_refused`
  with `reason` and nothing is stored. Pause keeps working, and a camera inside a silent window stays mute while
  paused (state `silent` flag followed by the alert player).
- State topic: `window` (`mode`, `from`, `to`, `locked`, `until`, `note`, `index`, `start`), `override_blocked`,
  `silent`, `last_refusal`.
- Home Assistant: the active-window sensor reads in words (`Vigilancia silenciosa hasta 12:00 (bloqueada)`), the mode
  select / silent switch / `set_mode` fail with the reason inside a locked window, the panel's Calendar tab has a
  **Lock** checkbox with help text and Overview shows a 🔒 badge, disables the manual mode controls with the reason
  and shows the last refused change (ES/EN).

### Changed

- The calendar rules over old manual choices: a manual override made before a window starts is dropped when it
  starts, and an override made inside a window ends with that window (the camera returns to its configured mode
  instead of staying in the manual mode indefinitely). `override` in the state shows only the override in force.
  Override timestamps are persisted in `data/state.json`.

### Home Assistant integration

- Panel: **no more raw JSON for alert sounds and speakers.** The Alerts tab now has a step editor (beeps, siren, tone,
  melody, pause, voice with `{name}` / `text_anon` explained, units, ranges, reorder, one-line summary, `max_seconds`
  warning), a speaker editor (add/remove, `codec`/`rate`/`header_rate`/`input`; an in-use speaker cannot be removed),
  `notify` / `clip` forms (inherit / off / adjust here) and `names` rows. Every field that stays JSON (zone
  `calibration`, camera structures, the *Advanced JSON* tab) now shows its allowed keys with type/unit/default, an
  example, *Insert example* / *Restore default* buttons and live validation that names the offending key. Disabled
  controls state why; the "no calibration, cannot draw" message now says what to do. Coverage matrix: `steps`,
  `notify`, `clip`, `names` and `speakers` move from `json` to `form`. No tracker behaviour or file format changed.
- Entity state translations (EN + ES): the mode `select` options and the tracker state, manual override and
  configured mode sensors now show labels (e.g. `privacy` → *Privacidad* / *Privacy*) instead of raw keys.
  Select option values are unchanged. The three sensors are now `device_class: enum`; **the tracker state sensor
  value is lowercased** (`SEGUIR` → `seguir`, a requirement of HA state translations) — automations that compared
  it with the uppercase value must use the lowercase one (the raw value stays in the `state` attribute).

## [0.4.0-beta.1] - 2026-12-16

First public community beta. Home Assistant integration `ptz_tracker` 0.4.0.

### Tracker

- Label-agnostic deterministic tracker (FOLLOW / SEARCH / PATROL / HOME) with per-label geofence, profiles
  (`pets`, `vehicles`, `wildlife`, `packages`, opt-in `people`), privacy by default, identity via Frigate
  `sub_label`, pluggable backends (`xiaomi_miss`, `onvif` experimental, `sim`) and a frozen-stream watchdog.
- Search and patrol: exit hints, verified HOME, quiet pose probes, door/outer-sector flow, day/night `schedule`
  (HOME + geofence per profile).
- Modes `off | dry_run | live | privacy | silent`, calendar `mode_windows` (silent surveillance = live without
  sound), layered protocols (site defaults → protocol catalog → per-camera overrides) and per-identity greetings.
- Absolute pan/tilt zones (stable while the PTZ moves) with sound alerts (beeps, TTS, siren) through the camera
  speaker, person zones with identity tiers and pet-overlap filtering.
- Config service over MQTT: validated set / dry-run diff / optimistic lock / backups and restore / hot reload /
  pause / journal queries.
- Manual PTZ over MQTT (`<prefix>/<camera>/ptz/set`), clamped to the geofence, refused in privacy/off/paused/dry_run,
  with a temporary hold of automatic tracking and preemption of running walks; every Xiaomi step ends with `stop`.
- Generated configuration reference (`docs/configuration.md`) enforced by a test.

### Home Assistant integration (`custom_components/ptz_tracker`)

- Entities per camera (mode, silent, pause, state, pose, manual override, active window, PTZ buttons and hold) and
  services (`set_mode`, `pause`, `ptz`, …).
- Admin-only sidebar panel in Spanish/English: overview, targets editor (Follow yes/no), calendar with
  plain-language preview, camera PTZ pad with live progress, zones with a visual area editor, alerts, backups,
  journal, review-in-words save flow.
- History tab: incidents with identity in words, photo and clip through an admin-only signed media proxy.

### go2rtc / notifier / docs

- Patched go2rtc 1.9.15 for local Xiaomi PTZ (MISS) and an audio-timestamp fix; 16 kHz camera speaker support.
- Optional clip notifier with validated clips (video/audio checks) and census mode.
- User guide (EN/ES), getting-started guide, supported-hardware matrix, troubleshooting and lessons learned.

### Community release

- HACS layout (`custom_components/` at the repository root, `hacs.json`), CI (tests, secret scan, hassfest, HACS
  validation), multi-arch tracker image on GHCR, release workflow with `ptz_tracker.zip`, community files.

[Unreleased]: https://github.com/Jorgelig-Labs/frigate-ptz-tracker/compare/v0.4.0-beta.1...HEAD
[0.4.0-beta.1]: https://github.com/Jorgelig-Labs/frigate-ptz-tracker/releases/tag/v0.4.0-beta.1
