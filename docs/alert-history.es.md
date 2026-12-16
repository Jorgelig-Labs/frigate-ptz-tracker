# Historial de alertas: referencia de diseño

Este documento es la referencia de diseño de la pestaña **Historial** del panel de Home Assistant (`ptz_tracker`).
Arriba: las decisiones del dueño, la calibración de la identidad y en qué se apartó la implementación del análisis
UX y por qué. Abajo: el análisis UX completo (externo, saneado: nombres de personas, cámaras y zonas sustituidos por
ejemplos genéricos). Guía de uso: [user-guide.es.md](user-guide.es.md) §4.10. Contrato técnico:
[home-assistant-integration.es.md](home-assistant-integration.es.md) («Media de alertas»).

## Decisiones del dueño (preguntas abiertas del §11)

| | Pregunta | Decisión |
| --- | --- | --- |
| G-1 | ¿Difuminar fotos por defecto? | No. Interruptor opcional «Difuminar fotos hasta tocar», por dispositivo, apagado por defecto. |
| G-2 | ¿Abrir el Historial a no administradores? | No, por ahora solo administradores (panel, websocket y vista de media). |
| G-3 | Umbrales de «seguridad alta/media» | Calibrados con la distribución real de `identity_score` (abajo). |
| G-4 | ¿Cuántos días? | Lo que Frigate todavía tenga; si ya lo borró, el estado «Frigate ya borró…» en vez de un error. |
| G-5 | ¿Mostrar las que no sonaron? | Sí, atenuadas, detrás del filtro «Mostrar las que no sonaron», apagado por defecto. |
| G-6 | ¿Pestaña nueva o sustituir la Bitácora? | Pestaña nueva «Historial» (segunda) + la actual como «Bitácora técnica». |
| G-7 | ¿«Abrir en Frigate»? | Omitido en el MVP. |

## Calibración de la identidad (G-3)

Distribución medida en un diario de alertas real (una semana, 536 filas, 211 personas sin identidad):

| Tipo | n | mín | mediana | máx |
| --- | --- | --- | --- | --- |
| identidad con nombre (`hit.identity`) | 18 | 0.90 | 0.93 | 1.00 |
| candidato anónimo (`hit.candidate`) | 8 | 0.85 | 0.87 | 0.896 |

Frigate no pone `sub_label` por debajo de su `face_recognition.recognition_threshold` (0.85 en ese sitio) y el tracker
solo saluda por nombre desde `welcome_named_min` (0.90 en ese sitio). Las bandas del análisis (0.60 / 0.80) nunca se
dan con estos datos, así que la escala quedó (constantes `H_CONF_VERY_HIGH` / `H_CONF_HIGH` del panel):

* conocido ≥ 0.95: «seguridad muy alta»; 0.90–0.949: «seguridad alta»; < 0.90 (una zona con `welcome_named_min`
  más bajo): «seguridad media»; sin score: solo el nombre;
* candidato (por debajo de `welcome_named_min`): siempre «Posible X · sin confirmar», nunca como conocido; en el
  detalle con el porcentaje («Parece X, pero el sistema no está seguro (87 %). Se trató como desconocido.»);
* persona sin identidad: «Desconocido»; animales y objetos: sin etiqueta de identidad.

## Desviaciones respecto al análisis, y por qué

1. **Umbrales de confianza** (§3.3): cambiados por la calibración de arriba (las bandas propuestas no ocurren).
2. **Un cuarto caso de identidad que el análisis no vio**: la fila `alert_notified` puede traer en `identity` el
   `sub_label` que Frigate asignó *después* de la alarma (la detección que disparó la alarma no tenía identidad). Se
   muestra «Posible X · reconocido después» y cuenta como desconocido para los filtros (la alarma sí sonó).
3. **Códec del clip** (§3.7 decía «mp4 H.264»): los exports de Frigate conservan el códec de la cámara; en el sitio de
   prueba son **H.265/HEVC 1080p**. Safari / la app de iOS y la mayoría de los Android lo reproducen; un navegador sin
   decodificador HEVC reproduce solo el audio. El panel lo detecta (`videoWidth == 0` o error) y lo dice, con la
   descarga como alternativa. No se transcodifica (costo de CPU en el host).
