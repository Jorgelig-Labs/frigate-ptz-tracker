# Home Assistant integration (`ptz_tracker`)

A custom integration that manages, from Home Assistant, everything of the PTZ tracker that Frigate does not manage:
modes, silent surveillance, pause, the mode calendar, protocols, site defaults, per-camera overrides, zones and zone
templates, alerts, backups and the journals. Frigate keeps its own objects, masks, zones and recordings (use the
Frigate integration for those).

* Entities per camera, discovered from `<prefix>/+/state`.
* An **admin-only sidebar panel** ("PTZ tracker") served by the integration itself: a vanilla web component, no
  build step and no npm.
* It talks to the tracker **only over MQTT through Home Assistant's MQTT integration**: no new broker credentials.
* Deterministic: no LLM anywhere.

Simple YAML MQTT entities (without the integration) are still described in [home-assistant.md](home-assistant.md).

## Requirements

| Needs | For |
| --- | --- |
| Home Assistant MQTT integration connected to the tracker's broker | everything |
| tracker publishing `<prefix>/<camera>/state` and `<prefix>/tracker/status` | entities, overview, mode/silent |
| tracker config service ([config-service.md](config-service.md)): `config_service.enabled: true` | panel editors, pause, active window, backups, journal |
| `config_service.allow_write: true` in `tracker.json` | saving and restoring (without it the panel previews only) |
| Frigate integration (HACS) loaded in the same Home Assistant | History tab photos and clips (optional: without it the History lists incidents without media) |

Until `<prefix>/config/current` appears the integration degrades instead of failing: the config-service binary sensor
is `off`, the pause switch and the active-window sensor are `unavailable`, and the panel's editors show "config
service unavailable" while the overview, mode select and silent switch keep working.

## Install

