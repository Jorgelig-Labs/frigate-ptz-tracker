# Zonas absolutas y alertas sonoras (PTZ)

Base genérica para "si se detecta `<label>` en `<zona>`, ejecuta `<alerta>`" en cámaras PTZ que se mueven
(tracking, patrulla, búsqueda). Nada aquí depende de un cuarto, mueble, mascota o modelo de cámara concreto.

## Por qué no usar las zonas de Frigate en una PTZ

Una zona de Frigate se dibuja sobre la imagen. Cuando el tracker gira la cámara, la misma zona en píxeles cubre
otra parte del cuarto: la alerta salta donde no debe o no salta. Además, una zona real puede abarcar varias vistas
y las vistas se solapan.

Solución: definir las zonas en **coordenadas del motor** (las mismas unidades que `pose`: paneo / inclinación) y
proyectar cada detección a esas coordenadas usando la pose de la cámara en ese momento.

```
pan_abs  = pose_pan  + pan_sign  * (x - 0.5) * pan_units_per_frame
tilt_abs = pose_tilt + tilt_sign * (0.5 - y) * tilt_units_per_frame
```

`x, y` = punto de la caja normalizado (0..1; por defecto el centro inferior = patas / punto de contacto).

`pan` y `tilt` de una zona son cada uno un rango **[mínimo, máximo]** en esas unidades absolutas (no «ángulo,
elevación» de un punto). En Home Assistant el panel deja dibujar el rectángulo sobre la foto de la cámara y lo
convierte con la misma fórmula (inversa) usando la calibración y la pose leída.

### Cámaras fijas: toda la imagen y `frigate_zones`

En una cámara **fija** las zonas de Frigate sí sirven: la imagen no se mueve. Una zona del tracker sin `pan`/`tilt` es
**toda la imagen** (no necesita calibración) y, opcionalmente, `frigate_zones: ["porch_area"]` la limita a los objetos
que Frigate reporta dentro de alguna de esas zonas (`after.current_zones` del evento MQTT). Las zonas se dibujan en la
interfaz de Frigate; el tracker solo usa sus nombres. Limitaciones: la cámara debe estar en `cameras` del tracker (puede
estar en modo `off`), y las detecciones del respaldo por API (sin MQTT) no traen `current_zones`, así que no cuentan
para esas zonas. En una PTZ no uses `frigate_zones` mientras la cámara se mueva: la zona de Frigate gira con la imagen.

## Flujo

```
Frigate (MQTT frigate/events)
  -> tracker: Detection + pose actual  -> zones.py (proyección, dwell, cooldown, horario)
  -> MQTT {topic_prefix}/{camera}/zone  {"zone","alert","label","score","abs":[pan,tilt],...}
  -> alert_player.py: renderiza la alerta (tonos, sirena, TTS local) por formato de bocina
  -> go2rtc backchannel (POST /api/streams?dst=<camera>&src=ffmpeg:http://...)
```

El consumidor es intercambiable: Home Assistant, un notificador o cualquier cliente MQTT puede escuchar
`{topic_prefix}/+/zone` en lugar de (o además de) `alert_player`.

## 1. Calibrar la cámara (una vez)

1. Barrido de poses con `tools/map_camera.py` (rejilla de paneo × inclinación).
2. `tools/ptz_panorama.py <map_dir> pano.jpg` une las vistas en un panorama con reglas P/T y mide la calibración
   cruzando vistas vecinas (ORB + mediana). Imprime `px_per_pan_unit`, `px_per_tilt_unit`, `fov_pan_units`,
   `fov_tilt_units`:
   * `pan_units_per_frame = fov_pan_units`, `tilt_units_per_frame = fov_tilt_units`
   * signo: si el contenido se desplaza a la derecha cuando el paneo crece → `pan_sign: -1`.
3. Dibuja la zona sobre el panorama: un rectángulo `pan: [a, b]`, `tilt: [c, d]`.
4. Valida: proyecta las detecciones históricas (pose de `decisions.jsonl` + caja del evento) con `--points` y
   revisa que caigan donde esperas. Cuenta cuántas habrían disparado: es tu tasa de alertas esperada.

Haz el barrido **de día** si puedes: en IR nocturno los muebles casi no se distinguen.

## 2. Configurar zonas (`tracker.json`)

```json
"zone_alerts": {
  "calibration": {"cam1": {"pan_units_per_frame": 21.5, "tilt_units_per_frame": 104, "pan_sign": -1, "tilt_sign": 1}},
  "defaults": {"labels": ["dog", "cat"], "min_score": 0.6, "dwell_s": 1.0, "cooldown_s": 60,
               "anchor": "bottom", "max_uncertainty": 4.0},
  "zones": [{"name": "counter", "camera": "cam1", "pan": [76, 101], "tilt": [1, 45], "alert": "counter_alert",
             "schedule": ["08:00-22:00"]}]
}
```