4. **Espera del clip** (§3.5 suponía 60+10+3×30 ≈ 160 s): con la configuración real (`delay_s` 120, 10 reintentos de
   60 s) son unos 15 minutos. En vez de adivinar, el reproductor de alertas escribe ahora una fila
   `alert_clip_scheduled` con `due` (B-9) y `ts` en `alert_clip`; «Preparando» dura hasta `due`, después «Clip no
   disponible». Para filas viejas sin esa fila se usa el doble de la espera calculada con la configuración de la alerta.
   Una alerta con `"clip": null` (opt-out de `alert_defaults`) muestra «Sin clip», como hace el reproductor.
5. **Proxy de media (B-1)**: las vistas de la integración Frigate (HACS) **no sirven**: no tienen vista de exports, no
   exigen administrador, y su vista de notificaciones (`/api/frigate/notifications/<evento>/…`) acepta peticiones
   **sin autenticación** mientras el «notification proxy» esté activo y sin caducidad (su valor por defecto). Se hizo
   una vista mínima propia, solo administradores, con mapa cerrado de rutas; de la integración Frigate solo se reusa
   la URL y la autenticación de su cliente. Esa exposición de la integración HACS no se tocó (no es de este
   proyecto): conviene desactivar o poner caducidad a su notification proxy si no se usa.
6. **Firmas (B-2)**: en vez de que el panel llame `auth/sign_path` ruta por ruta, el comando `ptz_tracker/media`
   valida los ids y firma por lote en el servidor (`async_sign_path` con el refresh token de la conexión, 5 min). El
   mecanismo es el mismo `authSig` de HA; revocar la sesión invalida los enlaces.
7. **Estado del export (B-4)**: una sola consulta `GET /api/exports` (en caché 8 s) para todos los exports en
   pantalla, en vez de una por id. Estados: listo / procesando / borrado (no está en la lista) / desconocido.
8. **Incidentes en el servidor (B-3)**: no se hizo (era Fase 2 en el propio análisis). La agrupación es del panel; los
   filtros alerta/persona son de cliente con paginación automática (hasta 5 páginas si quedan < 10 tarjetas). Sí se
   agregó `until` (B-5) al diario del tracker para «Ver alertas anteriores».
9. **Páginas de 150 filas** (no 100): con la nueva fila programada un suceso ocupa hasta ~5 filas.
10. **Sondeo**: `since` = la fila más nueva − 1 s (o el suceso más viejo con clip o aviso pendiente), no la última
    fila vista sin más: las filas del clip llegan minutos después del suceso.
11. **Omitido** (además de G-7): «Reintentar clip» (B-6, necesita un canal nuevo al reproductor de alertas), push
    (B-7), selección múltiple de cámaras/personas, atajos ↑/↓ (Esc sí cierra el detalle), aviso de `saveData`.
12. **Incluido de la Fase 2** por barato: vista dividida en escritorio, anterior/siguiente, «Ver grabación del evento»
    (clip del evento de Frigate por el mismo proxy) y el difuminado opcional.
13. **Verificado del análisis**: P7 era cierto (la Bitácora decía «Clip … exportado» también con error): corregido
    también en la Bitácora técnica. P21 (`event=<obj_id>` devuelve todas las filas del objeto) es cierto. P16 (el
    `render()` global destruye imágenes y video) es cierto: el Historial se actualiza por partes y un video en
    reproducción sobrevive a un render global.

---

# Análisis UX original (saneado)

Alcance: solo diseño. Base del análisis: lectura del panel (`ptz-tracker-panel.js`), `websocket.py`, `hub.py`,
`protocol.py`, `tracker/config_service.py` (`query_journal`), `tracker/alert_player.py`, `tracker/zones.py`, la guía
de usuario y las vistas de la integración Frigate (HACS).

Persona objetivo: el dueño, no técnico, hispanohablante, en el teléfono (app HA), de pie, con prisa y con la pregunta
«¿quién fue y qué hizo?». Pregunta secundaria: «¿ya se mandó el aviso?».

