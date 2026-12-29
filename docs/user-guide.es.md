# Guía de uso: cámaras que siguen a tus mascotas (y a quien tú decidas)

Esta guía es para quien **usa** el sistema todos los días, no para quien lo instala. Explica qué hace, dónde está el
panel en Home Assistant y cómo cambiar cada cosa sin tocar archivos. Los nombres de cámara de los ejemplos (`cam1`,
`office`, `kitchen`) son genéricos: en tu casa verás los tuyos.

English version: [user-guide.md](user-guide.md). Detalle técnico: [home-assistant-integration.es.md](home-assistant-integration.es.md).

## 1. Qué hace el sistema

```
Frigate detecta  ──►  el tracker decide y actúa  ──►  Home Assistant te deja verlo y controlarlo
(perro, persona…)     (mueve la cámara, avisa,         (panel «PTZ tracker», botones,
                       suena una bocina, manda          interruptores y automatizaciones)
                       WhatsApp con foto o clip)
```

* **Frigate** mira el video y dice «hay un perro aquí, con esta confianza (score)». Frigate se configura aparte (qué
  objetos detecta, máscaras, grabaciones): eso **no** se cambia desde este panel.
* **El tracker** recibe esas detecciones y, según la configuración de cada cámara, la **mueve** para seguir al
  objetivo, la regresa a su posición de reposo (**HOME**) cuando ya no hay nada, y dispara **alertas** cuando algo
  entra a una **zona** (por ejemplo, un perro subido a una mesa o barra).
* **Home Assistant** muestra el estado y te deja cambiar todo: modos, calendario, objetivos, zonas, alertas,
  respaldos y bitácora.

No hay inteligencia artificial "pensando" en el camino: las reglas son fijas y siempre hacen lo mismo con la misma
entrada.

## 2. Dónde está el panel

1. Abre Home Assistant (navegador o app del teléfono) con un usuario **administrador**.
2. En la barra lateral izquierda pulsa **PTZ tracker** (ícono de cámara de vigilancia). En el teléfono, abre el menú
   ☰ para ver la barra lateral.
3. El panel aparece en **español**. El botón **English** de arriba lo cambia a inglés (y al revés); la elección se
   recuerda en ese navegador.

Arriba siempre verás: si el tracker está **en línea**, la revisión de la configuración y, si tienes cambios sin
guardar, un aviso naranja **● N cambio(s) sin guardar**.

## 3. Uso diario

### Los modos

Cada cámara está siempre en un modo. Se cambia en la pestaña **Resumen** (selector **Modo** + **Aplicar**).

| Modo en el panel | Clave | Qué hace |
| --- | --- | --- |
| **Normal** | `live` | Sigue a sus objetivos, las alertas suenan, manda mensajes y clips. |
| **Vigilancia silenciosa** | `silent` | **Exactamente lo mismo que Normal, pero sin sonido**: sigue, avisa, manda mensajes, fotos y clips; ninguna bocina suena. |
| **Privacidad** | `privacy` | La cámara se va a su posición de privacidad (por ejemplo, mirando a la pared) y no sigue a nadie. |
| **Prueba (no mueve)** | `dry_run` | Decide qué haría pero no mueve el motor. Sirve para probar una configuración nueva. |
| **Apagado** | `off` | No mueve la cámara ni sigue a nadie. |
| **Volver al configurado** | `default` | Quita tu cambio manual: la cámara vuelve a su modo normal o al que marque el calendario. |

Lo que una cámara sigue (perro, persona…) **no depende del modo**: depende de sus **objetivos** (sección 4.2).

### Silencio a mano o por calendario

* **A mano**: en **Resumen**, botón **Activar silencio**. Queda así hasta que pulses **Quitar silencio** (o elijas
  otro modo). Ejemplo: llega una visita y no quieres que la bocina hable.
* **Por calendario**: pestaña **Calendario** → **Agregar horario** → modo **Vigilancia silenciosa**, días **Lun**,
  de **09:00** a **12:00**. El panel lo resume como «Lunes 09:00–12:00: vigilancia silenciosa». Cada lunes a las
  9:00 se pone en silencio y a las 12:00 vuelve sola.
* Si cambias el modo **a mano** mientras un horario está activo, tu cambio manda **hasta que el horario termina**;
  luego la cámara vuelve sola a su modo configurado. Un cambio manual hecho antes de un horario se olvida cuando el
  horario empieza: manda el calendario.
