# Alerts tab (“Configurar alertas”) — UX review

Scope: `custom_components/ptz_tracker/frontend/ptz-tracker-panel.js`, tab `alerts`, as of PR #5 (guided JSON editors).
Method: read `r_alerts` and the PR #5 editors, rendered the tab in the Node harness used by `tests/ha` (ES and EN),
checked each point against the owner's mobile-first expectations (HA companion app, 360–420 px).
Examples use generic names only (`cam1`, `speaker1`, `a1`).

| # | Finding | Why it hurts | Severity | Fix |
|---|---------|--------------|----------|-----|
| 1 | The alert list is a grid of big cards, each with three lines of chips/labels (“Suena en: … / Horario: … / Mensaje: sí · Clip: no · Espera: 60 s”). | Hard to scan; the reader must assemble the meaning. Long names can push the card wider than a phone. | High | One plain sentence per alert (“Suena en cam1 de 22:00 a 06:00 · manda mensaje · espera 60 s”), a real list (`ul`/`li`, `aria-current` on the selected one), wrapped long names. |
| 2 | The editor starts with the generic key table (speakers / schedule / cooldown / max_seconds), then steps, notify, clip, names. | Order does not match how people think (what plays → where → when → message → clip). Each row has Set/Reset buttons and a type hint (“lista separada por comas”). | High | Numbered sections: 1 What plays, 2 Where, 3 When, 4 Message, 5 Clip, then “Opciones avanzadas” (names, max duration, note). A one-sentence summary on top. |
| 3 | No way to hear a sound from the panel. | Owner edits blind. | Medium | **Not added.** The only existing contract is MQTT `<prefix>/<cam>/zone {"alert": "<name>"}`; the panel has no WebSocket command that publishes it, so a button needs a new HA-side command (outside this PR's scope), and the result is only visible in the journal. The tab now explains how to test and where the result appears. Follow-up listed in the PR. |
| 4 | Schedule is a comma text field (`HH:MM-HH:MM`). Typos only show after Set. | Error-prone on a phone keyboard; “from 22:00 to 06:00 crosses midnight” is invisible. | High | Time-window editor: three choices (“Igual que todas las alertas” / “Siempre” / “Solo en estas horas”), per-row From/To time pickers, add/remove rows, “termina al día siguiente” note. Rows that the pickers cannot show (e.g. `00:00-24:00`) are kept verbatim. |
| 5 | Speakers are a comma text field; the available names are only in a hint. | Typos create unknown speakers (validation error later). | High | One checkbox per configured speaker; speakers that are no longer configured stay visible (checked, with a note) so nothing is silently dropped; empty state links to the speaker formats section. |
| 6 | Number fields need typing + pressing “Set”; an override can be left half-done. Mixed “Set/Reset” wording. | Easy to think a value is saved when it is not. | Medium | Values apply on change; each override has “Volver a lo heredado” and the inherited value as placeholder; invalid input shows an inline message. |
| 7 | Free-text names: “comment/note” has no explanation. | Could be mistaken for something that changes behaviour. | Low | Labelled “Nota (solo un recordatorio, no cambia nada)”. |
| 8 | Accessibility: list cards are buttons with `aria-pressed` but not in a list; inputs in the key table rely on `aria-label` only; no region labels. | Screen-reader users get no structure. | Medium | `ul`/`li`, `aria-current`, `fieldset`/`legend` per section, `<label for>` on every new input, focus ring already global, `prefers-reduced-motion` honoured (no new animation). |
| 9 | Empty/loading/error: no alerts → one line; loading the form shows nothing. | Looks broken. | Low | Empty state with a hint and the add field; the editor is built from the working copy, so it no longer waits on (or goes blank without) the server form; duplicate names are refused with a message. |
| 10 | Touch targets: Set/Reset/remove buttons 34 px on desktop CSS; on phone `button{min-height:44px}` already applies but checkboxes were 20 px with no padded label. | Mis-taps. | Medium | New checkbox/radio rows are full-width labels with ≥ 44 px height. |
| 11 | Microcopy mixes “Horario”, “Schedule”, “Valores de todas las alertas”, key names in main label. | Inconsistent for a non-technical owner. | Low | All new strings live in ES+EN dictionaries (`au_*`), key names only as small secondary text. |

## Deferred / follow-ups
- “Probar sonido” button: needs a Home Assistant WebSocket command that publishes the existing zone message (or a new tracker contract); intentionally not invented here.
- The top-level tab bar is a shared helper (`role=tab` without `aria-controls`); left untouched.
- Alert-defaults block (“Valores de todas las alertas”) keeps its key-table layout; only reached via an advanced section.

## Status after implementation
Fixed: 1, 2, 4, 5, 6, 7, 8, 9, 10, 11. Deferred: 3 (test button, needs an HA-side command), shared tab bar ARIA, alert-defaults block layout. Layout measured in a real browser at 360/390/420 px: no horizontal overflow, every measured control ≥ 44 px (see PR).

Update: the alert-defaults block layout and the browser-side half of finding 3 are addressed in round 2 below.

## Round 2 — guided controls and a sound editor (owner feedback on PR #6)

Owner feedback: *"in Alert settings the form components are still text inputs where I do not know what values to put;
for sounds there is no form to ADD sounds or to UNDERSTAND which ones exist and how they sound."* Valid values below come
from `tracker/alert_player.py` (render / tone_steps / notify / schedule_clip / speaker format) and `docs/zone-alerts.md`.

| # | Finding | Fix |
|---|---------|-----|
| 12 | Numbers were `<input>` with `inputmode`, no unit/min/max; the notify/clip tables and speaker fields were free text with a grey placeholder as the only hint. | `type=number` with unit, `min`/`max`/`step` (integers step 1), the inherited value as placeholder **and** as a sentence ("Empty = uses 60 s (factory value)"); out-of-range values are refused with a message and never stored. |
| 13 | Notify `to` was a comma list; speaker `codec`, `rate`, `header_rate`, `input` were text. | `to` = one checkbox per defined notifier (an undefined one stays visible with a note); `codec` = radio (opus/pcma, an unknown value stays visible); rates = select of common values; `input` = select (`file` default, `speaker2x`, *Another name…* reveals a validated short field). |
| 14 | "Values for all alerts" was a generic key table (text inputs + Set/Reset per row). | The same guided editors as an alert (speaker checkboxes, hour windows, numbers with the factory value, notify/clip forms) writing `alert_defaults`; an emptied `alert_defaults` is not left behind as `{}`. |
| 15 | TTS text, `text_anon` and the note were one-line inputs / generic textareas without help. | Textareas with an example placeholder; TTS shows characters and estimated seconds (≈ 14 chars/s, labelled as an estimate); `{name}` explained. |
| 16 | Help said `max_seconds`/`lead_s`/`tail_s` "empty = none / no cap", and `lead_s`/`tail_s` sat under *Video clip*. | Real defaults (8 / 0.2 / 0.6 s, from `alert_player.render`) in the help; both moved to *Advanced options* (they are audio padding, not video). |
| 17 | No way to add a sound by understanding it: a bare `<select>` with the type name. | *Add a sound* catalogue (description + how it sounds + Hear + Add), ready-made sounds, per-step estimated length, total-vs-`max_seconds` meter (informational), melody note picker (C4..B6 ↔ Hz, duration chips) with raw JSON under *Advanced*. |
| 3 (revisited) | No way to hear a sound. | **Browser preview** (WebAudio) per step / note / catalogue entry / whole alert, user gesture only, Stop on the same button, explicit "approximate" note, optional small-speaker low-pass, voice shown as text + estimate. *Play on the real speaker* is **still deferred** (needs an HA command + tracker contract). |

Text inputs that remain (closed allowlist, enforced by `tests/ha/test_panel_alerts_sounds.py`): new alert name,
notify title, notify "unknown" word, identity key / spoken name pairs, custom go2rtc template name. Each has an
example placeholder and a helper line saying what is valid.

Deviation from the brief: the note picker spans **C4..B6** (not B5) because the documented example melody uses 1175 Hz
(D6); 880 Hz = A5.

### Status after round 2
Fixed: 12–17, and 3 as a browser-side approximation. Deferred: playing on the real speaker (HA WebSocket command +
tracker contract), the shared tab bar ARIA. Layout measured in headless Chrome with a real DOM at 360 / 390 / 1280 px
(ES and EN, every `<details>` open): no horizontal overflow, every control ≥ 44 px on the 360/390 mobile layout; the
1280 px desktop layout keeps the 34 px buttons of the earlier passes. A real-Chrome click test created the
AudioContext only on the click, ran without errors for step / note / catalogue / preset / whole-alert playback, and an
offline render of the whole alert was non-silent, free of NaN and cut at the available length.

- (Update) **Voice** can now be heard from the panel (“Try this voice”, `ptz_tracker/tts_preview`, calls the configured voice server straight from Home Assistant, no tracker MQTT topic). Playing on the *real speaker* and uploading custom clips remain open: see `docs/design/custom-audio-steps.md`.
