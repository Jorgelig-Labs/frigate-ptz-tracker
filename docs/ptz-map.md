# Mapa del campo visual PTZ (`tools/map_camera.py`)

Recorre los limites mecanicos de una camara, calibra grados/paso y toma una
rejilla de capturas para saber que ve la camara en cada pose (util para elegir
la pose HOME y para traducir "pixel → grados" en el tracker).

```bash
GO2RTC_API=http://127.0.0.1:1984 PTZ_MAP_DIR=./ptz_map \
  python3 tools/map_camera.py cam1 --pan-step 18 --tilt-levels 3
# fases sueltas: --phase limits|grid|sheet|home ; --home A,E para la pose final
```

Mueve una camara a la vez; el script siempre manda stop al terminar.
Las imagenes (`pose_*.jpg`, `contact_sheet.jpg`) quedan en `ptz_map/` y estan
en `.gitignore`: **no subas capturas** (pueden mostrar personas/interiores).

## Formato `ptz_map/CAM/state.json`

```json
{
  "camera": "cam1",
  "start_pose": [90.0, 60.0],
  "limits": {"angle_min": 0.0, "angle_max": 180.0, "elev_min": 0.0, "elev_max": 100.0},
  "calibration": {
    "pan_deg_per_step": 4.0,  "pan_samples": [4.1, 3.9, 4.0],
    "tilt_deg_per_step": 9.0, "tilt_samples": [9.2, 8.8]
  },
  "grid_targets": {"angles": [180, 162, 144], "elevs": [92, 50, 8]},
  "grid": [
    {"target": [180, 92], "angle": 179.6, "elevation": 91.4, "file": "pose_179_91.jpg"}
  ],
  "returned_to": [9.2, 67.5]
}
```

| Campo | Descripcion |
|---|---|
| `start_pose` | pose leida al iniciar `[angle, elevation]` |
| `limits` | extremos alcanzados moviendo hasta que la posicion deja de cambiar |
| `calibration` | grados por movimiento de 400 ms (media de muestras) |
| `grid_targets` | angulos/elevaciones objetivo (serpentina, 8% dentro de los extremos de tilt) |
| `grid[]` | pose real alcanzada y captura asociada (`file: null` si fallo) |
| `returned_to` | pose final tras `--phase home` |

Los valores del ejemplo son ilustrativos, no medidos.
