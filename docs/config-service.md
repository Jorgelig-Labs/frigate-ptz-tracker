# Config service (runtime configuration over MQTT)

The tracker can expose its whole configuration (`tracker.json` + `alerts.json`) over MQTT so that a panel, for
example a Home Assistant integration, can read it, validate a change, preview the effect, write it with a
backup and apply it **without restarting** anything. Everything is deterministic: validation is the same code the
tracker and the alert player run at start, there is no LLM or vision model anywhere, and a reload never moves a
camera.

Spanish version: [config-service.es.md](config-service.es.md).

## Enable it

```json
"config_service": {"enabled": true, "allow_write": true}
```

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `false` | answer `<tp>/config/*` and `<tp>/journal/get`; publish `<tp>/config/current` |
| `allow_write` | `false` | also accept real writes (`config/set` without `dry_run`, `config/restore`) |

With `enabled: false` the tracker publishes a retained `{"enabled": false}` on `<tp>/config/current` (this also
clears a config published earlier) and answers every request with an error. Pause and mode commands
(`<tp>/<cam>/pause/set`, `<tp>/<cam>/set`) work regardless of this setting, just like the existing `set` topic.

`<tp>` is `topic_prefix` (default `petcam`). The camera names `config`, `journal` and `tracker` are reserved.

## Deployment: mount the config directory

A write replaces the file atomically (temporary file + `os.replace`) and stores backups next to it. A Docker bind
mount of a **single file** keeps pointing at the old inode after `os.replace`, so the container would not see the
new file. Mount the **directory** instead (see `compose.tracker.yaml`):

```yaml
petcam-tracker:
  environment: {TRACKER_CONFIG: /config/tracker.json, ALERTS_CONFIG: /config/alerts.json}
  volumes: ["./config:/config"]          # read-write: the tracker writes and keeps the backups here
alert-player:
  environment: {ALERTS_CONFIG: /config/alerts.json}
  volumes: ["./config:/config:ro"]       # read-only: it only reloads
```

Keep only `tracker.json`, `alerts.json` and their backups in that directory (never `.env`). With a read-only mount
the service still publishes the configuration and answers dry runs; writes fail with a clear error.

## Topics

| Topic | Direction | Payload |
| --- | --- | --- |
| `<tp>/config/current` | tracker → panel, **retained** | current configuration (below); published at start, after every write and on `<tp>/config/get` |
| `<tp>/config/get` | panel → tracker | anything (ignored); re-publishes `config/current` |
| `<tp>/config/set` | panel → tracker | `{"req", "base_rev", "tracker"?, "alerts"?, "dry_run"?, "reason"?}` |
| `<tp>/config/restore` | panel → tracker | `{"req", "name", "base_rev"?, "dry_run"?}` |
| `<tp>/config/result` | tracker → panel | `{"req", "ok", "errors", "warnings", "diff", "rev", ...}` |
| `<tp>/config/reload` | tracker → alert player | `{"rev", "files", "ts"}` after every write |
| `<tp>/journal/get` | panel → tracker | `{"req", "kind": "alerts"\|"decisions", "camera"?, "event"?, "since"?, "until"?, "limit"?}` |
| `<tp>/journal/result` | tracker → panel | `{"req", "ok", "kind", "items": [...]}` |
| `<tp>/<cam>/pause/set` | panel → tracker | `ON` \| `OFF` |
| `<tp>/<cam>/ptz/set` | panel → tracker | manual PTZ: `{"action", "step"?, "pose"?, "waypoint"?, "req"?}` or plain `left`, `right 4`, `goto 40,20`, `waypoint door`, `home`, `stop`, `resume` |
| `<tp>/<cam>/ptz/result` | tracker → panel | `{"req", "camera", "action", "ok", "reason", "pose", "before"?, "target"?, "clamped"?, "steps"?, "manual_until"}` |
| `<tp>/<cam>/state` | tracker → panel, retained | existing state plus `paused`, `pause_reason` and the manual PTZ fields (below) |

### `config/current`

