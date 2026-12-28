# Lecciones aprendidas (ptz-tracker)

Todo lo aprendido operando cámaras Xiaomi con PTZ local y dónde quedó aplicado en el
código. Los números son **medidos**, no supuestos; los datos crudos de cada sitio viven fuera de este repo (ver
`sites/` y la sección de privacidad).

| # | Lección | Dónde quedó |
|---|---|---|
| 1 | Hardware y protocolo Xiaomi | `patches/`, `ptz_backends.XiaomiMissBackend`, [hardware/xiaomi.md](hardware/xiaomi.md) |
| 2 | Pasos de motor medidos | perfil `pets` (`pose_margin`), `step_pan/step_tilt` por cámara |
| 3 | Posición vacía / inconsistente | `ptz_backends.pose_from_reply`, `poses_from_box`, sonda `probe` |
| 4 | Reloj de audio | `patches/xiaomi-audio-ts.patch`, [audio-fix.md](audio-fix.md) |
| 5 | Caja en reposo (resting box) | `controller._fresh_pets`, `confirm_hold`, perfil `pets` |
| 6 | Zonas muertas e histéresis | perfil `pets` (`deadzone_*`, `reverse_deadzone_*`) |
| 7 | Geocerca (márgenes, bordes, empates) | `geofence.py`, `tests/test_geofence_ties.py` |
| 8 | Geocerca **por label** | `geofence.Box.labels`, `check_track_move(label=…)` |
| 9 | Patrulla / búsqueda | `controller._search`, perfil `pets` |
| 10 | Movimientos externos | `ptz_tracker._monitor`, alertas `external_move` / `self_motion_suspected` |
| 11 | Stream congelado | `tracker/stream_watchdog.py`, [troubleshooting.md](troubleshooting.md#stream-congelado) |
| 12 | Privacidad y personas | `person_policy`, `allow_person_tracking`, perfil `people` (opt-in) |
| 13 | Identidad (sub_label) | `TargetSpec.identity`, `tools/identity/`, [identity.md](identity.md) |
| 14 | Hardware del host | OpenVINO CPU basta; ver abajo |
| 15 | Notificaciones | `notifier/whatsapp.py` (Evolution v2 sendMedia), `clip_validate.py` |
| 16 | Operación remota | ControlMaster SSH / fail2ban |
| 17 | Cámaras genéricas ONVIF | `ptz_backends.OnvifBackend`, [hardware/generic-onvif.md](hardware/generic-onvif.md) |
| 18 | Aprendizajes adicionales (pose fuera de zona, HOME de privacidad, sitio remoto, entrenamiento, borrado por label) | sección 18, `tools/frigate_purge_label.py`, [troubleshooting](troubleshooting.md) |

## 1. Hardware Xiaomi (c301 / 046a01)

* `chuangmi.camera.046a01` y `mxiang.camera.c301`: **sin ONVIF**; el motor se mueve por el canal local MISS
  (cmd `0x112`) que expone el go2rtc parcheado (`POST /api/xiaomi/ptz`). El parche **siempre manda stop**.
* Pose en **unidades de firmware 0..~101**, no grados (1 u de pan ≈ 3.6°). El piso mecánico es elevation ≈ 1.
* La cámara **empuja su pose sola** cuando se mueve (mensaje `0x1001` con payload `00000113{"angle","elevation"}`),
  también si la mueve otro (mano, app, su propio seguimiento). Antes se filtraba por `cmd == 0x113` y se perdían.
* c301: el 2K real solo llega con `subtype=3`; `subtype=1/2` = 848x480. ~15 fps nativos (no es pérdida).
* `ffmpeg:CAM#video=h264#width=1280` sin altura da 1280x725 → `height not divisible by 2`: da ambas dimensiones.
* go2rtc en red bridge no conecta (CS2/UDP 32108 no cruza el NAT): `network_mode: host`.
* Desactiva en la app Mi Home el **seguimiento de movimiento** y la **posición de sueño/privacidad**: si no, la
  cámara se mueve sola (lo detecta `self_motion_suspected`: ≥3 movimientos no comandados en 10 min).

## 2. Pasos medidos

* Valores típicos observados en c301: **pan 4.0 u** por comando (≈14°, la imagen se desplaza 0.119 del ancho); **tilt 8–14 u, no
  constante** (71→63→71, 71→58→45…). Otras unidades midieron pan 4.0–4.1 u y tilt 18.6–19.0 u (varía por modelo/firmware).
* Config conservadora: `step_pan` 4.0, `step_tilt` 13, `pose_margin` 1.0 y **corregir con la pose leída después
  de cada paso** (dead-reckoning solo como respaldo: `uncertainty` crece y obliga a re-leer si pasa de 4 u).
* Un comando tarda ~3.5 s; más `settle` 1.5 s y `cooldown` 5 s. Sirve para un objetivo que deambula o descansa, no
  para uno que corre. `max_moves_per_min` 4 (desgaste y ruido).
* Mide tus pasos con `tools/ptz_sweep.py` / `tools/map_camera.py` antes de pasar a live.

## 3. Posición vacía / inconsistente

* La respuesta 0x113 a veces llega en `reply`, a veces en `stop` (hex con prefijo `00000113`), a veces **vacía**
  (c301). Se busca en todos los campos y en un listener paralelo de `/api/xiaomi/motor`.
* Paso con ack `0x114` y sin pose = **tope mecánico** (`at_limit`), no error.
* La pose asumida/guardada **no es confiable**: una cámara se creía en el tope (pan 100.5) y estaba en 86.8. Al entrar en
  live se hace una **sonda neta cero** (abajo+arriba, o arriba+abajo si está en el piso) antes de mover, y una
  revalidación cada `revalidate_s` (120 s) cuando está inactiva y sin objetivo ni persona.
* El backend ONVIF sigue el mismo contrato: si `GetStatus` no trae posición, `after=None` y el controlador estima.

## 4. Reloj de audio (go2rtc Xiaomi)

El productor MISS usaba reloj de cámara para video y un contador sintético para audio que volvía a 0 en cada
reconexión: clips con PTS de audio absurdos (WhatsApp/iOS sin audio). Parche `xiaomi-audio-ts.patch`: sincroniza
el audio con el reloj de la cámara si se desvía > 0.5 s. Antes de enviar un clip se **valida** (`clip_validate.py`)
y, si no sirve, se manda un respaldo en vivo de 20 s. Detalle: [audio-fix.md](audio-fix.md).

## 5. Caja en reposo (resting box)

Frigate solo publica `update` cuando la caja cambia: objetivo quieto = silencio (p90 5.2 s, máx. 60 s). Con
`stale_after` 4 s el tracker creía que no había objetivo. Ahora: caja válida 20 s y **hasta 5 min si el conteo MQTT
dice que sigue y la cámara no se movió** desde esa caja; confirmación por `confirm_hold` (3 s de caja quieta
pidiendo el mismo giro). Si el conteo dice presente pero no hay caja: `/api/events?in_progress=1` cada 6 s.
`frigate/tracked_object_update` no sirve (en 0.18.2 solo lo publican GenAI/LPR).
Además `min_score` 0.55 tiraba el 18 % de las cajas reales (mediana 0.66, Frigate acepta dog desde 0.45): 0.40.

## 6. Zonas muertas, histéresis, adelanto

`deadzone_x` 0.22 / `deadzone_y` 0.36 (un paso mueve ~12 % del ancho: con menos, oscila). Deshacer el último
giro en 15 s exige 0.34 / 0.45. Adelanto por velocidad de la caja (`lead_s` 1 s, tope 0.15) y **2 pasos** si
|dx| > 0.40. Cajas tomadas antes de terminar un movimiento (+`settle`) no se comparan.

## 7. Geocerca

* Unidades de motor. `track` (donde puede aterrizar el seguimiento), `transit` (solo para acercarse a `track`),
  `forbidden` (nunca, ni yendo a HOME; solo se permite **salir** de una si alguien dejó la cámara dentro), `home`.
* Bugs encontrados con replay: el margen se aplicaba también al piso mecánico y a la frontera entre cajas
  adyacentes (v1: **0 movimientos y 600 bloqueos** desde HOME); el borde de una prohibida no contaba (`<`
  estricto); empate de medio paso hacia HOME sobrepasaba el destino (`_step_counts`).
* Un waypoint en prohibida o fuera de `track` se descarta y se reporta (`config_issue`). HOME en prohibida se
  reporta al arrancar.
* Fuzz: 40 corridas × 400 eventos, >500 comandos, **0 violaciones** (`test_fuzz_random_dogs_zero_violations`).

## 8. Geocerca por label

Las zonas de calle pasaron de **prohibidas** a **seguimiento**. En v2 eso significaba que la mascota también podía
llevar la cámara a la calle. En v3 cada caja `track`/`transit` puede llevar `"labels": ["car", "truck"]`: solo se
usa mientras se sigue esa etiqueta. Ejemplo: vehículos solo en la calle, mascotas solo dentro. Las prohibidas
siguen siendo globales. Patrulla y HOME usan la unión de zonas.

## 9. Búsqueda, patrulla, censo

SEGUIR → BUSCAR (2 pasos hacia el borde por donde salió la última caja, 25 s) → PATRULLA (waypoints, más
cercano primero, 12 s c/u, ≤40 pasos, ≤1 patrulla / 5 min) → HOME. Un episodio exige ≥3 detecciones en ≥4 s.
Modo censo (`data/CENSUS`): patrulla aunque no haya episodio, con tope de horas. Sin identificación individual el
censo solo cuenta simultáneos (ver 13). Validado con motor real en las 3 cámaras: 0 violaciones.

## 10. Movimientos externos

Hilo pasivo por cámara live: pose no comandada (>2.5 u pan / >6 u tilt) → `external_move`, se adopta la pose real
y se planea desde ahí. Cada paso compara pose esperada vs leída → `pose_mismatch`. `self_motion_suspected` con 3 en
10 min.

## 11. Stream congelado

El productor Xiaomi en go2rtc **se reconectó solo**, pero Frigate siguió con frames vacíos/idénticos para esa
cámara (sin eventos ni detecciones nuevas) hasta reiniciar Frigate. Nada avisó. Ahora `stream_watchdog.py`:
frame idéntico (`latest.jpg` con el mismo hash ≥ 90 s; un sensor vivo siempre tiene ruido), frame vacío (JPEG
diminuto), `camera_fps` ≈ 0, y bytes del productor de go2rtc. Diagnóstico **productor** (cámara/go2rtc) vs
**consumidor** (Frigate atorado, el caso real) y recuperación escalonada: alerta → toggle de la cámara en Frigate
(MQTT `enabled/set`) → reinicio de Frigate (`POST /api/restart`) → comando propio. Arranca en `dry_run` (solo
alerta). Ver [troubleshooting](troubleshooting.md#stream-congelado).

## 12. Privacidad

* Por defecto (`person_policy: privacy`) **nunca se sigue a una persona**; con una persona en cuadro no se busca
  ni se patrulla (solo se permite volver a HOME). `ignore`: tampoco se siguen pero no congelan (cámaras de calle).
* Seguir personas exige `person_policy: follow` **y** `allow_person_tracking: true` en la cámara (el perfil
  `people` no lo trae a propósito). El servicio emite `config_warning` de privacidad en cada arranque.
* Frigate: solo los labels objetivo generan review/clips; sin 24/7 ni grabación por movimiento; retención corta.
* Si borras de la DB de Frigate eventos de un label (haz antes un respaldo `frigate.db.bak-<fecha>`) y
  cambias la política, revisa también lo ya grabado.
* Datos de cada sitio **fuera del repo**: `sites/` ignorado salvo `sites/example/`, escáner `scripts/secret_scan.py`
  (tokens `V1:`, `did=`, IPs LAN, JIDs de WhatsApp, rutas `/home/…`, términos privados locales).

## 13. Identidad

Frigate solo dice `dog`. Frigate 0.18 trae `semantic_search` (modelo `small`, CPU) y `classification.custom` con
`object_config.classification_type: sub_label`: la clase ganadora queda como `sub_label` del evento. El tracker la
lee de MQTT/API y la usa en `targets[].identity` (preferir) o `identity_required` (solo ese individuo).
Dataset: `/media/frigate/clips/<modelo>/dataset/<clase>/`; tras activar semantic search, reindexar con
`PUT /api/reindex` en el puerto interno 5000. Clusterizar recortes (MobileNetV2, coseno, umbral ≈0.45–0.48 en
mascotas) ayuda a etiquetar rápido. Flujo: [identity.md](identity.md).
Lección colateral: la `box` de Frigate es `[x, y, w, h]` con **esquina superior izquierda** (con centro, el
recorte salía con fondo).

## 14. Hardware del host

i5-7300HQ, 3 cámaras 1280x720 @5 fps, YOLO11n 320 ONNX en **OpenVINO CPU** + semantic search small: suficiente.
El driver NVIDIA desalineado del host **no es requisito**; no bloquees el despliegue por la GPU. El tracker usa
~17 MB RAM y CPU ~0 (no decodifica video).

## 15. Notificaciones

Clips por WhatsApp (Evolution API v2 `sendMedia`) tras validar el mp4, con throttle por cámara y tope por hora.
Genérico y opcional (`notifier/whatsapp.py`): destinatario y llaves solo por entorno; backend `stdout` por
defecto.

## 16. Operación remota

Si administras el host por SSH con fail2ban activo, **no** abras decenas de conexiones (barridos, bucles de `ssh`):
usa `ControlMaster auto` + `ControlPersist` en `~/.ssh/config` y agrupa comandos. Nada de escaneos de red.

## 17. Cámaras genéricas ONVIF (V380 / V360 Pro)

Backend `onvif` (ContinuousMove+Stop o RelativeMove, `GetStatus` si da posición). Lo no probado en hardware está
marcado en [hardware/generic-onvif.md](hardware/generic-onvif.md).

## 18. Aprendizajes adicionales

* **Pose fuera de toda zona `track` al arrancar.** Una cámara quedó en una pose como (30, 78) con `track` = giro 0–35: el tracker
  leyó la pose, no podía mover sin salir de la geocerca y se estacionó (`HOME`, sin acción). La regla actual solo
  permite *salir* de una zona **prohibida**; una pose en "tierra de nadie" no se corrige sola. **Pendiente de
  código:** al arrancar o en `external_move`, si la pose no está en `track`/`transit`, mover hacia la caja más
  cercana (o al menos emitir alerta `pose_outside_track`). Mientras tanto: pausar (`data/PAUSE.<cam>`), colocar la
  cámara a mano y guardar esa pose como HOME ampliando `track`.
* **HOME de privacidad vs. búsqueda.** Un HOME que mira una pared/cama deja al tracker sin ver nada: sin cajas no
  hay seguimiento ni episodios, solo patrulla periódica. Un HOME debe ver la habitación; la privacidad se resuelve
  con zonas `forbidden`, no con una pared (snapshot casi liso: ~8 KB, desviación ~18, frente a 60–100 KB).
* **Sitio remoto sin equipo local.** El cliente CS2/MISS solo hace *LAN search*: con la URL sin IP la nube de Xiaomi
  sí entrega las llaves (`miss_get_vendor`) pero el handshake falla (`cs2: handshake: lan search: no reply`). No hay
  relevo por internet en este parche. Para una cámara en otra red hace falta un equipo siempre encendido allí con
  Tailscale como *subnet router* (cualquier Linux con Ethernet; <100 MB de RAM). Una Pi Zero con solo wifi y un
  ESP32 no sirven. Las subredes de ambos sitios no deben coincidir.
* **Entrenar el clasificador en la UI.** Con las clases vacías el botón *Entrenar* está deshabilitado: exige
  imágenes en **≥2 clases**. Los recortes pendientes viven en `clips/<modelo>/train/` y las clases son carpetas
  en minúscula en `dataset/`. Con 17–54 imágenes por clase el modelo entrena (minutos, ~360 % de CPU del
  contenedor) pero las clases parecidas se confundirán; ver [identity.md](identity.md).
* **Sin identidad no hay "encontrar a los N".** El censo solo cuenta objetivos *simultáneos*; el mensaje debe
  decirlo y no afirmar quiénes son (la suma entre cámaras puede contar dos veces al mismo).
* **Borrado por label.** `tools/frigate_purge_label.py` borra eventos de un label y las grabaciones de esos
  momentos solo con la API. Dry-run por defecto; irreversible con `--apply`. Sigue deteniéndose a Frigate de
  detectar: para eso hay que quitar el label de `objects.track`.
* **`PUT /api/streams` de go2rtc no persiste** en `go2rtc.yaml`: sirve para probar una fuente y borrarla
  (`DELETE /api/streams?src=…`) sin tocar la config ni reiniciar.

## 19. Búsqueda y probes (v4)

* **Salir por el borde superior centrado = la cámara mira de lejos.** El objetivo se aleja hacia donde la cámara
  no llega con un paso; subir el tilt repetidamente solo se pasa. Mejor un hint de salida (ir/esperar donde
  reaparece) que repetir pasos hacia el borde.
* **Los pasos de tilt grandes se pasan.** Con la caja tocando el borde, medio paso (`tilt_edge_scale`) y máximo un
  paso lateral; si no aparece, hint o patrulla.
* **El motor puede ser asimétrico** (subir ≠ bajar en unidades reales). Un probe "arriba y abajo" no es neutro: cada
  uno desplaza HOME. Los probes que mueven desordenan HOME; evitarlos con actividad reciente, limitarlos en el
  tiempo y verificar HOME contra una tolerancia (`home_tol_*`) en vez de dar por bueno cualquier `home_reached`.
* **Volver a HOME demasiado pronto** pierde al objetivo que sigue cerca de donde salió: esperar `hint_dwell_s` en el
  punto probable cuando hubo un objetivo reciente.
* **Pose fuera de toda zona `track`** (arranque o movimiento externo): volver paso a paso a la caja más cercana sin
  entrar en zona prohibida; si no hay ruta, alerta y pausa. Nunca reanudar a ciegas.
* **Para comparar versiones usa lazo cerrado**, no solo el replay de decisiones: `tools/replay/closed_loop.py`
  reconstruye el mundo desde las detecciones y mueve una cámara simulada con el controlador a probar. Es un modelo
  (suposiciones documentadas), útil para pasos/probes/deriva/geocerca, no para medir la tasa real de reencuentro.
* **Calibrar hints con datos reales antes de asumirlos.** Una hipótesis "sale por arriba → va a X" puede ser falsa;
  marca el hint como provisional y revisa `search_episode` / `hint_learning.json`.
* **Bocina de cámaras Xiaomi MISS a 16 kHz.** go2rtc anuncia el canal de ida como PCMA/8000 sin indicar la
  frecuencia a la cámara; los modelos con micrófono a 16 kHz reproducen al doble de velocidad (ruido). Enviar 16 kHz
  reetiquetado a 8 kHz con `-readrate 2` (plantilla en `go2rtc.yaml`). No validar con el micrófono de la misma cámara:
  es half-duplex. Ver [speaker.md](speaker.md).
* **Zonas en una PTZ: coordenadas del motor, no píxeles.** Una zona dibujada en la imagen se desplaza con cada
  movimiento del tracker. Proyectar la detección con la pose (`pose + signo * (x-0.5) * unidades_por_cuadro`) da
  un punto absoluto estable; la calibración se mide una vez cruzando vistas vecinas de un barrido. Ignorar la
  detección mientras la cámara se mueve (pose desconocida) en vez de adivinar. Ver [zone-alerts.md](zone-alerts.md).
* **Proyectar el historial antes de activar una alerta.** Contar cuántas detecciones pasadas habrían caído en la
  zona da la tasa de alertas esperada y evita una sirena cada minuto.
* **Una mascota puede salir etiquetada a la vez como `dog` y `person`.** Ni la altura de caja ni el puntaje lo
  separan cuando está lejos; sí lo hace el solapamiento con el track `dog` simultáneo (`overlap_labels`). La cura de
  fondo es un clasificador de atributos sobre `person` entrenado con esos recortes.
* **El reconocimiento facial llega tarde en cámaras con caras pequeñas.** La alerta disuasoria dispara antes que el
  `sub_label`; mide la latencia por cámara antes de añadir una espera (`identity_grace_s`) y documenta su costo.
* **Un mapa automático puede contradecir las poses que el dueño elige.** Si `home` o `privacy_pose` caen dentro de
  una zona prohibida heredada (`from_map`), la caminata se bloquea (`home_blocked`): redefine la geocerca, no fuerces.
* **"Evento abierto" no es "está ahí ahora".** Un objeto estático confundido con mascota puede mantener un evento
  activo horas; para reportar ubicación usa el último movimiento, no solo `end_time == null`.
* **El fps anunciado no es el fps real.** Algunas cámaras declaran 30 fps (`r_frame_rate`) y entregan ~20; re-temporizar
  con el valor anunciado acorta el video, lo desfasa del audio y el clip termina enviándose sin audio. Mide
  paquetes / duración.
* **Una alarma con `repeat_s` necesita tope (`max_repeats`).** Una persona real quieta mucho tiempo (limpieza) la
  haría sonar sin fin.
* **"Evento sin clip" no siempre es un fallo.** Frigate publica por MQTT objetos que luego descarta como falso
  positivo (la API devuelve 404); no hay clip que enviar.
* **Ampliar una zona mete al objeto de al lado.** Al bajar el límite de una zona para capturar un caso confirmado
  entra también lo que está en el suelo justo delante o detrás, a veces más cercano a la cámara y con puntaje más
  alto que el caso real. La posición sola no separa "sobre la superficie" de "junto a la superficie": para eso la
  caja del objeto tiene que alcanzar una altura mínima dentro de la zona (`min_box_h`), porque el que está encima
  se ve más grande. Fíjate en el margen: si el caso confirmado más pequeño mide 0.21 y el falso más alto mide
  0.18, el umbral va en medio, no en el valor del caso real.
* **Un caso confirmado no basta para calibrar una zona.** Con un solo positivo, cualquier umbral queda a un pelo del
  falso positivo más cercano. Pide al dueño una verdad de terreno de varios positivos y varios negativos
  revisados visualmente, y valida el par (umbral, positivos) con backtest antes de desplegar.
* **El resumen de un subagente puede llegar corrupto.** Si el informe final sale con marcado de herramientas en
  vez de texto, no lo rescates a ojo: léelo desde el transcript de la ejecución y **verifica cada dato contra los
  datos crudos** (registros, API, snapshots). Un resumen ilegible es una pista de trabajo, no una evidencia.

## A safety pause must not be permanent

A tracker-made pause (`PAUSE.<cam>` containing `auto`) is retried: after `AUTO_UNPAUSE_S` (default 120) the
file is removed and the pose is re-read from the motor; the counter resets once the pose is back inside the track.
After `AUTO_UNPAUSE_MAX` (default 3) failures the pause stays and the owner is told once. A hand-made (empty)
`PAUSE.<cam>` is never touched. Reason: one bad pose reading outside every track zone had switched following off
for hours without anyone noticing, while detection and alerts kept working and hid the problem.

## Leaving a parking pose must clear "parked at HOME"

`parked` means "the camera is at HOME, do not walk there again". Any walk to another resting pose (privacy) must clear
it: otherwise switching privacy -> live leaves the camera at the privacy pose for hours while its state says it is
resting at HOME, and a repeated mode toggle looks like the camera has two different HOMEs. Set `home_tol_*` on cameras whose
tilt can drift (probes, hand moves): without it a parked camera never compares its read pose with HOME.
When the owner positions a camera by hand for several roles in one session (HOME, privacy, waypoints), confirm
the role of each read before saving it: a HOME one step from `privacy_pose` now raises a warning.

## A zone dwell is measured in camera time, not in delivery time

The two clocks of a detection are not the same thing: `frame_time` is when the camera saw the object, and the
delivery time is when the tracker processed it. Under host load, MQTT backlog or a burst of detections arriving
together, the delivery gap can be several seconds longer than the real gap between two frames. A dwell measured
on the delivery clock restarts on that gap and the alert never fires, even though the object really was there the
whole time. Measure the dwell as the span of `frame_time` of the sightings inside the zone, and measure the gaps
the same way: more than `dwell_s` + `exit_grace_s` of camera time without a sighting really does mean the object
left. Keep the delivery clock for identity, repeats and cooldown, which are about the alert, not about presence.

## A replay over the decision log is not a positive control

A backtest that reads the tracker decision log cannot prove that a zone alert still fires. When a zone holds the
camera, the detection loop returns before the decision stage, so the sightings consumed by the zone engine are
never written to the log; the replay only sees the detections that reached the decision stage. The log is
therefore missing exactly the detections that matter for a zone, and the replay reproduces none of the real
alerts. To validate a zone change you need a positive control: the real events, replayed with the calibration
in force today, not the log rows that happen to have a trigger. A zone geometry re-fitted later also makes old
events comparable only if the calibration of the camera was not changed in between.
