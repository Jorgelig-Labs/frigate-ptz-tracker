# frigate-ptz-tracker

[![CI](https://github.com/Jorgelig-Labs/frigate-ptz-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/Jorgelig-Labs/frigate-ptz-tracker/actions/workflows/ci.yml)
[![Docker image](https://github.com/Jorgelig-Labs/frigate-ptz-tracker/actions/workflows/docker.yml/badge.svg)](https://github.com/Jorgelig-Labs/frigate-ptz-tracker/pkgs/container/frigate-ptz-tracker)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**English | [Español](README.es.md)**

> **Community beta (0.4.0-beta).** Tested on Xiaomi PTZ cameras; ONVIF is experimental. See
> [supported hardware and limitations](docs/supported-hardware.md). Feedback and hardware reports are welcome.

## What it is

Automatic PTZ tracking for **Frigate**, managed from **Home Assistant**. Also a base **template** for projects that need to drive Xiaomi or generic Chinese PTZ cameras (V380 / V360 Pro /
ONVIF): local motor control, automatic tracking of whatever Frigate detects, and integration with
**Frigate** and **go2rtc**. It contains no data from any real site: adapt it with [docs/adapting.md](docs/adapting.md).

* Move PTZ motors locally (no cloud) on Xiaomi cameras through a patched go2rtc (MISS protocol).
* Deterministic tracker (no LLM) that follows the labels you configure (pets, vehicles, wildlife, packages;
  people only with explicit opt-in, **privacy by default**).
* Pluggable PTZ backends: `xiaomi_miss`, `onvif`, `sim`.
* Home Assistant integration (installable with HACS) with entities per camera and an admin panel: modes, calendar,
  targets, zones, alerts, manual PTZ, backups and an alert history.
* Optional notifier (validated clips) and a frozen-stream watchdog.

## Architecture

```
 Xiaomi camera ──CS2/UDP 32108 (MISS: video+audio+commands)──┐
                                                             ▼
                 patched go2rtc (PTZ + audio fixes, API 127.0.0.1:1984)
                  │  RTSP :8554                                  ▲ POST /api/xiaomi/ptz
                  ▼                                              │
              Frigate 0.18 ──MQTT frigate/events──► ptz-tracker ──► backend (xiaomi_miss | onvif | sim)
              (detector + local classifier)
```

* **go2rtc bridge**: v1.9.15 plus `patches/xiaomi-ptz.patch` / `xiaomi-audio-ts.patch`: PTZ endpoints (MISS cmds
  `0x112` move, `0x113` pose, `0x114` ack, `0x1001` push) and audio timestamp fix.
* **Tracker** (`tracker/`): deterministic state machine FOLLOW / SEARCH / PATROL / HOME (`SEGUIR / BUSCAR /
  PATRULLA / HOME` in logs) with a per-label geofence, modes `off | dry_run | live | privacy | silent` (silent
  surveillance: `live` with every speaker muted; protocols and alerts unchanged), calendar `mode_windows`, kill switch, JSONL
  log and replay. Layered configuration (site defaults, protocols per camera, `tools/effective_config.py`):
  [docs/protocols.md](docs/protocols.md). See [docs/modes.md](docs/modes.md) and the generated
  [configuration reference](docs/configuration.md). Runtime configuration over MQTT for a panel such as Home
  Assistant (validation, dry-run diff, optimistic lock, backups/restore, hot reload, pause, journal queries, manual
  PTZ clamped to the geofence with a temporary hold of automatic tracking): [docs/config-service.md](docs/config-service.md).
* **Notifier** (`notifier/`): validated clips (video/audio checks) and census mode; optional.
* **Classifier**: Frigate's local custom classification (`sub_label`) gives identity; no cloud.

## Quickstart

Step-by-step guide from zero to the first camera: **[docs/getting-started.md](docs/getting-started.md)**.

* **Tracker image**: `ghcr.io/jorgelig-labs/frigate-ptz-tracker` (amd64/arm64), see `compose.tracker.yaml`.
* **Home Assistant**: HACS → Custom repositories → `https://github.com/Jorgelig-Labs/frigate-ptz-tracker` (type Integration) → download **PTZ tracker** → restart →
  add the integration.

From source:

```bash
git clone https://github.com/Jorgelig-Labs/frigate-ptz-tracker.git && cd frigate-ptz-tracker
cp .env.example .env                                  # fill credentials and cameras (never commit .env)
cp config/go2rtc.example.yaml config/go2rtc.yaml
cp config/frigate.example.yml config/config.yml       # camera names = the ones in go2rtc.yaml
cp config/tracker.example.json config/tracker.json    # ONVIF: tracker.onvif.example.json
pip install ultralytics && yolo export model=yolo11n.pt format=onnx imgsz=320 && mv yolo11n.onnx detectors/

docker compose build go2rtc
docker compose up -d                       # go2rtc + frigate
docker compose --profile tracker up -d     # + tracker (starts in dry_run)

python3 -m unittest discover -s tracker/tests          # tests (also notifier/tests, tools/tests, tests/ha)
python3 scripts/secret_scan.py                          # before every commit
touch <site>/data/PAUSE                                 # kill switch
```

Then follow [docs/adapting.md](docs/adapting.md) to map your camera, define the geofence and pick a profile.

## Repository layout

```
compose.yaml / compose.tracker.yaml   go2rtc + frigate (+ tracker profile) / tracker alone
custom_components/ptz_tracker/        Home Assistant integration (HACS) + panel; tests in tests/ha/
config/                               *.example.* for go2rtc, frigate, tracker (xiaomi and onvif)
sites/example/                        sanitized example site (any other sites/* is gitignored)
go2rtc/  patches/                     patched go2rtc build
tracker/                              service, controller, geofence, backends, profiles/, tests/
notifier/                             clip notifier, census, validation, systemd units
tools/                                ptz_sweep, map_camera, ptz_check, identity/, replay/
scripts/                              secret_scan.py, install-hooks.sh
.github/                              CI, image build, release, issue/PR templates
docs/                                 documentation (below)
```

## Documentation

| Doc | Content |
|---|---|
| [docs/getting-started.md](docs/getting-started.md) | **zero → first camera**: Frigate, MQTT, tracker container, HA integration via HACS, panel, calibration/zones |
| [docs/supported-hardware.md](docs/supported-hardware.md) | supported-hardware matrix and known limitations |
| [docs/adapting.md](docs/adapting.md) | adapt the template to a new project + pre-publish checklist |
| [docs/architecture.md](docs/architecture.md) | state machine, geofence, backends, modes, kill switch, deployment |
| [docs/lessons.md](docs/lessons.md) | measured lessons and bugs |
| [docs/troubleshooting.md](docs/troubleshooting.md) | known issues and fixes |
| [docs/identity.md](docs/identity.md) | per-individual identity with Frigate classification |
| [docs/protocol.md](docs/protocol.md) | MISS/CS2 PTZ protocol and go2rtc endpoints |
| [docs/ptz-map.md](docs/ptz-map.md) | camera mapping tool |
| [docs/hardware/xiaomi.md](docs/hardware/xiaomi.md) · [docs/hardware/generic-onvif.md](docs/hardware/generic-onvif.md) | hardware notes |
| [docs/home-assistant.md](docs/home-assistant.md) · [docs/migration.md](docs/migration.md) · [docs/audio-fix.md](docs/audio-fix.md) | integration, migration from v2, audio fix |
| [docs/user-guide.md](docs/user-guide.md) · [docs/user-guide.es.md](docs/user-guide.es.md) | **user guide** for owners (non-technical): daily use of the Home Assistant panel, every tab step by step, saving, troubleshooting, glossary |
| [docs/home-assistant-integration.md](docs/home-assistant-integration.md) | Home Assistant custom integration `ptz_tracker`: entities per camera + admin panel for modes, calendar, protocols, overrides, zones, alerts, backups, journal; manual PTZ buttons/service/pad; coverage matrix |
| [docs/speaker.md](docs/speaker.md) | camera speaker (TTS, music, alerts) via go2rtc backchannel; 16 kHz Xiaomi fix |
| [docs/zone-alerts.md](docs/zone-alerts.md) | absolute pan/tilt zones (stable while the PTZ moves) -> MQTT zone hits -> sound alerts (beeps, TTS, siren); person zones with face identity (welcome / deterrence tiers, identity grace) and pet-overlap filtering |
| [docs/person-follow.md](docs/person-follow.md) | person following: face-seeking `aim: head`, per-target pacing (where the time between moves goes, `person_follow_bench.py`) and the [stationary filter](docs/design-stationary-filter.md) that ignores clothes on a line |

## Security and privacy

* The repo must contain **no data of any real site**: no names of rooms/people/pets, real poses or zones, IPs,
  phones, tokens, hostnames, captures. Site data goes in `sites/<site>/` (gitignored) or a separate private repo.
* `scripts/secret_scan.py` fails on tokens, device ids, private IPs, phones, home paths, e-mails, keys, literal
  secrets, media files and on every term in `private-terms.txt` (gitignored, one term per line, case-insensitive).
  `--staged` and `--diff <base>` modes; optional pre-commit hook: `sh scripts/install-hooks.sh`.
* go2rtc (1984) and Frigate internal API (5000) have no auth: bind them to `127.0.0.1`.
* People are never followed by default (`person_policy: privacy`); Frigate keeps clips only for target labels.
* Git history keeps whatever was committed: scrubbing files does not remove it from old commits.

## Status

Honest summary:

* **Tested on real hardware**: Xiaomi `mxiang.camera.c301` and `chuangmi.camera.046a01` (local PTZ, pose reading,
  geofence, search/patrol, `pets` profile) with Frigate 0.18 on CPU (OpenVINO).
* **Not tested on hardware**: ONVIF backend and V380 / V360 Pro cameras; profiles `vehicles`, `wildlife`,
  `packages`, `people` (dry_run first). The frozen-stream watchdog is validated only in dry_run.
* **No remote relay**: the MISS client only does LAN search; a camera on another network needs a VPN / subnet
  router on that site.
* Step size is coarse and variable and each command takes seconds: fine for slow targets, not fast ones.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) and [CHANGELOG.md](CHANGELOG.md).
Security issues: [SECURITY.md](SECURITY.md) (private vulnerability reporting).

## License

MIT for this repo's own code ([LICENSE](LICENSE)). The patch modifies [go2rtc](https://github.com/AlexxIT/go2rtc)
(© Alexey Khit, MIT) and is based on upstream PR #2531 and
[moguennouni/homebridge-xiaomi-go2rtc](https://github.com/moguennouni/homebridge-xiaomi-go2rtc); see
[NOTICE](NOTICE). Frigate is used unmodified under its own license.
