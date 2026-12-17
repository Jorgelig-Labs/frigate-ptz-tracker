# Arquitectura del tracker PTZ

Descripción genérica del servicio `tracker/` (ptz-tracker v3). Los valores numéricos son **ejemplos**; mide los
tuyos con `tools/ptz_sweep.py` y `tools/map_camera.py` ([ptz-map.md](ptz-map.md)). Para adaptarlo a un proyecto
nuevo: [adapting.md](adapting.md).

## Flujo de datos

```
Frigate ──MQTT frigate/events (caja px + frame_time)──┐
        ──MQTT frigate/<cam>/<label> (conteos)────────┤
        ──API /api/events?in_progress=1 (respaldo)────┤
                                                      ▼
                                   ptz-tracker (contenedor, red host)
                                      │ decide: 1 comando por decisión
                                      ▼
                      backend PTZ  (xiaomi_miss | onvif | sim)
                      xiaomi_miss: go2rtc parcheado  POST /api/xiaomi/ptz (1 paso + stop)
                                                      GET  /api/xiaomi/motor (0x113 pose / 0x114 tope)
```

El lazo de control es **100 % determinista y local**: sin LLM ni visión propia. Las entradas son las cajas que
Frigate ya calcula, la pose del motor, la geocerca y reglas con umbrales en `tracker.json`. Solo stdlib de
Python. El mismo evento + la misma pose dan siempre la misma decisión, por eso el replay y los tests reproducen
el comportamiento exacto.

## Máquina de estados

```
            caja fresca de un objetivo
   ┌───────────────────────────────────────────────────────────┐
   ▼                                                           │
SEGUIR ──pierde la caja y el conteo es 0 (>3 s)──► BUSCAR ──────┤
 centra con zona muerta,   │  1-2 pasos hacia el borde por el que salió la última caja
 histéresis, adelanto por  │  (solo si la geocerca lo permite)
 velocidad, 1-2 pasos      ▼
                        PATRULLA ── waypoints, `patrol_dwell` s cada uno ──┤ (si ve un objetivo → SEGUIR)
                           │ terminó (o hay persona y pasaron home_after s)
                           ▼
                         HOME ── camina hasta `geofence.home` y se estaciona ──┘
```

* **SEGUIR**: zona muerta (`deadzone_x/y`), histéresis de reversa, `cooldown`, `settle`, `max_moves_per_min` y un
  `stop` explícito tras cada comando; adelanto por velocidad de la caja (`lead_s`); 2 pasos seguidos si el
  objetivo está lejos del centro (`double_step_x`); confirmación también por caja en reposo.
* **BUSCAR**: hasta `side_max_steps` pasos hacia el borde que tocaba la última caja. Si la geocerca lo bloquea,
  se salta.
* **PATRULLA**: recorre `waypoints` (el más cercano primero), cada paso validado por la geocerca, con
  `patrol_dwell` s en cada punto; máximo `patrol_max_steps` por patrulla y una cada `patrol_min_interval` s. Un
  episodio solo empieza tras varias detecciones sostenidas. Con una persona a la vista no se busca ni se
  patrulla.
* **HOME**: tras `home_after` s sin objetivo vuelve por un camino planificado paso a paso y re-planificado con
  cada pose leída. Si HOME cae en zona prohibida el arranque lo reporta (`config_issue`).

### Búsqueda y seguimiento v4 (todo opt-in; los valores por defecto reproducen v3)

* **`exit_hints`** (por cámara): lista `{edge: top|bottom|left|right|any, from: {angle:[a0,a1], elevation:[e0,e1]}?,
  waypoint?: nombre, hold?: true, steps?: n, after?: home|patrol, dwell_s?: s}`. Cuando se pierde un objetivo cuya
  última caja tocaba ese borde y la pose actual cae en `from`, se va **de inmediato** al waypoint (en pasos y con
  geocerca) o, con `hold`, se da `steps` (≤1) medio paso hacia el borde y se **espera** `hint_dwell_s` (150 s por
  defecto) antes de volver a HOME. Solo si hubo objetivo hace menos de `hint_recent_s` (300 s) y no más de una vez
  cada `hint_min_interval`. Sin hint aplicable: BUSCAR normal, pero la patrulla prioriza el waypoint más cercano a
  la zona de la última detección.
* **`tilt_edge_scale`** (<1): un paso de tilt hacia un borde que la caja toca se acorta (p. ej. 0.5) para no pasarse.
  `side_max_steps: 1` limita BUSCAR a un paso antes de hint/patrulla.
* **HOME verificado**: `home_tol_pan/tilt` (por defecto step/2 = comportamiento v3). Con una tolerancia menor,
  `home_reached` solo se declara dentro de la tolerancia y, si no, se corrige con pasos mínimos (hasta el límite del rango).
* **Revalidación sin mover**: `probe_quiet_s` (nada de probes con actividad reciente), `probe_min_interval` y
  `probe_parked_s` (parado en HOME se relee muy de vez en cuando; los movimientos externos se oyen pasivamente).