```json
{"enabled": true, "allow_write": true,
 "rev": "<sha256 of tracker.json + NUL + alerts.json bytes>", "loaded_rev": "<rev the tracker is running>",
 "tracker": {...}, "alerts": {...},              // as on disk, secrets redacted
 "effective": {"<cam>": {...}},                  // tools/effective_config.py output, per camera
 "errors": [], "warnings": [],                   // validation of the files on disk
 "schema": {"tracker": {...}, "camera": {...}, "target": {...}, "mode_window": {...}, "layers": {...},
            "zone": {...}, "alerts": {...}, "alert": {...}, "config_service": {...}},
 "profiles": {"pets": {...}, "people": {...}},
 "backups": ["tracker.json.bak-20260101-120000-panel", "..."],   // newest first, at most 30
 "topic_prefix": "petcam", "ts": 1767268800.0}
```

`schema` comes from the same code that generates [configuration.md](configuration.md): per section, every key with
`default` (the code literal, as a string), `description` (the inline comment), `type` (the annotation, when there
is one) and `enum` (known value sets: modes, person policies, exempt scopes, step types...). `loaded_rev` differs
from `rev` when somebody edited a file by hand after the last start or write (the tracker only reloads on a write
through the service or on a restart).

### `config/set`

1. `base_rev` must equal the current `rev` (optimistic lock). Otherwise: `ok: false`, `conflict: true` and the
   current `rev`; read `config/current` again and redo the change.
2. `tracker` and `alerts` are **full documents** (either or both). Any value still equal to `"[REDACTED]"` is
   replaced by the value stored on disk at the same path; a placeholder with nothing behind it is an error.
3. Validation of the pair (the new document plus the current other one): unknown top-level / camera / target /
   zone / `zone_alerts` / alert / `config_service` keys, every camera resolved through its protocols and built
   (`CameraConfig.from_dict` + geofence + waypoints), `mode_windows`, zones (`ZoneEngine.from_config`), alerts
   (`apply_alert_defaults`, speakers, notifier types, step types, schedule format), reserved / duplicated camera
   names. A zone pointing at an alert that does not exist is a warning.
4. `dry_run: true`: nothing is written. The result carries `diff` and `changed`.
5. Otherwise each changed file is backed up as `<file>.bak-YYYYMMDD-HHMMSS-panel` (the last 30 per file are kept;
   other backups are never deleted), replaced atomically with the same permissions, the tracker hot-reloads and
   `<tp>/config/reload` is published. A document identical to the one on disk is not written.

Result:

```json
{"req": "42", "ok": true, "errors": [], "warnings": [],
 "diff": {"cam1": {"mode": {"old": "live", "new": "silent"}}},   // effective config, changed keys only
 "changed": {"tracker": ["cameras"], "alerts": []},             // top-level keys that differ
 "rev": "<new rev>", "backups": ["tracker.json.bak-...-panel"],
 "reload": {"kept": ["cam2"], "rebuilt": ["cam1"], "added": [], "removed": [], "deferred": [], "zones": "kept"},
 "ts": 1767268800.0}
```

`diff` keys per camera: `{"old", "new"}` pairs of the effective configuration, `{"_added": true}` or
`{"_removed": true}` for whole cameras.

### `config/restore`

`name` is a file name from `backups` (any `tracker.json.bak-*` / `alerts.json.bak-*` in the config directory,
including hand-made ones) or a stamp `YYYYMMDD-HHMMSS` (restores every panel backup of that moment). The backup is
validated like a `set`, the current file is backed up first, then the backup is written byte for byte and
reloaded. `base_rev` is optional here; when given it is checked. `dry_run` works as in `set`.

### Journal queries

`kind: decisions` reads `data/decisions.jsonl` (tracker); `kind: alerts` reads the alert player's `journal`
(`alerts.json`, default `data/alerts.jsonl`). The file is read backwards from the end (at most 16 MB), so a query
costs the same on a large file. Filters: `camera` (row `camera` or `hit.camera`), `event` (row type such as
`alert_played`, or a Frigate object id), `since` (epoch seconds; older rows end the scan), `until` (epoch seconds;
newer rows are skipped: a page cursor, pass the oldest `ts` of the previous page; rows without `ts` are never
skipped, so callers de-duplicate), `limit` (default 100, max 500). Items are **newest first**.

