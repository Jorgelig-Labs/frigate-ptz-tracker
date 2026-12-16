# Adaptar la plantilla a un proyecto nuevo

Este repo es una **plantilla base**: no contiene datos de ningún sitio. Todo lo propio (cámaras, poses, zonas,
credenciales) vive fuera del repo (`sites/<tu-sitio>/` ignorado por git, o mejor un repo privado aparte).

1. **Hardware y backend.** Elige por cámara `ptz_backend`:
   * `xiaomi_miss`: Xiaomi con motor local (c301, 046a01…) vía go2rtc parcheado ([hardware/xiaomi.md](hardware/xiaomi.md)).
   * `onvif`: V380 / V360 Pro y genéricas con PTZ ONVIF ([hardware/generic-onvif.md](hardware/generic-onvif.md)); sin probar en hardware.
   * `sim`: sin motor, para ensayar la config y los tests.
2. **Sitio.** `cp -r sites/example sites/<tu-sitio>` (ignorado) y copia `config/*.example.*` a sus nombres reales;
   `.env` desde `.env.example` (nunca al repo). Nombra las cámaras igual en go2rtc, Frigate y `tracker.json`.
3. **Mapa de la cámara.** Con el stream activo y el tracker en `PAUSE`:
   `python3 tools/ptz_sweep.py CAM` (límites) y `python3 tools/map_camera.py CAM` (límites + calibración + rejilla,
   [ptz-map.md](ptz-map.md)). Anota `step_pan` / `step_tilt` medidos.
4. **Geocerca.** En `tracker.json` define `geofence.track` (donde seguir), `forbidden` (privacidad/mecánica),
   opcional `transit`, y `home`. Verifica a ojo con las capturas; HOME debe ver la habitación y no caer en zona
   prohibida. `python3 tracker/ptz_tracker.py check --config tracker.json` reporta waypoints/HOME inválidos.
5. **Waypoints** de patrulla (opcional): poses dentro de `track`; los inválidos se descartan y se reportan.
6. **Perfil de objetivo.** `profile`: `pets`, `vehicles`, `wildlife`, `packages` o `people` (opt-in) en
   `tracker/profiles/`, o define `targets` (label, prioridad, `identity`). Copia un perfil y ajusta los umbrales
   con tus propias mediciones. Empieza siempre en `mode: dry_run`.
7. **Frigate / go2rtc.** Streams y cámaras en `config/go2rtc.yaml` y `config/config.yml` (nombres coherentes);
   solo los labels objetivo deben generar alertas/clips. No actives el autotracker nativo de Frigate y este
   tracker sobre la misma cámara.
8. **Despliegue.** `compose.tracker.yaml` junto a un Frigate existente (ver [architecture.md](architecture.md)).
   Valida en `dry_run`, revisa `decisions.jsonl`, y solo entonces `allow_live: true` + `mode: live`, de una
   cámara a la vez, con el kill switch a mano (`touch data/PAUSE`).
9. **Notifier (opcional).** `notifier/` (clips validados + censo) por WhatsApp/Evolution u otro backend; destino
   y credenciales solo por variables de entorno.
10. **Regresión.** Ejecuta los tests; para tu propio replay usa `tools/replay/build_replay_fixture.py` y
    anonimiza antes de compartir.

## Checklist antes de publicar: nada de datos propios

- [ ] `python3 scripts/secret_scan.py` → 0 hallazgos, con tu `private-terms.txt` cargado (un término por línea:
      nombres de personas y mascotas, habitaciones/cámaras reales, teléfonos, hostnames/VPN, IPs, DIDs).
- [ ] `python3 scripts/secret_scan.py --diff main` sobre la rama a publicar (solo líneas añadidas).
- [ ] Hook activo: `scripts/install-hooks.sh` (pre-commit con `--staged`).
- [ ] `private-terms.txt`, `.env`, `sites/<tu-sitio>/` y evidencia cruda siguen ignorados (`git status` limpio de ellos).
- [ ] Sin poses/HOME/zonas/waypoints reales, fechas u horas de incidentes, nombres de habitaciones o mascotas en
      docs, tests, fixtures ni mensajes (usa `cam1`, `zona-1`, `wp1`).
- [ ] Sin capturas, clips, jsonl de decisiones ni DBs de Frigate.
- [ ] Recuerda: lo ya commiteado vive en el **historial**; borrar archivos no basta (reescritura o repo nuevo).
