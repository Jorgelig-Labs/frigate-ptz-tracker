# Servicio de configuración (configuración en caliente por MQTT)

El tracker puede exponer toda su configuración (`tracker.json` + `alerts.json`) por MQTT para que un panel, por
ejemplo una integración de Home Assistant, la lea, valide un cambio, vea su efecto, lo escriba con respaldo y lo
aplique **sin reiniciar** nada. Todo es determinista: la validación es el mismo código que el tracker y el
reproductor de alertas ejecutan al arrancar, no hay LLM ni modelo de visión en ningún punto, y una recarga nunca
mueve una cámara.

Versión en inglés: [config-service.md](config-service.md).

## Activarlo

```json
"config_service": {"enabled": true, "allow_write": true}
```

| Clave | Default | Significado |
| --- | --- | --- |
| `enabled` | `false` | responde `<tp>/config/*` y `<tp>/journal/get`; publica `<tp>/config/current` |
| `allow_write` | `false` | además acepta escrituras reales (`config/set` sin `dry_run`, `config/restore`) |

Con `enabled: false` el tracker publica retenido `{"enabled": false}` en `<tp>/config/current` (así también borra
una configuración publicada antes) y responde con error a cada petición. Los comandos de pausa y modo
(`<tp>/<cam>/pause/set`, `<tp>/<cam>/set`) funcionan siempre, igual que el topic `set` existente.

`<tp>` es `topic_prefix` (default `petcam`). Los nombres de cámara `config`, `journal` y `tracker` están reservados.

## Despliegue: montar el directorio de configuración

Una escritura reemplaza el archivo de forma atómica (archivo temporal + `os.replace`) y guarda los respaldos a su
lado. Un bind mount de Docker de **un solo archivo** sigue apuntando al inodo viejo tras `os.replace`, así que el
contenedor no vería el archivo nuevo. Monta el **directorio** (ver `compose.tracker.yaml`):

```yaml
petcam-tracker:
  environment: {TRACKER_CONFIG: /config/tracker.json, ALERTS_CONFIG: /config/alerts.json}
  volumes: ["./config:/config"]          # lectura-escritura: el tracker escribe y guarda ahí los respaldos
alert-player:
  environment: {ALERTS_CONFIG: /config/alerts.json}
  volumes: ["./config:/config:ro"]       # solo lectura: solo recarga
```

En ese directorio deja solo `tracker.json`, `alerts.json` y sus respaldos (nunca `.env`). Con un montaje de solo
lectura el servicio sigue publicando la configuración y respondiendo simulaciones; las escrituras fallan con un
error claro.

## Topics

| Topic | Dirección | Payload |
| --- | --- | --- |
| `<tp>/config/current` | tracker → panel, **retenido** | configuración actual (abajo); se publica al arrancar, tras cada escritura y con `<tp>/config/get` |
| `<tp>/config/get` | panel → tracker | cualquier cosa (se ignora); re-publica `config/current` |
| `<tp>/config/set` | panel → tracker | `{"req", "base_rev", "tracker"?, "alerts"?, "dry_run"?, "reason"?}` |
| `<tp>/config/restore` | panel → tracker | `{"req", "name", "base_rev"?, "dry_run"?}` |
| `<tp>/config/result` | tracker → panel | `{"req", "ok", "errors", "warnings", "diff", "rev", ...}` |
| `<tp>/config/reload` | tracker → reproductor de alertas | `{"rev", "files", "ts"}` tras cada escritura |
| `<tp>/journal/get` | panel → tracker | `{"req", "kind": "alerts"\|"decisions", "camera"?, "event"?, "since"?, "until"?, "limit"?}` |
| `<tp>/journal/result` | tracker → panel | `{"req", "ok", "kind", "items": [...]}` |
| `<tp>/<cam>/pause/set` | panel → tracker | `ON` \| `OFF` |
| `<tp>/<cam>/ptz/set` | panel → tracker | PTZ manual: `{"action", "step"?, "pose"?, "waypoint"?, "req"?}` o texto `left`, `right 4`, `goto 40,20`, `waypoint door`, `home`, `stop`, `resume` |
| `<tp>/<cam>/ptz/result` | tracker → panel | `{"req", "camera", "action", "ok", "reason", "pose", "before"?, "target"?, "clamped"?, "steps"?, "manual_until"}` |
| `<tp>/<cam>/state` | tracker → panel, retenido | el estado existente más `paused`, `pause_reason` y los campos de PTZ manual (abajo) |

