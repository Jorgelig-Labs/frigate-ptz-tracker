# Troubleshooting / issues conocidos

Estado: varios de estos problemas siguen en diagnostico. Se documentan con el
sintoma y la mitigacion recomendada.

## Video

### Perdida de frames HEVC (~15 de 20 fps)
- Sintoma: el stream nativo entrega ~15 fps cuando la camara anuncia 20.
- Hipotesis: la cola CS2 (`popBuf=100`) se comparte entre audio y video y se
  desborda en rafagas. En algunos modelos (c301) ~15 fps es la tasa nativa:
  deltas de 60/80 ms sin huecos en la secuencia MISS **no** son perdida.
- Mitigacion: mide con `ffprobe`/secuencia MISS antes de tocar nada; usa `fps: 5`
  para deteccion.

### `height not divisible by 2 (1280x725)`
- Causa: `ffmpeg:CAM#video=h264#width=1280` genera `scale=1280:-1`; una fuente
  848x480 produce altura impar y libx264 aborta.
- Solucion: da ambas dimensiones (`#width=1280#height=720`) o usa una altura par
  (`scale=1280:-2`).

### `Could not find ref with POC` / `Error constructing the frame RPS`
- Normalmente ruido de arrancar a mitad de GOP. Si persiste en un modelo, apunta
  Frigate al stream HEVC nativo (sin el salto `_h264`).

### subtype / resolucion
- En `mxiang.camera.c301`, `subtype=1` y `2` entregan 848x480; el 2K real
  (2304x1296) requiere `subtype=3`.

### Reproduccion iOS: error -12909
- Grabaciones HEVC con tag `hev1`. Activa `ffmpeg.apple_compatibility: true`
  (remux a `hvc1`) o graba el derivado H.264.

### Stream congelado
- Sintoma: la vista y la deteccion de UNA camara se quedan con el mismo frame
  (o gris/vacio), no aparecen eventos nuevos ni segmentos utiles; en go2rtc el productor Xiaomi **se
  reconecto solo** y recibe bytes, pero Frigate sigue sin frames buenos hasta reiniciarlo.
- Diagnostico rapido:
  - `docker exec <frigate> curl -s http://127.0.0.1:5000/api/stats` → `cameras.<cam>.camera_fps`,
    `process_fps`, `reconnects_last_hour`, `stalls_last_hour`.
  - `curl -s http://127.0.0.1:1984/api/streams` → `producers[].bytes_recv` creciendo = productor OK.
  - Dos `latest.jpg` de la camara con el mismo hash a 1-2 min = congelado (un sensor vivo siempre tiene ruido).
- Recuperacion escalonada (de mas barata a mas cara):
  1. Si el **productor** no recibe bytes: es la camara/go2rtc (red, sesion Xiaomi); go2rtc reintenta solo.
  2. Si el productor recibe pero Frigate no avanza (**consumidor**, el caso observado): apaga/enciende la
     camara en Frigate (`mosquitto_pub -t frigate/<cam>/enabled/set -m OFF` y luego `ON`; Frigate >= 0.16,
     por verificar en 0.18) para reiniciar su ffmpeg sin tocar las demas.
  3. Si sigue: reinicia Frigate (`POST http://127.0.0.1:5000/api/restart` o `docker restart`).
- Automatico: `tracker/stream_watchdog.py` (perfil `watchdog` de `compose.tracker.yaml`) hace esto por
  camara, empieza en `mode: dry_run` (solo alertas MQTT `<prefix>/watchdog/<cam>`) y solo actua con
  `mode: live`. Escalones configurables en `watchdog.stages` de `tracker.json`.

## Audio
- `preset-record-generic` (global) usa `-an`: todas las camaras quedan sin audio
  salvo override por camara con `preset-record-generic-audio-aac`.
- El Opus de `mxiang.camera.c301` posiblemente esta mal identificado (codec /
  sample rate); verifica con `ffprobe` un mp4 real en `storage/recordings/...`.