* **`outside_track`**: `off` (v3) | `recover` (camina paso a paso a la caja `track` más cercana sin *entrar* en zona
  prohibida) | `pause` (alerta `pose_outside_track` y la cámara se pausa). Si `recover` no tiene ruta, alerta y pausa.
* **Métricas**: cada episodio de pérdida escribe `search_episode` en `decisions.jsonl` (borde de salida, hint usado,
  `dt_found`, pasos, pasos de tilt inútiles) y `data/hint_learning.json` cuenta (borde, zona) → dónde se reencontró
  (solo informativo: **no** se autoaplica). `tools/episode_report.py` resume la efectividad;
  `tools/replay/closed_loop.py` compara dos versiones del tracker con una cámara simulada sobre un log real.

## Geocerca

Unidades del motor (p. ej. 0–101, **no** grados). Cajas `{angle:[a0,a1], elevation:[e0,e1]}` de tres tipos:

| Tipo | Significado |
|---|---|
| `track` | donde se puede seguir un objetivo |
| `transit` | corredor solo para acercarse a `track` (p. ej. HOME → zona de seguimiento) |
| `forbidden` | nunca se entra (privacidad, mecánica); si la cámara ya está dentro, solo se permite salir |

Cada caja puede llevar `labels` (p. ej. vehículos solo en la zona de la calle). Un comando solo se manda si la
pose **destino** estimada (pose + 1 paso + margen + incertidumbre) cae en `track`, o en `transit` acercándose.
La geocerca puede venir de un mapa (`from_map` → `ptz_map/recommendations.json`, generado con
`tools/map_camera.py`) y/o de cajas explícitas en `tracker.json`. Prueba exhaustiva en rejilla y fuzz en los
tests: ningún comando permitido cae en zona prohibida.

## Pose

* Cada comando abre un listener de la pose del motor y compara con la esperada (`pose_mismatch`).
* Una pose *asumida* o *guardada* nunca sirve para mover en `live`: primero se lee (sonda neta cero).
* Hilo pasivo por cámara live: una pose no comandada → `external_move`, se adopta la real y se vuelve a HOME.
  Repetidos sin que nadie mande → alerta `self_motion_suspected` (la cámara tiene seguimiento propio).

## Backends

| Backend | Uso | Estado |
|---|---|---|
| `xiaomi_miss` | Xiaomi vía go2rtc parcheado (MISS 0x112/0x113/0x114) | probado en hardware (c301, 046a01) |
| `onvif` | cámaras genéricas V380/V360 Pro (ContinuousMove+Stop / RelativeMove, `GetStatus`) | **sin probar** en hardware |
| `sim` | simulador sin motor para tests y desarrollo | tests |

## Modos, pausa y kill switch

| Modo | Efecto |
|---|---|
| `off` | no decide ni mueve |
| `dry_run` | decide y registra (`would_execute`), **nunca manda comandos** |
| `live` | manda comandos; solo si la cámara tiene `allow_live: true` (si no, se rechaza: `mode_refused`) |
| `privacy` | camina una vez a `privacy_pose` (p. ej. apuntando a una pared) y se queda: sin seguir, buscar, patrullar ni revalidar. Requiere `allow_live: true` (si no, equivale a `off`); sin `privacy_pose` no se mueve. Al volver a `live`/`silent` la cámara camina de nuevo a HOME. Un HOME a un paso o menos de `privacy_pose` genera un aviso (`config_issues`, validación del servicio de config) |

| Acción | Cómo |
|---|---|
| Pausar todo al instante | `touch <sitio>/data/PAUSE` (se revisa en cada decisión y antes de cada comando) |
| Pausar una cámara | `touch <sitio>/data/PAUSE.<cam>` |
| Reanudar | `rm <sitio>/data/PAUSE` (o `PAUSE.<cam>`) |
| Cambiar modo | `docker exec <contenedor> python /app/ptz_tracker.py set --camera <cam> --mode off\|dry_run\|live\|privacy\|default` |
| Estado | `... ptz_tracker.py status` · `... ptz_tracker.py check` (valida la config) |
| MQTT | publicar `off\|dry_run\|live\|privacy\|default` en `<prefix>/<cam>/set`; estado retenido en `<prefix>/<cam>/state`; alertas en `<prefix>/<cam>/alert`; `<prefix>/tracker/status` = online/offline |

| Ir a una pose con nombre | `docker exec <contenedor> python3 /app/ptz_goto.py <cam> list` · `... <cam> home` · `... <cam> <waypoint> --keep-pause` |

`ptz_goto.py` mueve en lazo cerrado (pasos acortados al final, lee la pose tras cada paso, `stop` al terminar) y pausa
la cámara mientras se mueve; con `--keep-pause` la deja ahí hasta `rm data/PAUSE.<cam>`. Nombres: `home`,
`privacidad` (`privacy_pose`), `home_<perfil>` del horario y cada waypoint. Algunos motores solo se detienen en
ciertas elevaciones: si una pose configurada nunca se alcanza, muévela a mano con la app y guarda la pose leída.

`PAUSE` gana sobre todo. El modo pedido se guarda en `data/state.json` y sobrevive reinicios.

## Privacidad de personas

