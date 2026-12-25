# Modos y estados

Cada cámara tiene un **modo** (lo que el tracker tiene permitido hacer) y, mientras se mueve, un **estado** (lo
que está haciendo la máquina de estados). Ambos son genéricos: funcionan igual con cualquier backend PTZ
(`xiaomi`, `onvif`, `sim`) y todo lo de abajo es una clave de `tracker.json`; nada depende de una casa concreta.

## Modos

| Modo | Mueve la cámara | Sigue a | Bocinas | Uso típico |
| --- | --- | --- | --- | --- |
| `off` | nunca | — | normal | mantenimiento, kill switch |
| `dry_run` | nunca (registra movimientos virtuales) | `targets` | normal | validar una config antes de ir a live |
| `live` | sí | `targets` (mascotas por defecto) | normal | seguimiento diario |
| `privacy` | solo para aparcar en `privacy_pose`, una vez | nadie | normal | cuartos/horas en que la cámara debe mirar a otro lado |
| `silent` | sí | `targets` (igual que `live`) | **mudas** para toda alerta | vigilancia silenciosa (abajo) |

`live`, `silent` y `privacy` mueven la cámara, así que exigen `allow_live: true`; si no, `live`/`silent` caen a
`dry_run` y `privacy` a `off`. Un archivo `PAUSE` o `PAUSE.<camara>` en el directorio de datos fuerza `off`.

### Vigilancia silenciosa (`silent`)

Exactamente `live`, sin sonido. Mismos objetivos, mismas zonas, mismas alertas, mismas fotos, mensajes de WhatsApp o del
notificador y clips de alarma; lo único que cambia es que **ninguna alerta suena en la bocina de esa cámara** (ni
pitidos, ni voz, ni sirena, tampoco las alertas de otras cámaras que usen esa bocina). Úsalo cuando la cámara deba
seguir vigilando sin que el cuarto "hable" (una visita supervisada, una junta, un bebé dormido).

* Los hits de zona de una cámara silenciosa llevan `"silent": true`; el alert player además lee el estado retenido del
  tracker (`state_topics`, por defecto cada tópico `.../zone` con `/state`) y silencia toda bocina cuya cámara esté en
  `silent`. Las alertas silenciadas se registran como `alert_silenced`, siguen notificando (`silent_notify`, por defecto
  `true`) y siguen exportando el clip de la alarma.
* A quién sigue una cámara lo deciden sus protocolos (perfiles), nunca el modo: para seguir personas en ambos modos
  agrega el protocolo `people` a la cámara (ver [protocols.es.md](protocols.es.md)).
* Se activa a mano (`silent` en `<prefix>/<camara>/set`; se queda hasta que publiques otro modo o `default`) o por
  calendario con `mode_windows` (abajo).

### Ventanas de modo (`mode_windows`)

Una cámara puede cambiar de modo por calendario, sin que nadie pulse un botón:

```json
"mode_windows": [
  {"mode": "silent", "from": "09:00", "to": "12:00", "days": ["mon", "thu"], "lock": true, "note": "visita de limpieza"},
  {"mode": "silent", "from": "15:00", "to": "17:00", "dates": ["2026-01-05"]},
  {"mode": "privacy", "from": "22:00", "to": "06:00", "days": ["sat", "sun"]}
]
```

* `from`/`to` son `HH:MM` locales; `to` es exclusivo; un rango puede cruzar la medianoche (pertenece al día en
  que empezó). `days` (`mon`…`sun`) y `dates` (`YYYY-MM-DD`) son filtros opcionales; sin ninguno la ventana se
  repite cada día. Gana la primera ventana activa.
* Precedencia: archivo `PAUSE` > una ventana **bloqueada** (`"lock": true`) > un `/set` manual hecho **dentro** de
  la ventana activa (sin bloquear) > la ventana > un `/set` manual hecho fuera de toda ventana > `mode`.
* **Manda el calendario.** Al empezar una ventana se descarta el override manual hecho antes (el estado muestra
  `override: null`). Un override manual hecho dentro de una ventana sin bloquear termina con esa ventana: en `to` la
  cámara vuelve a su `mode` configurado (ya no se queda en el modo manual indefinidamente). Solo un override hecho
  fuera de toda ventana dura hasta `default` o hasta que empiece la siguiente ventana.
