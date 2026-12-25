# Configuration reference

Generated from the code by `tools/gen_config_ref.py` (do not edit by hand; a test fails when it is stale).
Modes and states: [modes.md](modes.md). Layers and protocols: [protocols.md](protocols.md). Zones walkthrough: [zone-alerts.md](zone-alerts.md).

## Top level (`tracker.json`)

| Key | Default | Meaning |
| --- | --- | --- |
| `cameras` | `required` | list of camera blocks (see Camera) |
| `defaults` | `{}` | site-wide camera keys |
| `zone_alerts` | `{}` | zones: `zones`, `defaults`, `templates`, `calibration` |
| `topic_prefix` | `"petcam"` | MQTT prefix of this service (a change needs a restart) |
| `tracker_topic_prefix` | `none` | legacy alias of topic_prefix |
| `frigate_topic_prefix` | `"frigate"` | Frigate's MQTT prefix (a change needs a restart) |
| `profiles_dir` | `none` | extra directory with protocol (profile) JSON files |
| `map_dir` | `none` | PTZ map directory (geofence `from_map`) |
| `watchdog` | `none` | stream watchdog block (stream_watchdog.py) |
| `site` | `none` | free-form site notes |
| `config_service` | `{}` | runtime configuration over MQTT (see Config service) |

## Config service (`tracker.json` → `config_service`)

Runtime configuration over MQTT for a panel (Home Assistant): [config-service.md](config-service.md).

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `false` | `tracker.json` → `config_service`: answer `<tp>/config/*` and `<tp>/journal/get` (see [config-service.md](config-service.md)) |
| `allow_write` | `false` | also accept `<tp>/config/set` (not dry_run) and `<tp>/config/restore` |

## Camera (`tracker.json` → `cameras[]`)