* **Bloquea** un horario (casilla **Bloquear: no permitir cambios manuales durante esta ventana**) cuando nadie deba
  cambiarlo, por ejemplo vigilancia silenciosa mientras está la persona de limpieza. Mientras está activo, la tarjeta
  en **Resumen** muestra **🔒 Bloqueado hasta 12:00**, el selector de modo y el botón de silencio quedan deshabilitados
  con el motivo, y se rechaza cualquier cambio manual (Home Assistant, panel o MQTT). **Pausar** sigue funcionando, y
  un horario silencioso bloqueado nunca suena, ni siquiera en pausa.

### Mover la cámara a mano (pad PTZ)

1. En **Resumen** pulsa **Mover cámara** en la tarjeta de la cámara (o abre la pestaña **Cámara**).
2. Usa las flechas ▲ ▼ ◀ ▶ (son las direcciones de la **imagen**), **⌂** para ir a HOME, o elige un **punto de
   patrulla** / escribe una pose y pulsa **Ir**. **Paso** cambia cuánto se mueve cada toque.
3. Cada movimiento termina con un alto (stop) y nunca sale de la zona permitida (geocerca); si pides algo fuera, la
   cámara llega hasta el borde.
4. Mientras la cámara se mueve, el panel muestra el avance en palabras: «Regresando a HOME… paso 3/6 (~25 s)», y el
   estado dice **Control manual** / **Regresando a HOME** (la pose se actualiza en cada paso). Un regreso a HOME largo
   tarda: cada paso del motor dura varios segundos.
5. **Puedes pulsar otro botón mientras se mueve**: tu nueva orden **reemplaza** a la anterior (la cámara termina el
   paso que está dando y sigue con la nueva). El panel lo dice: «La cámara aún se estaba moviendo; tu orden reemplazó a
   la anterior». **Detener** cancela el movimiento en curso.
6. Después de moverla a mano, el seguimiento automático **espera unos minutos** (por defecto 3; cada toque alarga la
   espera) para no quitarte la vista. **Reanudar automático** termina la espera ya.

Si los botones están grises, el panel dice por qué (también al pasar el dedo/ratón): la cámara está en
**Privacidad**, **Prueba**, **Apagado** o en **pausa**. Si activas **Privacidad** mientras la cámara camina (patrulla,
regreso a HOME o una orden tuya), la privacidad gana: se detiene en el siguiente paso y va a su pose de privacidad (tras
una orden tuya, cuando termina la espera del control manual o pulsas **Reanudar automático**).

### HOME y pose de privacidad (sin escribir coordenadas)

La pestaña **HOME y privacidad** reúne, por cámara, todos los lugares donde la cámara se estaciona:

* **HOME normal**: donde descansa en **Normal** y **Vigilancia silenciosa**.
* **HOME «nombre»**: una fila por cada horario de `schedule` (por ejemplo, otra posición de noche). Si el horario no
  tiene HOME propia, la fila dice que usa la HOME normal.
* **Pose de privacidad**: a dónde mira en **Privacidad**.

Cada fila muestra la pose guardada, si es propia de la cámara o heredada, qué modo la usa, cuál está **en uso ahora** y
dónde está la cámara en este momento. Para cambiar una pose:

1. Mueve la cámara a donde quieras (**Mover cámara**).
2. Vuelve a **HOME y privacidad** y pulsa **Usar la pose actual** en la fila que quieres cambiar.
3. El tracker revisa el cambio y el panel pregunta con el nombre de la cámara y de la fila: «¿Guardar la pose actual
   como «Pose de privacidad» de cam1?», con el valor de antes y el nuevo. **Guardar** crea un respaldo y lo aplica;
   **Cancelar** (o salir de la pestaña) no cambia nada.

**Ir a** mueve la cámara a esa pose con el control manual, con las mismas reglas del pad: respeta la geocerca y no
funciona en Privacidad, Prueba, Apagado o en pausa (el panel dice por qué).

Si la geocerca o los horarios son **heredados**, guardar una HOME copia ese ajuste completo a la cámara y el panel lo
avisa antes: desde entonces los cambios en el valor heredado ya no le llegan.

**Sin pose de privacidad**, activar **Privacidad** hace que la cámara deje de seguir, pero **no la mueve**: sigue mirando a
donde estaba. El panel lo advierte en **Resumen** y en esta pestaña.

Mientras la cámara va sola a HOME o a su pose de privacidad, el panel dice a dónde va y cuántos pasos faltan
aproximadamente. Si acabas de moverla a mano, Privacidad **espera a que termine el control manual** antes de ir a su pose:
pulsa **Ir ya** para no esperar.

### Pausa

**Pausar** (en **Resumen**) detiene todo movimiento automático de esa cámara hasta que pulses **Reanudar**. Una pausa
que pones tú nunca se quita sola. A veces el tracker se pausa solo por seguridad (si lee una posición imposible): la
tarjeta dice «pausada (automática)» y lo reintenta por su cuenta.

