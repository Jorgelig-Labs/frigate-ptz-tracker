# Protocolo PTZ local Xiaomi (MISS sobre CS2)

Las camaras Xiaomi que go2rtc soporta con `xiaomi://` hablan **MISS** sobre un
transporte P2P **CS2** (UDP 32108). Ademas de audio/video, la sesion tiene un
**canal de comandos**. El parche expone ese canal por HTTP.

## Mensajes relevantes

| cmd (hex) | Direccion | Payload | Significado |
|---|---|---|---|
| `0x112` | cliente → camara | `{"operation":N}` | `cmdMotorReq`: mover/parar motor |
| `0x113` | camara → cliente | `{"ret":0,"angle":X,"elevation":Y}` | estado del motor (posicion) |
| `0x114` | camara → cliente | (vacio/corto) | ack del comando |

`operation`:

| N | Accion |
|---|---|
| 1 | izquierda (pan) |
| 2 | derecha (pan) |
| 3 | arriba (tilt) |
| 4 | abajo (tilt) |
| 0 | **stop** |

**El motor gira hasta recibir `stop`.** Siempre manda `{"operation":0}` despues
de cualquier movimiento (el endpoint `/api/xiaomi/ptz` lo hace por ti).

### Endianness
El `cmd` de la cabecera MISS viaja **big endian**. go2rtc v1.9.15 lo leia como
little endian en `pkg/xiaomi/miss/cs2/conn.go` (`ReadCommand`), por lo que las
respuestas 0x113/0x114 nunca se reconocian. El parche lo corrige. Por eso a veces
veras el prefijo `00000113` delante del JSON en volcados hexadecimales.

## Convencion de signos (medida, verifica la tuya)
- `left` ⇒ `angle` aumenta; `up` ⇒ `elevation` aumenta.

## Pasos medidos (≈400 ms de motor)

| Modelo | PTZ en MIoT | pan/paso | tilt/paso |
|---|---|---|---|
| `mxiang.camera.c301` | si | ~3° | ~13.8° |
| `chuangmi.camera.046a01` | **no lo declara**, pero tiene motor | ~4° | ~9° |

> No deduzcas "sin motor" de la especificacion MIoT: pruebalo localmente.

## Endpoints HTTP del go2rtc parcheado

Todos en el API de go2rtc (por defecto `127.0.0.1:1984`, **sin autenticacion**:
no lo expongas fuera de localhost). Requieren que el stream este reproduciendose
(un consumidor activo, p. ej. Frigate); si no, responden `409`.

| Metodo | Ruta | Uso |
|---|---|---|
| POST | `/api/xiaomi/ptz?src=CAM&dir=left\|right\|up\|down\|stop[&ms=400]` | mueve `ms` milisegundos y para; devuelve posicion |
| POST | `/api/xiaomi/command?src=CAM&cmd=0x112&data={"operation":1}` | comando MISS crudo (¡manda tu el stop!) |
| GET | `/api/xiaomi/motor?src=CAM&seconds=5` | mensajes del canal de comandos (`cmd`,`text`,`hex`) |
| GET | `/api/xiaomi/motion?src=CAM` | lo mismo como Server-Sent Events |
| GET | `/api/xiaomi/watch?src=CAM&seconds=120` | sesion de control propia (sin video) |
| GET/POST | `/api/xiaomi/miot?src=CAM&props=2.1,3.1` / `&siid=&piid=&value=` | propiedades MIoT via nube |
| GET | `/api/xiaomi/events?src=CAM&minutes=60` | lista de eventos de la nube (solo lectura) |
| GET | `/api/xiaomi/image?src=CAM&fileId=&stoId=` | miniatura de un evento |
| POST | `/api/xiaomi/speaker?src=CAM&format=pcma\|pcm&rate=8000\|16000` | audio al altavoz (cuerpo = audio crudo) |

Respuesta de `/api/xiaomi/ptz`:

```json
{"reply":"{\"ret\":0,\"angle\":84.6,\"elevation\":2.59}","hex":"7b22...","stop":"","angle":84.6,"elevation":2.59}
```

### Issue conocido: lectura de posicion inconsistente
- A veces el 0x113 llega **en el campo `stop`** (hex, `00000113` + JSON) en vez de `reply`.
- En `mxiang.camera.c301` a veces no llega en absoluto (campos vacios).

Los clientes deben buscar la posicion en `angle/elevation`, `reply`, `hex` y
`stop`, y como respaldo escuchar `/api/xiaomi/motor` en paralelo
(ver `parse_pos()` en `tools/ptz_sweep.py`).

## Ejemplos

```bash
curl -X POST "http://127.0.0.1:1984/api/xiaomi/ptz?src=cam1&dir=left&ms=400"
curl -X POST "http://127.0.0.1:1984/api/xiaomi/ptz?src=cam1&dir=stop"
# stop crudo: data={"operation":0} url-encoded
curl -X POST "http://127.0.0.1:1984/api/xiaomi/command?src=cam1&cmd=0x112&data=%7B%22operation%22%3A0%7D"
# posicion actual (escucha 5 s el canal de comandos)
curl "http://127.0.0.1:1984/api/xiaomi/motor?src=cam1&seconds=5"
```