Reglas (deterministas, sin IA en el lazo):

* Se ignora la detección si la cámara **se está moviendo** o la pose es desconocida / con incertidumbre >
  `max_uncertainty`: nunca se adivina la posición.
* `dwell_s`: el objeto debe seguir dentro ese tiempo (filtra cruces rápidos y falsos positivos de 1 cuadro).
* Una alerta por objeto mientras siga dentro; `cooldown_s` por zona entre objetos distintos.
* `schedule`: ventanas locales `HH:MM-HH:MM` (cruzan medianoche si fin < inicio).
* Funciona en cualquier modo del tracker (`live`, `dry_run`, `off`) mientras haya pose.
* Etiquetas libres: `person`, `car`... — la privacidad (no seguir personas) la decide la configuración, no el código.

## 3. Configurar la alerta (`alerts.json`)

Ver `examples/alerts.example.json` y el docstring de `tracker/alert_player.py`. Una alerta es una lista de pasos:

| paso | parámetros |
|---|---|
| `beeps` | `freq`, `on`, `off`, `seconds` |
| `siren` | `low`, `high`, `period`, `seconds` |
| `tone` | `freq`, `seconds` |
| `tts` | `text` (Wyoming Piper local) |
| `pause` | `seconds` |

Cada paso admite `level` (0..1). `max_seconds` es un tope duro (se recorta con desvanecido y se registra).
Los clips se pre-renderizan al arrancar (sin latencia de TTS al disparar) y se sirven por HTTP local con una URL
única por reproducción: así varias cámaras suenan a la vez (go2rtc rechaza el mismo `src` simultáneo con HTTP 500).

Formatos de bocina (`speakers`): ver [speaker.md](speaker.md). OPUS/48 kHz directo; Xiaomi MISS que reproduce
a 16 kHz con canal anunciado PCMA/8000 → `rate: 16000, header_rate: 8000, input: <plantilla -readrate 2>`.

Zonas reutilizables: define el protocolo una vez en `zone_alerts.templates` y cada zona lo usa con `"template"`;
`exempt_scope` (`zone`, `hybrid`, `person`) decide si una persona reconocida calla toda la zona o solo a esa persona. Ver
[protocols.es.md](protocols.es.md). Antes de cambiar `exempt_scope`, reproduce el historial de personas: Frigate
guarda en `timeline` las cajas de cada objeto (`visible`, `stationary`, `gone`) con su `sub_label`; alimenta el
`ZoneEngine` real con esas detecciones (una por segundo entre puntos) con la configuración vieja y la nueva, compara
primero la vieja contra las alertas reales del journal (`alerts.jsonl`) para saber qué fracción reproduce el replay, y
revisa por foto cada alarma nueva antes de activarla.

Vigilancia silenciosa: el alert player lee el estado retenido del tracker (`state_topics`, por defecto los tópicos
`.../zone` con `/state`) y no suena en ninguna bocina cuya cámara esté en modo `silent`; las alertas silenciadas se
registran como `alert_silenced` y siguen notificando si `silent_notify` es `true` (por defecto). Ver
[modes.es.md](modes.es.md).

## 4. Desplegar

Mismo imagen que el tracker, segundo servicio (`compose.tracker.yaml`):

```yaml
  alert-player:
    image: local/ptz-tracker
    network_mode: host          # go2rtc debe poder leer http://127.0.0.1:<port>/...
    env_file: .env              # MQTT_HOST/PORT/USER/PASS
    environment: {ALERTS_CONFIG: /config/alerts.json}
    entrypoint: ["python", "/app/alert_player.py"]
    command: ["run"]
    volumes: ["./alerts.json:/config/alerts.json:ro"]
```

## 5. Probar sin simular detecciones

* Audio solo: `alert_player.py play <alert> [--camera C]` (o `render <alert> --out DIR` para escuchar el WAV).
* Cadena player: publicar en `{topic_prefix}/<camera>/zone` `{"alert": "<alert>", "test": true}`.
* Cadena completa: con un objeto real en la zona. No publiques eventos falsos en `frigate/events`.

## Zonas de personas: identidad, bienvenida y filtros anti-falsos positivos

Una zona puede vigilar `person` en **toda la vista** (sin `pan`/`tilt`) y distinguir personas registradas
(reconocimiento facial de Frigate, `sub_label` + puntaje) de desconocidas. Todo es opcional y por zona; con los
valores por defecto el comportamiento no cambia.