## 0. Resumen ejecutivo

1. La unidad de la pantalla es el INCIDENTE, no la fila del diario. Una tarjeta = una alarma (`obj_id` + alerta). Las
   filas `alert_played` / `alert_notified` / `alert_clip` pasan a ser «estado» dentro de la tarjeta.
2. Pestaña nueva de primer nivel: «Historial» (tras «Resumen»). La Bitácora queda como «Bitácora técnica». La pestaña
   «Alertas» (configuración) se renombra «Configurar alertas».
3. Móvil: lista de tarjetas con miniatura 16:9, chip de identidad con palabras, estado del clip en una línea; el
   detalle es una pantalla completa con botón atrás del sistema (`history.pushState`).
4. Media solo vía proxy autenticado de HA con URLs firmadas de vida corta. Miniaturas lazy (`IntersectionObserver`);
   el clip NO se pide hasta tocar «Ver clip».
5. Los clips tardan (espera + export de Frigate + reintentos): «aún no está» es un estado normal, con texto de espera
   honesto, no un error.
6. Difuminado: NO por defecto; interruptor opcional por dispositivo.
7. «En vivo» del MVP = sondeo cada 10 s con `since`, con pancarta «1 alerta nueva» (no inserta sola si el usuario está
   leyendo). Push real, después.

## 1. Problemas de la Bitácora (evidencia en código)

Contenido y modelo
* P1. Una alarma = 2–3 filas sueltas con el mismo `obj_id`; el dueño tiene que deducir que son el mismo suceso.
* P2. Cada fila repite la clave técnica en inglés y un botón «detalle» que vuelca JSON crudo.
* P3. La identidad aparece como un nombre suelto al final de la frase; la ausencia no se lee como «desconocido»; los
  candidatos con `identity_score` no se muestran.
* P4. La confianza se muestra como número crudo («persona 0.84»).
* P5. Nombres internos de alerta, zona y cámara tal cual.
* P6. No hay foto ni clip.
* P7. Un fallo de clip se presentaba igual que un éxito («Clip de «x» exportado»).
* P8. `alert_skipped` / `alert_silenced` sin explicar consecuencias; el motivo en bruto.

Interacción
* P9. Hay que pulsar «Cargar» cada vez.
* P10. Filtros orientados a ingeniería (tipo, evento libre, máximo); sin filtro por persona, alerta ni «solo
  desconocidos»; «Desde» con `datetime-local`.
* P11. Sin paginación ni `until`.
* P12. Sin actualización.
* P13. Estados de carga/vacío/error pobres, sin «Reintentar».

Presentación
* P14. Fecha larga en cada fila, sin agrupar por día; mezcla 12 h y 24 h.
* P15. En móvil la tabla apilada no tiene jerarquía visual.
* P16. `render()` reemplaza TODO el `shadowRoot`: con imágenes/vídeo es crítico (recarga miniaturas, mata el
  reproductor, resetea scroll). Hay que aislar el Historial (render parcial).
* P17. La barra de guardado aparece también donde no se edita nada.
* P18. 10 pestañas; la Bitácora es la 9.ª.

Permisos/técnico
* P19. Los comandos websocket son `require_admin` (decisión G-2).
* P20. El diario viaja por MQTT (timeout 15 s): progreso y reintento.
* P21. `query_journal` filtra solo por cámara / evento (tipo u `obj_id`) / `since`; `event=<obj_id>` ya devuelve todas
  las filas del objeto.

## 2. Modelo de información

### 2.1 Datos (diario de alertas)

* `alert_played`: ts, alert, results[{camera, http, seconds, t}], hit{zone, camera, label, score, obj_id, identity?,
  candidate?, identity_score?, abs, ts}
* `alert_notified`: ts, alert, http, message_id, image, identity (texto: «nombre», «nombre? (62%)» o null), hit
* `alert_clip`: alert, camera, start, end, http, export_id, message, hit (y ahora `ts`)
* `alert_clip_scheduled` (nuevo): alert, camera, ts, start, end, due, hit
* `alert_skipped`: alert, reason («schedule»), ts, hit
* `alert_silenced`: alert, ts, muted[], hit

