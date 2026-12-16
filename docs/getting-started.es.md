# Primeros pasos: de cero a tu primera cámara con seguimiento

**[English](getting-started.md) | Español**

Esta guía te lleva de un host vacío a una cámara PTZ que sigue lo que Frigate detecta, administrada desde el panel
de Home Assistant. Calcula una hora. Todo arranca en `dry_run`: la cámara no se mueve hasta que lo permitas.

> **Beta.** 0.4.0 es una beta comunitaria. Lee primero [hardware soportado y limitaciones](supported-hardware.es.md).

## 0. Qué necesitas

| Pieza | Versión / notas |
| --- | --- |
| Host Linux con Docker + Compose v2 | amd64 o arm64 (la imagen del tracker se publica para ambas) |
| Una cámara PTZ | probada: Xiaomi (protocolo MISS local vía el go2rtc parcheado). ONVIF: experimental |
| Frigate | probado con 0.18 (`ghcr.io/blakeblackshear/frigate`) |
| Broker MQTT | p. ej. Mosquitto; Frigate, el tracker y Home Assistant deben usar el **mismo** broker |
| Home Assistant | 2024.7 o más nuevo, con la integración MQTT configurada y [HACS](https://hacs.xyz) instalado |

Nombra cada cámara igual en todas partes (stream de go2rtc, cámara de Frigate, `tracker.json`). Aquí usamos `cam1`.

## 1. Frigate y go2rtc

Las **cámaras Xiaomi** necesitan el go2rtc parcheado de este repositorio (PTZ local + arreglos de audio):

```bash
git clone https://github.com/Jorgelig-Labs/frigate-ptz-tracker.git && cd frigate-ptz-tracker
cp .env.example .env                                  # sesión Xiaomi y cámaras (nunca subas .env)
cp config/go2rtc.example.yaml config/go2rtc.yaml
cp config/frigate.example.yml config/config.yml       # nombres de cámara = los de go2rtc.yaml
docker compose build go2rtc
docker compose up -d                                  # go2rtc + Frigate
```

Detalles de la sesión Xiaomi y modelos: [hardware/xiaomi.md](hardware/xiaomi.md). Revisa el stream en
`http://127.0.0.1:1984` y que `curl -X POST 'http://127.0.0.1:1984/api/xiaomi/ptz?src=cam1&dir=left&ms=200'` mueva
un poco la cámara.

Las **cámaras ONVIF** (experimental) pueden usar tu Frigate existente y go2rtc normal; ver
[hardware/generic-onvif.md](hardware/generic-onvif.md) y `config/tracker.onvif.example.json`.

Frigate debe detectar los labels que quieres seguir (`objects.track`, p. ej. `dog`, `cat`) y publicar en MQTT
(sección `mqtt:`). No actives el `autotracking` propio de Frigate en una cámara que maneje este tracker.

## 2. MQTT

Un solo broker para todos. En el `config.yml` de Frigate:

```yaml
mqtt:
  enabled: true
  host: host.docker.internal  # broker en el host de Docker (compose.yaml lo mapea); o su hostname
  user: "{FRIGATE_MQTT_USER}"
  password: "{FRIGATE_MQTT_PASSWORD}"
```

El tracker lee `MQTT_HOST`, `MQTT_PORT`, `MQTT_USER`, `MQTT_PASS` de su `.env`. La integración MQTT de Home
Assistant debe apuntar al mismo broker. Comprueba con `mosquitto_sub -t 'frigate/#' -v` que llegan eventos.

## 3. El contenedor del tracker

El tracker corre junto a Frigate (puede vivir en su propio directorio):

```bash
mkdir -p ~/ptz-site/config ~/ptz-site/data && cd ~/ptz-site
cp <repo>/compose.tracker.yaml compose.yaml
cp <repo>/.env.example .env && chmod 600 .env           # al menos MQTT_* y FRIGATE_API
cp <repo>/config/tracker.example.json config/tracker.json
```

Edita `config/tracker.json`:

* deja un bloque de cámara, `"name": "cam1"`, `"mode": "dry_run"`, `"allow_live": false`;
* elige `profile` (`pets`, `vehicles`, `wildlife`, `packages`; `people` es opt-in) y `ptz_backend`;
* `"topic_prefix": "ptz"` y `"config_service": {"enabled": true, "allow_write": true}` para que el panel de Home
  Assistant pueda editar la configuración.

Arráncalo con la imagen publicada (`ghcr.io/jorgelig-labs/frigate-ptz-tracker`, ver `TRACKER_IMAGE`):

```bash
docker compose up -d
docker exec petcam-tracker python /app/ptz_tracker.py check --config /config/tracker.json
docker exec petcam-tracker python /app/ptz_tracker.py status
docker logs --since 2m petcam-tracker                   # sin Traceback / ValueError
```

Para construir desde el código: `TRACKER_IMAGE=local/frigate-ptz-tracker:dev TRACKER_SRC=<repo>/tracker docker
compose up -d --build` (el build corre los tests unitarios).

Freno de emergencia en cualquier momento: `touch data/PAUSE` (todas las cámaras) o `touch data/PAUSE.cam1`.

## 4. Integración de Home Assistant (repositorio personalizado de HACS)

1. HACS → ⋮ → **Repositorios personalizados** → URL `https://github.com/Jorgelig-Labs/frigate-ptz-tracker`, tipo
   **Integración** → Añadir.
2. Abre **PTZ tracker** en HACS → **Descargar** (activa "mostrar versiones beta" si solo aparece una pre-release).
3. Reinicia Home Assistant.
4. Ajustes → Dispositivos y servicios → **Añadir integración** → **PTZ tracker**; escribe el prefijo de tópicos
   (`ptz`).

Instalación manual sin HACS: copia `custom_components/ptz_tracker` a `<config de ha>/custom_components/` (o
descomprime ahí `ptz_tracker.zip` de una release) y reinicia.

Aparecen entidades por cámara (selector de modo, interruptor silencioso, pausa, estado, pose, botones PTZ).
Referencia: [home-assistant-integration.es.md](home-assistant-integration.es.md).

## 5. El panel

En la barra lateral aparece **PTZ tracker** (solo administradores). Pestañas: resumen, objetivos, calendario, cámara
(pad PTZ manual), zonas, alertas, respaldos, bitácora, historial. El uso diario, para dueños no técnicos, está en la
[guía de usuario](user-guide.es.md). Cada cambio pasa por Revisar → Guardar y deja un respaldo.

## 6. Calibración, geocerca y zonas

1. **Mapea la cámara** (tracker en pausa: `touch data/PAUSE.cam1`): `python3 tools/ptz_sweep.py cam1` para los
   límites y `python3 tools/map_camera.py cam1` para la calibración y una rejilla de fotos ([ptz-map.md](ptz-map.md)).
   Anota `step_pan` / `step_tilt` medidos en `tracker.json`.
2. **Geocerca**: `geofence.track` (dónde puede seguir), `forbidden` (privacidad / mecánica), `home` (pose de
   reposo). Verifícala con `ptz_tracker.py check`. Ver [adapting.md](adapting.md).
3. **Zonas y alertas** (opcional): zonas absolutas pan/tilt que se quedan en el mismo punto real aunque la cámara se
   mueva, calibradas por cámara ([zone-alerts.md](zone-alerts.md)); edítalas desde la pestaña Zonas del panel.
4. **Pasa a live, una cámara a la vez**: revisa `data/decisions.jsonl` en `dry_run`; cuando las decisiones se vean
   bien pon `allow_live: true` y `mode: live` (panel o `tracker.json`), borra el archivo PAUSE y vigílala.

## Siguientes pasos

* Modos, vigilancia silenciosa y calendarios: [modes.es.md](modes.es.md)
* Protocolos por capas (qué sigue cada cámara): [protocols.es.md](protocols.es.md)
* Todas las claves de configuración: [configuration.md](configuration.md)
* Problemas: [troubleshooting.md](troubleshooting.md) y los [issues](https://github.com/Jorgelig-Labs/frigate-ptz-tracker/issues)
