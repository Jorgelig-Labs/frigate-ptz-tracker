# User guide: cameras that follow your pets (and whoever you decide)

This guide is for the people who **use** the system every day, not for whoever installs it. It explains what it does,
where the panel is in Home Assistant and how to change each thing without touching files. Camera names in the
examples (`cam1`, `office`, `kitchen`) are generic: at home you will see yours.

Versión en español (principal): [user-guide.es.md](user-guide.es.md). Technical detail:
[home-assistant-integration.md](home-assistant-integration.md).

## 1. What the system does

```
Frigate detects   ──►  the tracker decides and acts  ──►  Home Assistant lets you see and control it
(dog, person…)         (moves the camera, alerts,          ("PTZ tracker" panel, buttons,
                        plays a speaker, sends              switches and automations)
                        WhatsApp with photo or clip)
```

* **Frigate** watches the video and says "there is a dog here, with this confidence (score)". Frigate is configured
  separately (which objects it detects, masks, recordings): that is **not** changed from this panel.
* **The tracker** receives those detections and, following each camera's configuration, **moves** it to follow the
  target, sends it back to its rest position (**HOME**) when there is nothing left, and raises **alerts** when
  something enters a **zone** (for example a dog on a table or counter).
* **Home Assistant** shows the state and lets you change everything: modes, calendar, targets, zones, alerts,
  backups and journal.

There is no artificial intelligence "thinking" along the way: the rules are fixed and always do the same with the
same input.

## 2. Where the panel is

1. Open Home Assistant (browser or phone app) with an **administrator** user.
2. In the left sidebar press **PTZ tracker** (CCTV camera icon). On a phone, open the ☰ menu to see the sidebar.
3. The panel opens in **Spanish** unless your Home Assistant language is English. The **English / Español** button at
   the top switches it; the choice is remembered in that browser.

At the top you always see whether the tracker is **online**, the configuration revision and, if you have unsaved
changes, an orange **● N unsaved change(s)** badge.

## 3. Daily use

### Modes

Every camera is always in one mode. Change it in the **Overview** tab (**Mode** selector + **Apply**).

| Mode in the panel | Key | What it does |
| --- | --- | --- |
| **Normal** | `live` | Follows its targets, alerts sound, messages and clips are sent. |
| **Silent surveillance** | `silent` | **Exactly the same as Normal, without sound**: follows, alerts, sends messages, photos and clips; no speaker plays. |
| **Privacy** | `privacy` | The camera goes to its privacy pose (for example facing a wall) and follows nobody. |
| **Dry run (no moves)** | `dry_run` | Decides what it would do but never moves the motor. Used to test a new configuration. |
| **Off** | `off` | Never moves the camera, follows nobody. |
| **Back to configured** | `default` | Drops your manual change: the camera returns to its normal mode or to what the calendar says. |

What a camera follows (dog, person…) does **not** depend on the mode: it depends on its **targets** (section 4.2).

### Silence by hand or by calendar

* **By hand**: in **Overview**, button **Silent on**. It stays until you press **Silent off** (or choose another
  mode). Example: a visitor arrives and you do not want the speaker to talk.
* **By calendar**: **Calendar** tab → **Add window** → mode **Silent surveillance**, day **Mon**, from **09:00** to
  **12:00**. The panel summarises it as "Monday 09:00–12:00: Silent surveillance". Every Monday at 9:00 it goes
  silent and at 12:00 it comes back by itself.
* If you change the mode **by hand** while a window is active, your change wins **until the window ends**; then the
  camera goes back to its configured mode by itself. A manual change made before a window is forgotten when the
  window starts: the calendar rules.
* **Lock** a window (checkbox **Lock: refuse manual changes while this window is active**) when nobody must change
  it, e.g. silent surveillance while a cleaning visit is at home. While it is active the card in **Overview** shows
  **🔒 Locked until 12:00**, the mode selector and the silent button are disabled with the reason, and any manual
  change (Home Assistant, panel, MQTT) is refused. **Pause** still works, and a locked silent window never sounds,
  not even while paused.

### Moving the camera by hand (PTZ pad)

