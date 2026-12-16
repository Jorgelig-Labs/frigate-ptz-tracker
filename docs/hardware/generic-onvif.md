# Cámaras chinas genéricas: familia V380 Pro / V360 Pro (ONVIF)

> **Estado: NO probado en hardware en este repo.** Todo lo marcado *(por verificar)* viene de documentación
> pública/experiencia común con estas cámaras y debe confirmarse con tu modelo y firmware. No se escaneó la red
> ni se autenticó contra ningún dispositivo para escribir esto.

Muchas cámaras PTZ baratas se configuran con la app **V380 Pro** o **V360 Pro**. Suelen compartir firmware de
pocos fabricantes de SoC; trátalas igual hasta que tu hardware diga lo contrario.

## Lo que suele funcionar *(por verificar)*

| Tema | Típico | Notas |
|---|---|---|
| RTSP | `rtsp://IP:554/live/ch00_0` (principal), `rtsp://IP:554/live/ch00_1` (sub) | Reportado para V380. Algunos firmwares usan otra ruta: pide la URI con ONVIF `GetStreamUri` en vez de adivinar. |
| Habilitar | Desde la app: ajustes de la cámara → RTSP/ONVIF (o "NVR") | En algunos firmwares viene apagado de fábrica. |
| Credenciales | usuario `admin` + la contraseña que defines en la app | No es la cuenta cloud. Guárdala solo en `.env`. |
| ONVIF | puerto **8899** frecuente; a veces 80 | `http://IP:8899/onvif/device_service`. |
| PTZ ONVIF | muchas exponen `ContinuousMove` + `Stop` | `RelativeMove` y `GetStatus` con posición son menos comunes. |
| Códec | H.264 o H.265 | Para detección usa el substream o un derivado H.264 en go2rtc. |

## ¿Autotracker nativo de Frigate o este tracker?

Usa el **autotracker nativo de Frigate** (`cameras.<cam>.onvif.autotracking`) cuando la cámara:
* implementa ONVIF PTZ con **RelativeMove en espacio FOV** (o al menos movimientos relativos fiables),
* reporta posición en `GetStatus` (Frigate la usa para calibrar y para `return_preset`),
* tiene presets ONVIF (para volver a casa).
Frigate lo valida al arrancar y avisa si la cámara no soporta lo necesario.

Usa **este tracker** (`ptz_backend: "onvif"`) cuando:
* solo hay `ContinuousMove`/`Stop` (sin FOV relativo ni posición fiable) — aquí se dan pulsos cortos (`step_ms`)
  y se estima la pose por pasos como en las Xiaomi,
* necesitas **geocercas/zonas prohibidas** (privacidad: ventanas del vecino, recámaras), **zonas por label**,
  política de personas, identidad por `sub_label`, patrulla/HOME, kill switch y log de decisiones,
* quieres la misma operación para Xiaomi (sin ONVIF) y ONVIF.

**Nunca actives ambos sobre la misma cámara.**

## Configuración

* go2rtc: `config/go2rtc.example.yaml` (streams `cam3` / `entrada_sub`).
* Frigate: `config/frigate.example.yml` (cámara `cam3`, bloque `onvif` comentado).
* Tracker: `config/tracker.onvif.example.json` (`ptz_backend: onvif`, credenciales por nombre de variable).

Opciones del backend (`ptz`): `url` (servicio PTZ), `media_url`, `profile_token`, `user_env`/`password_env`,
`move` (`continuous` | `relative`), `speed`, `step_ms`, `rel_pan`/`rel_tilt`, `invert_pan`/`invert_tilt`.
Autenticación WS-Security **PasswordDigest** (nunca se envía la clave en claro). Pose ONVIF [-1, 1] → 0..100.

## Puesta en marcha segura (pendiente de hardware)

1. `dry_run` siempre primero: `python3 tracker/ptz_tracker.py check --config <sitio>/tracker.json`.
2. Con la cámara a la vista y el tracker en PAUSE, prueba un paso manual por dirección y anota: ¿se movió hacia
   donde esperas? (`invert_*`), ¿cuánto cambió la pose leída? (`step_pan/step_tilt`), ¿`GetStatus` trae posición?
3. Si no hay posición, mantén `max_uncertainty` bajo y HOME en un tope mecánico fácil de re-encontrar.
4. Mide la geocerca en unidades 0..100 con la pose leída (o en pasos si no hay posición) y solo entonces
   `allow_live: true`.

## Pendientes explícitos
- [ ] Confirmar rutas RTSP y puerto ONVIF en un V380 Pro y un V360 Pro reales.
- [ ] Confirmar si `GetStatus` reporta `Position` y si `RelativeMove` funciona.
- [ ] Medir tamaño de paso por `step_ms` y velocidad; sentido de pan/tilt.
- [ ] Probar el autotracker nativo de Frigate con la misma cámara y documentar el resultado.
