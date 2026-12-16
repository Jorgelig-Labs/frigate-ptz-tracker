# Fix de origen: audio de cámaras Xiaomi en go2rtc/Frigate

## Síntoma
Segmentos/clips de Frigate de dos cámaras con audio de PTS roto (p. ej. un paquete a 38365 s en un
clip de 14 s, duración 76742 s, 3 paquetes de audio). iOS/WhatsApp no reproducen o pierden el audio.

## Causa raíz
`pkg/xiaomi/miss/producer.go` pone al VIDEO el reloj de la cámara (`TimeToRTP(pkt.Timestamp, 90000)`) pero al
AUDIO un contador sintético `audioTS` que empieza en 0 en cada `Producer.Start()`. Cuando el productor se
reconecta (p. ej. `cs2: pop buffer is full`) go2rtc mantiene vivo al consumidor RTSP (el ffmpeg de grabación de
Frigate): el video sigue continuo y el audio vuelve a 0, quedando atrasado tanto como durara el productor
anterior. El segmentador (`-reset_timestamps 1`, video como referencia) acaba guardando segmentos con 1 muestra
de audio y PTS negativos/enormes.

## Parche
`patches/xiaomi-audio-ts.patch` (se aplica en `go2rtc/Dockerfile` después de `xiaomi-ptz.patch`): sincroniza
`audioTS` con el reloj de la cámara (mismo reloj en ms que el video) en el primer paquete y cada vez que se desvía
más de 0,5 s; si no, mantiene el contador sintético.

## Medición (go2rtc de prueba aislado, puertos 1993/8564, reconexión forzada del productor cada ~35 s, 110 s)
| | video-audio tras 51 s | tras 82 s | saltos hacia atrás |
|---|---|---|---|
| sin parche | -37,09 s | -79,18 s | 2 (audio vuelve a 0) |
| con parche | +0,03 s | +0,08 s | 0 |

## Despliegue (producción)
Solo el bridge (`frigate-stack-xiaomi-bridge-1`): corte de ~5-15 s en las 3 cámaras mientras reconectan.
```
docker tag local/go2rtc-ptz:1.9.15 local/go2rtc-ptz:1.9.15-prev        # respaldo
docker build -t local/go2rtc-ptz:1.9.15-audiofix <dir con Dockerfile FROM local/go2rtc-ptz:1.9.15 + binario nuevo>
docker tag local/go2rtc-ptz:1.9.15-audiofix local/go2rtc-ptz:1.9.15
docker compose up -d --no-deps xiaomi-bridge
```
## Rollback
```
docker tag local/go2rtc-ptz:1.9.15-prev local/go2rtc-ptz:1.9.15 && docker compose up -d --no-deps xiaomi-bridge
```
## Verificación
Segmentos nuevos de Frigate: audio ~47 paquetes/s, pts dentro de la duración, salto máximo 0,02 s
(`ffprobe -select_streams a -show_entries packet=pts_time`). Un clip directo de `rtsp://127.0.0.1:8554/<cam>` debe dar
|dur_audio - dur_video| < 1 s. Nota: `volumedetect` depende del cuarto (una habitación de noche ~ -90 dB = silencio digital
del micrófono, no un fallo).

## Validación previa al envío (notifier)
`notifier/clip_validate.py`: duración 1..MAX+5 s, cuadros >= dur*fps*0.8, h264/yuv420p, decodificación sin errores,
audio AAC con PTS monotónicos, sin saltos > 2 s y duración = video ±1,5 s. Si el audio falla: `aresample async`,
PTS regenerados, y si no queda: se envía sin audio con "(sin audio)" en el caption. Si el video no pasa se usa un
clip en vivo de respaldo (20 s) o no se envía. Resultado en `data/notifier.jsonl` (audio_ok, dur, frames, metodo).
