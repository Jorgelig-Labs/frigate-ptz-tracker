# Bocina (audio de ida) en cámaras Xiaomi MISS vía go2rtc

Cómo reproducir voz (TTS), música, alertas o sirenas en la bocina de una cámara Xiaomi que go2rtc expone con el
backend `xiaomi://` (protocolo MISS/CS2), y por qué la forma "obvia" suena a ruido en algunos modelos.

## Síntoma

`POST /api/streams?dst=<cam>&src=ffmpeg:/ruta/audio.wav#audio=pcma#input=file` responde 200 y la cámara emite
sonido, pero:

* la voz no se entiende ("ruido", "interferencia"), dura menos que el archivo;
* subir o bajar el volumen del archivo casi no cambia nada (porque lo que suena no es la señal).

## Causa raíz

`pkg/xiaomi/miss/backchannel.go` anuncia el canal de ida como **PCMA/8000** y reenvía la carga útil en bloques de
40 ms sin indicar la frecuencia de muestreo en la cabecera (`WriteAudio` solo pone longitud, códec y timestamp). Los
modelos cuyo micrófono va a **16 kHz** (en `GET /api/streams`, el productor muestra
`audio, recvonly, PCMA/16000`) reproducen el canal de ida también a 16 kHz:

* audio enviado a 8 kHz → se reproduce al **doble de velocidad y una octava más agudo** → ininteligible;
* enviar `#audio=pcma/16000` no sirve: el canal sigue anunciado como 8 kHz y la cámara no emite nada útil.

Probado en `chuangmi.camera.046a01` (micrófono PCMA/16000). Los modelos con micrófono a 8 kHz probablemente no
necesitan nada de esto: verifica primero con el método directo.

## Diagnóstico en 2 pruebas (≤ 5 s cada una)

1. **A**: frase TTS enviada normal (`-ar 8000`).
2. **B**: la misma frase a 16 kHz **reetiquetada** como 8 kHz (`aresample=16000,asetrate=8000`, el archivo dura el
   doble) y enviada con `#input=file`.

Si B se oye con **tono normal pero entrecortada** y A no se entiende, la bocina va a 16 kHz. B se corta porque
`#input=file` (`-re`) entrega los datos a la mitad del ritmo que consume la bocina (subdesbordamiento).

> El micrófono de la misma cámara no sirve para validar: estos modelos son half-duplex y silencian el micrófono
> mientras la bocina suena. La validación es humana (alguien escuchando en el cuarto).

## Solución (sin recompilar go2rtc)

El audio va 16 kHz reetiquetado como 8 kHz y se envía **al doble de ritmo** (`-readrate 2`) para que llegue a 16 000
muestras/s reales. La API de go2rtc rechaza fuentes con espacios (`streams: source with spaces may be insecure`), así
que el argumento de entrada se define como plantilla con nombre en `go2rtc.yaml`:

```yaml
ffmpeg:
  bocina16k: "-readrate 2 -i {input}"
```

Reinicia go2rtc (las cámaras se cortan unos segundos) y reproduce con:

```bash
# preparar: 16 kHz mono, normalizado, 0.6 s de silencio al final (evita que se corte la cola), reetiquetado a 8 kHz
ffmpeg -i entrada.wav -af 'aresample=16000,loudnorm=I=-14:TP=-1.5,aresample=16000,apad=pad_dur=0.6,asetrate=8000' \
       -ac 1 /ruta/visible/por/go2rtc/aviso.wav
curl -X POST 'http://127.0.0.1:1984/api/streams?dst=cam1&src=ffmpeg:/ruta/visible/por/go2rtc/aviso.wav%23audio=pcma%23input=bocina16k'
```

`tools/speaker_play.py` hace ambas cosas (preparar + enviar) y limita la duración.

### Notas

* El archivo tiene que existir **dentro del contenedor de go2rtc** (montaje o `docker cp`).
* `POST` responde ~2 s después de empezar, no al terminar: espera la duración real antes de enviar el siguiente.
* `AddTrack` duerme 1 s tras `StartSpeaker`; los audios muy cortos pueden perder el inicio. Deja ~0.3 s de silencio
  al principio si se pierde la primera sílaba.
* El volumen de la bocina se fija en la app de la cámara; escalar el archivo solo ajusta dentro de ese rango.
* Úsalo con criterio: audio a mascotas o personas en casa es una intervención; documenta cuándo y por qué suena.

## Otros modelos y varias cámaras a la vez

* Modelos con canal de ida **OPUS/48000** (p. ej. `mxiang.camera.c301`): enviar `#audio=opus#input=file` a 48 kHz,
  sin el truco de 16 kHz. Validado de oído.
* **Reproducción simultánea**: si dos cámaras reciben exactamente el mismo `src` en el mismo instante, la segunda
  petición devuelve HTTP 500. Usa un archivo distinto por cámara; así sonaron 3 cámaras a la vez (desfase < 0.01 s),
  validado de oído.

## Rollback

Quitar el bloque `ffmpeg: bocina16k` de `go2rtc.yaml` (o restaurar el respaldo) y reiniciar go2rtc.