| Key | Default | Meaning |
| --- | --- | --- |
| `name` | `required` | camera name = Frigate camera name |
| `mode` | `"dry_run"` | off \| dry_run \| live \| privacy \| silent (see docs/modes.md) |
| `allow_live` | `False` | an MQTT 'live' request is refused unless True |
| `labels` | `["dog", "cat"]` | legacy: = targets with priority 0 |
| `privacy_labels` | `["person"]` | labels that freeze search/patrol (person_policy=privacy) |
| `targets` | `[]` | [TargetSpec \| {"label":..., "priority":...}]; empty = from `labels` |
| `person_policy` | `"privacy"` | privacy: never follow people, a person in view freezes search/patrol ignore:  never follow people, they do not freeze search (e.g. street cams) follow:  people may be targets (needs allow_person_tracking=True) |
| `allow_person_tracking` | `False` | explicit opt-in acknowledgement for person_policy=follow |
| `tiebreak` | `"size_score"` | same priority: size_score (v2: score*sqrt(area)) \| recent (newest frame) |
| `target_noun` | `"perro"` | word used in decision reasons/logs (profiles override it) |
| `profile` | `None` | informative: profile the config was built from (see config.py) |
| `ptz_backend` | `"xiaomi_miss"` | motor backend: xiaomi_miss \| onvif \| sim (see ptz_backends.py) |
| `ptz` | `{}` | backend options (no secrets: credentials via env var names) |
| `frame` | `[1280, 720]` | Frigate detect resolution |
| `step_pan` | `3.38` | motor units per command |
| `step_tilt` | `9.0` | motor units per tilt command |
| `left_increases_angle` | `True` | motor 'left' increases the reported pan angle |
| `up_increases_elevation` | `True` | motor 'up' increases the reported elevation |
| `image_pan_inverted` | `False` | True if motor 'left' moves the view to the image RIGHT |
| `image_tilt_inverted` | `False` | True if motor 'up' moves the view DOWN in the image |
| `deadzone_x` | `0.22` | \|cx-0.5\| must exceed this to pan |
| `deadzone_y` | `0.36` | \|cy-0.5\| must exceed this to tilt |
| `reverse_deadzone_x` | `0.34` | stricter threshold to undo the previous move... |
| `reverse_deadzone_y` | `0.45` | same as reverse_deadzone_x for tilt |
| `reverse_window` | `15.0` | ...during this many seconds |
| `tilt` | `True` | False: never tilt (pan-only following) |
| `min_score` | `0.40` | Frigate already filters dog at threshold 0.45 (median score ~0.5-0.66) |
| `min_area` | `0.0015` | minimum box area (fraction of the frame) to follow |
| `confirm_updates` | `2` | consecutive fresh updates wanting the same move |
| `confirm_window` | `4.0` | ...within this many seconds |
| `confirm_hold` | `3.0` | a resting box (no new updates) asking for the same move this long counts as confirmed |
| `cooldown` | `5.0` | s after a move finished before the next one |
| `settle` | `1.5` | ignore detections with frame_time < move_end + settle |
| `move_duration` | `3.5` | expected duration of one command (for replay/dry-run) |
| `stale_after` | `20.0` | box age limit. Frigate only sends 'update' when the box changes (measured p90 gap 5 s, max 60 s on a resting dog), so a box stays valid while the object is active and not 'ended' |
| `lead_s` | `1.0` | box velocity lead: predicted dx = dx + v*lead_s (capped) |
| `lead_cap` | `0.15` | max lead added to dx (fraction of the frame) |
| `double_step_x` | `0.40` | \|dx\| beyond this -> 2 pan steps in one go (steps are ~14 deg) |
| `double_step_y` | `0.50` | \|dy\| beyond this -> 2 tilt steps in one go |
| `revalidate_s` | `120.0` | idle: re-read the real pose this often (detects hand/app moves) |
| `external_tol_pan` | `2.5` | pose read off the expected one by more than this = external move |
| `external_tol_tilt` | `6.0` | same for tilt |
| `search_grace` | `3.0` | s without a pet before BUSCAR starts |
| `side_max_steps` | `2` | BUSCAR: steps toward the exit side before patrol |
| `side_window` | `25.0` | BUSCAR toward the exit side only within this many seconds |
| `edge_margin` | `0.06` | box edge closer than this to the frame border = left through there |
| `patrol_dwell` | `12.0` | s looking at each waypoint |
| `patrol_max_steps` | `40` | motor wear bound per patrol |
| `patrol_min_interval` | `300.0` | no new patrol within this many s of the previous one (motor wear) |
| `min_episode_s` | `4.0` | a pet must be seen at least this long (and 3 sightings) to count as an episode |
| `waypoints` | `[]` | [{"name": "...", "pose": [angle, elevation]}] |
| `presence_timeout` | `20.0` | pet event without updates counts as present this long |
| `max_moves_per_min` | `4` | rate limit (motor wear) |
| `home_after` | `60.0` | s without a target before going HOME |
| `home_when_person` | `True` | parking is privacy-preserving, allowed with a person in view |
| `pose_margin` | `0.5` | units of slack when checking a destination against the geofence |
| `max_uncertainty` | `4.0` | re-read the pose before moving if dead-reckoning error exceeds this |
| `assumed_pose` | `None` | pose to assume for dry_run when it was never read |
| `view_shift_pan` | `0.12` | image-width fraction one pan step shifts the view (replay sim) |
| `view_shift_tilt` | `0.35` | image-height fraction one tilt step shifts the view (replay sim) |
| `geofence` | `{}` | ---- v4 (all optional; defaults keep the v3 behaviour unless noted) |
| `exit_hints` | `[]` | [{"edge": "top\|bottom\|left\|right\|any", "from": {angle, elevation}?, "waypoint": name \| "hold": true, "steps": 1, "dwell_s": n, "after": "patrol\|home", "provisional": bool}] |
| `hint_dwell_s` | `150.0` | look this long at the hint target when a pet was seen < hint_recent_s ago |
| `hint_recent_s` | `300.0` | exit hints apply only if the pet was seen this recently |
| `hint_min_interval` | `90.0` | a hint trip may repeat this often (patrol_min_interval does not apply to hints) |
| `tilt_edge_scale` | `1.0` | <1: a tilt step toward a frame edge the pet touches is shortened (0.5 = half step) |
| `home_tol_pan` | `None` | None = step/2 (v3). A smaller value makes HOME verify/correct the pose |
| `home_tol_tilt` | `None` | same as home_tol_pan for tilt |
| `privacy_pose` | `None` | [angle, elevation] mode=privacy parks here (e.g. facing a wall) and stays |
| `probe_quiet_s` | `0.0` | no revalidation probe within this many s of any pet activity |
| `probe_min_interval` | `0.0` | nor sooner than this after the last probe / pose read |
| `probe_parked_s` | `0.0` | a camera parked at HOME is re-read this rarely (external moves are heard passively) |
| `outside_track` | `"off"` | pose outside every track box: off (v3) \| recover \| pause |
| `outside_tol` | `1.0` | units of slack before a pose counts as outside |
| `recover_max_steps` | `6` | RECUPERAR: max steps to walk back inside a track box, then pause |
| `useful_window_s` | `15.0` | a search step is "useful" if the pet is seen within this many s after it ---- v5 door flow (all optional; empty door_waypoint = v4 behaviour). Generic: "door" = a waypoint through which pets leave the tracked view toward an outer sector ("terrace"), and come back. |
| `door_waypoint` | `""` | name of the door waypoint (must be in `waypoints`) |
| `terrace_waypoint` | `""` | name of the outer-sector waypoint |
| `door_tilt` | `None` | elevation override of the door waypoint (PROVISIONAL unless measured) |
| `terrace_tilt` | `None` | idem for the outer-sector waypoint |
| `terrace_max_pan` | `None` | a pose with pan <= this is "in the outer sector" (A) |
| `door_dwell_s` | `20.0` | look at the door after an interior exit through it |
| `terrace_dwell_s` | `150.0` | look at the outer sector after an exit through the door |
| `door_return_wait_s` | `60.0` | wait at the door (>= 60 s) before going HOME after the outer sector |
| `door_lower_frac` | `0.6` | last box centre below this fraction of the frame height ... |
| `door_vy_min` | `0.02` | ... and moving down faster than this (frame heights/s) = door exit |
| `unseen_hold_s` | `0.0` | >0: no pet seen for this long after a loss -> stay at HOME (no more patrols or census rounds) until a pet shows up |
| `view_aliases` | `[]` | [{"names": [wp\|"home", ...], "keep": wp\|None}]: same view; only `keep` is patrolled (None = covered by HOME / the tracked view) |
| `schedule` | `[]` | [{"name", "from": "HH:MM", "to": "HH:MM", "home": [a, e], "geofence": "off" \| {...} \| omitted = base geofence}] first match wins (ranges may wrap midnight); none matches = base profile |
| `target_overrides` | `{}` | {label: {priority/min_score/...} \| null}: tweak or DROP (null) a target that came from a profile/protocol |
| `mode_windows` | `[]` | [{"mode", "from": "HH:MM", "to": "HH:MM", "days"?: ["mon",..], "dates"?: ["YYYY-MM-DD"], "note"?, "lock"?: bool}] first active window sets the mode (over `mode`); a manual /set made inside an unlocked window wins until the window ends; `lock: true` refuses every manual mode change while the window is active |
| `manual_step` | `None` | manual PTZ (`<tp>/<cam>/ptz/set`): default step of a manual left/right/up/down in pose units (rounded to whole motor commands); None = one motor command (step_pan / step_tilt) |
| `manual_hold_s` | `180.0` | after a manual PTZ command automatic tracking, search, patrol, probes and the HOME return wait this long; every manual command extends it, `resume` ends it |
| `allow_manual_in_privacy` | `False` | manual PTZ is refused in mode privacy unless True (off/paused/dry_run: always) |

