# Protocolos y capas de configuración

Un sitio tiene varias cámaras que comparten casi todo y difieren en poco. La configuración va en capas para que cada
ajuste se escriba **una vez**, en el nivel al que pertenece. Así, una cámara o un protocolo nuevos actualizan todas
las cámaras que los usan sin copiar valores.

| Capa (de menor a mayor) | Dónde | Contiene |
| --- | --- | --- |
| valores internos | código (`docs/configuration.md`) | valores seguros para cada clave |
| **protocolos** | `profile` de la cámara (seguimiento), `zone_alerts.templates` (zonas), `alert_defaults` (alertas) | qué significa un tipo de vigilancia, escrito una vez |
| **sitio** | `tracker.json` → `defaults`, `zone_alerts.defaults`, `alerts.json` → `alert_defaults` | valores comunes a todas las cámaras del sitio |
| **cámara** | `cameras[]`, `zones[]`, `alerts{}` | solo lo que esa cámara hace distinto (pose, geocerca, waypoints, su propio horario) |

Gana la capa más alta. Las listas (`targets`, `waypoints`) se reemplazan, no se mezclan, salvo donde se indica abajo.

## Protocolos de seguimiento = perfiles

`profile` es un protocolo (`pets`, `people`, `vehicles`, `packages`, `wildlife`; ver `tracker/profiles/`). Una cámara
puede combinarlos: `"profile": ["pets", "people"]`. El **primero** es la base (aplican todas sus claves). Cada protocolo
siguiente solo **agrega** sus objetivos (cada uno con su propio `min_score`/`min_area`) y, si sigue personas, su
política de personas. Seguir personas sigue exigiendo `allow_person_tracking: true` en la propia cámara.

Ajusta o quita un objetivo heredado por cámara con `target_overrides`:

```json
"profile": ["pets", "people"],
"allow_person_tracking": true,
"target_overrides": {"person": {"priority": 5}, "cat": null}
```

(`null` quita el objetivo; por ejemplo, cuando el detector no tiene `cat`; en el panel de Home Assistant es
**Seguir: No**, y **Quitar ajuste** borra el ajuste para que vuelvan a valer los valores heredados.) Los modos nunca cambian a quién sigue una
cámara: `silent` es `live` sin sonido ([modes.es.md](modes.es.md)).

## Protocolos de zona = plantillas

```json
"zone_alerts": {
  "defaults": {"labels": ["dog"], "dwell_s": 3.0},
  "templates": {"restricted_area": {"labels": ["person"], "min_box_h": 0.3, "exclude_sub_labels": ["alice"],
                                    "welcome_alert": "welcome", "exempt_scope": "hybrid"}},
  "zones": [{"name": "office", "camera": "cam1", "template": "restricted_area", "alert": "intruder"}]
}
```

`defaults` < plantilla < claves de la zona. Así se comportan las personas reconocidas (`exclude_sub_labels`) según
`exempt_scope`:

| `exempt_scope` | Alarmas mientras hay una persona reconocida | Bienvenidas |
| --- | --- | --- |
| `zone` (por defecto) | silencia toda la zona durante `exclude_hold_s` | una por zona cada `exclude_hold_s`: una segunda persona puede quedarse sin bienvenida |
| `hybrid` | silencia toda la zona (como `zone`) | una por **identidad** cada `exclude_hold_s` |
| `person` | solo esa persona queda exenta (mismo seguimiento, o un corte de seguimiento dentro de `reappear_s` cerca de donde estaba); un extraño dispara la alarma aunque haya alguien reconocido en pantalla | una por identidad |

`person` es el más estricto. Haz backtest antes de usarlo ([zone-alerts.md](zone-alerts.md)): si no se reconoce la cara
de alguien de la casa mientras sí se reconoce a otro, `person` le dispara la alarma, y `hybrid` no.

## Protocolos de alerta = `alert_defaults`

```json
"alert_defaults": {"notify": {"to": ["phone"], "min_gap_s": 120}, "clip": {"pre_s": 10, "post_s": 10}},
"alerts": {"dog_on_counter": {"speakers": ["kitchen"], "schedule": ["10:00-22:00"], "notify": {"title": "Dog"}},
           "welcome": {"speakers": ["office"], "clip": null}}
```

Ganan las claves de la alerta. `notify` y `clip` se mezclan a un nivel de profundidad, y `"clip": null` /
`"notify": null` desactivan el valor por defecto en esa alerta. El `schedule` es propiedad de la alerta que lo
necesita (por ejemplo, una sirena solo de día) y nunca un valor por defecto del sitio, porque también corta el mensaje.

## Ver el resultado

`tools/effective_config.py --tracker tracker.json --alerts alerts.json` imprime, por cámara: modo y calendario,
protocolos, objetivos, política de personas, qué claves vienen de los valores del sitio, cuáles cambia la cámara, y
cada zona con sus alertas (horario, bocinas, notificación, clip). Ejecútalo antes y después de un cambio y compara las
dos salidas.