Alert journal rows used by the History tab: `alert_played`, `alert_silenced`, `alert_skipped`, `alert_notified`,
`alert_clip_scheduled` (`ts`, `start`, `end`, `due` = the latest time the result can appear, after every retry) and
`alert_clip` (`ts`, `start`, `end`, `http`, `export_id`, `message`). Rows written by an older alert player have no
`alert_clip_scheduled` row and no `ts` on `alert_clip`. Phone numbers (10-15 digits), messaging JIDs and values of keys such as
`to` / `number` / `phone` are replaced by `"[REDACTED]"`.

### Pause

`<tp>/<cam>/pause/set` `ON` writes `data/PAUSE.<cam>` with the content `manual` (the tracker's automatic
un-pause never removes it); `OFF` removes `data/PAUSE.<cam>` whatever made it. The global `data/PAUSE` is never
touched. `pause_reason` in the state: `global` (data/PAUSE), `manual` (made over MQTT), `auto` (the tracker's own
pose-safety pause), `file` (any other `PAUSE.<cam>`, e.g. `touch`), or `null`.

### Manual PTZ

`<tp>/<cam>/ptz/set` moves a camera by hand (Home Assistant buttons, the `ptz_tracker.ptz` service or the panel's PTZ
pad). Deterministic, no vision: the command goes through the same motor path as an automatic move.

| Action | Effect |
| --- | --- |
| `left` / `right` / `up` / `down` | **view** directions (`image_pan_inverted` / `image_tilt_inverted` applied). `step` in pose units (the units of `pose`, `track`, `waypoints`; not degrees), rounded to whole motor commands (`step_pan` / `step_tilt` each), at least 1 and at most 10; default `manual_step`, or one command |
| `goto` | `pose: [angle, elevation]`; a target outside the tracking geofence is **clamped** to the nearest pose inside the `track` boxes (minus `pose_margin`); a clamp that lands in a `forbidden` box is refused. The walk is closed loop (one step, read the pose, next step) |
| `waypoint` | `waypoint: name` of a configured waypoint (they already lie inside the geofence) |
| `home` | the normal HOME walk (it never enters a forbidden box) |
| `stop` | sends the backend's stop and **cancels the running manual command** at its next step boundary; never moves, accepted in every mode |
| `resume` | ends the manual hold at once |

Rules:

* **Geofence is never bypassed.** Every step of `left/right/up/down/goto/waypoint` is checked with the same
  `check_track_move` as tracking (destination in `track`, or in `transit` while getting closer, never in `forbidden`,
  inside the mechanical limits). A directional request stops at the edge (`clamped: true`); if not even one step
  fits it is refused with the geofence reason and nothing moves.
* **Every motor step ends with an explicit stop** (the backends' `step`: Xiaomi and ONVIF send `stop`, the
  simulator logs it). A pose unknown or uncertain is read first with the normal net-zero probe.
* **Modes**: allowed in `live` and `silent`. Refused with a reason in `dry_run` (dry_run never moves the motor),
  `off`, when paused (`PAUSE` / `PAUSE.<cam>`), and in `privacy` unless the camera sets
  `allow_manual_in_privacy: true`. `stop` and `resume` are always accepted.
* **Hold**: an accepted command suspends automatic tracking, search, patrol, revalidation probes and the HOME return
  for `manual_hold_s` (default 180 s) counted from the end of the move; every new command extends it, `resume`
  ends it. An automatic walk already running aborts at its next step. When the hold lapses the camera goes back to
  its normal mode: with nothing to follow it walks HOME after `home_after` (the episode was closed), a privacy camera
  walks back to `privacy_pose`. The hold is not persisted: a tracker restart ends it.
* **A new command replaces the running one (preemption).** A moving command (`left/right/up/down/goto/waypoint/home`)
  that arrives while another manual command is still walking is **accepted**: the running one stops at its next step
  boundary (a motor step is never cut in half; its stop is still sent) and answers `{"ok": false, "preempted": true,
  "reason": "replaced by a newer command"}` (or `ok` if it had already arrived), then the new one starts from the read
  pose and its result carries `"replaced": "<old action>"`. decisions.jsonl logs `manual_preempt` and
  `<kind>_interrupted`. There is no queue: the last command wins, which is what a person pressing HOME twice expects.
