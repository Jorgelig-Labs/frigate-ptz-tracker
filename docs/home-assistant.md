# Home Assistant (esbozo)

El API de go2rtc escucha en `127.0.0.1:1984` del host del stack. Si Home
Assistant corre en otra maquina, **no** abras el puerto 1984 a la LAN sin un
proxy con autenticacion (los endpoints mueven motores y leen la nube Xiaomi).
Opciones: HA en el mismo host con `network_mode: host`, o un reverse proxy con
auth/IP allowlist delante de `/api/xiaomi/ptz`.

## rest_command

```yaml
# configuration.yaml
rest_command:
  petcam_ptz:
    url: "http://127.0.0.1:1984/api/xiaomi/ptz?src={{ cam }}&dir={{ dir }}&ms={{ ms | default(400) }}"
    method: POST
    timeout: 20
```

## Botones (dashboard)

```yaml
type: grid
columns: 3
cards:
  - type: button
    name: "◀"
    tap_action:
      action: perform-action
      perform_action: rest_command.petcam_ptz
      data: {cam: cam1, dir: left}
  - type: button
    name: "▲"
    tap_action:
      action: perform-action
      perform_action: rest_command.petcam_ptz
      data: {cam: cam1, dir: up}
  - type: button
    name: "▶"
    tap_action:
      action: perform-action
      perform_action: rest_command.petcam_ptz
      data: {cam: cam1, dir: right}
  - type: button
    name: "■ stop"
    tap_action:
      action: perform-action
      perform_action: rest_command.petcam_ptz
      data: {cam: cam1, dir: stop}
  - type: button
    name: "▼"
    tap_action:
      action: perform-action
      perform_action: rest_command.petcam_ptz
      data: {cam: cam1, dir: down}
```

## Tracker (MQTT)

El tracker publica (prefijo `topic_prefix`, por defecto `petcam`; instalaciones nuevas: `ptz`):
* `<prefix>/<cam>/state` (retenido): `mode`, `state` (SEGUIR/BUSCAR/PATRULLA/HOME), `pose`, `target_id`,
  `counts`, `home_blocked`, `config_issues`…
* `<prefix>/<cam>/alert`: `external_move`, `pose_mismatch`, `self_motion_suspected`, `home_blocked`,
  `config_issue`, `config_warning` (p. ej. camara que sigue personas por opt-in).
* `<prefix>/watchdog/<cam>`: alertas del watchdog de streams congelados (diagnostico y escalon).
* `<prefix>/tracker/status`: `online` / `offline` (LWT).
Control: publica `off` | `dry_run` | `live` | `privacy` | `silent` | `default` en `<prefix>/<cam>/set` (`live` y `silent`
se rechazan si la camara no tiene `allow_live: true`). Modos, estados y ventanas por calendario: [modes.es.md](modes.es.md).
Pausa por camara: `ON` | `OFF` en `<prefix>/<cam>/pause/set` (el estado trae `paused` y `pause_reason`). Leer,
validar, simular y escribir toda la configuracion (con respaldos y recarga sin reinicio), y consultar los diarios:
[config-service.es.md](config-service.es.md).

```yaml
mqtt:
  sensor:
    - name: "PTZ cam1 estado"
      state_topic: "petcam/cam1/state"
      value_template: "{{ value_json.state }}"
      json_attributes_topic: "petcam/cam1/state"
  select:
    - name: "PTZ cam1 modo"
      command_topic: "petcam/cam1/set"
      state_topic: "petcam/cam1/state"
      value_template: "{{ value_json.mode }}"
      options: ["off", "dry_run", "live", "privacy", "silent"]
automation:
  - alias: "Aviso stream congelado"
    trigger: {platform: mqtt, topic: "petcam/watchdog/#"}
    action:
      - service: notify.notify
        data: {message: "Camara {{ trigger.payload_json.camera }}: {{ trigger.payload_json.reasons }}"}
```

## Integracion Frigate (HACS) en Home Assistant en contenedor

Con Home Assistant en `network_mode: host` en el mismo equipo, configura la integracion con la API interna:

- URL: `http://127.0.0.1:5000` (el `compose.yaml` publica 5000 solo en loopback). No uses el nombre del
  contenedor ni la URL de ejemplo del add-on de HassOS: con red host no resuelven.
- Usuario y contrasena **vacios** y `validate_ssl` desactivado. La integracion solo hace login si ambos campos
  tienen valor, y el formulario vuelve a rellenar los del intento anterior.
- No uses el puerto 8971 (o un proxy delante) desde HA: el login de Frigate verifica un hash de contrasena que, con
  el equipo cargado, tarda mas que el timeout del cliente (~10 s). Sintoma: "Failed to connect" con credenciales
  correctas y `POST /api/login 499` en el log de nginx de Frigate.
- Evita la IP del bridge de Docker (`172.x`): cambia al recrear el contenedor.

## Ideas
- Script "estacionar" que llame varias veces a `petcam_ptz` hacia la pose HOME.
- Desactivar el tracker cuando haya alguien en casa: publicar `off` en `<prefix>/<cam>/set` (o `default` al
  salir), sin tocar contenedores.
- Alertas de la integracion Frigate (HACS, ver arriba) de los labels objetivo (con `sub_label` si usas identidad).