## 4. Las pestañas, paso a paso

### 4.1 Resumen

Una tarjeta por cámara: modo (y si lo cambiaron a mano), estado (siguiendo, buscando, patrullando, en reposo…),
posición, foto actual, horario del calendario activo, control manual activo, pausa y **qué sigue**. Debajo, la
explicación de cada modo.

Si el modo puesto a mano no es el configurado (o el del calendario), la tarjeta lo dice, por ejemplo «Modo cambiado a mano:
está en Normal; lo configurado es Privacidad», con un botón **Volver a Privacidad**.

### 4.2 Objetivos (qué sigue cada cámara)

Arriba, en letra grande, el resumen: **«Esta cámara sigue: perro (prioridad 0, score ≥ 0.40), persona (prioridad 5,
score ≥ 0.55)»**. Si algo no se sigue, aparece «No sigue: gato».

* **Protocolos**: paquetes ya preparados de objetivos (`pets` = mascotas, `people` = personas, etc.). El primero
  marcado es la base. Seguir **personas** necesita además marcar **Permitir seguir personas en esta cámara** (es un
  consentimiento explícito).
* **La tabla de objetivos** muestra una fila por cada objetivo que traen los protocolos:
  * **Seguir: Sí / No** — «No» desactiva ese objetivo **solo en esta cámara**. *Ejemplo*: el protocolo de mascotas
    trae «gato»; si en tu casa no hay gatos, puedes dejarlo en No (no hace daño dejarlo en Sí si Frigate no detecta
    gatos: simplemente nunca aparece).
  * **Prioridad**: si la cámara ve varios objetivos a la vez, sigue al de **número más alto**. Ejemplo: perro 0,
    persona 5 → si están los dos, sigue a la persona.
  * **Score mínimo**: qué tan seguro debe estar Frigate (de 0 a 1). Más alto = menos falsas alarmas, pero puede perder
    al objetivo de noche.
  * Los valores en **gris** son los **heredados** (los del protocolo o los del sitio). Si escribes uno, la fila se
    marca **ajustado aquí**.
  * **Quitar ajuste** borra lo que cambiaste en esa fila y la regresa a los valores heredados.
  * Si aparece «**Frigate no detecta esta etiqueta en esta cámara; no tiene efecto**», ese objetivo nunca va a llegar
    porque Frigate no lo busca en esa cámara (eso se cambia en Frigate, no aquí).
* **Agregar objetivo/ajuste**: elige una etiqueta de la lista (las de otros protocolos, las que Frigate detecta en esa
  cámara u otras conocidas) o escríbela, y pulsa **Agregar**. Si viene de otro protocolo, el panel te avisa que lo va
  a activar.

**Valores del sitio vs. por cámara**: lo que pones en **Valores del sitio** vale para **todas** las cámaras; lo que
pones en una cámara (pestaña **Cámara** u **Objetivos**) solo vale para esa cámara y gana sobre lo del sitio.

### 4.3 Calendario

Cada horario es una tarjeta con su frase en palabras («Lunes 09:00–12:00: vigilancia silenciosa»):

1. **Agregar horario**.
2. Elige el **Modo**, **Desde** y **Hasta** (el «hasta» no se incluye; puede pasar la medianoche, por ejemplo
   22:00–06:00).
3. Toca los **días** (o los atajos **Lun–Vie**, **Fin de semana**, **Todos los días**). Sin días marcados = todos los
   días (el panel lo avisa).
4. **Nota (opcional, solo para ti)**: un recordatorio, por ejemplo «limpieza». No cambia nada del funcionamiento y
   aparece junto a la frase del horario. En **Más opciones** puedes poner fechas concretas.
5. **Bloquear** (opcional): rechaza los cambios manuales de modo mientras el horario está activo; la frase termina en
   «(bloqueada)».
6. Si algo está mal (falta una hora, horas iguales, fecha inválida) lo verás en rojo junto al campo y **Revisar** queda
   deshabilitado diciendo por qué.
7. Guarda con la barra de abajo (sección 5): **Revisar** → **Guardar**.

### 4.4 Cámara

El pad de control manual (sección 3) y, debajo, los ajustes de esa cámara: primero los **esenciales** (modo, permitir
mover, pose de privacidad, volver a HOME tras…, score mínimo, control manual) y el resto plegado en **Opciones
avanzadas**. Cada ajuste dice su valor, de dónde viene (propio, del sitio, del protocolo o predeterminado) y a qué
vuelve si pulsas **Quitar ajuste**. **Buscar ajuste…** busca en todos (también en los avanzados). Escribe el valor y
pulsa **Aplicar** (si el formato está mal, el error aparece debajo del campo). **Valores del sitio** y **Configurar alertas**
tienen la misma división esenciales / avanzadas.

