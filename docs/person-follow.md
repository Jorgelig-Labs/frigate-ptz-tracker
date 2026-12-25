# Following a person: face-seeking aim and faster pacing

Both are opt-in per **target** (`targets` / `target_overrides` of a camera that already follows people with
`person_policy: follow` + `allow_person_tracking: true`). Defaults leave every existing target (dogs, cats...)
exactly as before. See also [design-stationary-filter.md](design-stationary-filter.md).

## Face-seeking aim (`aim`)

Frigate's face recognition (`sub_label`) needs the face in the frame. The PTZ has pan and tilt only, **no zoom**,
so the tracker can only keep the head region in view.

| Key | Default | Meaning |
| --- | --- | --- |
| `aim` | `center` | `center` = unchanged (centre the box); `head` = aim at the head region |
| `head_fraction` | `0.2` | with `aim: head`: the aimed point is this fraction of the box height below its top |

With `aim: head` the vertical error is measured to that point, not to the middle of the body, and when the box top
touches the frame border (head cut off, box at least 0.2 tall) a tilt toward it is requested. Everything else is the
existing logic: vertical deadzone, reverse deadzone (no oscillation), confirmation, cooldown, rate limit,
geofence. The pan axis is unchanged.

Not implemented (follow-up): a short bounded **dwell on the person** after a restricted-zone hit to give face
recognition time. A zone already can hold the camera (`hold_camera_margin`) and delay the first alert until a name
exists (`identity_grace_s`); a dedicated dwell would need a new state in the controller.

## Where the time goes between moves

From the code and the `move_duration` the project measured on a Xiaomi PTZ (3.5 s for one command end to end; not
re-measured here, no hardware was available):

| Part | Default | Where |
| --- | --- | --- |
| command: listener start (0.3 s) + timed move (`step_ms` 300) + explicit stop + wait for the motor's pose push | ~3.5 s | `ptz_backends.py` `XiaomiMissBackend._step` |
| wait for a box taken after the move | `settle` 1.5 s (overlaps the cooldown) | `controller._fresh_pets` |
| pause between moves | `cooldown` 5 s after the move ended | `controller._gate_move` |
| confirmation | `confirm_updates` 2 updates (+`confirm_hold` 3 s for a resting box) | `controller.decide` |
| motor wear limit | `max_moves_per_min` 4 | `controller._gate_move` |

So a follow cycle is about 3.5 + 5 = 8.5 s, matching the 7-8 s cadence seen in the logs; the cooldown is the
biggest part we can change without touching the motor.

## Per-target pacing

A target may override the camera-wide values (`null` / absent = camera value):

`settle`, `cooldown`, `confirm_updates`, `max_moves_per_min`, `double_step_x`.

Example "person_fast" (not applied anywhere by default):

```json
"target_overrides": {
  "person": {"aim": "head", "settle": 1.0, "cooldown": 2.0, "max_moves_per_min": 8, "double_step_x": 0.30}
}
```

What stays: the step size (`step_pan` / `step_tilt`, quantised commands), the mechanical limits and geofence, the
rate limit itself (now per target), the explicit stop after every command. The overrides apply to the label being
followed (also to the search steps right after losing it).

### Measured in the replay simulator

`python3 tools/replay/person_follow_bench.py --speed 0.015 --seconds 60` (synthetic person, box 0.34 x 0.75,
walking across a frame; simulated motor: exact steps, 3.5 s per command, one pan step shifts the view 0.12 of the
frame; the simulator applies a command's shift when it starts, so "seconds to centre" is optimistic by up to one
command for **both** columns):

| walking speed (frame widths/s) | pacing | s to centre | mean offset | s out of frame (of 60) | pan commands |
| --- | --- | --- | --- | --- | --- |
| 0.010 | default | 20.0 | 0.302 | 0 | 4 |
| 0.010 | cooldown/settle/rate only | 9.0 | 0.202 | 0 | 7 |
| 0.010 | `person_fast` | 2.0 | 0.180 | 0 | 7 |
| 0.015 | default | 11.0 | 0.377 | 19 | 4 |
| 0.015 | cooldown/settle/rate only | 30.0 | 0.267 | 0 | 8 |
| 0.015 | `person_fast` | 2.0 | 0.212 | 0 | 8 |
| 0.020 | default | 11.0 | 0.430 | 29 | 4 |
| 0.020 | `person_fast` | 2.0 | 0.276 | 5 | 8 |

Reading: `double_step_x` 0.30 (two steps at once when the person is far off-centre) gives the fast first
centring; the shorter cooldown/settle and the 8 moves/min keep up afterwards (fewer seconds out of frame). With
the default pacing the 4 moves/min cap is hit often (24 blocked decisions at 0.010). The "cooldown/settle/rate
only" row at 0.015 shows a longer first centring (30 s) than default (11 s): the sim person walks away faster
than a single step recovers, the first centred sample is a transient; use mean offset / out-of-frame as the
indicators, not that one number. A brisk walk (0.03 and above) outruns one pan step per cycle in any pacing.

### Not verified on hardware

* That the Xiaomi motor and firmware tolerate 8 commands/minute and a 2 s pause (the default 4/min and 5 s were
  chosen for wear and for the camera's own tracking not to fight the commands). Start with `dry_run`, raise
  gradually, watch `pose_mismatch` alerts.
* The real per-command latency of a given go2rtc / ONVIF setup (the table above is from the project's measured
  default, not from a new measurement).