1. **HACS** (recommended): HACS → ⋮ → Custom repositories → `https://github.com/Jorgelig-Labs/frigate-ptz-tracker`, type Integration → download **PTZ tracker**.
   Manual: copy `custom_components/ptz_tracker` (or the contents of a release's `ptz_tracker.zip`) into
   `<ha config>/custom_components/ptz_tracker/`.
2. Restart Home Assistant.
3. Settings → Devices & services → Add integration → **PTZ tracker**; enter the tracker topic prefix (`topic_prefix`
   in `tracker.json`; v2 sites use `petcam`, new installs `ptz`). One entry per prefix; a second prefix gets its own
   panel (`/ptz-tracker-<prefix>`).

## Entities (per camera)

| Entity | Behaviour |
| --- | --- |
| `select` mode | `off`, `dry_run`, `live`, `privacy`, `silent`, `default`; publishes on `<prefix>/<camera>/set`. `default` drops the manual override (back to the configured mode or the active calendar window). Inside a locked window any other option fails with the reason (nothing is sent). Options keep these values (automations use them) and are shown translated (e.g. `privacy` = Privacy / Privacidad). Attributes: configured mode, override, allow_live, window, override_blocked |
| `switch` silent surveillance | ON publishes `silent`, OFF publishes `default` |
| `switch` pause | publishes `ON`/`OFF` on `<prefix>/<camera>/pause/set`; attribute `pause_reason` |
| `sensor` tracker state | ENUM `home` / `seguir` / `buscar` / `patrulla` / `recuperar` / `privacy` / `manual` (the tracker's `HOME`/`SEGUIR`/... lowercased), shown translated (Resting (HOME), Following, Searching, Patrolling, ...); the full state JSON as attributes, raw value in `state` |
| `sensor` pose | `angle, elevation`; attributes pose source, uncertainty, home, parked |
| `sensor` manual override | ENUM: the override mode or `none` (translated) |
| `sensor` configured mode | ENUM: `mode` from `tracker.json` (translated) |
| `sensor` active calendar window | the active `mode_windows` entry in words, e.g. `Silent surveillance until 12:00 (locked)` (Spanish when HA is not in English: `Vigilancia silenciosa hasta 12:00 (bloqueada)`), attributes mode/from/to/locked/until/note/index/start/override_blocked; `none` without a window. Taken from the tracker's `window` state field (older trackers: computed from the config) |
| `button` PTZ left / right / up / down / home | manual PTZ on `<prefix>/<camera>/ptz/set` (one default step; view directions). **Unavailable** while the tracker reports the camera may not move (privacy without `allow_manual_in_privacy`, off, paused, dry_run); attribute `manual_refusal` says why |
| `button` PTZ stop / PTZ resume automatic | `stop` (never moves) / `resume` (ends the manual hold now); always available |
| `sensor` manual PTZ hold until | timestamp of `manual_until` (automatic tracking resumes then) or unknown; attributes `active`, `allowed`, `refusal`, `last_result` (`ok`, `reason`, `pose`...), `hold_s`, `step` |

Hub device: `binary_sensor` tracker online (LWT `<prefix>/tracker/status`) and `binary_sensor` config service (with
`rev`, `ts`, number of backups).

## Services

| Service | Fields | Notes |
| --- | --- | --- |
| `ptz_tracker.set_mode` | `camera` (one or a list), `mode` | same as the select |
| `ptz_tracker.pause` | `camera`, `paused` | |
| `ptz_tracker.ptz` | `camera`, `action` (`left` `right` `up` `down` `home` `goto` `waypoint` `stop` `resume`), `step` (pose units), `pose` (`[angle, elevation]`), `waypoint` | waits for `<prefix>/<camera>/ptz/result` (120 s) and returns it as response data; a refusal (privacy, off, paused, dry_run, geofence) fails the call with the tracker's reason. Rules (clamping, hold, stop): [config-service.md](config-service.md#manual-ptz) |
| `ptz_tracker.apply_config` | `tracker` and/or `alerts` (full documents), `dry_run` (default `true`), `reason` | always runs the dry run first; applies only if it passed, with the current revision. Returns the dry-run result (and the apply result) as response data |
| `ptz_tracker.restore_backup` | `name` | returns the tracker's result |

`entry_id` is optional on every service (only needed with several prefixes).

## The panel

Sidebar entry **PTZ tracker** (admins only). Step-by-step instructions for owners: [user-guide.md](user-guide.md)
(Spanish: [user-guide.es.md](user-guide.es.md)).

* **Language**: Spanish by default, English when the Home Assistant user language is English (`hass.language`); the
  header button switches and remembers the choice in the browser. Plain dictionaries inside the panel file, no
  external library. Config key names stay visible as small grey text next to each human label, so this
  documentation still maps.
* **Overview**: one card per camera with mode (human name + key), configured mode and whether it was changed by
  hand, state, pose, Frigate snapshot of `camera.<name>` when that entity exists, active calendar window, manual
  hold end, pause (with reason) and what the camera follows; controls for mode, silent on/off, pause/resume and a
  shortcut to the PTZ pad. A collapsible section explains every mode.
* **HOME and privacy**: one row per parking pose of the camera: `geofence.home`, each `schedule[i].home` and
  `privacy_pose`, with the saved value, origin (own / inherited from the site, the protocol or the normal HOME / PTZ map),
  the mode that uses it, the row in use (`mode` + `profile` of the state) and the live pose. **Use the current pose** takes
  the pose just read (never an assumed one) and follows the same path as any edit: `preview` (dry run with `base_rev`), a
  confirmation with camera, row, old → new value and the tracker's new notices, and `save` (backup). It only writes that
  camera; since layers replace whole keys, an inherited `geofence` or `schedule` is copied whole to the camera, and the
  confirmation says so. It is never mixed with other unsaved changes. **Go to** is the manual `goto` (clamped to the
  geofence). Without a `privacy_pose` there is a warning here and in **Overview**.
* **Progress of automatic moves**: the tracker publishes no plan for its own walks; the panel estimates it from `busy`,
  `last` and `pose` of the state, the destination (`home` or `privacy_pose`) and `step_pan`/`step_tilt`, polling every 2 s
  while it lasts. The number of steps is approximate.
* **Mode changed by hand**: when `override` differs from the mode the camera would return to (the active window or
  `configured_mode`), **Overview** and **HOME and privacy** show it with a button that publishes `default`.
* **Targets** (`profile`, `allow_person_tracking`, `target_overrides`): a live summary on top (*"This camera
  follows: dog (priority 0, score ≥ 0.40), person (priority 5, score ≥ 0.55)"*, computed from the effective config
  published by the tracker, or from the working copy with the same composition rules while there are unsaved
  changes). One row per target inherited from the protocols with a **Follow: Yes/No** switch (No = `null`
  override), priority, min score, min area, identity and identity-required inputs whose inherited values show as grey
  placeholders, an *adjusted here* badge and **Remove adjustment** (deletes the override: back to the inherited
  values). Help text explains priority (higher wins) and min score. **Add target/adjustment** offers a dropdown of
  labels from the other protocols (adding one enables that protocol), labels Frigate tracks on that camera and other
  known labels, plus free text (a label that no protocol provides pins the camera's own `targets` list, after a
  confirmation). Overrides for labels that are not targets are flagged (the tracker would reject them). When the
  Frigate integration is installed, a target that Frigate does not track on that camera gets an info note
  (*"Frigate does not detect this label on this camera; it has no effect"*); without it the warning is simply not
  shown.
* **Calendar** (`mode_windows`): one card per window with a plain-language preview (*"Monday 09:00–12:00: Silent
  surveillance"*), mode select, time pickers, weekday chips with *Mon–Fri / Weekend / Every day* shortcuts, optional
  dates and note, inline validation (equal or malformed times, bad dates) and an empty state that names the mode used
  without windows. Inherited site windows are listed.
* **Camera**: the manual PTZ pad (arrows, HOME, stop, resume automatic, step selector, go-to-pose, waypoint list,
  current mode/state/pose, hold end, snapshot; disabled with the tracker's reason in privacy/off/paused/dry_run). A
  command is sent with `wait: false` and the pad follows it live: *"Returning to HOME… step 3/6 (~25 s)"* from the
  tracker's `manual_progress` (state topic, republished with the pose after every motor step), the state shown as
  *Manual control* / *Returning to HOME*, a "any button replaces it; Stop cancels it" note, and the final answer
  matched by request id in `ptz_recent` (150 s visible timeout), translated to plain words
  (*"The camera was still moving; your command replaced the previous one"*). Below the pad, the camera keys: the
  essential ones first, the rest collapsed under **Advanced options** (search shows every match); each with value,
  origin, fallback and *Remove adjustment*.
* **Zones**: an intro sentence, a separate **＋ New zone** button that opens a 5-step wizard (name + camera, labels
  + min score, dwell, alert, schedule + whole image / area) with validation per step, and one card per zone with a
  single sentence (*"entrance: if an unknown person (score ≥ 0.75) stays 3 s anywhere in the image, “x” plays; known
  people: a, b → “welcome”; hybrid"*), **Edit** and **Delete** (confirmation). The editor shows the essential fields
  (labels as chips, min score, dwell, alert, schedule, recognised people, welcome, exempt_scope with its explanation)
  with the inherited value of each and *Remove adjustment*, a live preview of the sentence while typing, inline
  validation (score 0–1, dwell > 0, known labels, HH:MM-HH:MM, pan/tilt both-or-none and `[min, max]`, area needs a
  calibration) and the rest under **Advanced options**. **Where it watches**: *Whole image* (pan/tilt empty, no
  calibration; optional `frigate_zones` with the Frigate zones of that camera suggested) or *A specific area*: the
  `[min, max]` motor-unit inputs, the camera snapshot with the zone drawn when the current pose covers it, drawing a
  rectangle with the pointer (converted with `zone_alerts.calibration[cam]` and the read pose), *Go to this zone*
  (manual goto to its centre, only on click) when it is out of view, an explanation that PTZ zones live in motor
  coordinates, and a mini-map of the whole range (`range` in the camera state: limits, track and forbidden boxes) with
  the zone, the current view and the pose. Without calibration drawing is disabled and the calibration procedure is
  named. Templates, zone defaults and calibration are collapsed under *Advanced options for every zone*.
* **Alerts**: alert cards with speakers as chips, the schedule as text (*"from 10:00 to 22:00 (outside it there is no
  sound and no message)"* or *always*), message and clip on/off and the gap between alerts; the alert form
  (speakers, schedule, cooldown, max duration and message first; the rest under *Advanced options*),
  `alert_defaults`, speaker formats and `silent_notify`. No raw JSON is needed for the common case: a **step editor**
  (cards for beeps / siren / tone / melody / pause / voice with units and ranges, up/down/remove, a one-line summary
  such as *"2 beeps, then says «…»"* and a warning when the steps exceed `max_seconds`), a **speaker editor** (add /
  remove a camera speaker with `codec`, `rate`, `header_rate`, `input`; a speaker used by an alert cannot be removed,
  with the reason on the button), **notify** and **clip** forms (inherit / off / adjust here, every field with its
  description, unit and inherited value as grey hint) and **names** rows. Everything still goes through the working
  copy → *Review* (dry run + diff) → *Save* (backup) flow.
* **JSON guidance**: every field that stays JSON (zone calibration, camera structures, the *Advanced JSON* tab) has a
  *Format and allowed values* section with the allowed keys, their type/unit/default, an example, *Insert example* /
  *Restore default* buttons and live validation that names the offending key. Calibration, speakers, notify, clip,
  steps and the top-level keys of both files use a built-in catalogue taken from `tracker/alert_player.py`,
  `tracker/zones.py` and [zone-alerts.md](zone-alerts.md); other keys use the description/type of
  `config/current.schema`.
* **Site defaults**: schema form of every camera key under `defaults` (essential first, the rest under *Advanced
  options*), with search.
* **Backups**: human date, which file (tracking/zones or alerts), origin (saved from the panel or a hand-made
  backup) and **Restore** with a confirmation.
* **Technical log** (was *Journal*): filters (kind, camera, event with suggestions, since as a date-time picker, max rows) and one
  human-readable sentence per row (*"Alert «dog_on_counter» played · zone counter · dog 0.62"*), with the raw JSON in
  a details toggle.
* **Advanced JSON**: whole `tracker.json` / `alerts.json` for any key without a form, with a list of the top-level keys
  and live validation (JSON errors with the line, unknown keys, out-of-range values).
* **History** (second tab, the everyday view; design: [alert-history.es.md](alert-history.es.md)): one card per
  incident (Frigate object + alert; repeats within 15 min merge into "Sounded 3 times") built from the alert journal,
  with the Frigate thumbnail, the identity in words (known with *very high / high / medium* confidence, *maybe X ·
  not confirmed* for an anonymous candidate, *Unknown* for an unrecognised person, nothing for animals), the place,
  the time grouped by day, sound/silent/outside its hours, message sent and the clip state (*preparing → processing →
  ready*, or *could not be created / not available / deleted by Frigate / no clip*; "preparing" vs "lost" comes from
  the `alert_clip_scheduled` row's `due`, "ready" vs "processing" vs "deleted" from Frigate's export list). Filters:
  range, camera (server side), alert, person, unknown only, show the ones that did not sound (dimmed, off by
  default), blur thumbnails (per device, off by default). Detail: large snapshot, identity sentence with the
  percentage, clip on demand (`<video>` is created only on "Play clip"), downloads, timeline, *Also: …* links,
  technical JSON folded; full screen with back (browser history) on phones, side by side on desktops,
  previous/next. Polls every 10 s with `since` (paused when the tab is hidden); new incidents are inserted when the
  list is at the top, otherwise a "N new alerts · Show" banner appears. Pages of 150 rows with the `until` cursor,
  auto-paging (up to 5) when client filters leave fewer than 10 cards. Updates are partial (a playing clip and the
  loaded photos survive polls); the save bar is hidden here.

**Save bar** (same on every tab, always rendered, sticky at the bottom, also on phones) with explicit states: *No
changes* → *N unsaved changes* (with the list of changes in words, JSON path in small text) → **Review** (spinner
*"Checking with the tracker…"*; result with the effect per camera in words, tracker warnings shown as **informational
notes that do not block saving**, errors in red next to the field/card they belong to, translated to Spanish) →
**Save** (spinner *"Saving…"*; then a toast *"Saved · backup <file> · applied without a restart"*, or the error) and
**Discard**. Every disabled button says why, on the button (tooltip) and as text: no changes, review first, changed
after the review, fields in red (client-side validation blocks Review), stale version, read-only. The optional reason
field only appears after a passing review. Every websocket call has a visible timeout (*"The tracker did not answer
in 30 s"*).

**Stale drafts.** The working copy is kept in the session storage together with the revision it was built on and that
base document. When the configuration changed elsewhere (overview `rev` differs, a review answers `stale`/`conflict`,
or a stored draft has an older rev), the panel never overwrites silently: without unsaved changes it loads the new
version and says so; with a draft it shows a notice: *your changes are already in the current version* (OK), or
*re-apply my changes on the new version* (only the ops of base → draft that the new version does not already contain)
/ *discard my draft*. The preview sends the panel's `base_rev`; the backend answers `{"stale": true, "conflict": true}`
without contacting the tracker when it is not the current revision (a whole-document proposal built on an old rev
would undo the other change).

Accessibility: every control has a label, tabs use `role=tab`/`aria-selected`, toggles use `aria-pressed`,
messages use `aria-live`, focus is visible, colours come from the Home Assistant theme variables (works in light and
dark themes), status is never shown by colour alone, and below 700 px tables become stacked cards with larger touch
targets (Home Assistant app on a phone).

Saving rules (enforced by the backend, not only by the UI):

* Edits go to a working copy. **Save is only possible after a dry-run preview of exactly that copy** (the backend
  keeps a fingerprint of `base_rev` + documents; a different change or a second save needs a new preview).
* The preview shows the tracker's validation errors, warnings and diff, plus a local structural diff.
* Saving uses an optimistic lock: `base_rev` must still be the current revision, otherwise the panel asks to reload.
* Secrets arrive as `[REDACTED]` and must go back unchanged; changing one, or writing `[REDACTED]` where there was
  no secret, is refused before anything is sent.
* With `allow_write: false` the panel previews only.

Backend websocket commands (all admin-only): `ptz_tracker/overview`, `config`, `form`, `preview`, `save`, `restore`,
`journal`, `media` (see below), `tts_preview` (`text`, optional `voice`/`lang`: a short base64 WAV said by the voice server in `alerts.json` `tts`, called straight from Home Assistant, no MQTT; text <= 300 characters, audio <= 12 s, rate limited; an unreachable server is answered as `ok: false` + `error`, not as a websocket error), `set_mode`, `pause`, `ptz` (`wait: false` returns the request id at once; the result then appears in
`overview.cameras[cam].ptz_recent`), `frigate_labels` (read-only: labels and Frigate zone names per camera, from the
Frigate integration's loaded config when it is installed, else `{"available": false}`). A review (dry run) leaves a
`config_review` row in the tracker's `decisions.jsonl`, so you can prove it reached the tracker. Requests carry a `req` id and wait for the matching answer on
`<prefix>/config/result`, `<prefix>/journal/result` (15 s timeout) or `<prefix>/<camera>/ptz/result` (120 s: a goto
walks several motor steps); answers to other or expired ids are ignored.
When the service is absent they return `{"ok": false, "unavailable": true}`, on timeout `{"timeout": true}`.

**Alert media (History tab).** One admin-only view, `GET /api/ptz_tracker/media/<kind>/<id>` with `kind` =
`thumb` | `snapshot` (with the box) | `event_clip` (Frigate event id) or `export` (Frigate export id), streams from
Frigate through Home Assistant: no new port, Frigate's address and credentials stay server side (taken from the
installed Frigate integration's config entry and client), a closed path map (no free paths towards Frigate), ids
limited to `[0-9A-Za-z._-]`, `Range` passed through (206) and chunked streaming, `Cache-Control: private,
max-age=300` for thumbnails and `private, no-store` for the rest, `nosniff`, `?dl=alerta-<camera>-<date>.<ext>` for
a download name without identities. An `export` that is still being written answers 409, one Frigate deleted 410,
missing media 404, no Frigate integration 503, a non-admin 403, no session 401. `<img>`/`<video>` cannot send an
Authorization header, so the panel asks `ptz_tracker/media` (`items: [{key, event_id?, export_id?, camera?, ts?}]`,
`want: thumb | snapshot | event_clip | export | snapshot_dl | export_dl | event_clip_dl | state`, max 60 items) for
**signed paths valid 5 minutes**, bound to the caller's session (revoking the session kills them), and only for what
is on screen: thumbnails of the visible cards, the photo when a detail opens, the clip only on "Play clip". `state`
adds each export's real state from one cached `GET /api/exports`. The links are never logged. `ptz_tracker/journal`
also takes `until` (page cursor, see [config-service.md](config-service.md)).
Clips are Frigate exports, which keep the camera codec (often H.265/HEVC): Safari / the iOS app and most Android
phones play them; a browser without an HEVC decoder plays only the audio, and the panel says so and offers the download.

Forms are driven by the schema the tracker publishes in `config/current`; until it does, the integration uses a
bundled copy generated from [configuration.md](configuration.md) (`schema_fallback.json`).

## Coverage matrix

Every key of [configuration.md](configuration.md), the top-level structures of `tracker.json` / `alerts.json` and the
things outside them. **How**: `form` = typed field in the panel; `json` = validated JSON field or the raw JSON editor
(always checked by the tracker dry run before saving); `read-only` = shown, changed elsewhere on purpose; `no` = not
possible from Home Assistant.

**Verdict: Home Assistant is the panel.** Every setting in `tracker.json` and `alerts.json` is editable inside Home
Assistant (form or validated JSON), with preview, diff, optimistic revision and backups. What is not possible is
deliberately outside the configuration documents: container environment variables and secrets (they never travel over
MQTT), the PTZ map sweep (moves the motor with tools on the host), separate host services (pet clip notifier, census,
stream watchdog) and everything Frigate owns. A standalone web panel would not change that: it would need host access
or the same secrets, so it is not recommended. The `config_service` switches are read-only on purpose (a panel that
could turn its own write guard on would make the guard useless).

Regenerate the table with
`python3 custom_components/ptz_tracker/coverage_matrix.py docs/configuration.md`
(`tests/ha/test_coverage.py` fails when a key is not classified or missing here).

<!-- COVERAGE:BEGIN -->
Total 219 rows: form 153, json 40, read-only 5, no 21.

| Section | Key | How | Notes |
| --- | --- | --- | --- |
| tracker.json top | `cameras` | json | add/remove a camera in the raw JSON editor; per-key edits through the camera form |
| tracker.json top | `defaults` | form | site defaults tab |
| tracker.json top | `zone_alerts` | form | zones tab (zones, defaults, templates); calibration as a guided JSON field |
| tracker.json top | `topic_prefix` | json | raw JSON; changing it also needs the integration re-added with the new prefix |
| tracker.json top | `tracker_topic_prefix` | json | legacy alias of topic_prefix |
| tracker.json top | `frigate_topic_prefix` | json | raw JSON |
| tracker.json top | `profiles_dir` | json | raw JSON (path inside the container) |
| tracker.json top | `map_dir` | json | raw JSON (path inside the container) |
| tracker.json top | `watchdog` | json | raw JSON |
| tracker.json top | `site` | json | raw JSON |
| tracker.json top | `config_service` | read-only | the panel's own write switch: editing it from the panel would defeat it; set it in tracker.json on the host |
| config service | `enabled` | read-only | host-side switch of the MQTT config service (shown in the panel) |
| config service | `allow_write` | read-only | host-side write guard; when false the panel can preview but not save/restore |
| camera | `name` | json | camera identity = Frigate camera name; adding/renaming a camera is a raw JSON edit of `cameras` |
| camera | `mode` | form | select (configured mode); the live mode is the mode select entity |
| camera | `allow_live` | form | switch |
| camera | `labels` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `privacy_labels` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `targets` | json | list of TargetSpec; JSON field (usually inherited from the protocols) |
| camera | `person_policy` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `allow_person_tracking` | form | protocols tab switch (explicit opt-in) |
| camera | `tiebreak` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `target_noun` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `profile` | form | protocol list built from the available profiles |
| camera | `ptz_backend` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `ptz` | json | backend options object (credentials only as env var NAMES); JSON field |
| camera | `frame` | form | pair field |
| camera | `step_pan` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `step_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `left_increases_angle` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `up_increases_elevation` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `image_pan_inverted` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `image_tilt_inverted` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `deadzone_x` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `deadzone_y` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `reverse_deadzone_x` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `reverse_deadzone_y` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `reverse_window` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `min_score` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `min_area` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `confirm_updates` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `confirm_window` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `confirm_hold` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `cooldown` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `settle` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `move_duration` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `stale_after` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `lead_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `lead_cap` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `double_step_x` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `double_step_y` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `revalidate_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `external_tol_pan` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `external_tol_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `search_grace` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `side_max_steps` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `side_window` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `edge_margin` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `patrol_dwell` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `patrol_max_steps` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `patrol_min_interval` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `min_episode_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `waypoints` | json | list of {name, pose}; JSON field (pose values can be copied from the live pose sensor) |
| camera | `presence_timeout` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `max_moves_per_min` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `home_after` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `home_when_person` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `pose_margin` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `max_uncertainty` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `assumed_pose` | form | pose field with 'use current pose' |
| camera | `view_shift_pan` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `view_shift_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `geofence` | json | nested boxes (home/limits/track/forbidden); JSON field with dry-run validation |
| camera | `exit_hints` | json | list of hint objects; JSON field |
| camera | `hint_dwell_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `hint_recent_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `hint_min_interval` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `tilt_edge_scale` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `home_tol_pan` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `home_tol_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `privacy_pose` | form | pose field with 'use current pose' |
| camera | `probe_quiet_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `probe_min_interval` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `probe_parked_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `outside_track` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `outside_tol` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `recover_max_steps` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `useful_window_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_waypoint` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `terrace_waypoint` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `terrace_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `terrace_max_pan` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_dwell_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `terrace_dwell_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_return_wait_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_lower_frac` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_vy_min` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `unseen_hold_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `view_aliases` | json | list of alias groups; JSON field |
| camera | `schedule` | json | list of day/night profiles with nested geofence; JSON field |
| camera | `target_overrides` | form | targets tab: per label Follow yes/no (no = null), priority/min_score/min_area/identity, Remove adjustment |
| camera | `mode_windows` | form | calendar editor (mode, from/to time pickers, weekday chips, dates, note, lock checkbox, plain-language preview) |
| camera | `manual_step` | form | number (pose units; empty = one motor command); the PTZ pad's step selector overrides it per press |
| camera | `manual_hold_s` | form | number (seconds the automatic logic waits after a manual PTZ command) |
| camera | `allow_manual_in_privacy` | form | switch (manual PTZ in mode privacy; refused by default) |
| target | `label` | form | protocols tab, target override editor |
| target | `priority` | form | protocols tab, target override editor |
| target | `min_score` | form | protocols tab, target override editor |
| target | `min_area` | form | protocols tab, target override editor |
| target | `identity` | form | protocols tab: list of sub_labels |
| target | `identity_required` | form | protocols tab, target override editor |
| target | `aim` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `head_fraction` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `stationary_ignore_s` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `stationary_max_move` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `stationary_release_on_motion` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `stationary_action` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `settle` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `cooldown` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `confirm_updates` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `max_moves_per_min` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `double_step_x` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| layers | `defaults` | form | site defaults tab: schema form of every camera key |
| layers | `profile` | form | protocol list |
| layers | `zone_alerts.defaults` | form | zones tab, 'zone defaults' form |
| layers | `zone_alerts.templates` | form | zones tab, template forms (add/remove/rename) |
| layers | `template` | form | select in the zone form |
| layers | `zone_alerts.calibration` | json | per camera pan/tilt calibration object (measured with tools/); JSON field with key table, example and live validation |
| zone | `name` | form | schema-driven zone form |
| zone | `camera` | form | schema-driven zone form |
| zone | `pan` | form | visual editor: draw a rectangle on the camera snapshot (needs calibration) or type [min, max] in motor units; 'whole image' leaves both empty |
| zone | `tilt` | form | visual editor: draw a rectangle on the camera snapshot (needs calibration) or type [min, max] in motor units; 'whole image' leaves both empty |
| zone | `alert` | form | schema-driven zone form |
| zone | `labels` | form | schema-driven zone form |
| zone | `min_score` | form | schema-driven zone form |
| zone | `dwell_s` | form | schema-driven zone form |
| zone | `cooldown_s` | form | schema-driven zone form |
| zone | `anchor` | form | schema-driven zone form |
| zone | `max_uncertainty` | form | schema-driven zone form |
| zone | `schedule` | form | list of HH:MM-HH:MM |
| zone | `enabled` | form | schema-driven zone form |
| zone | `frame_min_score` | form | schema-driven zone form |
| zone | `exit_grace_s` | form | schema-driven zone form |
| zone | `hold_margin` | form | schema-driven zone form |
| zone | `exclude_sub_labels` | form | list of recognised identities (Frigate sub_labels) |
| zone | `exclude_hold_s` | form | schema-driven zone form |
| zone | `exempt_scope` | form | select; choosing `person` shows the backtest warning |
| zone | `reappear_s` | form | schema-driven zone form |
| zone | `reappear_dist` | form | schema-driven zone form |
| zone | `repeat_s` | form | schema-driven zone form |
| zone | `min_box_h` | form | schema-driven zone form |
| zone | `max_box_top` | form | schema-driven zone form |
| zone | `min_frames` | form | schema-driven zone form |
| zone | `max_repeats` | form | schema-driven zone form |
| zone | `dwell_on_frames` | form | schema-driven zone form |
| zone | `hold_camera_margin` | form | schema-driven zone form |
| zone | `hold_camera_max_s` | form | schema-driven zone form |
| zone | `hold_camera_refresh_s` | form | schema-driven zone form |
| zone | `max_stale_s` | form | schema-driven zone form |
| zone | `welcome_alert` | form | schema-driven zone form |
| zone | `overlap_labels` | form | schema-driven zone form |
| zone | `overlap_iou` | form | schema-driven zone form |
| zone | `overlap_window_s` | form | schema-driven zone form |
| zone | `welcome_named_min` | form | schema-driven zone form |
| zone | `identity_grace_s` | form | schema-driven zone form |
| zone | `static_policy` | form | schema-driven zone form |
| zone | `static_delay_s` | form | schema-driven zone form |
| zone | `static_alert` | form | schema-driven zone form |
| zone | `frigate_zones` | form | list of Frigate zone names (drawn in Frigate); for fixed cameras with the whole image |
| alert player | `topics` | json | raw JSON; changes the MQTT contract of the alert player (it re-subscribes on reload) |
| alert player | `state_topics` | json | raw JSON |
| alert player | `silent_notify` | form | switch in the alerts tab |
| alert player | `alert_defaults` | form | alerts tab: defaults form (speakers, schedule, notify, clip, cooldowns) |
| alert player | `go2rtc` | json | raw JSON (URL) |
| alert player | `journal` | json | raw JSON (path inside the container) |
| alert player | `http` | json | raw JSON (bind/port of the clip server) |
| alert player | `tts` | json | raw JSON (wyoming/http endpoint, voice) |
| alert player | `notifiers` | json | raw JSON for type and env var NAMES; secret values stay in the container environment |
| alert player | `speakers` | form | alerts tab: speaker editor (add/remove a camera speaker; codec, rate, header_rate, input fields) |
| alert player | `alerts` | form | alerts tab: speakers, schedule, cooldown_s, max_seconds, steps editor, notify, clip and names forms |
| alert | `speakers` | form | list of cameras (speaker names) |
| alert | `steps` | form | step editor: ordered cards per type (beeps/siren/tone/melody/pause/tts) with units, ranges, reorder, summary line |
| alert | `cooldown_s` | form | number |
| alert | `max_seconds` | form | number |
| alert | `lead_s` | form | number |
| alert | `tail_s` | form | number |
| alert | `schedule` | form | list of HH:MM-HH:MM |
| alert | `clip` | form | form (pre_s, post_s, delay_s, retries, retry_s): inherit / off (null) / adjust here; merged over alert_defaults |
| alert | `notify` | form | form (to, min_gap_s, title, unknown_label, retries, retry_s): inherit / off (null) / adjust here; merged over alert_defaults |
| alert | `names` | form | key/value rows: identity -> spoken name (used by the {name} TTS placeholder) |
| environment | `ALERTS_CONFIG` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `AUTO_UNPAUSE_MAX` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `AUTO_UNPAUSE_S` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `DATA_DIR` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `FRIGATE_API` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `FRIGATE_PASSWORD` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `FRIGATE_USER` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `GO2RTC_API` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `LOG_LEVEL` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `MQTT_HOST` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `MQTT_PASS` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `MQTT_PORT` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `MQTT_USER` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `PTZ_MAP_DIR` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `PTZ_PROFILES_DIR` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `TRACKER_CONFIG` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `WATCHDOG_CONFIG` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| runtime | manual mode override (`<tp>/<cam>/set`) | form | mode select + silent switch + set_mode service |
| runtime | pause (`PAUSE.<cam>` / `<tp>/<cam>/pause/set`) | form | pause switch + pause service |
| runtime | manual PTZ (`<tp>/<cam>/ptz/set`: arrows, home, goto, waypoint, stop, resume) | form | PTZ buttons per camera + `ptz_tracker.ptz` service + PTZ pad in the camera tab; hold shown as `manual_until` |
| runtime | backups list / restore | form | backups tab + restore_backup service (dry-run diff first) |
| runtime | alert / decision journal | read-only | journal tab (filter by camera/event) |
| catalog | protocol definitions (`tracker/profiles/*.json`) | read-only | shipped with the tracker image; listed in the panel. Tune them per site with `defaults`/camera keys/`target_overrides`, or add a profile file in the repo |
| host | environment variables (MQTT/Frigate/notifier credentials, LOG_LEVEL, AUTO_UNPAUSE_*) | no | container environment (.env): secrets never travel over MQTT; needs a container restart |
| host | PTZ map sweep (`ptz_map/`, panoramas, recommendations) | no | produced by tools/ptz_sweep.py moving the motor with the tracker paused; not part of the MQTT contract |
| host | pet clip notifier, census and stream watchdog services | no | separate host services with their own settings; outside tracker.json/alerts.json |
| frigate | Frigate objects, masks, Frigate zones, recordings, face/classifier training | no | managed by Frigate (and its own Home Assistant integration) by design |
<!-- COVERAGE:END -->

## Tests

`/usr/bin/python3 -m unittest discover -s tests/ha` (standard library only; Home Assistant is stubbed):
topics, request/result correlation (ids, timeouts, late answers, concurrency), calendar windows (wrap, days, dates),
layer resolution (value + origin + inherited), schema-driven widgets and parsing, diff, secret checks, the hub's
preview-before-save / optimistic revision / read-only flow, the coverage matrix, and a Node smoke test that renders
every panel tab (skipped without `node`). `test_media.py` runs the media view against a fake Frigate (aiohttp:
admin check, closed paths, Range/206, export states, auth injected server side); `test_panel_history.py` renders the
History tab in Node (grouping, identity wording, clip states, filters, empty/error states, the new-alerts banner,
no clip request before "Play clip", auto-paging with `until`).
