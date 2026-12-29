# Integración de Home Assistant (`ptz_tracker`)

Una integración personalizada que administra desde Home Assistant todo lo del tracker PTZ que Frigate no administra:
modos, vigilancia silenciosa, pausa, el calendario de modos, protocolos, valores del sitio, ajustes por cámara, zonas
y plantillas de zona, alertas, respaldos y los diarios. Frigate conserva sus propios objetos, máscaras, zonas y
grabaciones (para eso usa la integración de Frigate).

* Entidades por cámara, descubiertas desde `<prefix>/+/state`.
* Un **panel lateral solo para administradores** ("PTZ tracker") servido por la propia integración: un web component
  sin dependencias, sin paso de build y sin npm.
* Habla con el tracker **solo por MQTT a través de la integración MQTT de Home Assistant**: sin credenciales nuevas
  del broker.
* Determinista: ningún LLM en ninguna parte.

Las entidades MQTT simples en YAML (sin la integración) siguen descritas en [home-assistant.md](home-assistant.md).

## Requisitos

| Necesita | Para |
| --- | --- |
| integración MQTT de Home Assistant conectada al broker del tracker | todo |
| tracker publicando `<prefix>/<camera>/state` y `<prefix>/tracker/status` | entidades, resumen, modo/silencio |
| servicio de configuración del tracker ([config-service.es.md](config-service.es.md)): `config_service.enabled: true` | editores del panel, pausa, ventana activa, respaldos, diario |
| `config_service.allow_write: true` en `tracker.json` | guardar y restaurar (sin él el panel solo previsualiza) |
| integración de Frigate (HACS) cargada en el mismo Home Assistant | fotos y clips de la pestaña Historial (opcional: si falta, el Historial muestra los sucesos sin imágenes) |

Mientras no aparezca `<prefix>/config/current` la integración se degrada en lugar de fallar: el binary sensor del
servicio de configuración queda en `off`, el switch de pausa y el sensor de ventana activa quedan `unavailable`, y los
editores del panel muestran "config service unavailable"; el resumen, el select de modo y el switch de silencio
siguen funcionando.

## Instalación

1. **HACS** (recomendado): HACS → ⋮ → Repositorios personalizados → `https://github.com/Jorgelig-Labs/frigate-ptz-tracker`, tipo Integración → descarga **PTZ
   tracker**. Manual: copia `custom_components/ptz_tracker` (o el contenido de `ptz_tracker.zip` de una release) a
   `<config de ha>/custom_components/ptz_tracker/`.
2. Reinicia Home Assistant.
3. Ajustes → Dispositivos y servicios → Añadir integración → **PTZ tracker**; escribe el prefijo de topics del
   tracker (`topic_prefix` en `tracker.json`; los sitios v2 usan `petcam`, las instalaciones nuevas `ptz`). Una
   entrada por prefijo; un segundo prefijo tiene su propio panel (`/ptz-tracker-<prefix>`).

## Entidades (por cámara)

| Entidad | Comportamiento |
| --- | --- |
| `select` modo | `off`, `dry_run`, `live`, `privacy`, `silent`, `default`; publica en `<prefix>/<camera>/set`. `default` quita el override manual (vuelve al modo configurado o a la ventana de calendario activa). Dentro de una ventana bloqueada cualquier otra opción falla con el motivo (no se envía nada). Las opciones conservan estos valores (las automatizaciones los usan) y se muestran traducidas (p. ej. `privacy` = Privacidad / Privacy). Atributos: modo configurado, override, allow_live, window, override_blocked |
| `switch` vigilancia silenciosa | ON publica `silent`, OFF publica `default` |
| `switch` pausa | publica `ON`/`OFF` en `<prefix>/<camera>/pause/set`; atributo `pause_reason` |
| `sensor` estado del tracker | ENUM `home` / `seguir` / `buscar` / `patrulla` / `recuperar` / `privacy` / `manual` (el `HOME`/`SEGUIR`/... del tracker en minúsculas), mostrado traducido (En reposo (HOME), Siguiendo, Buscando, Patrullando, ...); el JSON de estado completo como atributos, valor crudo en `state` |
| `sensor` pose | `angle, elevation`; atributos origen de la pose, incertidumbre, home, parked |
| `sensor` override manual | ENUM: el modo del override o `none` (traducido) |
| `sensor` modo configurado | ENUM: `mode` de `tracker.json` (traducido) |
| `sensor` ventana de calendario activa | la entrada activa de `mode_windows` en palabras, p. ej. `Vigilancia silenciosa hasta 12:00 (bloqueada)` (en inglés si HA está en inglés), atributos mode/from/to/locked/until/note/index/start/override_blocked; `none` sin ventana. Sale del campo `window` del estado del tracker (trackers antiguos: se calcula de la configuración) |
| `button` PTZ izquierda / derecha / arriba / abajo / HOME | PTZ manual en `<prefix>/<camera>/ptz/set` (un paso por defecto; direcciones de la vista). **No disponible** mientras el tracker informa que la cámara no puede moverse (privacy sin `allow_manual_in_privacy`, off, en pausa, dry_run); el atributo `manual_refusal` dice por qué |
| `button` PTZ detener / PTZ reanudar automático | `stop` (nunca mueve) / `resume` (termina ya la retención manual); siempre disponibles |
| `sensor` PTZ manual retenido hasta | marca de tiempo de `manual_until` (el seguimiento automático vuelve entonces) o desconocido; atributos `active`, `allowed`, `refusal`, `last_result` (`ok`, `reason`, `pose`...), `hold_s`, `step` |