### 2.2 Agrupación

Clave: (`hit.obj_id`, alerta). Un mismo objeto puede disparar dos alertas distintas (saludo y alarma): son sucesos
distintos. Misma clave dentro de 15 min: un solo incidente («Sonó 3 veces»). Sin `obj_id` (pruebas manuales): clave
por alerta + cámara + tiempo, marcada «Prueba», sin foto ni identidad. Alertas distintas del mismo objeto: dos
tarjetas que se enlazan («También: …»). Frontera de página: fusionar por clave al cargar la siguiente.

### 2.3 Estado derivado

* Sonido: «Sonó» (×N) · «En silencio» · «No sonó: fuera de horario».
* Aviso: «Aviso enviado» · «No se pudo enviar el aviso» · «Aviso pendiente» (reciente, sin fila).
* Identidad: conocido / candidato (tratado como desconocido) / desconocido (persona) / sin chip (no persona).
* Clip: pendiente → procesando → listo | falló | no llegó | caducó | no hay.

### 2.4 Tarjeta y detalle

Tarjeta (leer en ≤ 2 s): miniatura 16:9, chip de identidad (icono + texto), «Objeto · Lugar», cuándo, sonido/aviso,
estado del clip. Nunca: `obj_id`, scores, claves, JSON, `http`, `export_id`.
Detalle: foto grande con recuadro, reproductor bajo demanda, identidad explicada, cronología (detectado, sonó, aviso,
clip), datos, descargas, detalles técnicos plegados.

## 3. Layout

Breakpoints del panel: móvil ≤ 700 px, escritorio > 700 px; objetivos táctiles ≥ 44 px.

* Pestañas: Resumen · **Historial** · Objetivos · Calendario · Cámara · Zonas · Configurar alertas · Valores del sitio
  · Respaldos · Bitácora técnica · JSON avanzado.
* Móvil, lista: un carril de tarjetas con cabecera por día (Hoy / Ayer / «lun 14 dic»), rango + «Filtros (n)», chips
  de filtros activos con ✕, pancarta «1 alerta nueva · Ver», «Ver alertas anteriores» al final.
* Chip de identidad: «✓ Nombre · seguridad alta» (verde), «? Posible Nombre · …» (ámbar), «⚠ Desconocido»
  (rojo/naranja), sin chip para animales. Siempre icono + texto.
* Móvil, detalle: pantalla completa, «‹ Atrás» siempre visible y el atrás del sistema lo cierra; `<video controls
  playsinline>` creado solo al tocar «Ver clip», sin autoplay; al cerrar se suelta la conexión.
* Estados del clip: no hay («Sin clip») · pendiente («Preparando clip…», «Puedes salir: seguirá preparándose») ·
  procesando («Frigate está terminando el video») · listo («Clip listo · 0:20») · falló («No se pudo crear el clip»
  + «Ver grabación del evento») · no llegó («Clip no disponible») · caducó («Frigate ya borró este clip por
  antigüedad»). Nunca «exportado» si falló.
* Escritorio: lista (~40 %) + detalle (~60 %, sticky) lado a lado; selección marcada.
* Descargas con nombre `alerta-<cámara>-<aaaa-mm-dd-hhmm>.<ext>` (sin nombre de persona). Sin «Compartir» ni «Copiar
  enlace» (las URLs firmadas caducan y no deben circular).

## 4. Filtros, orden y estados

* Rango (Hoy, Ayer, 7 días por defecto, 30 días, fechas), cámara (servidor), alerta, persona, «Solo desconocidos»
  (cliente; incluye candidatos). Si los filtros de cliente dejan < 10 resultados y hay más páginas: cargar más (máx.
  5) mostrando «Buscando…»; nunca «No hay alertas» mientras queden páginas.
