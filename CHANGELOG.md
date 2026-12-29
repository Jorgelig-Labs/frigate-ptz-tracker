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

- Zone dwell measured on camera time: the dwell window is now the span of `frame_time` of the sightings inside the
  zone (opt-in per zone with `dwell_on_frames`), instead of the delivery clock. Detections that arrive late and in a
  burst (host under load, MQTT backlog) used to restart the dwell and swallow the alert; with the camera-time span
  the real presence still counts. Gaps are measured in camera time as well (more than `dwell_s` + `exit_grace_s` of
  camera time without a sighting restarts the dwell). The delivery clock keeps driving identity, repeats and cooldown.
- The calendar rules over old manual choices: a manual override made before a window starts is dropped when it
  starts, and an override made inside a window ends with that window (the camera returns to its configured mode
  instead of staying in the manual mode indefinitely). `override` in the state shows only the override in force.
  Override timestamps are persisted in `data/state.json`.

### Home Assistant integration

- Panel: new **HOME and privacy** tab (ES/EN, no tracker or file-format change). One row per parking pose of a camera
  (normal HOME, each `schedule` HOME, privacy pose) with its value, own / inherited origin, the modes that use it and the
  live pose. *Use the current pose* saves the live pose through the existing dry run, a confirmation naming camera and
  row, and the save with backup; *Go to* is the manual goto. Warnings when a camera has no privacy pose (Privacy then stops
  tracking without moving it), destination and approximate progress of automatic walks to HOME / privacy, and a notice with
  a way back when the mode set by hand differs from the configured one.
- Panel fix: on a site without zones, opening the Zones tab or reviewing a change no longer adds an empty `zone_alerts` to
  the draft.
- Panel: **🔊 Try this voice** in a Voice step (and for `text_anon`): Home Assistant asks the voice server configured in
  `alerts.json` `tts` (Wyoming or http, the one the alert player uses) for a short WAV and the browser plays it only
  after a tap, with `{name}` read as a sample name, loading / informational error states (server unreachable, timeout,
  rate limited, bad config), a note that the real speaker may sound different (8 kHz) and the existing small-speaker
  low-pass option. New admin-only websocket command `ptz_tracker/tts_preview` (text <= 300 characters, audio <= 12 s,
  one at a time, <= 8 per minute, nothing sent over MQTT, no tracker change). ES/EN.
- Design only (no code): `docs/design/custom-audio-steps.md` — why custom audio clips (a `file` step) need a tracker-side
  change and the proposed design, risks and effort.

- Panel: **no more raw JSON for alert sounds and speakers.** The Alerts tab now has a step editor (beeps, siren, tone,
  melody, pause, voice with `{name}` / `text_anon` explained, units, ranges, reorder, one-line summary, `max_seconds`
  warning), a speaker editor (add/remove, `codec`/`rate`/`header_rate`/`input`; an in-use speaker cannot be removed),
  `notify` / `clip` forms (inherit / off / adjust here) and `names` rows. Every field that stays JSON (zone
  `calibration`, camera structures, the *Advanced JSON* tab) now shows its allowed keys with type/unit/default, an
  example, *Insert example* / *Restore default* buttons and live validation that names the offending key. Disabled
  controls state why; the "no calibration, cannot draw" message now says what to do. Coverage matrix: `steps`,
  `notify`, `clip`, `names` and `speakers` move from `json` to `form`. No tracker behaviour or file format changed.
- Panel, **Alert settings tab redesigned for phones** (ES/EN, no tracker or file-format change): the list is one plain
  sentence per alert ("Plays on cam1, only from 22:00 to 06:00, sends a message…"); the editor follows what people think —
  1 What plays, 2 Where (one checkbox per configured speaker), 3 When (a time-window editor with From/To pickers,
  *Same as all alerts / Always / Only during these hours*, midnight-crossing note), 4 Phone message, 5 Video clip,
  then *Advanced options* (max duration, a note labelled as a reminder, names). Numbers apply on change, every override
  has *Back to inherited*, disabled controls say why, informational notes never look like errors, touch targets are
  ≥ 44 px, long names wrap, no horizontal scroll at 360–420 px. A *Probar sonido*/test button is **not** included: the
  panel has no safe way to publish the existing zone message, so the tab explains how to test and where the result
  shows in the technical log (follow-up). See `docs/ux/alerts-tab-review.md`.
- Panel, **Alert settings, second pass: guided controls and a real sound editor** (ES/EN, no tracker or file-format
  change). Every remaining free text field became the right control: numbers are `type=number` with unit, min/max and
  the inherited value ("Empty = uses 60 s (factory value)"); notify recipients are checkboxes; speaker `codec` is a radio
  (opus / pcma), `rate` / `header_rate` / `input` are selects (an "another name" field only when none of the listed
  go2rtc templates fits); the voice text and the alert note are textareas with an example placeholder and a character /
  seconds estimate; "Values for all alerts" uses the same guided editors (speaker checkboxes, hour windows, numbers)
  instead of a key table with Set/Reset. The few single-line text fields that remain (alert name, notify title and
  "unknown" word, identity -> spoken name, custom template name) show an example and say what is valid; a test keeps
  that list closed.
- Panel, **sound catalogue and editor**: "Add a sound" lists beeps / siren / tone / melody / pause / voice, each with a
  plain description and how it sounds ("4 short beeps at 1200 Hz, about 1.2 s"); ready-made sounds (*Alerta corta*,
  *Sirena*, *Campanita*, *Aviso con voz*) insert pre-filled valid steps; every step shows its estimated length and a
  meter compares the total with `max_seconds - lead_s - tail_s` (informational note when the end would be cut); melody
  notes are picked by name (C4..B6 -> Hz) with duration chips, raw JSON stays under *Advanced*.
- Panel, **"How it sounds"**: Play/Stop per step, per note, per catalogue entry and for the whole alert, rendered in the
  browser with WebAudio (same envelopes as `alert_player.tone_steps`). It only starts from a click, never autoplays,
  says it approximates the real speaker (some cameras play 8 kHz PCMA; optional "small speaker" low-pass) and cannot
  preview the voice (shows the text and an estimated duration instead). No backend "play on speaker" command was added
  (still a follow-up: needs an HA-side command and a tracker contract).
- Fixed wrong help text: `max_seconds`, `lead_s` and `tail_s` default to 8 / 0.2 / 0.6 s (they said "empty = none"),
  and `lead_s` / `tail_s` (silence around the sound) moved out of the "Video clip" section.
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