### `config/current`

```json
{"enabled": true, "allow_write": true,
 "rev": "<sha256 de los bytes de tracker.json + NUL + alerts.json>", "loaded_rev": "<rev que corre el tracker>",
 "tracker": {...}, "alerts": {...},              // como en disco, secretos ocultos
 "effective": {"<cam>": {...}},                  // salida de tools/effective_config.py, por cámara
 "errors": [], "warnings": [],                   // validación de los archivos en disco
 "schema": {"tracker": {...}, "camera": {...}, "target": {...}, "mode_window": {...}, "layers": {...},
            "zone": {...}, "alerts": {...}, "alert": {...}, "config_service": {...}},
 "profiles": {"pets": {...}, "people": {...}},
 "backups": ["tracker.json.bak-20260101-120000-panel", "..."],   // del más nuevo al más viejo, máximo 30
 "topic_prefix": "petcam", "ts": 1767268800.0}
```

`schema` sale del mismo código que genera [configuration.md](configuration.md): por sección, cada clave con
`default` (el literal del código, como texto), `description` (el comentario en línea), `type` (la anotación, si
existe) y `enum` (conjuntos de valores conocidos: modos, políticas de personas, exempt scopes, tipos de paso...).
`loaded_rev` difiere de `rev` cuando alguien editó un archivo a mano después del último arranque o escritura (el
tracker solo recarga con una escritura por el servicio o con un reinicio).

### `config/set`

1. `base_rev` debe ser igual al `rev` actual (bloqueo optimista). Si no: `ok: false`, `conflict: true` y el `rev`
   actual; vuelve a leer `config/current` y rehaz el cambio.
2. `tracker` y `alerts` son **documentos completos** (uno o ambos). Todo valor que siga siendo `"[REDACTED]"` se
   sustituye por el valor guardado en disco en la misma ruta; un marcador sin valor detrás es un error.
3. Validación del par (el documento nuevo más el otro actual): claves desconocidas de nivel superior / cámara /
   target / zona / `zone_alerts` / alerta / `config_service`, cada cámara resuelta con sus protocolos y construida
   (`CameraConfig.from_dict` + geocerca + waypoints), `mode_windows`, zonas (`ZoneEngine.from_config`), alertas
   (`apply_alert_defaults`, bocinas, tipos de notificador, tipos de paso, formato de horario), nombres de cámara
   reservados / duplicados. Una zona que apunta a una alerta inexistente es una advertencia.
4. `dry_run: true`: no se escribe nada. El resultado trae `diff` y `changed`.
5. Si no, cada archivo que cambia se respalda como `<archivo>.bak-YYYYMMDD-HHMMSS-panel` (se guardan los últimos
   30 por archivo; los demás respaldos nunca se borran), se reemplaza de forma atómica con los mismos permisos, el
   tracker recarga en caliente y se publica `<tp>/config/reload`. Un documento idéntico al de disco no se escribe.

Resultado:

```json
{"req": "42", "ok": true, "errors": [], "warnings": [],
 "diff": {"cam1": {"mode": {"old": "live", "new": "silent"}}},   // configuración efectiva, solo claves cambiadas
 "changed": {"tracker": ["cameras"], "alerts": []},             // claves de nivel superior que difieren
 "rev": "<rev nuevo>", "backups": ["tracker.json.bak-...-panel"],
 "reload": {"kept": ["cam2"], "rebuilt": ["cam1"], "added": [], "removed": [], "deferred": [], "zones": "kept"},
 "ts": 1767268800.0}
```