* Orden: más reciente primero, cabeceras por día en hora local.
* Carga automática al abrir, skeletons con `aria-busy`, texto de espera a los 5 s.
* Estados: vacío por filtros («No hay alertas con estos filtros» + Quitar filtros / Ver 30 días), vacío real («Todo
  tranquilo»), error («No se pudo cargar el historial · Tus alertas no se perdieron» + Reintentar), servicio
  desactivado («El historial no está activado»), sin permiso («Solo administradores»), foto no disponible.
* En vivo: sondeo cada 10 s solo con la pestaña visible; arriba → se inserta resaltada y se anuncia por `aria-live`;
  leyendo → pancarta; un fallo de sondeo no vacía la lista («No se pudo actualizar · Reintentar»).

## 5. Microcopy

es-MX, tuteo, frases cortas, sin siglas técnicas, hora de 24 h, nombres de cámara/zona/alerta humanizados (guiones
bajos → espacios, mayúscula inicial; o el `title` del aviso de la alerta). No se usan «intruso», «sospechoso» ni
«ladrón»: «Desconocido» es neutral. Todas las cadenas en español e inglés (claves `h_*`).

## 6. Accesibilidad y privacidad

* Tarjeta = `<button>` con nombre accesible completo; foco visible; Esc cierra el detalle y el foco vuelve a la
  tarjeta; nunca solo color; `alt` útiles; `aria-live` solo para alerta nueva y errores; `<time datetime>`;
  `prefers-reduced-motion`; colores del tema de HA.
* Media solo por una vista de HA autenticada, solo administradores; sin puertos ni URLs de Frigate en el cliente;
  URLs firmadas de vida corta; `Cache-Control: private, no-store` (miniaturas `private, max-age=300`); `nosniff`;
  ids validados y mapa cerrado de rutas (sin SSRF ni path traversal); URLs firmadas nunca en logs ni en la UI;
  teléfonos siempre redactados en el JSON técnico; sin recursos externos.

## 7. Rendimiento

Miniaturas lazy (firmadas solo al acercarse a la vista), miniatura = `thumbnail.jpg` del evento (pocos KB), foto
completa solo en el detalle, clip solo al tocar, proxy con `Range` y envío por bloques, render parcial sin recargar
imágenes, sondeo en pausa con la pestaña oculta, `limit` acorde.

## 8. Contratos de backend (propuestos)

B-1 vista de media autenticada solo admin (miniatura, snapshot, clip de evento, export) · B-2 firmas · B-3 incidentes
agrupados en el servidor · B-4 estado real del export · B-5 `until` en el diario · B-6 reintentar clip · B-7 push de
alerta nueva · B-8 nombres amables configurables · B-9 `ts` en `alert_clip` + fila al programar el clip · B-10 acceso
de no administradores. Qué se hizo de cada uno: ver «Desviaciones».

## 9. Criterios de aceptación (resumen)

Una tarjeta por incidente con sus estados; «Sonó 3 veces»; dos alertas del mismo objeto = dos tarjetas enlazadas;
pruebas sin foto; ninguna clave técnica ni decimal de score visible; chips de identidad en palabras; estados de clip
correctos y nunca «exportado» si falló; 0 peticiones de clip antes de «Ver clip»; solo se firman/piden las miniaturas
visibles; toda URL de media firmada y bajo `/api/ptz_tracker/`, sin firma → 401; no admin → 403; cabeceras de caché
correctas y `Range` 206; rango por defecto 7 días; filtros combinables con chips y contador de incidentes;
paginación automática; los seis estados vacíos/error con su texto; sondeo con pancarta sin mover el scroll; el atrás
del teléfono cierra el detalle; descargas sin nombre de persona; Bitácora técnica igual que antes; sin barra de
guardado en Historial; i18n en es y en.

## 10. Fases

Fase 1: vista de media + firmas + estado del export; pestaña Historial con carga automática, agrupación, tarjeta y
detalle móvil, chip de identidad, estados de clip, filtros, estados vacíos/error, sondeo, render parcial; renombres
y guía. Fase 2: incidentes en el servidor, escritorio dividido, anterior/siguiente, difuminado, «Abrir en Frigate»,
«Ver grabación del evento». Fase 3: push, reintentar clip, nombres configurables, orden alternativo, no administradores.
