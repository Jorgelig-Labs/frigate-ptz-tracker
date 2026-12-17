# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Home Assistant integration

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