1. In **Overview** press **Move camera** on the camera's card (or open the **Camera** tab).
2. Use the arrows ▲ ▼ ◀ ▶ (they are the directions of the **image**), **⌂** to go HOME, or pick a **waypoint** /
   type a pose and press **Go**. **Step** changes how far each press moves.
3. Every move ends with a stop and never leaves the allowed area (geofence); if you ask for something outside it,
   the camera stops at the edge.
4. While the camera moves, the panel shows the progress in words: "Returning to HOME… step 3/6 (~25 s)", and the
   state says **Manual control** / **Returning to HOME** (the pose refreshes on every step). A long walk to HOME takes
   time: each motor step lasts several seconds.
5. **You can press another button while it moves**: your new command **replaces** the running one (the camera
   finishes the step it is taking and goes on with the new one). The panel says so: "The camera was still moving; your
   command replaced the previous one". **Stop** cancels the running move.
6. After a manual move, automatic tracking **waits a few minutes** (3 by default; every press extends the wait) so
   it does not take the view away from you. **Resume automatic** ends the wait now.

If the buttons are grey, the panel says why (also on hover): the camera is in **Privacy**, **Dry run**, **Off** or
**paused**. If you switch to **Privacy** while the camera is walking (patrol, return to HOME or your own command),
privacy wins: it stops at the next step and goes to its privacy pose (after a command of yours, once the manual wait ends
or you press **Resume automatic**).

### HOME and privacy pose (no coordinates to type)

The **HOME and privacy** tab gathers, per camera, every place where the camera parks:

* **Normal HOME**: where it rests in **Normal** and **Silent surveillance**.
* **HOME "name"**: one row per `schedule` entry (for example another position at night). When the entry has no HOME of
  its own, the row says it uses the normal HOME.
* **Privacy pose**: where it looks in **Privacy**.

Each row shows the saved pose, whether it is the camera's own or inherited, which mode uses it, which one is **in use
now** and where the camera is at this moment. To change a pose:

1. Move the camera where you want it (**Move camera**).
2. Go back to **HOME and privacy** and press **Use the current pose** on the row you want to change.
3. The tracker checks the change and the panel asks, naming the camera and the row: "Save the current pose as "Privacy
   pose" of cam1?", with the old and the new value. **Save** creates a backup and applies it; **Cancel** (or leaving the
   tab) changes nothing.

**Go to** moves the camera to that pose with manual control and the same rules as the pad: it respects the geofence and
does not work in Privacy, Dry run, Off or while paused (the panel says why).

When the geofence or the schedules are **inherited**, saving a HOME copies that whole setting to the camera, and the panel
says so first: from then on, changes to the inherited value no longer reach it.

**Without a privacy pose**, turning **Privacy** on makes the camera stop following but does **not move it**: it keeps
looking where it was. The panel warns about it in **Overview** and in this tab.

While the camera goes to HOME or to its privacy pose by itself, the panel says where it is going and about how many steps
are left. If you have just moved it by hand, Privacy **waits for manual control to end** before going to its pose: press
**Go now** to skip the wait.

### Pause

**Pause** (in **Overview**) stops every automatic move of that camera until you press **Resume**. A pause you set is
never removed by itself. Sometimes the tracker pauses itself for safety (when it reads an impossible position): the
card says "paused (automatic (pose safety))" and it retries on its own.

## 4. The tabs, step by step

### 4.1 Overview

One card per camera: mode (and whether it was changed by hand), state (following, searching, patrolling,
resting…), pose, current picture, active calendar window, manual control, pause and **what it follows**. Below,
what each mode means.

When the mode set by hand is not the configured one (or the calendar's), the card says so, for example "Mode changed by
hand: it is in Normal; the configured one is Privacy", with a **Back to Privacy** button.

### 4.2 Targets (what each camera follows)

On top, in large type, the summary: **"This camera follows: dog (priority 0, score ≥ 0.40), person (priority 5,
score ≥ 0.55)"**. If something is not followed you see "Not followed: cat".

* **Protocols**: ready-made packages of targets (`pets`, `people`, etc.). The first ticked one is the base.
  Following **people** also needs **Allow following people on this camera** (explicit consent).