* **Privacy wins over any walk.** Every walk (patrol, HOME, recover and manual commands) re-checks the effective mode
  before each step: when the camera switches to `privacy` (or `off`/`dry_run`), a patrol/HOME/manual walk stops at once
  (`<kind>_interrupted`, reason `mode privacy: privacy wins`) and the next tick walks to `privacy_pose`. A multi-step
  automatic move stops the same way.
* **Live progress**: while a manual command runs the state carries `manual_progress` = `{action, req, phase
  (waiting|moving), step (done), total, remaining, eta_s, replaced}` and is republished with the new pose after every
  motor step (automatic walks too), and `state` is `MANUAL`. The HA panel shows *"Returning to HOME… step 3/6 (~25 s)"*.
* **Zone alerts**: zones keep evaluating during the hold. While the motor is moving the camera is `busy`, so the
  zone engine ignores those frames exactly as during an automatic move, and every step re-reads the pose (zones also
  skip frames whose pose uncertainty exceeds their `max_uncertainty`). Once still, the absolute pose is read, so a
  manual view does not produce false zone hits; a real one still fires.
* State fields: `manual_until` (epoch or null), `manual_active`, `manual_allowed` + `manual_refusal` (why the camera
  may not move now; the HA buttons and pad use them), `manual_hold_s`, `manual_step`, `manual_busy`, `manual_last`
  (last result). The state shows `MANUAL` while held after a move. decisions.jsonl logs `manual_step` (each motor
  step) and `manual_ptz` (each result), plus `manual_hold_end` (`expired` / `resume`).
* Xiaomi granularity: one pan command is `step_pan` units, tilt stops are coarse (`step_tilt`), so a small `step`
  still moves one whole command, and a `goto` ends within half a step of the target.

## Hot reload

* Tracker: the new `tracker.json` is resolved and every changed camera is built **before** anything is touched (a
  failure leaves the running config intact). Unchanged cameras keep their controller object. A changed camera gets
  a new controller that inherits the runtime state: pose and its source, uncertainty, parked flag, rate limits,
  episode, counts, manual mode override. The search/patrol plan is reset only when the waypoint route changed.
  The same schedule profile stays active without the "profile switched" walk. A camera that is walking at that
  moment is swapped as soon as the walk ends. Nothing is commanded by the reload itself; a new HOME is used the
  next time the camera returns home. Zones: an unchanged `zone_alerts` keeps the engine; otherwise it is rebuilt
  and cooldowns / in-flight dwell of zones that keep their name are carried over. `topic_prefix` and
  `frigate_topic_prefix` changes need a restart (reported as a warning).
* Alert player: reloads `alerts.json` on `<tp>/config/reload` when the announcement lists `alerts` (the prefix
  is taken from its `.../zone` topics) and whenever the file's mtime changes (checked every 5 s). A bad file is logged and the previous config stays.
  Cooldowns, per-object notification gaps and the silent-camera set survive; rendered clips are re-rendered.
  Changing `http` bind/port needs a restart.

## Security model

* **The MQTT broker is the trust boundary.** Anyone who can publish to `<tp>/config/set` can change the tracker
  (within what validation accepts), exactly as anyone who can publish `<tp>/<cam>/set` can switch modes today. Run
  the broker with authentication (`allow_anonymous false` + `password_file`) and, ideally, an ACL that lets only
  the tracker and the panel's user write `<tp>/config/#`. Without that, keep `allow_write: false`.
* Secrets never leave the host through this service: values under keys matching
  `token|key|pass|secret|apikey|auth` (case-insensitive) are published as `"[REDACTED]"` and preserved on write.
  The project's convention still applies: notifier secrets live in environment variables, the config files only
  hold their **names** (which are redacted too, because they match the pattern).
* Every write leaves a backup and a `config_write` row in `decisions.jsonl` (`reason`, files, backups, rev).
* Validation cannot judge intent: a valid config can still point a camera somewhere you did not want. The panel
  should show the dry-run `diff` before writing.
* Writes need the config directory mounted read-write in the tracker container only; the alert player mounts it
  read-only.
