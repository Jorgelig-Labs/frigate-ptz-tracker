# Custom audio clips as a sound step — design (not implemented)

Status: **proposal**. Nothing in this document is in the code. Examples use generic names (`cam1`, `speaker1`, `a1`).

## Question

Can the owner add their own audio (a short WAV: a bark-away sound, a doorbell, a recorded phrase) as a step of an
alert, from the panel, safely and with a small change?

## Short answer

Playing a stored file is easy. **Getting the file from the browser to where the alert player can read it is not**,
because of how the pieces are deployed today. A safe version touches the tracker container, its compose file, the
config service contract and the schema, so it is not a "small, safe" change to the panel. It is deferred until the
decisions below are made.

## What the current architecture allows

| Piece | Facts (from the code) | Consequence |
|-------|----------------------|-------------|
| Panel → backend | Home Assistant websocket, admin only. | A WAV can be sent in base64 (HA allows large frames), size-capped. |
| Home Assistant integration → tracker | **Only MQTT** (`<prefix>/config/get|set|…`, request id + `.../result`). HA has no mount of the tracker's `config/` or `data/` and does not need to run on the same host layout. | HA cannot write the file itself. Binary over MQTT would need a new request kind and larger broker payloads. |
| Tracker config service | `tracker/config_service.py` reads/writes **only** `tracker.json` and `alerts.json` (atomic write, backup, optimistic `rev`, redaction). `compose.tracker.yaml` mounts `./config` rw into the tracker only when `config_service.allow_write` is on. | A file store needs a second, separately validated write path (not covered by the revision/backup/review flow). |
| Alert player | Separate container, `./config:ro`, `./data` rw. `render()` builds the clip from `steps` (`beeps`, `siren`, `tone`, `melody`, `pause`, `tts`) as float lists at the speaker's `rate`, then writes a mono PCM16 WAV with the speaker's `header_rate`. | A `file` step fits `render()` well (read WAV → resample → normalize → append). The read-only mount is the obstacle for uploads, not for playing. |
| Schema | `config_schema.STEP_TYPES`, the docs reference (`tools/gen_config_ref.py`) and the panel's `STEP_CAT` list the allowed types. `config_service.validate` rejects unknown step types. | A new step type needs schema, validation, generated reference and panel changes together. |
| Old trackers | A tracker that does not know `file` rejects the whole `alerts.json`. | The panel must hide the option unless the tracker advertises support (feature flag in `config/current`), otherwise a saved config would be refused by a tracker that has not been updated. |

## Proposed design

### 1. Storage

* Directory `config/audio/` (next to `alerts.json`), files named by a **server-generated id** only:
  `^[a-z0-9][a-z0-9_-]{0,39}\.wav$`. The owner's file name is a label shown in the panel, kept in
  `config/audio/index.json` (`{id: {label, seconds, rate, bytes, sha256}}`), never used as a path.
* The step references the id, never a path: `{"type": "file", "clip": "bark-away", "level": 0.8}`.
  The player resolves `os.path.join(AUDIO_DIR, id + ".wav")` **after** the regex check and a `realpath` prefix check
  (reject `/`, `..`, absolute paths, symlinks escaping the directory). No arbitrary filesystem path is ever accepted
  or returned.

### 2. Accepted audio

* WAV only (RIFF PCM 16-bit, mono or stereo → first channel), 8–48 kHz, **≤ 15 s and ≤ 1 MB** after upload.
  Anything else is refused with a plain reason (no transcoding in the container: no ffmpeg dependency in the tracker
  image; the panel can say "export as WAV 16-bit mono").
* Validated on upload (header, length, sample width, rate) and again at render time (a file that vanished or changed
  makes the alert fall back to the other steps and journals `alert_step_failed`, like a TTS failure should).
* `render()` converts per speaker exactly like TTS: `resample(x, rate_file, speaker.rate)` →
  `normalize(…, level × PEAK)`; PCMA 8 kHz and Opus 48 kHz speakers get the same pipeline as today. The step counts
  against `max_seconds` and is cut with the same fade-out.

### 3. Upload path (the hard part) — options