* **The targets table** has one row per target the protocols bring:
  * **Follow: Yes / No** — "No" disables that target **on this camera only**. *Example*: the pets protocol includes
    "cat"; if there are no cats at home you can set it to No (leaving it on Yes is harmless if Frigate does not
    detect cats: it simply never shows up).
  * **Priority**: when the camera sees several targets at once it follows the **highest number**. Example: dog 0,
    person 5 → with both in view it follows the person.
  * **Min score**: how sure Frigate must be (0 to 1). Higher = fewer false alarms, but the target may be lost at
    night.
  * Values in **grey** are **inherited** (from the protocol or the site). When you type one, the row is marked
    **adjusted here**.
  * **Remove adjustment** deletes what you changed in that row and returns it to the inherited values.
  * "**Frigate does not detect this label on this camera; it has no effect**" means that target can never arrive
    because Frigate does not look for it on that camera (change that in Frigate, not here).
* **Add target/adjustment**: pick a label from the list (from other protocols, what Frigate detects on that camera or
  other known labels) or type it, and press **Add**. If it comes from another protocol the panel tells you it will
  enable that protocol.

**Site defaults vs per camera**: what you set in **Site defaults** applies to **every** camera; what you set on one
camera (**Camera** or **Targets** tab) applies only to it and wins over the site value.

### 4.3 Calendar

Each window is a card with its sentence in words ("Monday 09:00–12:00: Silent surveillance"):

1. **Add window**.
2. Choose the **Mode**, **From** and **To** ("to" is not included; it may wrap midnight, e.g. 22:00–06:00).
3. Tap the **days** (or the **Mon–Fri**, **Weekend**, **Every day** shortcuts). No day selected = every day (the
   panel says so).
4. **Note (optional, just for you)**: a reminder such as "cleaning". It changes nothing and is shown next to the
   window's sentence. **More options** holds specific dates.
5. **Lock** (optional): refuse manual mode changes while the window is active; the sentence then ends in "(locked)".
6. Anything wrong (missing time, equal times, invalid date) shows in red next to the field, and **Review** is disabled
   saying why.
7. Save with the bar at the bottom (section 5): **Review** → **Save**.

### 4.4 Camera

The manual control pad (section 3) and, below it, the camera's settings: the **essential** ones first (mode, allow
moving, privacy pose, back to HOME after…, min score, manual control) and the rest collapsed under **Advanced
options**. Each setting shows its value, where it comes from (own, site, protocol or built-in) and what it returns to
when you press **Remove adjustment**. **Search setting…** searches all of them (advanced included). Type the value and
press **Apply** (if the format is wrong the error shows under the field). **Site defaults** and **Alert settings** use the same
essential / advanced split.

### 4.5 Zones and recognised people

A **zone** is an area of one camera (for example a counter or a door): when an object stays there for the set time,
an **alert** plays / is sent.

**Seeing the zones.** Each zone is a card with one full sentence, for example: "entrance: if an unknown person
(score ≥ 0.75) stays 3 s anywhere in the image, “restricted_area” plays; known people: ann, bob → “welcome”; hybrid".
Each card has **Edit** and **Delete** (asks for confirmation).

**Creating a zone.** The big **＋ New zone** button (on top, apart from the cards) opens a 5-step wizard: 1) name and
camera, 2) what to detect (tap the labels) and the minimum confidence, 3) how many seconds inside before the alert,
4) which alert plays, 5) schedule (optional) and where: **Whole image** or **A specific area** (drawn afterwards).
Each step validates what you type. When done, the zone is in your draft: review and save with the bottom bar.

**Editing a zone.** The **essential** fields come first (what it detects, min score, how long, which alert, schedule,
recognised people, welcome, exemption scope); each shows its **inherited** value (template, zone defaults or
built-in) and **Remove adjustment** to go back to it. On top, **"Result:"** updates the sentence while you type. The
rest (anchor, margins, repeats, etc.) is collapsed under **Advanced options**.