Dispositivo del hub: `binary_sensor` tracker en línea (LWT `<prefix>/tracker/status`) y `binary_sensor` servicio de
configuración (con `rev`, `ts` y número de respaldos).

## Servicios

| Servicio | Campos | Notas |
| --- | --- | --- |
| `ptz_tracker.set_mode` | `camera` (una o lista), `mode` | igual que el select |
| `ptz_tracker.pause` | `camera`, `paused` | |
| `ptz_tracker.ptz` | `camera`, `action` (`left` `right` `up` `down` `home` `goto` `waypoint` `stop` `resume`), `step` (unidades de pose), `pose` (`[angle, elevation]`), `waypoint` | espera `<prefix>/<camera>/ptz/result` (120 s) y lo devuelve como datos de respuesta; un rechazo (privacy, off, pausa, dry_run, geocerca) hace fallar la llamada con el motivo del tracker. Reglas (ajuste, retención, stop): [config-service.es.md](config-service.es.md#ptz-manual) |
| `ptz_tracker.apply_config` | `tracker` y/o `alerts` (documentos completos), `dry_run` (por defecto `true`), `reason` | siempre corre antes el dry run; aplica solo si pasó, con la revisión actual. Devuelve el resultado del dry run (y el de aplicar) como datos de respuesta |
| `ptz_tracker.restore_backup` | `name` | devuelve el resultado del tracker |

`entry_id` es opcional en todos los servicios (solo hace falta con varios prefijos).

## El panel

Entrada **PTZ tracker** en la barra lateral (solo administradores). Instrucciones paso a paso para el dueño:
[user-guide.es.md](user-guide.es.md) (inglés: [user-guide.md](user-guide.md)).

* **Idioma**: español por defecto, inglés cuando el idioma del usuario de Home Assistant es inglés (`hass.language`);
  el botón de la cabecera cambia de idioma y recuerda la elección en el navegador. Diccionarios simples dentro del
  archivo del panel, sin librerías externas. Los nombres de las claves de configuración siguen visibles en gris junto
  a cada etiqueta, para que esta documentación siga sirviendo.
* **Resumen**: una tarjeta por cámara con el modo (nombre en palabras + clave), el modo configurado y si se cambió a
  mano, estado, pose, snapshot de Frigate de `camera.<name>` si esa entidad existe, horario activo del calendario,
  fin del control manual, pausa (con motivo) y qué sigue la cámara; controles de modo, silencio, pausar/reanudar y un
  atajo al pad PTZ. Una sección plegable explica cada modo.
* **HOME y privacidad**: una fila por pose de estacionamiento de la cámara: `geofence.home`, cada `schedule[i].home` y
  `privacy_pose`, con valor guardado, origen (propia / heredada del sitio, del protocolo o de la HOME normal / mapa PTZ),
  modo que la usa, fila en uso (`mode` + `profile` del estado) y pose actual. **Usar la pose actual** toma la pose recién
  leída (nunca una supuesta) y sigue el mismo camino que cualquier edición: `preview` (prueba en seco con `base_rev`),
  confirmación con cámara, fila, valor anterior → nuevo y avisos nuevos del tracker, y `save` (respaldo). Solo escribe esa
  cámara; como las capas reemplazan claves completas, una `geofence` o `schedule` heredada se copia entera a la cámara y se
  avisa. No se mezcla con otros cambios sin guardar. **Ir a** es el `goto` manual (ajustado a la geocerca). Sin
  `privacy_pose` hay una advertencia aquí y en **Resumen**.
* **Avance de los movimientos automáticos**: el tracker no publica un plan para sus propios trayectos; el panel lo estima
  con `busy`, `last` y `pose` del estado, el destino (`home` o `privacy_pose`) y `step_pan`/`step_tilt`, y consulta cada
  2 s mientras dura. El número de pasos es aproximado.
* **Modo cambiado a mano**: si `override` difiere del modo al que volvería la cámara (la ventana activa o
  `configured_mode`), **Resumen** y **HOME y privacidad** lo muestran con un botón que publica `default`.
* **Objetivos** (`profile`, `allow_person_tracking`, `target_overrides`): un resumen en vivo arriba (*"Esta cámara
  sigue: perro (prioridad 0, score ≥ 0.40), persona (prioridad 5, score ≥ 0.55)"*, calculado con la configuración
  efectiva que publica el tracker, o con la copia de trabajo y las mismas reglas de composición mientras hay cambios
  sin guardar). Una fila por objetivo heredado de los protocolos con un interruptor **Seguir: Sí/No** (No = ajuste
  `null`), prioridad, score mínimo, área mínima, identidad y "solo con identidad"; los valores heredados aparecen en
  gris como marcador, la insignia *ajustado aquí* y el botón **Quitar ajuste** (borra el ajuste: vuelve a lo
  heredado). Textos de ayuda explican la prioridad (gana el número más alto) y el score mínimo. **Agregar
  objetivo/ajuste** ofrece una lista de etiquetas de los otros protocolos (agregar una activa ese protocolo), las que
  Frigate detecta en esa cámara y otras conocidas, además de texto libre (una etiqueta que ningún protocolo trae fija
  la lista `targets` propia de la cámara, tras confirmar). Los ajustes de etiquetas que no son objetivos se marcan (el
  tracker los rechazaría). Si la integración de Frigate está instalada, un objetivo que Frigate no detecta en esa
  cámara lleva una nota (*"Frigate no detecta esta etiqueta en esta cámara; no tiene efecto"*); si no está instalada, el
  aviso simplemente no aparece.
* **Calendario** (`mode_windows`): una tarjeta por horario con la vista previa en palabras (*"Lunes 09:00–12:00:
  vigilancia silenciosa"*), selector de modo, selectores de hora, chips de días con atajos *Lun–Vie / Fin de semana /
  Todos los días*, fechas y nota opcionales, validación junto al campo (horas iguales o mal escritas, fechas
  inválidas) y un estado vacío que dice qué modo se usa sin horarios. Se listan los horarios heredados del sitio.
* **Cámara**: el pad de PTZ manual (flechas, HOME, detener, reanudar automático, paso, ir a una pose, puntos de
  patrulla, modo/estado/pose, fin de la espera, snapshot; desactivado con el motivo del tracker en
  privacy/off/pausa/dry_run). La orden se envía con `wait: false` y el pad la sigue en vivo: *"Regresando a HOME…
  paso 3/6 (~25 s)"* desde `manual_progress` del tracker (topic de estado, republicado con la pose tras cada paso del
  motor), el estado como *Control manual* / *Regresando a HOME*, la nota "cualquier botón lo reemplaza; «Detener» lo
  cancela" y la respuesta final buscada por id en `ptz_recent` (timeout visible de 150 s), en palabras (*"La cámara aún
  se estaba moviendo; tu orden reemplazó a la anterior"*). Debajo, las claves de la cámara: primero las esenciales, el
  resto plegado en **Opciones avanzadas** (el buscador muestra todas); cada una con valor, origen, a qué vuelve y
  *Quitar ajuste*.
* **Zonas**: una frase de introducción, un botón aparte **＋ Nueva zona** que abre un asistente de 5 pasos (nombre +
  cámara, etiquetas + score mínimo, tiempo dentro, alerta, horario + toda la imagen / área) con validación en cada
  paso, y una tarjeta por zona con una sola frase (*"entrada: si una persona desconocida (score ≥ 0.75) está 3 s en
  cualquier parte de la imagen, suena «x»; personas conocidas: a, b → «bienvenida»; híbrido"*), **Editar** y
  **Eliminar** (con confirmación). El editor muestra los campos esenciales (etiquetas como chips, score mínimo, tiempo
  dentro, alerta, horario, personas reconocidas, bienvenida, `exempt_scope` con su explicación) con el valor heredado
  de cada uno y *Quitar ajuste*, la frase actualizada mientras escribes, validación junto al campo (score 0–1, tiempo >
  0, etiquetas conocidas, HH:MM-HH:MM, pan/tilt juntos o ninguno y `[mín, máx]`, un área necesita calibración) y el
  resto en **Opciones avanzadas**. **Dónde vigila**: *Toda la imagen* (pan/tilt vacíos, sin calibración; opcional
  `frigate_zones` con las zonas de Frigate de esa cámara sugeridas) o *Un área concreta*: los campos `[mín, máx]` en
  unidades del motor, la foto de la cámara con la zona dibujada cuando la pose actual la cubre, dibujar un rectángulo
  con el puntero (se convierte con `zone_alerts.calibration[cam]` y la pose leída), *Ir a esta zona* (goto manual al
  centro, solo al pulsar) cuando queda fuera de la vista, la explicación de que las zonas PTZ viven en coordenadas del
  motor, y un mini-mapa de todo el rango (`range` en el estado de la cámara: límites, cajas de seguimiento y
  prohibidas) con la zona, la vista actual y la pose. Sin calibración el dibujo se desactiva y se explica cómo
  calibrar. Plantillas, valores de zona y calibración quedan plegados en *Opciones avanzadas de todas las zonas*.
* **Alertas**: tarjetas con las bocinas como chips, el horario en texto (*"de 10:00 a 22:00 (fuera de ese horario no
  suena ni manda mensaje)"* o *siempre*), mensaje y clip sí/no y la espera entre alertas; el formulario de la alerta
  (bocinas, horario, espera, duración máxima y mensaje primero; el resto en *Opciones avanzadas*), `alert_defaults`,
  formato de bocinas y `silent_notify`. Para el caso común no hace falta JSON: un **editor de pasos** (tarjetas de
  pitidos / sirena / tono / melodía / pausa / voz con unidades y rangos, subir/bajar/quitar, una línea de resumen como
  *«2 pitidos, luego dice «…»»* y un aviso si los pasos pasan de `max_seconds`), un **editor de bocinas** (agregar /
  quitar la bocina de una cámara con `codec`, `rate`, `header_rate`, `input`; una bocina que usa una alerta no se puede
  quitar y el botón dice por qué), formularios de **notify** y **clip** (heredar / desactivar / ajustar aquí, cada campo
  con su descripción, unidad y el valor heredado como sugerencia gris) y filas de **names**. Todo sigue el flujo copia
  de trabajo → *Revisar* (dry run + diff) → *Guardar* (respaldo).
* **Guía de JSON**: cada campo que sigue siendo JSON (calibración de zonas, estructuras de cámara, pestaña *JSON
  avanzado*) tiene la sección *Formato y valores permitidos* con las claves permitidas, su tipo/unidad/valor por
  defecto, un ejemplo, botones *Insertar ejemplo* / *Restaurar valor por defecto* y validación en vivo que nombra la
  clave con el problema. Calibración, bocinas, notify, clip, pasos y las claves de primer nivel de ambos archivos usan un
  catálogo incluido tomado de `tracker/alert_player.py`, `tracker/zones.py` y [zone-alerts.md](zone-alerts.md); el
  resto usa la descripción/tipo de `config/current.schema`.
* **Valores del sitio**: formulario por esquema de cada clave de cámara bajo `defaults` (esenciales primero, el resto
  en *Opciones avanzadas*), con buscador.
* **Respaldos**: fecha en palabras, qué archivo (seguimiento/zonas o alertas), origen (guardado desde el panel o
  respaldo hecho a mano) y **Restaurar** con confirmación.
* **Bitácora técnica** (antes *Bitácora*): filtros (tipo, cámara, evento con sugerencias, desde con selector de fecha y hora, máximo) y una
  frase legible por fila (*"Sonó la alerta «dog_on_counter» · zona counter · perro 0.62"*), con el JSON en un
  desplegable.
* **JSON avanzado**: `tracker.json` / `alerts.json` completos para cualquier clave sin formulario, con la lista de las
  claves de primer nivel y validación en vivo (errores de JSON con la línea, claves desconocidas, valores fuera de rango).
* **Historial** (segunda pestaña, la vista de todos los días; diseño: [alert-history.es.md](alert-history.es.md)): una
  tarjeta por suceso (objeto de Frigate + alerta; las repeticiones en 15 min se juntan en «Sonó 3 veces») armada con
  el diario de alertas, con la miniatura de Frigate, la identidad en palabras (conocido con seguridad *muy alta / alta
  / media*, *Posible X · sin confirmar* para un candidato anónimo, *Desconocido* para una persona no reconocida, nada
  para animales), el lugar, la hora agrupada por día, sonó/silencio/fuera de horario, aviso enviado y el estado del
  clip (*preparando → procesando → listo*, o *no se pudo crear / no disponible / borrado por Frigate / sin clip*;
  «preparando» frente a «perdido» sale del `due` de la fila `alert_clip_scheduled`, «listo» frente a «procesando» y
  «borrado» de la lista de exports de Frigate). Filtros: rango, cámara (en el servidor), alerta, persona, solo
  desconocidos, mostrar las que no sonaron (atenuadas, apagado por defecto), difuminar miniaturas (por dispositivo,
  apagado por defecto). Detalle: foto grande, frase de identidad con porcentaje, clip bajo demanda (el `<video>` se
  crea solo al pulsar «Ver clip»), descargas, cronología, enlaces *También: …*, JSON técnico plegado; pantalla
  completa con atrás (historial del navegador) en teléfonos, lado a lado en escritorio, anterior/siguiente. Consulta
  cada 10 s con `since` (en pausa con la pestaña oculta); los sucesos nuevos se insertan si la lista está arriba, si
  no aparece «N alertas nuevas · Ver». Páginas de 150 filas con el cursor `until`, paginación automática (hasta 5)
  cuando los filtros dejan menos de 10 tarjetas. Las actualizaciones son parciales (un clip en reproducción y las
  fotos cargadas sobreviven al sondeo); la barra de guardado no aparece aquí.

**Barra de guardado** (igual en todas las pestañas, siempre visible, fija abajo, también en el teléfono) con estados
explícitos: *Sin cambios* → *N cambios sin guardar* (con la lista en palabras y la ruta JSON en letra chica) →
**Revisar** (indicador *"Revisando con el tracker…"*; resultado con el efecto por cámara en palabras, los avisos del
tracker como **avisos informativos que no impiden guardar**, los errores en rojo junto al campo o la tarjeta que los
causa, traducidos) → **Guardar** (indicador *"Guardando…"*; luego *"Guardado · respaldo <archivo> · aplicado sin
reiniciar"* o el error) y **Descartar**. Cada botón deshabilitado dice por qué, en el botón (tooltip) y en texto: sin
cambios, falta revisar, cambiaste algo después de revisar, campos en rojo (la validación local bloquea Revisar),
versión desactualizada, solo lectura. El campo opcional de motivo aparece solo tras una revisión correcta. Cada
llamada websocket tiene un timeout visible (*"El tracker no respondió en 30 s"*).

**Borradores desactualizados.** La copia de trabajo se guarda en el almacenamiento de la sesión junto con la revisión
y el documento sobre el que se hizo. Si la configuración cambió en otro lado (el `rev` del resumen es otro, la revisión
responde `stale`/`conflict`, o un borrador guardado es de una revisión anterior), el panel nunca sobrescribe en
silencio: sin cambios pendientes carga la versión nueva y lo avisa; con borrador muestra un aviso: *tus cambios ya
están en la versión actual* (Entendido), o *reaplicar mis cambios sobre la versión nueva* (solo las operaciones base →
borrador que la versión nueva no contiene ya) / *descartar mi borrador*. La revisión envía el `base_rev` del panel; el
backend responde `{"stale": true, "conflict": true}` sin contactar al tracker si no es la revisión actual (una
propuesta de documento completo hecha sobre una revisión vieja desharía el otro cambio).

Accesibilidad: cada control tiene etiqueta, las pestañas usan `role=tab`/`aria-selected`, los interruptores
`aria-pressed`, los mensajes `aria-live`, el foco es visible, los colores vienen de las variables del tema de Home
Assistant (funciona en tema claro y oscuro), el estado nunca se indica solo con color, y por debajo de 700 px las
tablas se vuelven tarjetas apiladas con botones más grandes (app de Home Assistant en el teléfono).

Reglas al guardar (las impone el backend, no solo la interfaz):

* Los cambios van a una copia de trabajo. **Solo se puede guardar después de una vista previa (dry run) de
  exactamente esa copia** (el backend guarda una huella de `base_rev` + documentos; otro cambio o un segundo guardado
  requieren otra vista previa).
* La vista previa muestra los errores de validación, avisos y el diff del tracker, más un diff estructural local.
* Guardar usa un bloqueo optimista: `base_rev` debe seguir siendo la revisión actual; si no, el panel pide recargar.
* Los secretos llegan como `[REDACTED]` y deben volver sin cambios; cambiar uno, o escribir `[REDACTED]` donde no había
  secreto, se rechaza antes de enviar nada.
* Con `allow_write: false` el panel solo previsualiza.

Comandos websocket del backend (todos solo para administradores): `ptz_tracker/overview`, `config`, `form`,
`preview`, `save`, `restore`, `journal`, `media` (ver abajo), `tts_preview` (`text`, opcionales `voice`/`lang`: un WAV corto en base64 dicho por el servidor de voz de `tts` en `alerts.json`, llamado directo desde Home Assistant, sin MQTT; texto <= 300 caracteres, audio <= 12 s, con límite de frecuencia; un servidor inaccesible se responde como `ok: false` + `error`, no como error de websocket), `set_mode`, `pause`, `ptz` (`wait: false` devuelve el id al instante; el
resultado aparece luego en `overview.cameras[cam].ptz_recent`), `frigate_labels` (solo lectura: etiquetas y nombres de
zonas de Frigate por cámara, tomadas de la configuración cargada por la integración de Frigate si está instalada; si
no, `{"available": false}`). Una revisión (dry run) deja una fila `config_review` en `decisions.jsonl` del tracker:
prueba de que llegó al tracker. Cada petición lleva un id `req` y espera la
respuesta con el mismo id en `<prefix>/config/result`, `<prefix>/journal/result` (timeout de 15 s) o
`<prefix>/<camera>/ptz/result` (120 s: un goto camina varios pasos del motor); las respuestas a otros ids o a ids
vencidos se ignoran. Sin el servicio responden `{"ok": false, "unavailable": true}`, y en timeout
`{"timeout": true}`.

**Media de alertas (pestaña Historial).** Una sola vista solo para administradores,
`GET /api/ptz_tracker/media/<kind>/<id>` con `kind` = `thumb` | `snapshot` (con el recuadro) | `event_clip` (id de
evento de Frigate) o `export` (id de export de Frigate), transmite desde Frigate a través de Home Assistant: ningún
puerto nuevo, la dirección y las credenciales de Frigate se quedan en el servidor (las de la integración de Frigate
instalada), mapa cerrado de rutas (ninguna ruta libre hacia Frigate), ids limitados a `[0-9A-Za-z._-]`, `Range`
transferido (206) y envío por bloques, `Cache-Control: private, max-age=300` para miniaturas y `private, no-store`
para lo demás, `nosniff`, `?dl=alerta-<cámara>-<fecha>.<ext>` como nombre de descarga sin identidades. Un `export` que
Frigate aún escribe responde 409, uno que Frigate borró 410, media inexistente 404, sin integración de Frigate 503,
quien no es administrador 403, sin sesión 401. `<img>`/`<video>` no pueden mandar la cabecera Authorization, así que
el panel pide a `ptz_tracker/media` (`items: [{key, event_id?, export_id?, camera?, ts?}]`, `want: thumb | snapshot |
event_clip | export | snapshot_dl | export_dl | event_clip_dl | state`, máximo 60 items) **rutas firmadas válidas 5
minutos**, atadas a la sesión de quien pide (revocar la sesión las anula), y solo para lo que está en pantalla:
miniaturas de las tarjetas visibles, la foto al abrir un detalle, el clip solo al pulsar «Ver clip». `state` agrega
el estado real de cada export con un solo `GET /api/exports` en caché. Los enlaces nunca se registran en logs.
`ptz_tracker/journal` acepta además `until` (cursor de página, ver [config-service.es.md](config-service.es.md)).
Los clips son exports de Frigate, que conservan el códec de la cámara (a menudo H.265/HEVC): Safari / la app de iOS y
la mayoría de los Android los reproducen; un navegador sin decodificador HEVC solo reproduce el audio, y el panel lo
avisa y ofrece la descarga.

Los formularios se construyen con el esquema que el tracker publica en `config/current`; mientras no lo publique, la
integración usa una copia incluida generada desde [configuration.md](configuration.md) (`schema_fallback.json`).

## Matriz de cobertura

Cada clave de [configuration.md](configuration.md), las estructuras de primer nivel de `tracker.json` /
`alerts.json` y lo que queda fuera de ellas. **How**: `form` = campo tipado en el panel; `json` = campo JSON validado
o el editor JSON crudo (siempre revisado por el dry run del tracker antes de guardar); `read-only` = se muestra, se
cambia en otro lado a propósito; `no` = no es posible desde Home Assistant. La tabla es generada (notas en inglés).

**Veredicto: Home Assistant es el panel.** Todos los ajustes de `tracker.json` y `alerts.json` se pueden editar dentro
de Home Assistant (formulario o JSON validado), con vista previa, diff, revisión optimista y respaldos. Lo que no es
posible queda fuera de los documentos de configuración a propósito: variables de entorno y secretos del contenedor
(nunca viajan por MQTT), el barrido del mapa PTZ (mueve el motor con herramientas del host), servicios aparte del host
(notificador de clips de mascotas, censo, watchdog de streams) y todo lo que pertenece a Frigate. Un panel web aparte
no cambiaría eso: necesitaría acceso al host o los mismos secretos, así que no se recomienda. Los interruptores de
`config_service` son de solo lectura a propósito (un panel que pudiera activar su propio candado de escritura lo
volvería inútil).

Regenera la tabla con
`python3 custom_components/ptz_tracker/coverage_matrix.py docs/configuration.md`
(`tests/ha/test_coverage.py` falla si una clave no está clasificada o falta aquí).

<!-- COVERAGE:BEGIN -->
Total 219 rows: form 153, json 40, read-only 5, no 21.

| Section | Key | How | Notes |
| --- | --- | --- | --- |
| tracker.json top | `cameras` | json | add/remove a camera in the raw JSON editor; per-key edits through the camera form |
| tracker.json top | `defaults` | form | site defaults tab |
| tracker.json top | `zone_alerts` | form | zones tab (zones, defaults, templates); calibration as a guided JSON field |
| tracker.json top | `topic_prefix` | json | raw JSON; changing it also needs the integration re-added with the new prefix |
| tracker.json top | `tracker_topic_prefix` | json | legacy alias of topic_prefix |
| tracker.json top | `frigate_topic_prefix` | json | raw JSON |
| tracker.json top | `profiles_dir` | json | raw JSON (path inside the container) |
| tracker.json top | `map_dir` | json | raw JSON (path inside the container) |
| tracker.json top | `watchdog` | json | raw JSON |
| tracker.json top | `site` | json | raw JSON |
| tracker.json top | `config_service` | read-only | the panel's own write switch: editing it from the panel would defeat it; set it in tracker.json on the host |
| config service | `enabled` | read-only | host-side switch of the MQTT config service (shown in the panel) |
| config service | `allow_write` | read-only | host-side write guard; when false the panel can preview but not save/restore |
| camera | `name` | json | camera identity = Frigate camera name; adding/renaming a camera is a raw JSON edit of `cameras` |
| camera | `mode` | form | select (configured mode); the live mode is the mode select entity |
| camera | `allow_live` | form | switch |
| camera | `labels` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `privacy_labels` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `targets` | json | list of TargetSpec; JSON field (usually inherited from the protocols) |
| camera | `person_policy` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `allow_person_tracking` | form | protocols tab switch (explicit opt-in) |
| camera | `tiebreak` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `target_noun` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `profile` | form | protocol list built from the available profiles |
| camera | `ptz_backend` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `ptz` | json | backend options object (credentials only as env var NAMES); JSON field |
| camera | `frame` | form | pair field |
| camera | `step_pan` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `step_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `left_increases_angle` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `up_increases_elevation` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `image_pan_inverted` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `image_tilt_inverted` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `deadzone_x` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `deadzone_y` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `reverse_deadzone_x` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `reverse_deadzone_y` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `reverse_window` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `min_score` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `min_area` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `confirm_updates` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `confirm_window` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `confirm_hold` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `cooldown` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `settle` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `move_duration` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `stale_after` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `lead_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `lead_cap` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `double_step_x` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `double_step_y` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `revalidate_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `external_tol_pan` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `external_tol_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `search_grace` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `side_max_steps` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `side_window` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `edge_margin` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `patrol_dwell` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `patrol_max_steps` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `patrol_min_interval` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `min_episode_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `waypoints` | json | list of {name, pose}; JSON field (pose values can be copied from the live pose sensor) |
| camera | `presence_timeout` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `max_moves_per_min` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `home_after` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `home_when_person` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `pose_margin` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `max_uncertainty` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `assumed_pose` | form | pose field with 'use current pose' |
| camera | `view_shift_pan` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `view_shift_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `geofence` | json | nested boxes (home/limits/track/forbidden); JSON field with dry-run validation |
| camera | `exit_hints` | json | list of hint objects; JSON field |
| camera | `hint_dwell_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `hint_recent_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `hint_min_interval` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `tilt_edge_scale` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `home_tol_pan` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `home_tol_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `privacy_pose` | form | pose field with 'use current pose' |
| camera | `probe_quiet_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `probe_min_interval` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `probe_parked_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `outside_track` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `outside_tol` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `recover_max_steps` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `useful_window_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_waypoint` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `terrace_waypoint` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `terrace_tilt` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `terrace_max_pan` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_dwell_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `terrace_dwell_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_return_wait_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_lower_frac` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `door_vy_min` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `unseen_hold_s` | form | schema-driven camera form (value, inherited value + origin, reset to inherited) |
| camera | `view_aliases` | json | list of alias groups; JSON field |
| camera | `schedule` | json | list of day/night profiles with nested geofence; JSON field |
| camera | `target_overrides` | form | targets tab: per label Follow yes/no (no = null), priority/min_score/min_area/identity, Remove adjustment |
| camera | `mode_windows` | form | calendar editor (mode, from/to time pickers, weekday chips, dates, note, lock checkbox, plain-language preview) |
| camera | `manual_step` | form | number (pose units; empty = one motor command); the PTZ pad's step selector overrides it per press |
| camera | `manual_hold_s` | form | number (seconds the automatic logic waits after a manual PTZ command) |
| camera | `allow_manual_in_privacy` | form | switch (manual PTZ in mode privacy; refused by default) |
| target | `label` | form | protocols tab, target override editor |
| target | `priority` | form | protocols tab, target override editor |
| target | `min_score` | form | protocols tab, target override editor |
| target | `min_area` | form | protocols tab, target override editor |
| target | `identity` | form | protocols tab: list of sub_labels |
| target | `identity_required` | form | protocols tab, target override editor |
| target | `aim` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `head_fraction` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `stationary_ignore_s` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `stationary_max_move` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `stationary_release_on_motion` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `stationary_action` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `settle` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `cooldown` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `confirm_updates` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `max_moves_per_min` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| target | `double_step_x` | json | camera `target_overrides.<label>` (or `targets`) in the raw JSON; the target editor covers priority/min_score/min_area/identity only |
| layers | `defaults` | form | site defaults tab: schema form of every camera key |
| layers | `profile` | form | protocol list |
| layers | `zone_alerts.defaults` | form | zones tab, 'zone defaults' form |
| layers | `zone_alerts.templates` | form | zones tab, template forms (add/remove/rename) |
| layers | `template` | form | select in the zone form |
| layers | `zone_alerts.calibration` | json | per camera pan/tilt calibration object (measured with tools/); JSON field with key table, example and live validation |
| zone | `name` | form | schema-driven zone form |
| zone | `camera` | form | schema-driven zone form |
| zone | `pan` | form | visual editor: draw a rectangle on the camera snapshot (needs calibration) or type [min, max] in motor units; 'whole image' leaves both empty |
| zone | `tilt` | form | visual editor: draw a rectangle on the camera snapshot (needs calibration) or type [min, max] in motor units; 'whole image' leaves both empty |
| zone | `alert` | form | schema-driven zone form |
| zone | `labels` | form | schema-driven zone form |
| zone | `min_score` | form | schema-driven zone form |
| zone | `dwell_s` | form | schema-driven zone form |
| zone | `cooldown_s` | form | schema-driven zone form |
| zone | `anchor` | form | schema-driven zone form |
| zone | `max_uncertainty` | form | schema-driven zone form |
| zone | `schedule` | form | list of HH:MM-HH:MM |
| zone | `enabled` | form | schema-driven zone form |
| zone | `frame_min_score` | form | schema-driven zone form |
| zone | `exit_grace_s` | form | schema-driven zone form |
| zone | `hold_margin` | form | schema-driven zone form |
| zone | `exclude_sub_labels` | form | list of recognised identities (Frigate sub_labels) |
| zone | `exclude_hold_s` | form | schema-driven zone form |
| zone | `exempt_scope` | form | select; choosing `person` shows the backtest warning |
| zone | `reappear_s` | form | schema-driven zone form |
| zone | `reappear_dist` | form | schema-driven zone form |
| zone | `repeat_s` | form | schema-driven zone form |
| zone | `min_box_h` | form | schema-driven zone form |
| zone | `max_box_top` | form | schema-driven zone form |
| zone | `min_frames` | form | schema-driven zone form |
| zone | `max_repeats` | form | schema-driven zone form |
| zone | `dwell_on_frames` | form | schema-driven zone form |
| zone | `hold_camera_margin` | form | schema-driven zone form |
| zone | `hold_camera_max_s` | form | schema-driven zone form |
| zone | `hold_camera_refresh_s` | form | schema-driven zone form |
| zone | `max_stale_s` | form | schema-driven zone form |
| zone | `welcome_alert` | form | schema-driven zone form |
| zone | `overlap_labels` | form | schema-driven zone form |
| zone | `overlap_iou` | form | schema-driven zone form |
| zone | `overlap_window_s` | form | schema-driven zone form |
| zone | `welcome_named_min` | form | schema-driven zone form |
| zone | `identity_grace_s` | form | schema-driven zone form |
| zone | `static_policy` | form | schema-driven zone form |
| zone | `static_delay_s` | form | schema-driven zone form |
| zone | `static_alert` | form | schema-driven zone form |
| zone | `frigate_zones` | form | list of Frigate zone names (drawn in Frigate); for fixed cameras with the whole image |
| alert player | `topics` | json | raw JSON; changes the MQTT contract of the alert player (it re-subscribes on reload) |
| alert player | `state_topics` | json | raw JSON |
| alert player | `silent_notify` | form | switch in the alerts tab |
| alert player | `alert_defaults` | form | alerts tab: defaults form (speakers, schedule, notify, clip, cooldowns) |
| alert player | `go2rtc` | json | raw JSON (URL) |
| alert player | `journal` | json | raw JSON (path inside the container) |
| alert player | `http` | json | raw JSON (bind/port of the clip server) |
| alert player | `tts` | json | raw JSON (wyoming/http endpoint, voice) |
| alert player | `notifiers` | json | raw JSON for type and env var NAMES; secret values stay in the container environment |
| alert player | `speakers` | form | alerts tab: speaker editor (add/remove a camera speaker; codec, rate, header_rate, input fields) |
| alert player | `alerts` | form | alerts tab: speakers, schedule, cooldown_s, max_seconds, steps editor, notify, clip and names forms |
| alert | `speakers` | form | list of cameras (speaker names) |
| alert | `steps` | form | step editor: ordered cards per type (beeps/siren/tone/melody/pause/tts) with units, ranges, reorder, summary line |
| alert | `cooldown_s` | form | number |
| alert | `max_seconds` | form | number |
| alert | `lead_s` | form | number |
| alert | `tail_s` | form | number |
| alert | `schedule` | form | list of HH:MM-HH:MM |
| alert | `clip` | form | form (pre_s, post_s, delay_s, retries, retry_s): inherit / off (null) / adjust here; merged over alert_defaults |
| alert | `notify` | form | form (to, min_gap_s, title, unknown_label, retries, retry_s): inherit / off (null) / adjust here; merged over alert_defaults |
| alert | `names` | form | key/value rows: identity -> spoken name (used by the {name} TTS placeholder) |
| environment | `ALERTS_CONFIG` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `AUTO_UNPAUSE_MAX` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `AUTO_UNPAUSE_S` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `DATA_DIR` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `FRIGATE_API` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `FRIGATE_PASSWORD` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `FRIGATE_USER` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `GO2RTC_API` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `LOG_LEVEL` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `MQTT_HOST` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `MQTT_PASS` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `MQTT_PORT` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `MQTT_USER` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `PTZ_MAP_DIR` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `PTZ_PROFILES_DIR` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `TRACKER_CONFIG` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| environment | `WATCHDOG_CONFIG` | no | container environment (.env/compose): needs a container restart; secrets never travel over MQTT |
| runtime | manual mode override (`<tp>/<cam>/set`) | form | mode select + silent switch + set_mode service |
| runtime | pause (`PAUSE.<cam>` / `<tp>/<cam>/pause/set`) | form | pause switch + pause service |
| runtime | manual PTZ (`<tp>/<cam>/ptz/set`: arrows, home, goto, waypoint, stop, resume) | form | PTZ buttons per camera + `ptz_tracker.ptz` service + PTZ pad in the camera tab; hold shown as `manual_until` |
| runtime | backups list / restore | form | backups tab + restore_backup service (dry-run diff first) |
| runtime | alert / decision journal | read-only | journal tab (filter by camera/event) |
| catalog | protocol definitions (`tracker/profiles/*.json`) | read-only | shipped with the tracker image; listed in the panel. Tune them per site with `defaults`/camera keys/`target_overrides`, or add a profile file in the repo |
| host | environment variables (MQTT/Frigate/notifier credentials, LOG_LEVEL, AUTO_UNPAUSE_*) | no | container environment (.env): secrets never travel over MQTT; needs a container restart |
| host | PTZ map sweep (`ptz_map/`, panoramas, recommendations) | no | produced by tools/ptz_sweep.py moving the motor with the tracker paused; not part of the MQTT contract |
| host | pet clip notifier, census and stream watchdog services | no | separate host services with their own settings; outside tracker.json/alerts.json |
| frigate | Frigate objects, masks, Frigate zones, recordings, face/classifier training | no | managed by Frigate (and its own Home Assistant integration) by design |
<!-- COVERAGE:END -->

## Pruebas

`/usr/bin/python3 -m unittest discover -s tests/ha` (solo biblioteca estándar; Home Assistant se simula):
topics, correlación petición/resultado (ids, timeouts, respuestas tardías, concurrencia), ventanas de calendario
(cruce de medianoche, días, fechas), resolución de capas (valor + origen + heredado), widgets y parseo por esquema,
diff, revisión de secretos, el flujo del hub (vista previa antes de guardar / revisión optimista / solo lectura), la
matriz de cobertura y una prueba con Node que dibuja cada pestaña del panel (se omite sin `node`). `test_media.py`
prueba la vista de media contra un Frigate falso (aiohttp: solo administradores, rutas cerradas, Range/206, estados
de export, autenticación inyectada en el servidor); `test_panel_history.py` dibuja la pestaña Historial en Node
(agrupación, identidad en palabras, estados del clip, filtros, vacío/error, aviso de alertas nuevas, ninguna petición
de clip antes de «Ver clip», paginación automática con `until`).