| Clave | Efecto |
|---|---|
| `exclude_sub_labels` | identidades registradas que **no** disparan la alerta de la zona |
| `exclude_hold_s` | silencio de la zona tras ver una identidad excluida (p. ej. 600 s) |
| `welcome_alert` | alerta a reproducir para una identidad excluida (cortinilla + saludo) en vez de la disuasoria |
| `welcome_named_min` | puntaje mínimo para saludar **por nombre**; entre el umbral de Frigate y este valor se saluda sin nombre (`text_anon`) |
| `max_repeats` | con `repeat_s`: máximo de repeticiones por objeto tras la primera alerta (`-1` = sin tope) |
| `dwell_on_frames` | además del reloj de llegada, acepta el `dwell_s` medido en tiempo de cámara (diferencia de `frame_time` dentro de la zona): si las detecciones llegan tarde y en ráfaga por carga del host, la permanencia real sigue contando. Los huecos se miden también en tiempo de cámara: más de `dwell_s` + `exit_grace_s` sin avistamiento reinicia la permanencia. El reloj de entrega sigue mandando en identidad, repeticiones y enfriamiento |
| `identity_grace_s` | mientras el objeto **aún no tiene** `sub_label`, la primera alerta espera hasta N s desde que entró; si llega una identidad registrada solo hay bienvenida, si vence el plazo sin identidad suena de inmediato. Un nombre no registrado no espera |
| `repeat_s` | repetir la alerta mientras el mismo objeto siga dentro |
| `min_box_h` / `max_box_top` | altura mínima de la caja y tope superior (fracción del cuadro): descarta mascotas cercanas etiquetadas como persona, y separa "sobre la superficie" de "junto a la superficie" (el que está encima se ve más grande) |
| `overlap_labels`, `overlap_iou`, `overlap_window_s` | ignora un cuadro de `person` que se encima (IoU ≥ `overlap_iou`) con un track de esas etiquetas (`dog`, `cat`) visto en la última ventana: un animal etiquetado a la vez como perro y persona no dispara |

Niveles recomendados: sin cara o puntaje bajo → disuasión; puntaje medio → bienvenida anónima; puntaje alto →
bienvenida con nombre. Ver [identity.md](identity.md) para registrar caras.

`identity_grace_s` es un compromiso medible: un intruso oye la alarma N s más tarde y las visitas más cortas que N
no suenan. Elige N con la latencia real de reconocimiento de **esa** cámara (hora de cada intento de cara en
`clips/faces/train` menos el inicio del evento) y un backtest de visitas; no con la mediana global.

## Objetos que nunca se mueven (ropa tendida detectada como persona)

`static_policy` (`off` | `suppress` | `watch`, con `static_delay_s` y `static_alert`) decide qué hace la zona con una
pista de una etiqueta cuyo objetivo usa el filtro de estáticos (`stationary_ignore_s`) y que **nunca** mostró
movimiento real. `suppress`: no alerta hasta que se mueva. `watch`: una sola alerta tras `static_delay_s`, con el
nombre `static_alert` y `"static": true` en el hit. Diseño y límites en
[design-stationary-filter.md](design-stationary-filter.md) (en inglés). Por defecto `off`: sin cambios.

## Limitaciones conocidas

* La proyección lineal es exacta cerca del centro y aproximada en los bordes (distorsión de lente); deja margen.
* La pose entre comandos es estimada (dead reckoning); por eso existe `max_uncertainty`.
* Con zoom óptico, la calibración cambia con el zoom (no soportado: cámaras sin zoom).

## Hold the camera while a zone measures dwell

A zone's dwell is measured with the pose the detection was seen at. If the tracker starts following the object
after its first frames, the pose changes mid-dwell, later frames are skipped (`moving`) or project elsewhere, and
the zone never fires. `hold_camera_margin` (units, >0) makes the tracker leave the camera still while a matching
object, above the frame gate and not yet alerted, is inside the zone grown by that margin. `hold_camera_max_s`
(default 12) bounds the hold per object, after which following resumes. Keep the margin small so objects that
are merely near the zone do not freeze the camera. The hold also blocks the tracker's periodic (1 s) decisions and
the pose-revalidation probe, which run without a fresh detection, for `hold_camera_refresh_s` (default 2.5) after
each held detection; without that, the camera moves a few seconds into the dwell because the detector reports a
still object only now and then.

Separately, an alert can only fire if the detector reports the object: a small, light-coloured animal among
clutter may sit below the detector's confirmation threshold. Check the detector's own event list for the
moment before tuning zone geometry.

## A surface that runs toward the camera spans a long tilt range

A counter or table that runs diagonally toward the lens projects (bottom anchor) from high tilt at its far end to
near the camera's own tilt at its near end. A zone fitted only to far-end cases misses a pet on the near end. The
object people climb to reach it (a stool, a chair) sits just below the near end: put the zone's lower tilt
bound in the middle of the gap between the two, measured from real boxes. Pets seen from behind on a cluttered
surface score low (0.3-0.5); when the zone's own score gate is lowered to catch them, rerun the backtest and
review any new hit. When the detector never reported the case, extract the recording frames and run the
detector model on tight crops around the animal to obtain its boxes and scores, then feed them through the
zone engine at the pose of that moment.
