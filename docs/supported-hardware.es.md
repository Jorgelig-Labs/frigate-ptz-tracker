# Hardware soportado y limitaciones

**[English](supported-hardware.md) | Español**

## Matriz de hardware

| Cámara / ruta | Backend (`ptz_backend`) | Estado | Qué se verificó |
| --- | --- | --- | --- |
| Xiaomi `chuangmi.camera.046a01` | `xiaomi_miss` vía go2rtc parcheado (MISS sobre CS2/UDP, LAN) | **Probada** | pasos pan/tilt locales, lectura de pose, geocerca, seguir/buscar/patrullar, PTZ manual, pose de privacidad, bocina |
| Xiaomi `mxiang.camera.c301` | `xiaomi_miss` vía go2rtc parcheado | **Probada** | igual que arriba; los pasos de tilt son gruesos y variables (ver [hardware/xiaomi.md](hardware/xiaomi.md)) |
| Otras Xiaomi con motor local | `xiaomi_miss` | Sin probar | puede funcionar si la cámara responde a los cmd MISS `0x112` / `0x113`; reporta tu modelo |
| PTZ ONVIF genéricas (familia V380 Pro / V360 Pro…) | `onvif` (pulsos ContinuousMove + Stop) | **Experimental** | solo tests unitarios, nunca en hardware real; ver [hardware/generic-onvif.md](hardware/generic-onvif.md) y `config/tracker.onvif.example.json` |
| Cualquier cámara, sin motor | `sim` | Solo pruebas | ensayo de configuración y replays |

Software probado en conjunto: Frigate 0.18 (detector CPU / OpenVINO), go2rtc 1.9.15 + los parches de este repo, Home
Assistant 2026.12 (mínimo declarado: 2024.7), Mosquitto, Docker en amd64. La imagen arm64 se construye en CI pero aún
no se ha ejecutado en hardware arm64 real.

Si tu cámara ONVIF soporta RelativeMove en espacio FOV y reporta su posición, el autotracker propio de Frigate
probablemente sea mejor opción; este tracker apunta a cámaras que no pueden hacer eso.

## Limitaciones conocidas

* **Panel solo para administradores.** El panel lateral de Home Assistant y su vista de medios
  (`/api/ptz_tracker/media/…`) requieren un usuario administrador. Los demás usuarios solo ven las entidades.
* **Clips H.265 en navegadores de escritorio.** Las exportaciones de Frigate conservan el códec de la cámara. Los
  clips HEVC del Historial suenan pero no muestran imagen en la mayoría de navegadores de escritorio (Chrome/Firefox
  en Linux/Windows); Safari y las apps móviles de HA suelen reproducirlos. El panel muestra un aviso.
* **Idiomas.** El panel y la documentación están solo en inglés y español (el panel sigue el idioma de Home
  Assistant; cualquier idioma que no sea inglés muestra español).
* **Sin identidad por animal solo con Frigate.** Frigate reporta `dog`/`cat`; nombrar individuos requiere la
  clasificación personalizada de Frigate ([identity.md](identity.md)).
* **Motores gruesos y lentos.** Los pasos Xiaomi son ~4 unidades de pan y 8–19 de tilt, y cada comando tarda
  segundos: sirve para mascotas y objetivos lentos, no para rápidos.
* **Xiaomi solo en LAN.** El cliente MISS busca en la LAN; una cámara en otra red necesita VPN o ruta de subred.
* **Sin auth en las APIs internas de go2rtc / Frigate.** Liga los puertos 1984 y 5000 a `127.0.0.1`.
* **Beta.** Las claves de configuración pueden cambiar antes de 1.0; lee el [CHANGELOG](../CHANGELOG.md) antes de
  actualizar.
