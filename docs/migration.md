# Migración v2 (petcam-tracker) → v3 (ptz-tracker)

**Resumen: no hay que cambiar nada para seguir igual.** Un `tracker.json` v2 carga sin cambios y produce
exactamente las mismas decisiones (prueba `TestFixtureReplay` sobre 4411 decisiones grabadas y anonimizadas).

## Qué se mantiene (compatibilidad)

| v2 | v3 |
|---|---|
| `tracker/petcam_ptz.py` | sigue existiendo como alias de `ptz_tracker.py` (mismos subcomandos) |
| claves `labels`, `min_score`, `privacy_labels` | equivalen a `targets` con prioridad 0 y `person_policy: privacy` |
| tópicos MQTT `petcam/<cam>/state|set|alert`, `petcam/tracker/status` | default `topic_prefix: "petcam"` |
| contenedor `petcam-tracker`, proyecto compose `petcam` | iguales en `compose.tracker.yaml` (reemplazo en sitio) |
| `data/PAUSE`, `PAUSE.<cam>`, `CENSUS`, `decisions.jsonl` | iguales (el log añade `sub_label` solo si existe) |
| textos de razones ("perro centrado"…) | iguales con el perfil `pets` (`target_noun: "perro"`) |

## Qué cambia

* `ENTRYPOINT` del contenedor: `ptz_tracker.py` (el alias sigue en `/app/petcam_ptz.py`).
* La imagen incluye `profiles/` (`PTZ_PROFILES_DIR=/app/profiles`).
* `notifier/clip_notifier.py` y `census.py` ya no traen teléfono, rutas ni nombres por defecto:
  * `NOTIFY_TO` (o el antiguo `NOTIFY_PHONE`) **obligatorio** para enviar; sin backend configurado imprimen
    (`NOTIFY_BACKEND=stdout`).
  * Para seguir usando el helper de la skill de notificación heredada: `NOTIFY_BACKEND=skill`, `WA_SKILL_DIR=<dir con
    evolution.py>`, `WA_SECRETS_FILE=<archivo de secretos>`. O Evolution directo: `NOTIFY_BACKEND=evolution`,
    `EVOLUTION_URL`, `EVOLUTION_INSTANCE`, `EVOLUTION_API_KEY`.
  * `census.py` exige `CENSUS_CAMERAS` (antes tenía nombres de cámaras por defecto); `CENSUS_LABEL` (dog).
  * `TRACKER_DIR` (por defecto `../tracker` relativo al notifier) y `DATA_DIR`.
* Unidades systemd de ejemplo con rutas `%h/ptz-site` y `%h/frigate-ptz`: ajústalas a tu sitio.

## Pasar a perfiles (opcional, recomendado)

```json
{"name": "cam1", "profile": "pets", "mode": "live", "allow_live": true,
 "step_pan": 4.0, "step_tilt": 13.0, "assumed_pose": [50, 1], "waypoints": [...], "geofence": {...}}
```
Deja en la cámara solo hardware (pasos, orientación, pose asumida), waypoints y geocerca; el comportamiento
medido viene del perfil. `python3 tracker/ptz_tracker.py check --config tracker.json` muestra el resultado.

## Despliegue sin sobresaltos

1. `python3 tracker/ptz_tracker.py check --config <sitio>/tracker.json` (valida perfiles/targets/política).
2. `touch <sitio>/data/PAUSE` (kill switch).
3. `docker compose -f <sitio>/compose.yaml up -d --build` (el build corre los 98+ tests).
4. Revisa `decisions.jsonl` (evento `start` ahora incluye `targets`, `person_policy`, `profile`, `ptz_backend`).
5. `rm <sitio>/data/PAUSE`.
6. Opcional: `docker compose --profile watchdog up -d` (watchdog en `dry_run`, solo alerta).

**No** levantes un segundo contenedor con otro nombre sobre las mismas cámaras: dos trackers moverían el mismo
motor. Si renombras a `ptz-tracker`, baja primero el `petcam-tracker`.

## Datos privados del sitio

El repo ya no debe contener nada de la casa. Propuesta: un repo **privado** aparte (p. ej. `<org>/ptz-site-<casa>`
o `home-cams-private`) con `tracker.json`, `ptz_map/`, `.env.example` del sitio, `private-terms.txt` para el
escáner y la evidencia cruda; o `sites/<sitio>/` en este clon (ignorado por git). Antes de cada commit:
`python3 scripts/secret_scan.py` (o `--staged` como hook de pre-commit).
