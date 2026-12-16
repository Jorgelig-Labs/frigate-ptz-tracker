# Cámaras Xiaomi (probadas)

| Modelo | PTZ en MIoT | Motor local (MISS 0x112) | pan/paso medido | tilt/paso medido | Notas |
|---|---|---|---|---|---|
| `chuangmi.camera.046a01` | no lo declara | sí | ~4° | ~9° | |
| `mxiang.camera.c301` | sí | sí | **4.0–4.1 u** (≈14°) | **8–19 u**, variable | pose a veces vacía; 2K solo con `subtype=3`; ~15 fps nativos |

* Sin ONVIF: el autotracker nativo de Frigate no aplica → `ptz_backend: "xiaomi_miss"` (go2rtc parcheado).
* Pose 0..~101 en unidades de firmware (1 u de pan ≈ 3.6°). La cámara empuja su pose (`0x1001`) al moverse.
* Desactiva en Mi Home el seguimiento de movimiento propio y la posición de sueño/privacidad.
* Protocolo: [../protocol.md](../protocol.md). Mapa PTZ: [../ptz-map.md](../ptz-map.md). Audio: [../audio-fix.md](../audio-fix.md).
* Lecciones medidas: [../lessons.md](../lessons.md).