Claves de `diff` por cámara: pares `{"old", "new"}` de la configuración efectiva, `{"_added": true}` o
`{"_removed": true}` para cámaras enteras.

### `config/restore`

`name` es un nombre de archivo de `backups` (cualquier `tracker.json.bak-*` / `alerts.json.bak-*` del directorio
de configuración, incluidos los hechos a mano) o un sello `YYYYMMDD-HHMMSS` (restaura todos los respaldos del panel
de ese momento). El respaldo se valida igual que un `set`, primero se respalda el archivo actual, luego se escribe
el respaldo byte a byte y se recarga. Aquí `base_rev` es opcional; si viene, se comprueba. `dry_run` funciona igual
que en `set`.

### Consultas al diario

`kind: decisions` lee `data/decisions.jsonl` (tracker); `kind: alerts` lee el `journal` del reproductor de alertas
(`alerts.json`, default `data/alerts.jsonl`). El archivo se lee hacia atrás desde el final (máximo 16 MB), así que
una consulta cuesta lo mismo con un archivo grande. Filtros: `camera` (`camera` de la fila o `hit.camera`),
`event` (tipo de fila como `alert_played`, o un id de objeto de Frigate), `since` (segundos epoch; filas más
viejas terminan la búsqueda), `until` (segundos epoch; las filas más nuevas se saltan: es el cursor de página, pasa
el `ts` más viejo de la página anterior; las filas sin `ts` nunca se saltan, así que quien consulta quita
duplicados), `limit` (default 100, máximo 500). Los items van **del más nuevo al más viejo**.

Filas del diario de alertas que usa la pestaña Historial: `alert_played`, `alert_silenced`, `alert_skipped`,
`alert_notified`, `alert_clip_scheduled` (`ts`, `start`, `end`, `due` = lo más tarde que puede llegar el resultado,
tras todos los reintentos) y `alert_clip` (`ts`, `start`, `end`, `http`, `export_id`, `message`). Las filas que
escribió un reproductor de alertas anterior no tienen fila `alert_clip_scheduled` ni `ts` en `alert_clip`. Los
números de teléfono (10-15 dígitos), los JID de mensajería y los valores de claves como `to` / `number` / `phone`
se sustituyen por `"[REDACTED]"`.

### Pausa

`<tp>/<cam>/pause/set` `ON` escribe `data/PAUSE.<cam>` con el contenido `manual` (la despausa automática del
tracker nunca lo quita); `OFF` borra `data/PAUSE.<cam>` sin importar quién lo creó. El `data/PAUSE` global nunca se
toca. `pause_reason` en el estado: `global` (data/PAUSE), `manual` (hecho por MQTT), `auto` (la pausa de seguridad
de pose del propio tracker), `file` (cualquier otro `PAUSE.<cam>`, p. ej. `touch`) o `null`.

### PTZ manual

`<tp>/<cam>/ptz/set` mueve una cámara a mano (botones de Home Assistant, el servicio `ptz_tracker.ptz` o el pad PTZ
del panel). Determinista, sin visión: el comando usa el mismo camino de motor que un movimiento automático.

| Acción | Efecto |
| --- | --- |
| `left` / `right` / `up` / `down` | direcciones de la **vista** (se aplican `image_pan_inverted` / `image_tilt_inverted`). `step` en unidades de pose (las de `pose`, `track`, `waypoints`; no grados), redondeado a comandos enteros del motor (`step_pan` / `step_tilt` cada uno), mínimo 1 y máximo 10; por defecto `manual_step`, o un comando |
| `goto` | `pose: [angle, elevation]`; un destino fuera de la geocerca de seguimiento se **ajusta** a la pose más cercana dentro de las cajas `track` (menos `pose_margin`); si el ajuste cae en una caja `forbidden` se rechaza. La caminata es en lazo cerrado (un paso, leer la pose, siguiente paso) |
| `waypoint` | `waypoint: nombre` de un waypoint configurado (ya están dentro de la geocerca) |
| `home` | la caminata normal a HOME (nunca entra en una caja prohibida) |
| `stop` | envía el stop del backend; nunca mueve, se acepta en cualquier modo |
| `resume` | termina la retención manual en el acto |