## Target (`targets[]` and `target_overrides{}`; a plain string is the label)

| Key | Default | Meaning |
| --- | --- | --- |
| `label` | `required` | Frigate label (dog, cat, person...) |
| `priority` | `0` | higher wins when several targets are in view |
| `min_score` | `None` | per-label score filter (None = camera min_score) |
| `min_area` | `None` | per-label area filter (None = camera min_area) |
| `identity` | `[]` | preferred Frigate sub_labels (face, classifier class, plate) |
| `identity_required` | `False` | True: ignore objects of this label without one of those identities ---- face-seeking framing (default `center` = unchanged). Pan/tilt only: there is no zoom. |
| `aim` | `"center"` | center: centre the box \| head: centre the head region (see head_fraction) and tilt up when the box top is cut by the frame |
| `head_fraction` | `0.2` | aim=head: the aimed point is this fraction of the box height below its top (0 < f < 1) ---- stationary filter (default off). A track that never really moves (clothes on a line mistaken for a person) is inert: no follow, no search/patrol freeze, no HOME countdown reset. See docs/design-stationary-filter.md. |
| `stationary_ignore_s` | `0.0` | >0 enables the filter: a track that moved is `stopped` after this many s without displacement |
| `stationary_max_move` | `0.06` | displacement (fraction of the frame, vs the reference box) that counts as motion; jitter below it is ignored |
| `stationary_release_on_motion` | `True` | a stopped track that moves again is a normal target again at once (false: stays stopped until it ends) |
| `stationary_action` | `"hold"` | what happens to a track that moved and then stopped: hold (no follow moves, but it keeps counting as present: no patrol, no HOME) \| ignore (inert like clothes) \| follow (keep following it) ---- per-target pacing (None = the camera-wide value). Lets a person be followed faster than a dog. |
| `settle` | `None` | s after a move before a box counts again |
| `cooldown` | `None` | s after a move before the next one |
| `confirm_updates` | `None` | consecutive updates wanting the same move |
| `max_moves_per_min` | `None` | motor wear limit for this target |
| `double_step_x` | `None` | \|dx\| beyond this -> 2 pan steps in one go |

