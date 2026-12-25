# Design note: stationary filter (clothes on a line are not a person)

Status: opt-in, off by default. Code: `tracker/stationary.py` (filter), `tracker/controller.py` (follow / search /
HOME), `tracker/zones.py` (alerts). Tests: `tracker/tests/test_stationary.py`.

## Problem

A shirt hanging on a line is detected as `person` again and again with a decent score (0.58-0.83). Seen from the
event data of one site: box about 0.10-0.12 of the frame wide and 0.33 tall, glued to the top border (`y0 = 0`),
essentially no horizontal motion and 3-6 path points over 27-67 s; a real person is about 0.34 x 0.75 and crosses
the frame with ~18 points. Effects: the tracker follows the "person", patrol keeps returning to that waypoint, the
"no target for `home_after` s -> HOME" countdown never finishes (Frigate's count keeps the label alive) and zone
alerts for people fire.

Rejected on purpose: masking the area in Frigate (the area is not always occupied by clothes and night
surveillance there matters) and raising `min_area` (a distant real person can be small).

## What separates the two: behaviour, not size or score

Clothes never *move* (they sway); a person has to move to get there. So the filter judges the **track**
(Frigate `obj_id`) instead of the single frame. Enable it per target with `stationary_ignore_s > 0`:

| State | Meaning | Follow / search / patrol / HOME | Zone alert |
| --- | --- | --- | --- |
| `unproven` | never showed confirmed motion | inert: not followed, no activity, no presence, Frigate's count of it is discounted | by the zone's `static_policy` |
| `moving` | confirmed motion in the last `stationary_ignore_s` s | normal target | normal |
| `stopped` | moved once, then no displacement for `stationary_ignore_s` s | by `stationary_action` (`hold` default) | normal (it was alerted while moving) |

* **Motion** = the box moved more than `stationary_max_move` (fraction of the frame, default 0.06) relative to a
  *reference box* on at least **2 consecutive distinct frames**. One bad frame is never motion. The reference is
  the box when the track last moved (or was first seen), so a slow drift still ends up counting.
* **Jitter and size flicker**: "moved" is judged on three points per axis (left edge / centre / right edge and top /
  centre / bottom) and **all three** must have moved. A box glued to a border whose other edge flickers keeps one
  point still and is not motion; a translation moves all three. A size change above 60 % (a person walking toward
  the lens) also counts as motion.
* **Release**: any confirmed motion makes the track `moving` at once (`stationary_release_on_motion: true`,
  default). With `false` a `stopped` track stays stopped until it ends.
* **Camera moves**: when the pose changes the box shifts by itself. The reference is re-anchored and the state is
  kept (clothes stay clothes after the camera turns). A `moving` track must then prove it is still for a full
  `stationary_ignore_s` before it is `stopped`. Frames received while the motor runs, or within `settle` after it,
  are not evidence.
* **Lazy clock**: a still object gets almost no Frigate updates, so `stopped` is decided from the clock when
  the state is asked, not when a message arrives.

## Policies (explicit and configurable)

`stationary_action` (target) decides what happens to a person who **walked in and then stood still**:

* `hold` (default): no more follow moves, but the person still counts as present: no patrol, no HOME while Frigate
  counts them. The camera stays where it is. The protective choice.
* `ignore`: inert like clothes after `stationary_ignore_s`: the HOME countdown can finish.
* `follow`: never demoted (the filter then only affects tracks that never moved).

`static_policy` (zone) decides what a **never-moved** track does to alerts (labels with a stationary target only):

* `off` (default): unchanged.
* `suppress`: silent until it moves (then it alerts at once through the normal path). Best for a clothes line area.
* `watch`: a single alert after `static_delay_s` (default 30 s) of dwell, named `static_alert` (e.g. a quiet,
  notification-only alert) and flagged `"static": true` in the zone hit. A still intruder is not missed, clothes
  cost one low-priority alert per new track.

## Thresholds and why

| Value | Default | Rationale |
| --- | --- | --- |
| `stationary_max_move` | 0.06 | chosen above the sway/jitter we assume for a hanging shirt (the field data only says "no real horizontal motion"; the synthetic tests use +-0.012) and well below the person's travel (0.8 of the frame over 18 updates, about 0.04 per update) |
| confirmation | 2 frames | rejects a single outlier box without adding visible latency (follow needs 2 updates anyway) |
| size change | 60 % | the synthetic clothes flicker is about 15 %; a person walking toward the lens doubles in size |
| `stationary_ignore_s` | off (0); 20-30 s suggested | long enough for a person's pauses (door, phone) not to demote them, short enough for HOME to complete |

These come from the numbers quoted above, not from a tuned dataset: check them on your own `decisions.jsonl`
(`track_state` events are journaled when a track changes state).

## Limits (read before enabling)

* A person who is **first seen standing still and never moves** is `unproven`: not followed, no presence. With
  `static_policy: watch` the zone still alerts once; with `suppress` it does not until they move. This is the
  price of telling them from clothes; choose per zone.
* A `stopped` person under `ignore` lets the camera go HOME while they stand there.
* Only labels that are **targets** of the camera have a filter (a label that only freezes search/patrol through
  `person_policy: privacy` is not tracked).
* Frigate must keep one `obj_id` for the clothes. If it re-creates the track often each new one is `unproven` again
  (still inert; the zone `watch` policy then alerts once per new track).
* The thresholds were reasoned from numbers, not validated on real hardware or a long recording.

## Rollback

Set `stationary_ignore_s` back to `0` (or remove the keys): the filter is not created for that label and behaviour
is identical to before. Zones: `static_policy: "off"`.