* **Ventanas bloqueadas** (`"lock": true`): mientras la ventana está activa se rechaza cualquier cambio manual de modo
  (`<prefix>/<camara>/set`, el select / interruptor de silencio / panel de Home Assistant) y **no se guarda**, así que
  nada queda pendiente después de la ventana. El tracker registra `mode_refused` con
  `reason: "ventana de calendario bloqueada (hasta HH:MM)"` y republica el estado; Home Assistant muestra el mismo
  motivo en vez de enviar la orden. `default` se acepta (no cambia nada). **Pausar sigue funcionando**
  (`<prefix>/<camara>/pause/set`, archivo `PAUSE`): detiene el motor por seguridad, y las bocinas de una cámara dentro
  de una ventana silenciosa siguen mudas mientras está pausada, porque el reproductor de alertas sigue la bandera
  `silent` del estado (el modo deseado antes de la pausa / `allow_live`), no solo el `mode` efectivo. Usa una ventana
  silenciosa bloqueada cuando nadie deba poder hacer sonar la alarma por error, por ejemplo durante una visita de
  limpieza.
* El retenido `<prefix>/<camara>/state` lleva `window` (`{mode, from, to, locked, until, note, index, start}`,
  `until` = fin en segundos epoch, `null` fuera de una ventana), `override_blocked` (true dentro de una ventana
  bloqueada), `override` (solo el override vigente), `silent` y `last_refusal` (`{requested, reason, ts}`).
* Los reinicios conservan todo esto: la ventana se recalcula con el reloj y el override con sus marcas de tiempo está
  en `data/state.json` (un override de un archivo de estado antiguo sin marcas se descarta al empezar la siguiente
  ventana).
* `mode_windows` es independiente de `schedule` (que solo cambia HOME y la geocerca por hora del día).

## Estados (mientras se mueve)

| Estado (logs) | Significado |
| --- | --- |
| `SEGUIR` | hay un objetivo a la vista: mantenerlo centrado (deadzone, confirmación, cooldown, geocerca) |
| `BUSCAR` | se perdió el objetivo: esperar `search_grace` y mirar hacia el borde por el que salió (`exit_hints`) |
| `PATRULLA` | sigue perdido: visitar `waypoints` (`patrol_dwell` s cada uno, con tope `patrol_max_steps`) |
| `HOME` | nada que seguir: ir (y quedarse) en la pose HOME del perfil de `schedule` activo |
| `RECUPERAR` | la pose leída está fuera de todas las cajas de seguimiento: volver dentro (`outside_track: recover`, como mucho `recover_max_steps`), o pausar (`pause`) / no actuar (`off`) según `outside_track` |
| `PRIVACY` | modo `privacy`: aparcar en `privacy_pose` una vez y quedarse; nunca sigue a nadie. Al volver a `live`/`silent` camina de nuevo a HOME. Un HOME a un paso o menos de `privacy_pose` genera un aviso (`config_issues`, validación del servicio de config) |

Un objetivo puede activar el **filtro de objetos estáticos** (`stationary_ignore_s`): una pista que nunca se mueve de
verdad (ropa tendida detectada como `person`) es inerte para SEGUIR / BUSCAR / PATRULLA / la cuenta atrás a HOME, y una
persona que entró y se quedó quieta se rige por `stationary_action`. Ver
[design-stationary-filter.md](design-stationary-filter.md) (en inglés). El encuadre de cara (`aim: head`) y el ritmo
por objetivo para personas están en [person-follow.md](person-follow.md) (en inglés).

Una zona que está midiendo permanencia congela la cámara (`hold_camera_margin`, ver
[zone-alerts.md](zone-alerts.md)); ese congelamiento también bloquea los movimientos periódicos y la lectura de
pose durante el `hold_camera_refresh_s` de la zona.

## Control

* MQTT: publica `off` | `dry_run` | `live` | `privacy` | `silent` | `default` en `<prefix>/<camara>/set`
  (`default` quita el override manual). El modo efectivo está en el retenido `<prefix>/<camara>/state`.
* Home Assistant: ver [home-assistant.md](home-assistant.md) (añade `silent` a las opciones del select).