### 4.5 Zonas y personas reconocidas

Una **zona** es un área de una cámara (por ejemplo, una barra o una puerta): si un objeto se queda ahí el tiempo
indicado, suena/avisa una **alerta**.

**Ver las zonas.** Cada zona es una tarjeta con una frase completa, por ejemplo: «entrada: si una persona
desconocida (score ≥ 0.75) está 3 s en cualquier parte de la imagen, suena «area_restringida»; personas conocidas:
ana, beto → «bienvenida»; híbrido». Cada tarjeta tiene **Editar** y **Eliminar** (pide confirmación).

**Crear una zona.** El botón grande **＋ Nueva zona** (arriba, separado de las tarjetas) abre un asistente de 5 pasos:
1) nombre y cámara, 2) qué detectar (toca las etiquetas) y la confianza mínima, 3) cuántos segundos dentro antes de
avisar, 4) qué alerta suena, 5) horario (opcional) y dónde: **Toda la imagen** o **Un área** (la dibujas después).
Cada paso valida lo que escribes. Al terminar, la zona queda en tu borrador: revisa y guarda con la barra de abajo.

**Editar una zona.** Primero los campos **esenciales** (qué detecta, score mínimo, cuánto tiempo, qué alerta, horario,
personas reconocidas, bienvenida, alcance de la exención); cada uno muestra el valor **heredado** (de la plantilla, de
los valores de zona o el predeterminado) y **Quitar ajuste** para volver a él. Arriba, **«Así quedará:»** actualiza la
frase mientras escribes. El resto (anclaje, márgenes, repeticiones, etc.) está plegado en **Opciones avanzadas**.

**Dónde vigila (cámaras PTZ).** Las zonas de una cámara que gira se guardan en **coordenadas del motor** (pan/tilt),
no en píxeles: así siguen pegadas al mismo lugar real aunque la cámara se mueva, y pueden estar en cualquier parte del
rango de movimiento, no solo en la vista actual.
* **Pan (horizontal)** y **Tilt (vertical)** son cada uno un rango **[mínimo, máximo]** en unidades absolutas del
  motor (por ejemplo pan 86, 95 y tilt -3.5, 39). No son «ángulo, elevación» de un punto.
* Lo fácil: **arrastra sobre la foto** de la cámara para dibujar el rectángulo; el panel lo convierte a pan/tilt con la
  **calibración** de esa cámara y su pose actual. La zona guardada se ve dibujada en azul cuando la vista actual la
  cubre. Si queda fuera de la vista, el panel lo dice y ofrece **Ir a esta zona** (mueve la cámara a su centro; solo si
  pulsas).
* El **mapa del rango de movimiento** muestra toda el área que la cámara puede recorrer: verde = zona de seguimiento,
  rojo = prohibida, azul = la zona, punteado = la vista actual, punto = pose actual.
* Si la cámara **no tiene calibración**, no se puede dibujar (falta saber cuántas unidades del motor abarca una
  imagen): elige **Toda la imagen** o escribe el rango a mano. La calibración se mide una vez con la cámara en pausa
  (barrido de poses y cálculo; ver [zone-alerts.md](zone-alerts.md), sección 1) y se pega en **Opciones avanzadas de
  todas las zonas → Calibración**.

**Toda la imagen (cámaras fijas o zonas grandes).** Deja pan/tilt vacíos: la zona es toda la vista y no necesita
calibración. Opcionalmente, **Solo dentro de estas zonas de Frigate**: nombres de zonas que dibujaste en Frigate
(`frigate_zones`); el objeto solo cuenta si Frigate dice que está en una de ellas.

* **Personas reconocidas** (`exclude_sub_labels`): nombres que Frigate reconoce por la cara; no hacen sonar la
  alarma y pueden recibir una **bienvenida**.
* **Alcance de la exención** (`exempt_scope`), cuando hay alguien reconocido:
  * **zona**: toda la zona queda en silencio; un solo saludo por zona.
  * **híbrido**: toda la zona queda en silencio, pero saluda una vez **a cada** persona reconocida.
  * **persona**: solo la persona reconocida queda exenta; un desconocido hace sonar la alarma aunque haya alguien
    reconocido. Es el más estricto: **pide antes una prueba con eventos pasados**, porque si la cara de alguien de la
    casa no se reconoce en ese momento, le sonará la alarma.

### 4.6 Configurar alertas (bocina, WhatsApp y clip)

