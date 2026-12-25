# frigate-ptz-tracker

[![CI](https://github.com/Jorgelig-Labs/frigate-ptz-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/Jorgelig-Labs/frigate-ptz-tracker/actions/workflows/ci.yml)
[![Docker image](https://github.com/Jorgelig-Labs/frigate-ptz-tracker/actions/workflows/docker.yml/badge.svg)](https://github.com/Jorgelig-Labs/frigate-ptz-tracker/pkgs/container/frigate-ptz-tracker)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**[English](README.md) | Español**

> **Beta comunitaria (0.4.0-beta).** Probado en cámaras PTZ Xiaomi; ONVIF es experimental. Ver
> [hardware soportado y limitaciones](docs/supported-hardware.es.md). Se agradecen comentarios y reportes de hardware.

## Qué es

Seguimiento PTZ automático para **Frigate**, administrado desde **Home Assistant**. También es una **plantilla** base para proyectos que necesiten manejar cámaras Xiaomi o chinas genéricas con PTZ (V380 / V360
Pro / ONVIF): control local del motor, seguimiento automático de lo que detecte Frigate e integración con
**Frigate** y **go2rtc**. No contiene datos de ningún sitio real: adáptala con [docs/adapting.md](docs/adapting.md).

* Mueve motores PTZ en local (sin nube) en cámaras Xiaomi con un go2rtc parcheado (protocolo MISS).
* Tracker determinista (sin LLM) que sigue los labels que configures (mascotas, vehículos, fauna, paquetes;
  personas solo con opt-in explícito, **privacidad por defecto**).
* Backends PTZ enchufables: `xiaomi_miss`, `onvif`, `sim`.
* Integración de Home Assistant (instalable con HACS) con entidades por cámara y un panel de administración: modos,
  calendario, objetivos, zonas, alertas, PTZ manual, respaldos e historial de alertas.
* Notifier opcional (clips validados) y watchdog de streams congelados.

## Arquitectura

```
 Cámara Xiaomi ──CS2/UDP 32108 (MISS: video+audio+comandos)──┐
                                                             ▼
                 go2rtc parcheado (PTZ + fix de audio, API 127.0.0.1:1984)
                  │  RTSP :8554                                  ▲ POST /api/xiaomi/ptz
                  ▼                                              │
              Frigate 0.18 ──MQTT frigate/events──► ptz-tracker ──► backend (xiaomi_miss | onvif | sim)
              (detector + clasificador local)
```

* **Bridge go2rtc**: v1.9.15 más `patches/xiaomi-ptz.patch` / `xiaomi-audio-ts.patch`: endpoints PTZ (cmds MISS
  `0x112` mover, `0x113` pose, `0x114` ack, `0x1001` push) y fix de timestamps de audio.
* **Tracker** (`tracker/`): máquina de estados determinista SEGUIR / BUSCAR / PATRULLA / HOME con geocerca por
  label, modos `off | dry_run | live | privacy | silent` (vigilancia silenciosa: `live` con todas las bocinas mudas;
  protocolos y alertas sin cambios), `mode_windows` por calendario, kill switch, log JSONL y replay. Configuración en capas (valores del sitio, protocolos por cámara,
  `tools/effective_config.py`): [docs/protocols.es.md](docs/protocols.es.md). Ver
  [docs/modes.es.md](docs/modes.es.md) y la [referencia de configuración](docs/configuration.md) generada del código.
  Configuración en caliente por MQTT para un panel como Home Assistant (validación, diff simulado, bloqueo
  optimista, respaldos/restauración, recarga sin reinicio, pausa, consultas al diario, PTZ manual ajustado a la
  geocerca con retención temporal del seguimiento automático): [docs/config-service.es.md](docs/config-service.es.md).
* **Notifier** (`notifier/`): clips validados (video/audio) y modo censo; opcional.
* **Clasificador**: la clasificación personalizada local de Frigate (`sub_label`) da la identidad; sin nube.

## Quickstart

Guía paso a paso de cero a la primera cámara: **[docs/getting-started.es.md](docs/getting-started.es.md)**.

* **Imagen del tracker**: `ghcr.io/jorgelig-labs/frigate-ptz-tracker` (amd64/arm64), ver `compose.tracker.yaml`.
* **Home Assistant**: HACS → Repositorios personalizados → `https://github.com/Jorgelig-Labs/frigate-ptz-tracker` (tipo Integración) → descarga **PTZ tracker** →
  reinicia → añade la integración.

Desde el código:

```bash
git clone https://github.com/Jorgelig-Labs/frigate-ptz-tracker.git && cd frigate-ptz-tracker
cp .env.example .env                                  # rellena credenciales y cámaras (nunca subas .env)
cp config/go2rtc.example.yaml config/go2rtc.yaml
cp config/frigate.example.yml config/config.yml       # nombres de cámara = los de go2rtc.yaml
cp config/tracker.example.json config/tracker.json    # ONVIF: tracker.onvif.example.json
pip install ultralytics && yolo export model=yolo11n.pt format=onnx imgsz=320 && mv yolo11n.onnx detectors/

docker compose build go2rtc
docker compose up -d                       # go2rtc + frigate
docker compose --profile tracker up -d     # + tracker (arranca en dry_run)

python3 -m unittest discover -s tracker/tests          # tests (también notifier/tests, tools/tests, tests/ha)
python3 scripts/secret_scan.py                          # antes de cada commit
touch <sitio>/data/PAUSE                                # kill switch
```

Después sigue [docs/adapting.md](docs/adapting.md) para mapear tu cámara, definir la geocerca y elegir perfil.

## Estructura

```
compose.yaml / compose.tracker.yaml   go2rtc + frigate (+ perfil tracker) / tracker solo
custom_components/ptz_tracker/        integración de Home Assistant (HACS) + panel; tests en tests/ha/
config/                               *.example.* de go2rtc, frigate, tracker (xiaomi y onvif)
sites/example/                        sitio de ejemplo sanitizado (cualquier otro sites/* está ignorado)
go2rtc/  patches/                     build de go2rtc parcheado
tracker/                              servicio, controller, geocerca, backends, profiles/, tests/
notifier/                             notifier de clips, censo, validación, unidades systemd
tools/                                ptz_sweep, map_camera, ptz_check, identity/, replay/
scripts/                              secret_scan.py, install-hooks.sh
.github/                              CI, build de imagen, release, plantillas de issues/PR
docs/                                 documentación (abajo)
```

## Documentación

| Doc | Contenido |
|---|---|
| [docs/getting-started.es.md](docs/getting-started.es.md) | **de cero a la primera cámara**: Frigate, MQTT, contenedor del tracker, integración de HA vía HACS, panel, calibración/zonas |
| [docs/supported-hardware.es.md](docs/supported-hardware.es.md) | matriz de hardware soportado y limitaciones conocidas |
| [docs/adapting.md](docs/adapting.md) | adaptar la plantilla a un proyecto nuevo + checklist antes de publicar |
| [docs/architecture.md](docs/architecture.md) | máquina de estados, geocerca, backends, modos, kill switch, despliegue |
| [docs/lessons.md](docs/lessons.md) | lecciones medidas y bugs |
| [docs/troubleshooting.md](docs/troubleshooting.md) | problemas conocidos y soluciones |
| [docs/identity.md](docs/identity.md) | identidad por individuo con la clasificación de Frigate |
| [docs/protocol.md](docs/protocol.md) | protocolo PTZ MISS/CS2 y endpoints de go2rtc |
| [docs/ptz-map.md](docs/ptz-map.md) | herramienta de mapeo de cámara |
| [docs/hardware/xiaomi.md](docs/hardware/xiaomi.md) · [docs/hardware/generic-onvif.md](docs/hardware/generic-onvif.md) | notas de hardware |
| [docs/home-assistant.md](docs/home-assistant.md) · [docs/migration.md](docs/migration.md) · [docs/audio-fix.md](docs/audio-fix.md) | integración, migración desde v2, fix de audio |
| [docs/user-guide.es.md](docs/user-guide.es.md) · [docs/user-guide.md](docs/user-guide.md) | **guía de uso** para el dueño (no técnica): uso diario del panel en Home Assistant, cada pestaña paso a paso, cómo se guarda, problemas comunes, glosario |
| [docs/home-assistant-integration.es.md](docs/home-assistant-integration.es.md) | integración personalizada de Home Assistant `ptz_tracker`: entidades por cámara + panel de administración para modos, calendario, protocolos, ajustes por cámara, zonas, alertas, respaldos y diario; botones/servicio/pad de PTZ manual; matriz de cobertura |
| [docs/speaker.md](docs/speaker.md) | bocina de la cámara (TTS, música, alertas) vía backchannel de go2rtc; fix Xiaomi 16 kHz |
| [docs/zone-alerts.md](docs/zone-alerts.md) | zonas absolutas paneo/inclinación (estables aunque la PTZ se mueva) -> MQTT -> alertas sonoras (pitidos, TTS, sirena); zonas de personas con identidad facial (niveles bienvenida / disuasión, espera de identidad) y filtro por solapamiento con mascotas |
| [docs/person-follow.md](docs/person-follow.md) | seguimiento de personas (en inglés): encuadre de cara `aim: head`, ritmo por objetivo (dónde se va el tiempo entre movimientos, `person_follow_bench.py`) y el [filtro de objetos estáticos](docs/design-stationary-filter.md) que ignora ropa tendida |

## Seguridad y privacidad

* El repo **no debe contener datos de ningún sitio real**: ni nombres de habitaciones/personas/mascotas, ni poses
  o zonas reales, IPs, teléfonos, tokens, hostnames o capturas. Los datos del sitio van en `sites/<sitio>/`
  (ignorado) o en un repo privado aparte.
* `scripts/secret_scan.py` falla con tokens, device ids, IPs privadas, teléfonos, rutas de usuario, correos,
  llaves, secretos literales, archivos de media y cada término de `private-terms.txt` (ignorado por git, un
  término por línea, sin distinguir mayúsculas). Modos `--staged` y `--diff <base>`; hook pre-commit opcional:
  `sh scripts/install-hooks.sh`.
* go2rtc (1984) y la API interna de Frigate (5000) no tienen autenticación: átalos a `127.0.0.1`.
* Por defecto nunca se sigue a personas (`person_policy: privacy`); Frigate solo retiene clips de los labels objetivo.
* El historial de git conserva lo ya commiteado: limpiar archivos no lo borra de commits viejos.

## Estado

Resumen honesto:

* **Probado en hardware real**: Xiaomi `mxiang.camera.c301` y `chuangmi.camera.046a01` (PTZ local, lectura de
  pose, geocerca, búsqueda/patrulla, perfil `pets`) con Frigate 0.18 en CPU (OpenVINO).
* **Sin probar en hardware**: backend ONVIF y cámaras V380 / V360 Pro; perfiles `vehicles`, `wildlife`,
  `packages`, `people` (primero dry_run). El watchdog de streams congelados solo está validado en dry_run.
* **Sin relevo remoto**: el cliente MISS solo hace *LAN search*; una cámara en otra red requiere VPN / subnet
  router en ese sitio.
* El paso es grueso y variable y cada comando tarda segundos: sirve para objetivos lentos, no rápidos.

## Contribuir

Ver [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) y [CHANGELOG.md](CHANGELOG.md).
Problemas de seguridad: [SECURITY.md](SECURITY.md) (reporte privado de vulnerabilidades).

## Licencia

MIT para el código propio de este repo ([LICENSE](LICENSE)). El parche modifica
[go2rtc](https://github.com/AlexxIT/go2rtc) (© Alexey Khit, MIT) y se basa en el PR upstream #2531 y en
[moguennouni/homebridge-xiaomi-go2rtc](https://github.com/moguennouni/homebridge-xiaomi-go2rtc); ver
[NOTICE](NOTICE). Frigate se usa sin modificar bajo su propia licencia.
