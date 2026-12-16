# Protocols and configuration layers

A site has several cameras that share most settings and differ in a few. The configuration is layered so that a
setting is written **once**, at the level where it belongs, and a new camera or a new protocol updates every camera
that uses it without copying values around.

| Layer (lowest first) | Where | Holds |
| --- | --- | --- |
| built-in defaults | code (`docs/configuration.md`) | safe values for every key |
| **protocols** | `profile` of the camera (tracking), `zone_alerts.templates` (zones), `alert_defaults` (alerts) | what a kind of surveillance means, written once |
| **site** | `tracker.json` → `defaults`, `zone_alerts.defaults`, `alerts.json` → `alert_defaults` | values shared by every camera of this site |
| **camera** | `cameras[]`, `zones[]`, `alerts{}` | only what this camera does differently (pose, geofence, waypoints, its own schedule) |

Higher layers win. Lists (`targets`, `waypoints`) are replaced, not merged, except where noted below.

## Tracking protocols = profiles

`profile` is a protocol (`pets`, `people`, `vehicles`, `packages`, `wildlife`, see `tracker/profiles/`). A camera can
combine them: `"profile": ["pets", "people"]`. The **first** is the base (all its keys apply); every further protocol
only **adds** its targets (each keeps its own `min_score`/`min_area`) and, if it follows people, its person policy.
Following people still needs the camera's own `allow_person_tracking: true`.

Tune or drop an inherited target per camera with `target_overrides`:

```json
"profile": ["pets", "people"],
"allow_person_tracking": true,
"target_overrides": {"person": {"priority": 5}, "cat": null}
```

(`null` drops the target, e.g. when the detector has no `cat`; in the Home Assistant panel this is **Follow: No**, and
**Remove adjustment** deletes the override so the inherited values apply again.) Modes never change what a camera follows: `silent`
is `live` without sound ([modes.md](modes.md)).

## Zone protocols = templates

```json
"zone_alerts": {
  "defaults": {"labels": ["dog"], "dwell_s": 3.0},
  "templates": {"restricted_area": {"labels": ["person"], "min_box_h": 0.3, "exclude_sub_labels": ["alice"],
                                    "welcome_alert": "welcome", "exempt_scope": "hybrid"}},
  "zones": [{"name": "office", "camera": "cam1", "template": "restricted_area", "alert": "intruder"}]
}
```

`defaults` < template < zone keys. Recognised people (`exclude_sub_labels`) and the zone (`exempt_scope`):

| `exempt_scope` | Alarms while a recognised person is present | Greetings |
| --- | --- | --- |
| `zone` (default) | muted for the whole zone for `exclude_hold_s` | one per zone per `exclude_hold_s`: a second person may get none |
| `hybrid` | muted for the whole zone (as `zone`) | one per **identity** per `exclude_hold_s` |
| `person` | only that person (same track, or a track break within `reappear_s` near where it was) is exempt; a stranger alarms even with someone recognised on screen | one per identity |

`person` is the strictest. Backtest it first ([zone-alerts.md](zone-alerts.md)): when a household member's face is
not recognised while another one is, `person` alarms on them, where `hybrid` stays quiet.

## Alert protocols = `alert_defaults`

```json
"alert_defaults": {"notify": {"to": ["phone"], "min_gap_s": 120}, "clip": {"pre_s": 10, "post_s": 10}},
"alerts": {"dog_on_counter": {"speakers": ["kitchen"], "schedule": ["10:00-22:00"], "notify": {"title": "Dog"}},
           "welcome": {"speakers": ["office"], "clip": null}}
```

Alert keys win; `notify` and `clip` merge one level deep; `"clip": null` / `"notify": null` opts out. A `schedule` is
a property of the alert that needs it (e.g. a siren only during the day), never a site default: it also stops the
message.

## Seeing the result

`tools/effective_config.py --tracker tracker.json --alerts alerts.json` prints, per camera: mode and calendar,
protocols, targets, person policy, which keys come from the site defaults, which ones the camera overrides, and every
zone with its alerts (schedule, speakers, notification, clip). Run it before and after a change and diff the two.