Cada alerta es una tarjeta: **en qué bocinas suena**, **horario** («de 10:00 a 22:00 (fuera de ese horario no suena
ni manda mensaje)» o «siempre»), si manda **mensaje** (WhatsApp con foto e identidad) y **clip** de video, y la
espera entre alertas. En **Vigilancia silenciosa** la bocina no suena, pero el mensaje y el clip sí (casilla «En modo
silencioso, las alertas igual mandan mensaje»).

La lista muestra una frase sencilla por alerta (por ejemplo «Suena en cam1, solo de 22:00 a 06:00, no manda mensaje,
sin clip de video y espera 30 s antes de repetirse.»). Toca una alerta para abrirla; el editor sigue el orden en que lo
pensarías:

1. **Qué suena**, 2. **Dónde suena**, 3. **Cuándo**, 4. **Mensaje al teléfono**, 5. **Clip de video**, y después
   **Opciones avanzadas** y **Cómo probar esta alerta**. La frase de arriba del editor se actualiza mientras cambias
   cosas y dice qué zonas activan la alerta.

* **Dónde suena**: una casilla por cada bocina configurada. Una bocina que ya no está configurada sigue visible con un
  aviso, para que nada desaparezca sin que lo notes. **Volver a lo heredado** quita la lista propia de la alerta.
* **Cuándo**: elige *Igual que todas las alertas*, *Siempre* o *Solo en estas horas*. Cada horario tiene selectores de
  hora **Desde** y **Hasta** y un botón **Quitar**; **Agregar horario** añade otro. Si «Hasta» es menor que «Desde», el
  horario cruza la medianoche (lo dice). Fuera de los horarios la alerta ni suena ni manda mensaje. Justo debajo está
  la espera entre avisos; vacío = heredado (se ve en gris).
* **Cómo probar**: todavía no hay botón de prueba. La alerta suena cuando una zona que la usa detecta algo; pasa frente
  a esa cámara y busca en **Bitácora técnica** `alert_played` (sonó) o `alert_skipped` (no sonó, con el motivo:
  horario o espera).

Dentro del editor también encontrarás:

* **Pasos (sonidos y voz)**: mira *Sonidos: catálogo, melodía y vista previa* más abajo.
* **Mensaje con foto** y **Clip de video**: elige *Heredar* (usa «Valores de todas las alertas»), *Desactivado para esta
  alerta* o *Ajustar aquí*; un campo vacío usa el valor heredado o el de fábrica, que se ve en gris. **Volver al
  heredado** quita el ajuste.
* **Nombres para saludar**: qué nombre dice la voz para cada identidad registrada en Frigate.
* **Formato de cada bocina** (al final de la pestaña): **Agregar bocina** con el nombre de la cámara y un formato
  inicial (Opus 48 kHz o el de Xiaomi MISS 16 kHz). Una bocina que todavía usa una alerta no se puede quitar; el botón
  dice cuáles.

Cada campo es el control que corresponde a lo que guarda: los **números** muestran su unidad, mínimo y máximo y, si
los dejas vacíos, el valor que heredan («Vacío = usa 60 s (valor de fábrica)»); un valor fuera de rango se rechaza con
un mensaje; **quién recibe el mensaje** son casillas; el **códec** de la bocina es una elección (opus / pcma), las
**frecuencias** y la **plantilla de entrada** de go2rtc son listas (*Otro nombre…* solo si la tuya no aparece); el
texto de la voz y la **nota** son cuadros de texto que muestran un ejemplo y cuentan caracteres. Los únicos campos de
una línea que quedan son: el nombre de la alerta nueva, el **título** del mensaje, la palabra que sale cuando nadie es
reconocido, los pares identidad → nombre que se dice y el nombre de una plantilla propia; cada uno muestra un ejemplo y
dice qué es válido. **Valores de todas las alertas** (casi al final) usa los mismos controles: bocinas, horarios,
espera, duración máxima, mensaje y clip.

#### Sonidos: catálogo, melodía y vista previa

Dentro de **1. Qué suena**:

* **Agregar un sonido** lista los seis tipos con una descripción sencilla y cómo suena: *Pitidos* («4 pitidos cortos a
  1200 Hz»), *Sirena*, *Tono*, *Melodía*, *Pausa* y *Voz* (la lee el servidor de voz). **＋ Agregar** lo pone al final;
  **▶ Escuchar** reproduce un ejemplo. **Sonidos listos para usar** (*Alerta corta*, *Sirena*, *Campanita*, *Aviso con
  voz*) insertan pasos ya rellenados y válidos; después cambia lo que quieras.
* Cada tarjeta de paso muestra su duración estimada, **▶ Escuchar** de ese paso, sus campos (unidad y rango) y los
  botones subir / bajar / quitar. Un **medidor** compara el total con el espacio disponible (`max_seconds` menos el
  silencio del inicio y del final); si el sonido es más largo, una nota dice que el final se cortará con un
  desvanecido y dónde subir el límite. La voz cuenta ≈ 14 caracteres por segundo (es una estimación).