Reglas:

* **La geocerca nunca se salta.** Cada paso de `left/right/up/down/goto/waypoint` se comprueba con el mismo
  `check_track_move` que el seguimiento (destino en `track`, o en `transit` si se acerca, nunca en `forbidden`,
  dentro de los límites mecánicos). Una petición direccional se detiene en el borde (`clamped: true`); si no cabe
  ni un paso se rechaza con el motivo de la geocerca y no se mueve nada.
* **Cada paso del motor termina con un stop explícito** (el `step` de los backends: Xiaomi y ONVIF envían `stop`, el
  simulador lo registra). Si la pose es desconocida o incierta primero se lee con la sonda neta cero normal.
* **Modos**: permitido en `live` y `silent`. Se rechaza con motivo en `dry_run` (dry_run nunca mueve el motor), `off`,
  en pausa (`PAUSE` / `PAUSE.<cam>`) y en `privacy` salvo que la cámara tenga `allow_manual_in_privacy: true`. `stop`
  y `resume` se aceptan siempre.
* **Retención**: un comando aceptado suspende el seguimiento automático, la búsqueda, la patrulla, las sondas de
  revalidación y la vuelta a HOME durante `manual_hold_s` (180 s por defecto) contados desde el final del
  movimiento; cada comando nuevo la extiende y `resume` la termina. Una caminata automática en curso se aborta en su
  siguiente paso. Al vencer, la cámara vuelve a su modo normal: sin nada que seguir camina a HOME tras `home_after`
  (el episodio se cerró), una cámara en privacidad vuelve a `privacy_pose`. La retención no se guarda: reiniciar el
  tracker la termina.
* **Una orden nueva reemplaza a la que está en curso (preempción).** Un comando que mueve
  (`left/right/up/down/goto/waypoint/home`) que llega mientras otro comando manual sigue caminando **se acepta**: el
  que corría se detiene en su siguiente límite de paso (nunca se corta un paso del motor; su stop se envía igual) y
  responde `{"ok": false, "preempted": true, "reason": "replaced by a newer command"}` (u `ok` si ya había llegado);
  luego el nuevo arranca desde la pose leída y su resultado lleva `"replaced": "<acción anterior>"`. decisions.jsonl
  registra `manual_preempt` y `<tipo>_interrupted`. No hay cola: gana la última orden, que es lo que espera quien pulsa
  HOME dos veces. `stop` también cancela el comando en curso.
* **La privacidad gana sobre cualquier caminata.** Toda caminata (patrulla, HOME, recuperación y comandos manuales)
  vuelve a comprobar el modo efectivo antes de cada paso: si la cámara pasa a `privacy` (u `off`/`dry_run`), la
  caminata se detiene en ese momento (`<tipo>_interrupted`, motivo `mode privacy: privacy wins`) y el siguiente ciclo
  camina a `privacy_pose`. Un movimiento automático de varios pasos se detiene igual.
* **Progreso en vivo**: mientras corre un comando manual el estado lleva `manual_progress` = `{action, req, phase
  (waiting|moving), step (hechos), total, remaining, eta_s, replaced}` y se republica con la pose nueva tras cada paso
  del motor (también en caminatas automáticas), y `state` es `MANUAL`. El panel de HA muestra *"Regresando a HOME…
  paso 3/6 (~25 s)"*.
* **Alertas de zona**: las zonas siguen evaluándose durante la retención. Mientras el motor se mueve la cámara está
  `busy`, así que el motor de zonas ignora esos frames igual que en un movimiento automático, y cada paso vuelve a
  leer la pose (las zonas también descartan frames con incertidumbre de pose mayor a su `max_uncertainty`). Ya
  quieta, la pose absoluta está leída, así que una vista manual no produce disparos falsos; uno real sí dispara.