`person_policy: privacy` (por defecto): nunca se sigue a una persona y una persona congela búsqueda y patrulla
(solo se permite estacionarse en HOME). `follow` es opt-in explícito (`allow_person_tracking: true`) y avisa en
cada arranque.

## Despliegue

El tracker se despliega **separado** del stack de Frigate (`compose.tracker.yaml`):

```
<sitio>/
  compose.yaml     (= compose.tracker.yaml del repo)
  .env             600: MQTT_*, FRIGATE_* (respaldo), GO2RTC_API, TRACKER_SRC, PTZ_MAP_DIR
  tracker.json     600: config real del sitio
  data/            decisions.jsonl (rotación), state.json, PAUSE*
```

Contenedor con `network_mode: host` (go2rtc escucha solo en `127.0.0.1:1984`), ~0 % CPU, <100 MB. `docker compose
up -d --build` reconstruye y **corre los tests** en el build. Apagar el contenedor no mueve nada.

## Logs y replay

`data/decisions.jsonl`: una línea por decisión/evento (`camera`, `mode`, `pose`, `pose_source`, `event`,
`decision{action,direction,reason,dest,blocked,target}`, `moved`, `would_execute`, `result`). Resumen:
`python3 tools/petcam_log.py data/decisions.jsonl --since-min 60 --tail 20`.

* `ptz_tracker.py export` vuelca eventos históricos de Frigate; `ptz_tracker.py replay` simula qué habría hecho
  (`view_shift_*` son estimaciones).
* `tracker/fixture_replay.py` + `tools/replay/build_replay_fixture.py`: replay de no-regresión sobre un log
  anonimizado (fixture en `tracker/tests/fixtures/`); el perfil `pets` debe reproducir las decisiones de v2.

## Pruebas

```bash
cd tracker  && python3 -m unittest discover -s tests     # también corre en el docker build
cd notifier && python3 -m unittest discover -s tests
cd tools    && python3 -m unittest discover -s tests
python3 scripts/secret_scan.py                           # antes de cada commit
```

## Limitaciones generales

* Paso grande y variable (pan ≈ 14°, tilt 8–19 u en c301): el encuadre es grueso.
* Latencia ~3.5 s por comando + `settle` + `cooldown`: sirve para objetivos que deambulan o descansan, no para
  uno que corre.
* El respaldo por API usa el usuario admin de Frigate; la clave vive solo en `.env` (600).
* Sin relevo remoto: el cliente MISS solo hace *LAN search*; una cámara en otra red requiere VPN/subnet router.

### Flujo de puerta v5 (opt-in; sin `door_waypoint` = v4)

Para una cámara cuyo encuadre interior tiene una **puerta** (waypoint `door_waypoint`) hacia un sector exterior A
(`terrace_waypoint`, pose con `pan <= terrace_max_pan`):

* **Salida por puerta** (borde virtual `door`): última caja tocando/centrada en el borde inferior, o en la parte baja
  del encuadre (`door_lower_frac`) bajando más rápido que `door_vy_min`. Un hint `{edge: "door", flow: "door"}`
  recorre `puerta` (`door_dwell_s`) → `terraza` (`terrace_dwell_s`, 150 s) → `puerta` (≥ `door_return_wait_s`, 60 s) → HOME.
  `door_tilt`/`terrace_tilt` fijan la elevación de esos waypoints (bajar es necesario para ver puerta/piso; son
  **provisionales** hasta medirlos; un paso de tilt es `step_tilt`, así que en la práctica solo hay poses a esa rejilla).
* **Perdido en A** (borde virtual `a`, hint `{edge: "a", flow: "a"}`): si salió por el borde que mira a la puerta
  vuelve a la puerta y espera ≥ 60 s antes de HOME; si no, mira A `terrace_dwell_s` y luego la puerta.
  Si el objetivo reaparece en cualquier momento: SEGUIR normal (pasos dentro de la geocerca; entrada A→interior igual).
* **`view_aliases`** `[{names: [waypoint|"home", ...], keep: waypoint|null}]`: sectores que enfocan lo mismo; la
  patrulla no visita los redundantes (con `keep: null` los cubre HOME / la vista de seguimiento).
* **`unseen_hold_s`**: pasado ese tiempo sin detecciones tras una pérdida, la cámara se queda en HOME (mirando la
  puerta) en vez de patrullar en bucle (incluye rondas de censo) hasta que haya una detección.
* **Métricas**: `search_episode` añade `flow`, `vedge`, `door_found`, `terrace_found`, `hold_unseen`;
  `tools/episode_report.py` los resume.

## Day/night profiles (`schedule`)

A camera can switch HOME and geofence by clock time. Each entry has `name`, `from`/`to` (`HH:MM`, may wrap midnight),
an optional `home: [pan, tilt]` and an optional `geofence` (`"off"` = whole range trackable, or a normal geofence block;
omitted = the base geofence). On a profile change the camera walks to the new HOME without waiting for `home_after`.

```json
"schedule": [
  {"name": "day",   "from": "08:00", "to": "22:00", "home": [46, 1]},
  {"name": "night", "from": "22:00", "to": "08:00", "home": [1, 55], "geofence": "off"}
]
```