* **Melodía**: elige cada nota por su nombre (C4 = do central … B6) y toca su duración (0.1 / 0.2 / 0.4 / 0.8 s);
  **▶ Escuchar** reproduce una nota; *Silencio* deja un espacio. *Avanzado: notas como JSON* muestra la lista cruda.
* En un paso de *Voz* escribe `{name}` donde va el nombre de la persona reconocida y rellena **Texto si no hay nombre**
  (`text_anon`). El cuadro muestra el conteo de caracteres y los segundos estimados.
* **Escuchar toda la alerta** reproduce todos los pasos en orden. La vista previa la genera **tu navegador**
  (WebAudio), empieza solo cuando tocas y es **aproximada**: la bocina real suena más delgada, algunas cámaras
  reproducen a 8 kHz y no pasan los tonos agudos (marca *Simular una bocina pequeña* para oír una versión sin agudos) y
  su volumen lo fija la cámara. En esta vista de toda la alerta la voz es un silencio de su duración estimada (el navegador no la genera): para oírla usa
  **🔊 Probar esta voz** en un paso de *Voz* (abajo).
* **Probar esta voz** (paso de *Voz*, y **Probar el texto sin nombre** si hay `text_anon`) le pide a Home Assistant que diga
  el texto con el servidor de voz de `tts` en `alerts.json` (Wyoming `host:puerto` o una URL `http`; el mismo que usa el
  reproductor de alertas) y reproduce el resultado en tu navegador, **solo cuando tocas**. En la prueba `{name}` se lee
  «Maria». Tiene límites (300 caracteres, 12 s de audio, una prueba cada 2 s y 8 por minuto); repetir el mismo texto se
  responde desde el panel sin volver a pedirlo. Si Home Assistant no alcanza el servidor de voz (por ejemplo solo lo ve la
  red del tracker) la tarjeta lo dice como información; nada se rompe ni se guarda. Usa el ajuste `tts` **guardado**, no una
  edición sin guardar. La prueba no suena en la cámara: la bocina real puede sonar distinto (algunas cámaras reproducen a
  8 kHz; marca *Simular una bocina pequeña* para aplicar el mismo filtro a la voz). Sigue sin haber un botón que suene
  en la bocina real.
* **Insertar ejemplo** agrega tres pasos de ejemplo; **Restaurar valor por defecto** los quita todos.

Lo que sigue siendo JSON (calibración de zonas, estructuras de cámara, la pestaña *JSON avanzado*) tiene una sección
**Formato y valores permitidos**: las claves, su tipo, unidad y valor por defecto, un ejemplo y validación en vivo que
nombra la clave equivocada. Nada se guarda hasta que pulsas **Revisar** y luego **Guardar**.

### 4.7 Respaldos

Cada vez que guardas, se hace un respaldo automático. La lista muestra **fecha**, **qué archivo** (seguimiento y
zonas, o alertas) y el **origen** («guardado desde el panel» u otro). **Restaurar** pide confirmación y, antes de
restaurar, respalda lo actual, así que siempre puedes volver atrás.

### 4.8 Bitácora técnica

Para revisar a detalle (lo de todos los días está en **Historial**, sección 4.10). Lo que pasó, en frases: «Sonó la alerta «dog_on_counter» · zona counter · perro 0.62», «Modo silencioso activado»,
«Movimiento manual «left»: aceptado». Filtra por **tipo** (alertas o decisiones del tracker), **cámara**, **evento**,
**desde** (fecha y hora) y **máximo** de filas, y pulsa **Cargar**. Lo más reciente sale primero; «detalle» muestra
los datos completos.

### 4.9 JSON avanzado

Para técnicos: el archivo completo. Si no sabes qué es, no lo necesitas. Bajo el título está la lista de claves que
acepta cada archivo y, mientras escribes, el panel señala errores de JSON (con la línea), claves desconocidas y valores
fuera de rango.

### 4.10 Historial (quién fue, foto y clip)

La segunda pestaña. Responde «¿quién fue y qué pasó?» sin abrir WhatsApp ni Frigate.

* **Una tarjeta por suceso**, no por fila: si la misma persona hizo sonar la misma alerta tres veces seguidas, verás
  una tarjeta con «Sonó 3 veces». La misma persona en dos alertas distintas (por ejemplo una alarma y un saludo) son
  dos tarjetas, y el detalle de cada una enlaza a la otra («También: …»).