**Where it watches (PTZ cameras).** Zones of a moving camera are stored in **motor coordinates** (pan/tilt), not
pixels: they stay on the same real spot whatever the camera does, and they can be anywhere in its range of movement,
not only in the current view.
* **Pan (horizontal)** and **Tilt (vertical)** are each a **[min, max]** range in absolute motor units (e.g. pan
  86, 95 and tilt -3.5, 39). They are not "angle, elevation" of one point.
* The easy way: **drag on the camera picture** to draw the rectangle; the panel converts it to pan/tilt with that
  camera's **calibration** and its current pose. The saved zone is drawn in blue when the current view covers it. When
  it is outside the view the panel says so and offers **Go to this zone** (moves the camera to its centre; only when
  you press).
* The **map of the range of movement** shows everything the camera can reach: green = tracking area, red =
  forbidden, blue = the zone, dashed = current view, dot = current pose.
* Without a **calibration** drawing is disabled (the number of motor units one image spans is unknown): choose **Whole
  image** or type the range. The calibration is measured once with the camera paused (pose sweep + computation; see
  [zone-alerts.md](zone-alerts.md), section 1) and pasted in **Advanced options for every zone → Calibration**.

**Whole image (fixed cameras or large zones).** Leave pan/tilt empty: the zone is the whole view and needs no
calibration. Optionally, **Only inside these Frigate zones**: names of zones you drew in Frigate (`frigate_zones`);
the object only counts while Frigate reports it inside one of them.

* **Recognised people** (`exclude_sub_labels`): names Frigate recognises by face; they never fire the alarm and may
  get a **welcome**.
* **Exemption scope** (`exempt_scope`), while someone recognised is present:
  * **zone**: the whole zone stays quiet; one greeting per zone.
  * **hybrid**: the whole zone stays quiet, but greets **every** recognised person once.
  * **person**: only the recognised person is exempt; a stranger fires the alarm even with someone recognised on
    screen. It is the strictest: **ask for a test against past events first**, because if a household member's face
    is not recognised at that moment, the alarm sounds for them.

### 4.6 Alert settings (speaker, WhatsApp and clip)

Each alert has: **which speakers** it plays on, **schedule** ("from 10:00 to 22:00 (outside it there is no
sound and no message)" or "always"), whether it sends a **message** (WhatsApp with photo and identity) and a video
**clip**, and the gap between alerts. In **Silent surveillance** the speaker stays quiet but the message and the clip
are still sent (checkbox "In silent mode, alerts still send their message").