| Option | How | Pros | Cons |
|--------|-----|------|------|
| A. MQTT upload to the config service | New request kinds `audio/put|list|delete` on `<prefix>/config/…`, base64 chunks (≤ 64 kB) with an upload id, assembled and validated by the tracker, written atomically to `config/audio/`. | Same trust model as today (HA admin → MQTT → tracker); works wherever HA runs. | New tracker contract (documented in `docs/protocol.md`), chunking, retained-message and broker size limits, needs `config` mounted rw in the tracker (already the case when `allow_write`). Largest change. |
| B. Shared directory | Mount the tracker's `config/audio` into the HA container and let the integration write it. | Smallest code. | Only valid when HA and the tracker share a host and the owner edits HA's container mounts; leaks storage layout into the integration; no validation inside the tracker. Rejected as the default. |
| C. Owner copies files by hand | Panel lists files that exist in `config/audio/` (listed by the tracker through `audio/list`), upload is done with SSH/Samba. | No upload code, no size/format attack surface from the panel. | Not "from the panel"; still needs the `file` step, list contract and schema change. A reasonable **first milestone**. |

Recommended order: **C first** (step type + list + validation + preview), **A** afterwards if the owner wants real
uploads.

### 4. Panel

* Sound catalogue gets *My audio* (only when the tracker advertises `audio_files: true`): list of labels with seconds
  and a ▶ button that plays the file in the browser (WebAudio decode of the same WAV, served through a signed,
  admin-only HA view like `media`), "Add as step".
* Upload (option A): file input `accept="audio/wav"`, client-side size check, progress, error text for each refusal
  (too long, not WAV, rate out of range, name collision). Delete asks for confirmation and refuses when an alert still
  uses the clip.
* The step card shows label, duration, level; ES/EN keys with parity tests, same as `tp_*` / `au_*`.

### 5. Tests that would be required

* Path safety: `../x`, `a/b`, absolute paths, `%2e%2e`, NUL, very long ids, symlink inside `config/audio` pointing out.
* Format: not RIFF, 24-bit, 6 channels, 96 kHz, 0 frames, truncated data chunk, header lying about length, 100 MB.
* `render()` golden tests at 8 kHz PCMA, 16 kHz header-rate trick and 48 kHz Opus; cap and fade at `max_seconds`.
* Upload: chunk order/duplicates, abandoned uploads expire, total quota (e.g. 20 files / 8 MB), admin-only, no MQTT
  payload logged.
* Compatibility: an old `alerts.json` is unchanged; a config with `file` steps is refused with a clear message by a
  tracker without the feature (panel hides the option).

## Risks

* **Privacy**: recordings can contain voices; they stay on the owner's host, are never sent to Frigate/notifiers, and
  are not part of config backups unless explicitly included.
* **Loudness / hearing damage and animals**: `normalize` caps the peak at −1.5 dBFS like every other step; a loud
  file is still loud on a small speaker. The panel keeps `level` ≤ 1.0 and the existing "volume is set by the camera"
  note.
* **Storage / DoS**: quota and size caps above; the player never keeps decoded files in memory beyond one render.
* **Divergent panel/tracker versions**: solved only by the capability flag; this is the main source of "saved config
  rejected" support issues.
* **Browser preview ≠ speaker**: same caveat as every other preview (8 kHz cameras, volume set by the camera).

## Effort (rough)

| Milestone | Scope | Estimate |
|-----------|-------|----------|
| M1 — `file` step with hand-copied files (option C) | `alert_player.render` + validation + schema/reference + `audio/list` + panel picker/preview + tests | 2–3 days |
| M2 — panel upload (option A) | chunked upload contract, quota, delete, panel UI, protocol docs, tests | 3–5 days |
| M3 — real-speaker test button | HA command that triggers a play through the existing `zone` contract or a new `alert/test` request | 1–2 days, needs a decision on a new tracker topic |

## Decisions needed from the owner

1. Is "copy the WAV by hand, pick it in the panel" (M1) good enough, or is panel upload (M2) required?
2. May the tracker's config service gain new request kinds (`audio/*`)? (Today's rule was not to invent tracker topics.)
3. Quota (files / MB) and maximum clip length (15 s proposed; alerts default to 8 s).