* Cada tarjeta muestra la **miniatura**, **quién era**, **qué y dónde** («Persona · Zona restringida»), la **hora**
  (agrupadas por día: Hoy, Ayer…), si **sonó** o estaba en silencio, si se **envió el aviso** y el **estado del clip**.
* **Quién era**, siempre con palabras:
  * «✓ Nombre · seguridad muy alta / alta / media»: el sistema reconoció a esa persona (registrada en Frigate).
  * «? Posible Nombre · sin confirmar»: se parece, pero no llegó al umbral para saludar por su nombre; la alerta la
    trató como desconocida.
  * «⚠ Desconocido»: una persona que no coincide con nadie registrado.
  * Perros y otros objetos no llevan esta etiqueta: solo dicen «Perro».
* **Estado del clip**: «Preparando clip…» (tarda unos minutos: la alerta espera a que Frigate grabe el momento),
  «Procesando clip…», «Clip listo · 0:20», «No se pudo crear el clip» (por ejemplo, Frigate no tenía grabación de
  ese momento), «Clip no disponible» (no llegó; puede ser un reinicio), «Clip ya no disponible» (Frigate lo borró
  por antigüedad) o «Sin clip» (esa alerta no guarda clips). Se actualiza solo.
* **Toca una tarjeta** para ver el detalle: foto grande con el recuadro, quién era (con el porcentaje), **Ver clip**
  (el video solo se descarga cuando lo tocas), **Descargar foto / clip**, «Qué pasó» (detectado, sonó, aviso,
  clip) y, plegado, los detalles técnicos. En el teléfono el detalle ocupa la pantalla: **‹ Atrás** o el botón atrás
  del teléfono vuelven a la lista. **‹ Anterior / Siguiente ›** pasan a la alerta de al lado. En la computadora la
  lista y el detalle se ven lado a lado.
* Si no hay clip, **Ver grabación del evento** muestra la grabación que Frigate guardó de esa persona (puede ser más
  larga o distinta del clip de la alarma).
* **Filtros**: rango (Hoy, Ayer, 7 días, 30 días o fechas), cámara, alerta, persona, **Solo desconocidos** y
  **Mostrar las que no sonaron** (fuera de horario; salen atenuadas, apagado por defecto). «Limpiar filtros» los
  quita. **Ver alertas anteriores** trae más.
* **Alertas nuevas**: la lista se revisa cada 10 s. Si estás arriba, la nueva aparece resaltada; si estás leyendo
  más abajo o viendo un detalle, aparece «1 alerta nueva · Ver» y nada se mueve bajo tu dedo.
* **Difuminar fotos hasta tocar** (en Filtros): apagado por defecto; se guarda solo en ese dispositivo.
* **Privacidad**: solo los administradores de Home Assistant ven el Historial. Las fotos y clips pasan por Home
  Assistant con enlaces que caducan en 5 minutos; Frigate nunca queda expuesto. Si Frigate ya borró la foto o el
  clip (por su retención), el panel lo dice en vez de fallar.
* **Video que se oye pero no se ve**: las cámaras graban en H.265 (HEVC). La app de Home Assistant en iPhone y la
  mayoría de los Android lo reproducen; algunos navegadores de computadora no. En ese caso el panel lo avisa y puedes
  descargar el clip.

## 5. Cómo se guardan los cambios

Abajo siempre está la **barra de guardado** (también en el teléfono). Dice en qué punto estás y, si un botón está gris,
**por qué** (en el propio botón y en texto).

1. **Sin cambios**: no hay nada que guardar.
2. Haz tus cambios en cualquier pestaña. Todavía **no se aplica nada**: la barra dice **«● N cambios sin guardar»** y
   lista los cambios en palabras. **Guardar** está gris con el motivo «Primero pulsa «Revisar»».
3. Pulsa **Revisar**. El tracker comprueba todo **sin aplicarlo** («Revisando con el tracker…») y te dice qué efecto
   tendrá en cada cámara. Los **avisos informativos** (por ejemplo, que una cámara sigue personas por consentimiento
   explícito) aparecen en azul bajo «Avisos informativos (no impiden guardar)»: no son errores.
4. Si el tracker rechaza algo, el error sale en rojo **junto al campo o la tarjeta** que lo causa (en español) y en la
   barra. Corrígelo y vuelve a **Revisar**. Si cambias algo después de revisar, hay que revisar otra vez.
5. Pulsa **Guardar** («Guardando…»). Al terminar verás: **«Guardado · respaldo <archivo> · aplicado sin reiniciar»**.
   Si una cámara estaba en pleno movimiento, el aviso dice que lo aplica al terminarlo.
6. (Opcional) tras revisar puedes escribir un **motivo**; queda en la bitácora junto al respaldo.
7. **Descartar** tira tus cambios (pide confirmación).