## PTZ
- **Posicion 0x113 inconsistente**: a veces llega en el campo `stop` (hex) del
  JSON de `/api/xiaomi/ptz`, y en c301 a veces viene vacia. Ver
  [protocol.md](protocol.md#issue-conocido-lectura-de-posicion-inconsistente).
- `409 no Xiaomi camera is playing on this stream`: nadie esta consumiendo el
  stream. Frigate debe estar leyendolo (o abre la vista en vivo).
- El motor sigue girando: algun cliente mando un comando crudo 0x112 sin stop.
  `curl -X POST "http://127.0.0.1:1984/api/xiaomi/ptz?src=CAM&dir=stop"`.
- Mueve **una camara a la vez** en herramientas de calibracion.
- El autotracker nativo de Frigate no aplica a Xiaomi (requiere ONVIF). Para camaras ONVIF genericas
  (V380/V360 Pro) ver [hardware/generic-onvif.md](hardware/generic-onvif.md): nativo vs `ptz_backend: onvif`.
- La camara se mueve sola: desactiva en Mi Home el seguimiento de movimiento y la posicion de sueno
  (alerta `self_motion_suspected`).
- `config_issue` / `config_warning` al arrancar: waypoint o HOME en zona prohibida, o camara que sigue
  personas por opt-in. `python3 tracker/ptz_tracker.py check --config tracker.json`.
- La mascota "no lleva" la camara a la calle aunque la calle sea `track`: es correcto si esa caja tiene
  `"labels": ["car", ...]` (geocerca por label). Razon en el log: `zona no permitida para 'dog'`.

## Host
- **GPU no requerida.** OpenVINO en CPU basta (referencia: i5-7300HQ, 3 camaras 1280x720 @5 fps + semantic
  search small). Un driver NVIDIA desalineado con el kernel no bloquea nada: no lo arregles antes de tiempo.
- Administracion remota con fail2ban: usa SSH `ControlMaster auto` + `ControlPersist 10m` y agrupa comandos;
  nada de bucles de `ssh` ni barridos de puertos (te banea a ti mismo).

## Red / arranque

### Frigate `Exited (255)` tras reiniciar el host
- `failed to bind host port 192.168.x.y:8971/tcp: cannot assign requested address`.
- Causa: publicar en una IP obtenida por DHCP; Docker arranca antes del lease.
- Solucion: `FRIGATE_BIND=0.0.0.0` + firewall LAN, o una unidad systemd
  `After=network-online.target` que ejecute `docker compose up -d`.
- Un contenedor cuya creacion de red fallo queda **sin red**: usa
  `docker compose up -d --force-recreate frigate` (no `docker start`).

### go2rtc en red bridge no conecta
- CS2/UDP 32108 no atraviesa el NAT de la red bridge: usa `network_mode: host`.

## Grabacion
- La estructura `recordings/<fecha>/<hora>` esta en **UTC**.
- `frigate.record.maintainer` no registra nada cuando funciona: verifica con la
  tabla `recordings` de `frigate.db`, no con los logs.

## Pose fuera de zona al arrancar

Síntoma: la cámara queda `HOME` sin moverse y `decisions.jsonl` muestra `pose` fuera de todas las cajas `track`.
Causa: alguien movió la cámara a mano, y la geocerca solo permite salir de una caja prohibida (ver lessons §18).
Arreglo: `touch data/PAUSE.<cam>`, colocar la cámara, leer la pose (`/api/xiaomi/motor`), guardar HOME y
ampliar `track` si hace falta, reiniciar solo el tracker y quitar el `PAUSE`.

## Borrado por label

Antes: copiar `frigate.db` (`cp /config/frigate.db /config/frigate.db.bak-<fecha>` dentro del contenedor).
`tools/frigate_purge_label.py --label person` cuenta; `--apply` borra eventos y grabaciones; `--events-only` deja
el video. Copiar el script dentro del contenedor y ejecutarlo con `docker exec` (el puerto 5000 es interno).
Los segmentos borrados no se recuperan; la copia de la base solo restaura los eventos.