## Layers (see protocols.md)

| Key | Default | Meaning |
| --- | --- | --- |
| `defaults` | `{}` | `tracker.json` top level: site-wide camera keys (profile < defaults < camera) |
| `profile` | `none` | camera: a protocol name or a list of them; the first is the base, the rest add targets |
| `zone_alerts.defaults` | `{}` | values under every zone |
| `zone_alerts.templates` | `{}` | named zone protocols: {name: {zone keys}} |
| `template` | `none` | zone: name of a template in zone_alerts.templates (defaults < template < zone) |
| `zone_alerts.calibration` | `{}` | per camera pan/tilt calibration for zones with pan/tilt |

## Zone (`tracker.json` → `zone_alerts.zones[]`)

| Key | Default | Meaning |
| --- | --- | --- |
| `name` | `required` | unique zone name (appears in hits and logs) |
| `camera` | `required` | camera the zone belongs to |
| `pan` | `required` | None (with tilt None) = the whole camera view: no calibration / pose needed |
| `tilt` | `required` | [min, max] absolute tilt of the zone (with pan) |
| `alert` | `required` | alert name published in the hit (alerts.json key) |
| `labels` | `("dog", "cat")` | Frigate labels that can fire the zone |
| `min_score` | `0.6` | best score the object must reach to fire |
| `dwell_s` | `2.0` | seconds inside before firing |
| `cooldown_s` | `60.0` | per zone: no new hit within this many s |
| `anchor` | `"bottom"` | box point projected to the room: bottom (feet) \| center |
| `max_uncertainty` | `4.0` | ignore frames when the pose uncertainty exceeds this |
| `schedule` | `None` | ["HH:MM-HH:MM", ...] local windows when the zone is active |
| `enabled` | `True` | False: zone kept in the file but inactive |
| `frame_min_score` | `None` | per-frame gate to count presence (default: min_score) |
| `exit_grace_s` | `0.0` | brief exits / low-score frames shorter than this do not reset dwell |
| `hold_margin` | `0.0` | once inside, stay "inside" within the zone grown by this many units |
| `exclude_sub_labels` | `()` | identities (Frigate sub_label: face, custom classifier...) that never fire |
| `exclude_hold_s` | `300.0` | scope zone: after an excluded identity is seen, mute the WHOLE zone this long. Scope person: greet the same identity again only after this long without seeing it (it never mutes anybody else) |
| `exempt_scope` | `"zone"` | zone \| person \| hybrid. hybrid: alarms muted for the whole zone like `zone` (a recognised person is present), greetings per identity like `person` (one recognised person never swallows another's welcome) |
| `reappear_s` | `60.0` | scope person: an UNNAMED object that appears within this many s after a recognised one stopped being seen (and, same camera pose, near where it was) inherits its identity: a face lost on a track break is not alarmed |
| `reappear_dist` | `0.2` | scope person: max distance (fraction of the frame) between that last box centre and the new one when the camera has not moved in between |
| `repeat_s` | `0.0` | >0: fire again for the same object every repeat_s while it stays |
| `min_box_h` | `0.0` | the box must reach this height (fraction of the frame) at least once while inside: tells a standing person from a dog/low object |
| `max_box_top` | `1.0` | <1: the box top (y1, fraction from the frame top) must reach this high at least once. With a roughly level camera a standing person's head is near the horizon at any distance; a dog close to the lens is tall but its top stays in the lower part of the frame. |
| `min_frames` | `0` | distinct detector frames (frame_time) needed inside before firing |
| `max_repeats` | `-1` | with repeat_s: cap of repeats per object after the first alert (-1 = no cap) |
| `dwell_on_frames` | `False` | also accept dwell measured on camera time (span of frame_time seen inside): detections delivered late in a burst still count real dwell |
| `hold_camera_margin` | `0.0` | >0: while a matching object is within the zone grown by this many units (and the zone has not fired for it) the tracker must NOT move the camera: a move invalidates the pose the dwell is measured with |
| `hold_camera_max_s` | `12.0` | upper bound of that hold per object (then following resumes) |
| `hold_camera_refresh_s` | `2.5` | the hold also blocks periodic moves/probes this long after the last held detection (Frigate reports a still object rarely) |
| `max_stale_s` | `0.0` | >0: only fire if a NEW frame of the object arrived within this many s |
| `welcome_alert` | `""` | alert fired (once per exclude_hold_s) when an excluded identity shows up |
| `overlap_labels` | `()` | a frame of this object is ignored while it overlaps a track of one of |
| `overlap_iou` | `0.35` | these labels (IoU >= overlap_iou, seen <= overlap_window_s ago): the |
| `overlap_window_s` | `1.0` | detector double-labelling one animal as e.g. dog AND person |
| `welcome_named_min` | `0.0` | identity confidence needed to greet BY NAME; below it the greeting is anonymous (hit.identity empty, hit.candidate set). Unknown score = named. |
| `identity_grace_s` | `0.0` | >0: while the object has NO sub_label yet, its first alert waits until it has been inside this long (time for face/classifier recognition to name it); if still unnamed then, it fires at once. An object that already carries a sub_label (excluded or not) is not delayed. Trade-off: an unknown object hears the alert up to this many s later, and one that leaves before it expires is never alerted. |
| `static_policy` | `"off"` | off \| suppress \| watch. Only for labels whose target uses the stationary filter (target.stationary_ignore_s). A track that has NEVER shown real motion (clothes on a line) is `unproven`. suppress: it never alerts (it alerts the moment it moves). watch: it alerts ONCE after static_delay_s of dwell, as `static_alert`, flagged static (a still intruder is not missed) |
| `static_delay_s` | `30.0` | static_policy=watch: dwell an unproven track needs before its single alert |
| `static_alert` | `""` | static_policy=watch: alert name of that single alert ("" = the zone's alert) |
| `frigate_zones` | `()` | Frigate zone names (drawn in Frigate's UI): when set, the object must be in one of them (MQTT `current_zones`) to count as inside. For FIXED cameras with pan/tilt omitted (whole view); no calibration needed |

## Alert player (`alerts.json`, top level)

| Key | Default | Meaning |
| --- | --- | --- |
| `topics` | `["petcam/+/zone"]` | MQTT topics whose JSON payload has an `alert` key |
| `state_topics` | `topics with /state` | tracker state; a camera in mode `silent` never sounds |
| `silent_notify` | `true` | muted (silent) alerts still send their notification |
| `alert_defaults` | `{}` | site-wide values under every alert; notify/clip merge one level; null opts out |
| `go2rtc` | `"http://127.0.0.1:1984"` | go2rtc API used to push the clip to a speaker |
| `journal` | `none` | JSONL with every alert played / skipped / silenced / clip |
| `http` | `{"bind": "127.0.0.1", "port": 18791}` | local HTTP server go2rtc downloads the clips from |
| `tts` | `{}` | `{"wyoming": "host:port", "voice": ...}` or `{"http": url, "voice", "rate"}` |
| `notifiers` | `{}` | named notifiers; secrets only through env var NAMES (see `alert_player.py`) |
| `speakers` | `required` | per camera speaker format, see [speaker.md](speaker.md) |
| `alerts` | `required` | per alert: `speakers`, `steps`, `cooldown_s`, `max_seconds`, `schedule`, `clip`, `notify` |

## Alert (`alerts.json` → `alerts{}`)

| Key | Default | Meaning |
| --- | --- | --- |
| `speakers` | `[]` | cameras whose speaker plays this alert (keys of `speakers`) |
| `steps` | `required` | sound program: `beeps`, `siren`, `tone`, `melody`, `pause`, `tts` steps |
| `cooldown_s` | `60` | minimum seconds between two plays of this alert |
| `max_seconds` | `none` | cap of the rendered clip length |
| `lead_s` | `none` | silence before the clip (speaker wake-up) |
| `tail_s` | `none` | silence after the clip |
| `schedule` | `none (24 h)` | local windows `["HH:MM-HH:MM", ...]`; outside them the alert is journaled only |
| `clip` | `none` | Frigate export around the alarm: `pre_s`, `post_s`, `delay_s`, `retries`, `retry_s` |
| `notify` | `none` | `to` (notifier names), `min_gap_s`, `title`, `unknown_label`, `retries`, `retry_s` |
| `names` | `{}` | identity -> display name for the `{name}` TTS placeholder |

## Environment variables

| Variable | Default | Read in |
| --- | --- | --- |
| `ALERTS_CONFIG` | `"/config/alerts.json"` | `alert_player.py` |
| `AUTO_UNPAUSE_MAX` | `3` | `ptz_tracker.py`: attempts before giving up and telling the owner |
| `AUTO_UNPAUSE_S` | `120` | `ptz_tracker.py`: safety pause -> re-read the pose after this |
| `DATA_DIR` | `"/data"` | `ptz_goto.py` |
| `FRIGATE_API` | `—` | `alert_player.py` |
| `FRIGATE_PASSWORD` | `""` | `alert_player.py` |
| `FRIGATE_USER` | `""` | `alert_player.py` |
| `GO2RTC_API` | `"http://127.0.0.1:1984"` | `ptz_backends.py` |
| `LOG_LEVEL` | `"INFO"` | `ptz_tracker.py` |
| `MQTT_HOST` | `"127.0.0.1"` | `alert_player.py` |
| `MQTT_PASS` | `""` | `alert_player.py` |
| `MQTT_PORT` | `"1883"` | `alert_player.py` |
| `MQTT_USER` | `""` | `alert_player.py` |
| `PTZ_MAP_DIR` | `—` | `config_service.py` |
| `PTZ_PROFILES_DIR` | `—` | `config.py` |
| `TRACKER_CONFIG` | `"/config/tracker.json"` | `ptz_goto.py` |
| `WATCHDOG_CONFIG` | `—` | `stream_watchdog.py` |