Si el tracker no responde, el panel lo dice («El tracker no respondió en 30 s») en lugar de quedarse esperando.

**Si la configuración cambió en otro lado** (otra pestaña, otra persona o el servicio de configuración) mientras tenías
cambios sin guardar, el panel no los sobrescribe ni los pierde: muestra un aviso con la versión nueva y te ofrece:
* «Tus cambios ya están en la versión actual: no hace falta guardar nada» → **Entendido**;
* **Reaplicar mis cambios sobre la versión nueva** (luego Revisar y Guardar) o **Descartar mi borrador**.
Sin cambios pendientes, simplemente carga la versión nueva y lo avisa.

Si cambias de pestaña, tus cambios se conservan. Si te vas a otra parte de Home Assistant y regresas, el panel los
recupera. Si intentas cerrar la página con cambios pendientes, el navegador te pregunta.

Los cambios guardados **se conservan** aunque se reinicie Home Assistant, el tracker o las cámaras, porque viven en
la configuración del tracker (Home Assistant solo la muestra). El modo elegido a mano también se conserva; el control
manual (pad) no: tras un reinicio la cámara vuelve a su modo.

Lo que es **de Frigate** (qué objetos detecta, máscaras, sus zonas, grabaciones) se cambia en Frigate.

## 6. Problemas comunes

| Lo que ves | Qué significa | Qué hacer |
| --- | --- | --- |
| Entidades **no disponibles** o «tracker sin conexión» | El tracker o el servidor MQTT no está corriendo | Revisar que el servicio del tracker y MQTT estén encendidos; al volver, todo reaparece solo |
| «Servicio de configuración no disponible» | El tracker no publicó su configuración | **Reintentar**; el Resumen, los modos y la pausa funcionan igual |
| Los botones del pad están grises / «rechazado» | La cámara está en Privacidad, Prueba, Apagado o en pausa | Cambia el modo a Normal o Vigilancia silenciosa, o quita la pausa |
| «La configuración cambió en otro lado» | Otra persona, otra pestaña o el servicio guardó antes que tú | Elige **Entendido** (si tus cambios ya están), **Reaplicar mis cambios** o **Descartar mi borrador** |
| **Guardar** está gris | Falta **Revisar**, cambiaste algo tras revisar, hay un campo en rojo o el servicio es de solo lectura | La barra dice el motivo exacto; pasa el dedo/ratón sobre el botón |
| «El tracker rechazó el cambio» | Algún valor no es válido | Lee el mensaje rojo junto al campo, corrígelo y vuelve a **Revisar** |
| «El tracker no respondió en 30 s» | El tracker o MQTT no contestó | Revisa que el tracker esté en línea y vuelve a intentar |
| No puedo dibujar una zona | La cámara no tiene calibración, o aún no hay pose leída | Usa **Toda la imagen** o escribe el rango; para calibrar, ver la sección 4.5 |
| Una cámara no sigue a alguien | El objetivo está en **Seguir: No**, su score mínimo es alto, Frigate no lo detecta en esa cámara, o la cámara está en pausa / privacidad | Mira el resumen de **Objetivos** y la tarjeta en **Resumen** |
| Sigue en silencio después del horario | Se cambió el modo a mano fuera de todo horario (un cambio hecho dentro de un horario termina con él) | Elige **Volver al configurado** |
| «ventana de calendario bloqueada (hasta HH:MM)» al cambiar el modo | El horario activo está bloqueado | Espera a que termine, o desmarca **Bloquear** en **Calendario** y guarda; **Pausar** sí funciona |

## 7. Glosario

* **Tracker**: el programa que decide cómo mover cada cámara y cuándo avisar.
* **Objetivo**: lo que una cámara sigue (perro, persona…). Viene de los **protocolos** y se ajusta por cámara.
* **Protocolo**: un paquete de objetivos y valores ya probado (`pets`, `people`…).
* **Ajuste**: un valor que cambiaste en una cámara; **Quitar ajuste** vuelve al heredado.
* **Heredado**: el valor que viene del protocolo o de los valores del sitio (se muestra en gris).
* **Prioridad**: a quién sigue primero si ve varios (gana el número más alto).
* **Score**: la seguridad de Frigate en una detección (0 a 1).
* **HOME**: la posición de reposo a la que vuelve la cámara.
* **Geocerca**: el área que la cámara tiene permitido mirar.
* **Zona**: un área fija que dispara una alerta.
* **Persona reconocida**: alguien a quien Frigate reconoce por la cara (no dispara la alarma).
* **Respaldo**: copia automática de la configuración antes de cada cambio.
* **Revisar (dry run)**: comprobar un cambio sin aplicarlo.