* Campos del estado: `manual_until` (epoch o null), `manual_active`, `manual_allowed` + `manual_refusal` (por qué la
  cámara no puede moverse ahora; los usan los botones y el pad de HA), `manual_hold_s`, `manual_step`, `manual_busy`,
  `manual_last` (último resultado). El estado muestra `MANUAL` mientras se retiene tras un movimiento.
  decisions.jsonl registra `manual_step` (cada paso del motor) y `manual_ptz` (cada resultado), y `manual_hold_end`
  (`expired` / `resume`).
* Granularidad Xiaomi: un comando de pan son `step_pan` unidades y las paradas de tilt son gruesas (`step_tilt`), así
  que un `step` pequeño mueve igualmente un comando entero y un `goto` termina a menos de medio paso del destino.

## Recarga en caliente

* Tracker: el `tracker.json` nuevo se resuelve y cada cámara cambiada se construye **antes** de tocar nada (un
  fallo deja intacta la configuración en marcha). Las cámaras sin cambios conservan su objeto controlador. Una
  cámara cambiada recibe un controlador nuevo que hereda el estado de ejecución: pose y su origen, incertidumbre,
  bandera de estacionada, límites de ritmo, episodio, conteos, override manual de modo. El plan de búsqueda /
  patrulla solo se reinicia si cambió la ruta de waypoints. El mismo perfil de horario sigue activo sin la caminata
  de "cambio de perfil". Una cámara que está caminando en ese momento se cambia en cuanto termina la caminata. La
  recarga en sí no manda ningún comando; un HOME nuevo se usa la siguiente vez que la cámara vuelve a casa. Zonas:
  un `zone_alerts` sin cambios conserva el motor; si no, se reconstruye y se heredan los cooldowns / dwell en curso
  de las zonas que conservan su nombre. Cambios de `topic_prefix` y `frigate_topic_prefix` requieren reinicio (se
  avisa como advertencia).
* Reproductor de alertas: recarga `alerts.json` con `<tp>/config/reload` cuando el aviso incluye `alerts` (el
  prefijo sale de sus topics `.../zone`) y cuando cambia el mtime del archivo (revisa cada 5 s). Un archivo malo se registra y sigue la configuración
  anterior. Se conservan los cooldowns, los intervalos de notificación por objeto y el conjunto de cámaras en
  silencio; los clips se vuelven a generar. Cambiar `http` bind/port requiere reinicio.

## Modelo de seguridad

* **El broker MQTT es la frontera de confianza.** Quien pueda publicar en `<tp>/config/set` puede cambiar el
  tracker (dentro de lo que acepta la validación), igual que hoy quien pueda publicar `<tp>/<cam>/set` cambia
  modos. Usa el broker con autenticación (`allow_anonymous false` + `password_file`) e, idealmente, una ACL que solo
  deje escribir `<tp>/config/#` al tracker y al usuario del panel. Sin eso, deja `allow_write: false`.
* Los secretos nunca salen del host por este servicio: los valores bajo claves que coinciden con
  `token|key|pass|secret|apikey|auth` (sin distinguir mayúsculas) se publican como `"[REDACTED]"` y se conservan al
  escribir. Sigue valiendo la convención del proyecto: los secretos de los notificadores viven en variables de
  entorno y los archivos de configuración solo guardan sus **nombres** (que también se ocultan, porque coinciden
  con el patrón).
* Cada escritura deja un respaldo y una fila `config_write` en `decisions.jsonl` (`reason`, archivos, respaldos,
  rev).
* La validación no juzga la intención: una configuración válida puede apuntar una cámara a donde no querías. El
  panel debe mostrar el `diff` de la simulación antes de escribir.
* Las escrituras necesitan el directorio de configuración montado en lectura-escritura solo en el contenedor del
  tracker; el reproductor de alertas lo monta de solo lectura.