The list shows one plain sentence per alert (for example "Plays on cam1, only from 22:00 to 06:00, sends no message,
no video clip and waits 30 s before repeating."). Tap an alert to open it; the editor follows the order in which you
would think about it:

1. **What plays**, 2. **Where it plays**, 3. **When**, 4. **Phone message**, 5. **Video clip**, then **Advanced options**
   and **How to test this alert**. The sentence at the top of the editor updates as you change things, and says which
   zones trigger the alert.

* **Where it plays**: one checkbox per configured speaker. A speaker that is no longer configured stays visible with a
  note so nothing disappears silently. **Back to inherited** removes the alert's own list.
* **When**: choose *Same as all alerts*, *Always* or *Only during these hours*. Each hour window has **From** and **To**
  time pickers and a **Remove** button; **Add time window** adds another. If "To" is earlier than "From" the window
  crosses midnight (it says so). Outside the windows the alert neither plays nor sends a message. The gap between
  alerts is right below; empty = inherited (shown in grey).
* **How to test**: there is no test button yet. The alert plays when a zone that uses it detects something; walk in
  front of that camera and look in **Technical log** for `alert_played` (it played) or `alert_skipped` (it did not,
  with the reason: schedule or gap).

Inside the editor you will also find:

* **Steps (sounds and voice)**: see *Sounds: catalogue, melody and preview* below.
* **Message with photo** and **Video clip**: choose *Inherit* (use "Values for all alerts"), *Off for this alert* or
  *Adjust here*; an empty field uses the inherited or factory value, shown in grey. **Back to inherited** removes the
  adjustment.
* **Names to greet**: which name the voice says for each identity registered in Frigate.
* **Speaker formats** (bottom of the tab): **Add speaker** with the camera name and a starting format (Opus 48 kHz, or
  the Xiaomi MISS 16 kHz one). A speaker that an alert still uses cannot be removed; the button says which alerts.

Every field is a control that matches what it holds: **numbers** show their unit, minimum and maximum and, when left
empty, the value they inherit ("Empty = uses 60 s (factory value)"); a value outside the range is refused with a
message; **who receives the message** is a list of checkboxes; the speaker **codec** is a choice (opus / pcma), the
**sample rates** and the go2rtc **input template** are lists (*Another name…* only if yours is not listed); the voice
text and the **note** are text boxes that show an example and count characters. The only single-line text fields left
are: the new alert's name, the message **title**, the word shown when nobody is recognised, the identity → spoken
name pairs and a custom template name; each shows an example and says what is valid. **Values for all alerts** (near
the bottom) uses the same controls: speakers, hours, gap, maximum length, message and clip.

#### Sounds: catalogue, melody and preview

Inside **1. What plays**:

* **Add a sound** lists the six types with a plain description and how it sounds: *Beeps* ("4 short beeps at 1200 Hz"),
  *Siren*, *Tone*, *Melody*, *Pause* and *Voice* (read by the voice server). **＋ Add** puts it at the end; **▶ Hear**
  plays an example. **Ready-made sounds** (*Short alert*, *Siren*, *Little bell*, *Notice with voice*) insert
  pre-filled steps that are valid as they are; change any value afterwards.
* Each step card shows its estimated length, **▶ Hear** for that step, its fields (unit and range), and the
  up / down / remove buttons. A **meter** compares the total with the space available (`max_seconds` minus the silence
  at the start and the end); if the sound is longer, a note says the end will be cut with a fade-out and where to raise
  the limit. The voice counts at about 14 characters per second (an estimate).
* **Melody**: pick each note by name (C4 = middle C … B6) and tap its length (0.1 / 0.2 / 0.4 / 0.8 s); **▶ Hear**
  plays one note; *Rest* leaves a gap. *Advanced: notes as JSON* shows the raw list.
* In a *Voice* step write `{name}` where the recognised person's name goes and fill **Text when there is no name**
  (`text_anon`). The text box shows the character count and estimated seconds.
* **Hear the whole alert** plays every step in order. The preview is made by **your browser** (WebAudio), starts only
  when you tap, and is **approximate**: the real speaker sounds thinner, some cameras play at 8 kHz and cannot
  reproduce high pitches (tick *Simulate a small speaker* to hear a low-passed version), and its volume is set by the
  camera. In this whole-alert preview the voice is a silence of its estimated length (the browser does not make it): use
  **🔊 Try this voice** in a *Voice* step to hear it (below).
* **Try this voice** (Voice step, and **Try the text without a name** when `text_anon` is set) asks Home Assistant to
  say the text with the voice server in `tts` of `alerts.json` (Wyoming `host:port` or an `http` URL; the same one the
  alert player uses) and plays the result in your browser, **only when you tap**. `{name}` is read as “Maria” in the test.
  It is capped (300 characters, 12 s of audio, about one test every 2 s and 8 per minute); a repeat of the same text is
  answered from the panel without asking again. If Home Assistant cannot reach the voice server (for example it is only
  reachable from the tracker's network) the card says so as information; nothing is broken or saved. It uses the **saved**
  `tts` setting, not an unsaved edit. The test does not play on the camera: the real speaker may sound different (some
  cameras play at 8 kHz; tick *Simulate a small speaker* to apply the same low-pass to the voice).
  There is still no button that plays on the real speaker.
* **Insert example** adds three example steps; **Restore default** removes them all.

Anything that stays JSON (zone calibration, camera structures, the *Advanced JSON* tab) has a **Format and allowed
values** section: the keys, their type, unit and default, an example, and live validation that names the key that is
wrong. Nothing is saved until you press **Review** and then **Save**.

### 4.7 Backups

Every save makes an automatic backup. The list shows the **date**, **which file** (tracking and zones, or alerts) and
the **origin** ("saved from the panel" or other). **Restore** asks for confirmation and backs up the current
configuration first, so you can always go back.

### 4.8 Technical log

For detailed checks (the everyday view is **History**, section 4.10). What happened, in sentences: "Alert “dog_on_counter” played · zone counter · dog 0.62", "Silent mode on", "Manual
move “left”: ok". Filter by **kind** (alerts or tracker decisions), **camera**, **event**, **since** (date and time)
and **max rows**, then press **Load**. Newest first; "details" shows the full data.

### 4.9 Advanced JSON

For technicians: the whole file. If you do not know what it is, you do not need it. Under the title there is the list of
keys each file accepts, and while you type the panel points at JSON errors (with the line), unknown keys and values out
of range.

### 4.10 History (who it was, photo and clip)

The second tab. It answers "who was it and what happened?" without opening WhatsApp or Frigate.

* **One card per incident**, not per row: if the same person set off the same alert three times in a row you see one
  card with "Sounded 3 times". The same person in two different alerts (an alarm and a greeting, say) gives two
  cards, and each detail links to the other ("Also: …").
* Each card shows the **thumbnail**, **who it was**, **what and where** ("Person · Restricted zone"), the **time**
  (grouped by day: Today, Yesterday…), whether it **sounded** or was silent, whether the **message was sent** and the
  **clip state**.
* **Who it was**, always in words:
  * "✓ Name · very high / high / medium confidence": the system recognised that person (registered in Frigate).
  * "? Maybe Name · not confirmed": looks like them but did not reach the threshold to greet them by name; the alert
    treated the person as unknown.
  * "⚠ Unknown": a person who does not match anybody registered.
  * Dogs and other objects get no such label: they just say "Dog".
* **Clip state**: "Preparing clip…" (takes a few minutes: the alert waits for Frigate to record the moment),
  "Processing clip…", "Clip ready · 0:20", "Clip could not be created" (e.g. Frigate had no recording of that
  moment), "Clip not available" (it never came; maybe a restart), "Clip no longer available" (Frigate deleted it,
  retention) or "No clip" (that alert keeps no clips). It updates by itself.
* **Tap a card** for the detail: large photo with the box, who it was (with the percentage), **Play clip** (the video
  is only downloaded when you tap), **Download photo / clip**, "What happened" (detected, sounded, message, clip) and,
  folded, the technical details. On a phone the detail fills the screen: **‹ Back** or the phone's back button return
  to the list. **‹ Previous / Next ›** move to the neighbouring alert. On a computer list and detail sit side by side.
* Without a clip, **Play the event recording** shows the recording Frigate kept of that person (may be longer or
  different from the alarm clip).
* **Filters**: range (Today, Yesterday, 7 days, 30 days or dates), camera, alert, person, **Unknown people only** and
  **Show the ones that did not sound** (outside their hours; dimmed, off by default). "Clear filters" removes them.
  **Show older alerts** loads more.
* **New alerts**: the list is checked every 10 s. At the top, a new one appears highlighted; while you read further
  down or look at a detail, "1 new alert · Show" appears and nothing moves under your finger.
* **Blur photos until tapped** (in Filters): off by default; saved on that device only.
* **Privacy**: only Home Assistant administrators see the History. Photos and clips go through Home Assistant with
  links that expire after 5 minutes; Frigate is never exposed. If Frigate already deleted the photo or clip
  (retention) the panel says so instead of failing.
* **Video you hear but do not see**: the cameras record H.265 (HEVC). The Home Assistant app on iPhone and most
  Android phones play it; some desktop browsers do not. The panel says so and you can download the clip.

## 5. How changes are saved

The **save bar** is always at the bottom (phones included). It says where you are and, when a button is grey,
**why** (on the button and in text).

1. **No changes**: nothing to save.
2. Make your changes in any tab. **Nothing is applied yet**: the bar says **"● N unsaved changes"** and lists them in
   words. **Save** is grey with the reason "Press “Review” first".
3. Press **Review**. The tracker checks everything **without applying it** ("Checking with the tracker…") and tells
   you the effect on each camera. **Informational notes** (e.g. a camera follows people by explicit consent) show in
   blue under "Informational notes (they do not block saving)": they are not errors.
4. If the tracker rejects something, the error shows in red **next to the field or card** that caused it and in the
   bar. Fix it and **Review** again. Changing anything after a review needs a new review.
5. Press **Save** ("Saving…"). Then you see **"Saved · backup <file> · applied without a restart"**. If a camera was
   in the middle of a move, the note says it applies when the move ends.
6. (Optional) after the review you can type a **reason**; it is kept in the journal next to the backup.
7. **Discard** throws your changes away (asks first).

If the tracker does not answer, the panel says so ("The tracker did not answer in 30 s") instead of waiting forever.

**If the configuration changed elsewhere** (another tab, another person or the config service) while you had unsaved
changes, the panel neither overwrites nor loses them: it shows a notice with the new version and offers:
* "Your changes are already in the current version: nothing to save" → **OK**;
* **Re-apply my changes on the new version** (then Review and Save) or **Discard my draft**.
Without pending changes it simply loads the new version and says so.

Switching tabs keeps your changes. If you go elsewhere in Home Assistant and come back, the panel restores them. If
you try to close the page with pending changes, the browser asks first.

Saved changes **persist** across restarts of Home Assistant, the tracker or the cameras, because they live in the
tracker's configuration (Home Assistant only shows it). A mode chosen by hand also persists; manual control (the pad)
does not: after a restart the camera returns to its mode.

Everything that belongs to **Frigate** (objects it detects, masks, its zones, recordings) is changed in Frigate.

## 6. Troubleshooting

| What you see | What it means | What to do |
| --- | --- | --- |
| Entities **unavailable** or "tracker offline" | The tracker or the MQTT broker is not running | Check that the tracker service and MQTT are up; everything comes back by itself |
| "Config service unavailable" | The tracker has not published its configuration | **Retry**; Overview, modes and pause still work |
| Pad buttons grey / "refused" | The camera is in Privacy, Dry run, Off or paused | Switch to Normal or Silent surveillance, or resume |
| "The configuration changed elsewhere" | Someone, another tab or the service saved before you | Choose **OK** (your changes are already in), **Re-apply my changes** or **Discard my draft** |
| **Save** is grey | **Review** is missing, something changed after the review, a field is red or the service is read-only | The bar says the exact reason; hover the button |
| "The tracker rejected the change" | A value is not valid | Read the red message next to the field, fix it and **Review** again |
| "The tracker did not answer in 30 s" | The tracker or MQTT did not reply | Check the tracker is online and try again |
| Cannot draw a zone | The camera has no calibration, or no pose has been read yet | Use **Whole image** or type the range; to calibrate see section 4.5 |
| A camera does not follow someone | The target is on **Follow: No**, its min score is high, Frigate does not detect it on that camera, or the camera is paused / in privacy | Check the **Targets** summary and the card in **Overview** |
| Still silent after the window | The mode was changed by hand outside any window (a change made inside a window ends with it) | Choose **Back to configured** |
| "locked calendar window (until HH:MM)" when changing the mode | The active window is locked | Wait for the window to end, or untick **Lock** in **Calendar** and save; **Pause** still works |

## 7. Glossary

* **Tracker**: the program that decides how to move each camera and when to alert.
* **Target**: what a camera follows (dog, person…). Comes from the **protocols** and is tuned per camera.
* **Protocol**: a tested package of targets and values (`pets`, `people`…).
* **Adjustment**: a value you changed on a camera; **Remove adjustment** returns to the inherited one.
* **Inherited**: the value that comes from the protocol or the site defaults (shown in grey).
* **Priority**: who is followed first when several are in view (highest number wins).
* **Score**: Frigate's confidence in a detection (0 to 1).
* **HOME**: the rest position the camera returns to.
* **Geofence**: the area the camera is allowed to look at.
* **Zone**: a fixed area that raises an alert.
* **Recognised person**: someone Frigate recognises by face (never fires the alarm).
* **Backup**: automatic copy of the configuration before every change.
* **Review (dry run)**: checking a change without applying it.
