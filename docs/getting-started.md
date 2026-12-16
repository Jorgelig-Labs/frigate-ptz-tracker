# Getting started: from zero to your first tracked camera

**English | [Español](getting-started.es.md)**

This guide takes you from an empty host to one PTZ camera that follows what Frigate detects, managed from the Home
Assistant panel. Plan about an hour. Everything starts in `dry_run`: the camera does not move until you allow it.

> **Beta.** 0.4.0 is a community beta. Read [supported hardware and limitations](supported-hardware.md) first.

## 0. What you need

| Piece | Version / notes |
| --- | --- |
| Linux host with Docker + Compose v2 | amd64 or arm64 (the tracker image is published for both) |
| A PTZ camera | tested: Xiaomi (local MISS protocol through the patched go2rtc). ONVIF: experimental |
| Frigate | tested with 0.18 (`ghcr.io/blakeblackshear/frigate`) |
| MQTT broker | e.g. Mosquitto; Frigate, the tracker and Home Assistant must use the **same** broker |
| Home Assistant | 2024.7 or newer, with the MQTT integration configured and [HACS](https://hacs.xyz) installed |

Name each camera the same everywhere (go2rtc stream, Frigate camera, `tracker.json`). This guide uses `cam1`.

## 1. Frigate and go2rtc

**Xiaomi cameras** need the patched go2rtc from this repository (local PTZ + audio fixes):

```bash
git clone https://github.com/Jorgelig-Labs/frigate-ptz-tracker.git && cd frigate-ptz-tracker
cp .env.example .env                                  # fill the Xiaomi session and camera values (never commit .env)
cp config/go2rtc.example.yaml config/go2rtc.yaml
cp config/frigate.example.yml config/config.yml       # camera names = the ones in go2rtc.yaml
docker compose build go2rtc
docker compose up -d                                  # go2rtc + Frigate
```

Details on the Xiaomi session and models: [hardware/xiaomi.md](hardware/xiaomi.md). Check the stream at
`http://127.0.0.1:1984` and that `curl -X POST 'http://127.0.0.1:1984/api/xiaomi/ptz?src=cam1&dir=left&ms=200'`
moves the camera a little.

**ONVIF cameras** (experimental) can use your existing Frigate and stock go2rtc; see
[hardware/generic-onvif.md](hardware/generic-onvif.md) and `config/tracker.onvif.example.json`.

Frigate must detect the labels you want to follow (`objects.track`, e.g. `dog`, `cat`) and publish to MQTT
(`mqtt:` section). Do not enable Frigate's own `autotracking` on a camera this tracker drives.

## 2. MQTT

Use one broker for everyone. In Frigate's `config.yml`:

```yaml
mqtt:
  enabled: true
  host: host.docker.internal  # broker on the Docker host (compose.yaml maps it); or its hostname
  user: "{FRIGATE_MQTT_USER}"
  password: "{FRIGATE_MQTT_PASSWORD}"
```

The tracker reads `MQTT_HOST`, `MQTT_PORT`, `MQTT_USER`, `MQTT_PASS` from its `.env`. Home Assistant's MQTT
integration must point at the same broker. Check with `mosquitto_sub -t 'frigate/#' -v` that events arrive.

## 3. The tracker container

The tracker runs next to Frigate (it can also live in its own directory):

```bash
mkdir -p ~/ptz-site/config ~/ptz-site/data && cd ~/ptz-site
cp <repo>/compose.tracker.yaml compose.yaml
cp <repo>/.env.example .env && chmod 600 .env           # MQTT_* and FRIGATE_API at least
cp <repo>/config/tracker.example.json config/tracker.json
```

Edit `config/tracker.json`:

* keep one camera block, `"name": "cam1"`, `"mode": "dry_run"`, `"allow_live": false`;
* choose `profile` (`pets`, `vehicles`, `wildlife`, `packages`; `people` is opt-in) and `ptz_backend`;
* `"topic_prefix": "ptz"` and `"config_service": {"enabled": true, "allow_write": true}` so the Home Assistant
  panel can edit the configuration.

Start it with the published image (`ghcr.io/jorgelig-labs/frigate-ptz-tracker`, see `TRACKER_IMAGE`):

```bash
docker compose up -d
docker exec petcam-tracker python /app/ptz_tracker.py check --config /config/tracker.json
docker exec petcam-tracker python /app/ptz_tracker.py status
docker logs --since 2m petcam-tracker                   # no Traceback / ValueError
```

To build from source instead: `TRACKER_IMAGE=local/frigate-ptz-tracker:dev TRACKER_SRC=<repo>/tracker docker
compose up -d --build` (the build runs the unit tests).

Kill switch at any time: `touch data/PAUSE` (all cameras) or `touch data/PAUSE.cam1`.

## 4. Home Assistant integration (HACS custom repository)

1. HACS → ⋮ → **Custom repositories** → URL `https://github.com/Jorgelig-Labs/frigate-ptz-tracker`, type
   **Integration** → Add.
2. Open **PTZ tracker** in HACS → **Download** (enable "show beta versions" if only a pre-release is listed).
3. Restart Home Assistant.
4. Settings → Devices & services → **Add integration** → **PTZ tracker**; enter the topic prefix (`ptz`).

Manual install instead of HACS: copy `custom_components/ptz_tracker` into `<ha config>/custom_components/` (or unzip
`ptz_tracker.zip` from a release there) and restart.

Entities appear per camera (mode select, silent switch, pause, state, pose, PTZ buttons). Reference:
[home-assistant-integration.md](home-assistant-integration.md).

## 5. The panel

An admin-only **PTZ tracker** entry appears in the sidebar. Tabs: overview, targets, calendar, camera (manual PTZ
pad), zones, alerts, backups, journal, history. Daily use is explained for non-technical owners in the
[user guide](user-guide.md). Every change goes through Review → Save and leaves a backup.

## 6. Calibration, geofence and zones

1. **Map the camera** (tracker paused: `touch data/PAUSE.cam1`): `python3 tools/ptz_sweep.py cam1` for the limits,
   then `python3 tools/map_camera.py cam1` for calibration and a photo grid ([ptz-map.md](ptz-map.md)). Write the
   measured `step_pan` / `step_tilt` in `tracker.json`.
2. **Geofence**: `geofence.track` (where it may follow), `forbidden` (privacy / mechanical), `home` (rest pose).
   Check it with `ptz_tracker.py check`. See [adapting.md](adapting.md).
3. **Zones and alerts** (optional): absolute pan/tilt zones that stay on the same real spot while the camera moves,
   calibrated per camera ([zone-alerts.md](zone-alerts.md)); edit them from the panel's Zones tab.
4. **Go live, one camera at a time**: watch `data/decisions.jsonl` in `dry_run`; when the decisions look right set
   `allow_live: true` and `mode: live` (panel or `tracker.json`), remove the PAUSE file, and keep an eye on it.

## Next steps

* Modes, silent surveillance and calendars: [modes.md](modes.md)
* Layered protocols (what each camera follows): [protocols.md](protocols.md)
* Every configuration key: [configuration.md](configuration.md)
* Problems: [troubleshooting.md](troubleshooting.md) and the [issue tracker](https://github.com/Jorgelig-Labs/frigate-ptz-tracker/issues)
