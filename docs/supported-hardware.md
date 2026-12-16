# Supported hardware and limitations

**English | [Español](supported-hardware.es.md)**

## Hardware matrix

| Camera / path | Backend (`ptz_backend`) | Status | What was verified |
| --- | --- | --- | --- |
| Xiaomi `chuangmi.camera.046a01` | `xiaomi_miss` via patched go2rtc (MISS over CS2/UDP, LAN) | **Tested** | local pan/tilt steps, pose read-back, geofence, follow/search/patrol, manual PTZ, privacy pose, speaker |
| Xiaomi `mxiang.camera.c301` | `xiaomi_miss` via patched go2rtc | **Tested** | same as above; tilt steps are coarse and variable (see [hardware/xiaomi.md](hardware/xiaomi.md)) |
| Other Xiaomi cameras with a local motor | `xiaomi_miss` | Untested | may work if the camera answers MISS cmd `0x112` / `0x113`; report your model |
| Generic ONVIF PTZ (V380 Pro / V360 Pro family…) | `onvif` (ContinuousMove + Stop pulses) | **Experimental** | unit-tested only, never on real hardware; see [hardware/generic-onvif.md](hardware/generic-onvif.md) and `config/tracker.onvif.example.json` |
| Any camera, no motor | `sim` | Test only | configuration rehearsal and replays |

Software tested together: Frigate 0.18 (CPU / OpenVINO detector), go2rtc 1.9.15 + this repo's patches, Home
Assistant 2026.12 (minimum declared: 2024.7), Mosquitto, Docker on amd64. The arm64 image is built in CI but has not
been run on real arm64 hardware yet.

If your ONVIF camera supports RelativeMove in FOV space and reports its position, Frigate's own autotracker is
probably the better choice; this tracker targets cameras that cannot do that.

## Known limitations

* **Admin-only panel.** The Home Assistant sidebar panel and its media view (`/api/ptz_tracker/media/…`) require an
  admin user. Non-admin users get the entities only.
* **H.265 clips in desktop browsers.** Frigate exports keep the camera codec. HEVC clips in the History tab play
  with audio but no picture in most desktop browsers (Chrome/Firefox on Linux/Windows); Safari and the HA mobile
  apps usually play them. The panel shows a note.
* **Languages.** The panel and docs are in English and Spanish only (the panel follows the Home Assistant language;
  anything other than English shows Spanish).
* **No per-animal identity from Frigate alone.** Frigate reports `dog`/`cat`; naming individuals needs Frigate's
  custom classification ([identity.md](identity.md)).
* **Coarse, slow motors.** Xiaomi steps are ~4 pan units and 8–19 tilt units, and each command takes seconds: fine
  for pets and slow targets, not for fast ones.
* **LAN only for Xiaomi.** The MISS client does a LAN search; a camera on another network needs a VPN or subnet
  route.
* **No auth on go2rtc / Frigate internal APIs.** Bind ports 1984 and 5000 to `127.0.0.1`.
* **Beta.** Configuration keys may still change before 1.0; read the [CHANGELOG](../CHANGELOG.md) before upgrading.
