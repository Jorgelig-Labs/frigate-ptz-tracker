// PTZ tracker admin panel for Home Assistant. Vanilla web component: no build step, no npm, no CDN.
// All data goes through the integration's admin-only websocket commands (ptz_tracker/*), which relay to the
// tracker MQTT contract. Edits go to a local working copy; saving ALWAYS needs a dry-run review of that exact copy.
// UI language: Spanish by default, English when hass.language is "en*" (or the header toggle); config key names stay
// visible as small secondary text so the docs still map.

// ---- texts (Spanish default, English) ----
const I18N = {
  es: {
    title: "PTZ Tracker", tracker: "tracker", online: "en línea", offline: "sin conexión", unknown: "?",
    config_rev: "config rev {rev}", config_unavailable: "config no disponible", read_only: "solo lectura (allow_write false)",
    reload: "Recargar", lang_toggle: "English", lang_toggle_aria: "Cambiar el idioma del panel a inglés",
    tab_overview: "Resumen", tab_protocols: "Objetivos", tab_calendar: "Calendario", tab_camera: "Cámara",
    tab_zones: "Zonas", tab_alerts: "Alertas", tab_defaults: "Valores del sitio", tab_backups: "Respaldos",
    tab_journal: "Bitácora", tab_raw: "JSON avanzado", tabs_aria: "Secciones del panel",
    loading: "cargando…", reloaded: "configuración recargada", camera: "Cámara",
    draft_restored: "Se recuperaron tus cambios sin guardar de la visita anterior.",
    kept_changes: "Tus cambios se conservan al cambiar de pestaña: guárdalos con «Revisar cambios» → «Guardar».",
    // save bar
    unsaved: "{n} cambio(s) sin guardar", no_changes: "Sin cambios pendientes",
    reason_ph: "Motivo (opcional, queda junto al respaldo)", review: "Revisar cambios", save: "Guardar", discard: "Descartar",
    discard_confirm: "¿Descartar todos los cambios sin guardar?", reviewing: "Revisando con el tracker (prueba en seco)…",
    review_ok: "Revisión correcta: se puede guardar", review_bad: "El tracker rechazó el cambio", review_unavail: "Servicio no disponible",
    review_timeout: "El tracker no respondió a tiempo", what_changes: "Qué cambia ({n})", effect: "Efecto por cámara ({n})",
    tech_detail: "Detalle técnico (rutas JSON)", no_effect: "(sin cambio efectivo en el seguimiento)",
    save_confirm: "¿Aplicar estos cambios al tracker? Se guarda un respaldo antes y se aplican sin reiniciar.",
    saved: "Guardado (rev {rev}). Se creó un respaldo; los cambios ya están activos.", save_failed: "No se pudo guardar",
    review_first: "Primero revisa exactamente estos cambios", conflict: "Alguien más cambió la configuración: pulsa «Recargar» y vuelve a hacer el cambio.",
    ro_note: "El servicio de configuración es de solo lectura: puedes revisar, pero no guardar ni restaurar (config_service.allow_write).",
    service: "servicio",
    // modes / states
    mode_off: "Apagado", mode_dry_run: "Prueba (no mueve)", mode_live: "Normal", mode_privacy: "Privacidad",
    mode_silent: "Vigilancia silenciosa", mode_default: "Volver al configurado",
    mode_help_off: "No mueve la cámara ni sigue a nadie.", mode_help_dry_run: "Decide pero no mueve el motor (para probar).",
    mode_help_live: "Sigue a sus objetivos y las alertas suenan.", mode_help_privacy: "Se estaciona mirando a otro lado y no sigue a nadie.",
    mode_help_silent: "Igual que Normal (sigue, avisa, manda mensajes y clips) pero ninguna bocina suena.",
    mode_help_default: "Quita el cambio manual: vuelve al modo configurado o al calendario.",
    modes_help_title: "¿Qué significa cada modo?",
    st_SEGUIR: "Siguiendo", st_BUSCAR: "Buscando", st_PATRULLA: "Patrullando", st_HOME: "En reposo (HOME)",
    st_RECUPERAR: "Volviendo a zona permitida", st_PRIVACY: "En privacidad", st_MANUAL: "Control manual",
    // overview
    ov_mode: "Modo", ov_configured: "configurado: {m}", ov_manual_override: "cambiado a mano", ov_state: "Estado",
    ov_pose: "pose {p}", ov_window: "Calendario", ov_window_none: "sin horario activo", ov_window_na: "n/d",
    ov_hold: "Control manual", ov_hold_until: "activo hasta {t}", ov_hold_none: "no", ov_pause: "Pausa",
    ov_paused_yes: "pausada ({r})", ov_paused_no: "no", ov_follows: "Sigue", apply: "Aplicar",
    silent_on: "Activar silencio", silent_off: "Quitar silencio", pause: "Pausar", resume: "Reanudar",
    move_camera: "Mover cámara", no_cameras: "El tracker todavía no publicó ninguna cámara.",
    mode_sent: "Modo enviado a {cam}", pause_sent: "Pausa enviada a {cam}", needs_config: "requiere el servicio de configuración",
    pause_r_global: "global", pause_r_manual: "manual", pause_r_auto: "automática (seguridad de pose)", pause_r_file: "archivo",
    // targets
    summary_follows: "Esta cámara sigue: {list}", summary_nothing: "Esta cámara no sigue nada (ningún objetivo activo).",
    summary_not: "No sigue: {list}", summary_saved: "según la configuración guardada",
    summary_draft: "con tus cambios sin guardar (la revisión lo confirma)",
    tgt_item: "{label} (prioridad {p}, score ≥ {s})", priority: "Prioridad", min_score: "Score mínimo", min_area: "Área mínima",
    identity: "Identidad (sub_labels)", identity_required: "Solo con identidad",
    help_priority: "Prioridad: si ve varios objetivos a la vez, sigue al de número MÁS ALTO.",
    help_min_score: "Score mínimo: confianza de Frigate (0–1) que necesita una detección para seguirla. Más alto = menos falsas alarmas, pero puede perder al objetivo de noche.",
    help_follow: "«Seguir: No» desactiva el objetivo solo en esta cámara. «Quitar ajuste» borra lo que cambiaste aquí y vuelve a lo heredado (gris).",
    protocols: "Protocolos", protocols_help: "El primero es la base (todas sus claves aplican); los demás solo agregan sus objetivos.",
    inherited_site: "Heredado de los valores del sitio: {v}", base: "base", up: "Subir", down: "Bajar",
    catalog_ro: "Las definiciones vienen con el tracker (solo lectura); ajústalas por cámara aquí abajo.",
    no_catalog: "El tracker no publicó catálogo de protocolos.",
    person_tracking: "Seguimiento de personas", allow_person: "Permitir seguir personas en esta cámara",
    allow_person_help: "Consentimiento explícito; lo exige el protocolo «people».",
    person_needs_opt: "El protocolo «people» está activo pero falta permitir seguir personas: el tracker rechazará la configuración.",
    targets: "Objetivos", target: "Objetivo", follow: "Seguir", yes: "Sí", no: "No", remove_adj: "Quitar ajuste",
    remove_adj_aria: "Quitar el ajuste de {l} y volver a lo heredado", adjusted: "ajustado aquí", inherited: "heredado",
    from_protocol: "del protocolo {p}", from_camera_list: "de la lista propia de la cámara",
    frigate_missing: "Frigate no detecta esta etiqueta en esta cámara; no tiene efecto.",
    orphan: "No es objetivo de ningún protocolo activo: el tracker rechazará este ajuste. Quítalo o activa un protocolo que lo incluya.",
    no_targets: "Esta cámara no tiene objetivos. Activa un protocolo arriba (por ejemplo «pets»).",
    add_target: "Agregar objetivo/ajuste", add_target_btn: "Agregar", add_choose: "Elige una etiqueta…",
    add_group_other: "De otros protocolos (activa el protocolo)", add_group_frigate: "Detectadas por Frigate en esta cámara",
    add_group_known: "Otras etiquetas conocidas", add_free_ph: "u otra etiqueta (texto libre)",
    add_free_aria: "Etiqueta escrita a mano", add_help: "Los objetivos que ya heredas aparecen arriba: cambia sus valores directamente. Aquí agregas uno nuevo.",
    add_already: "«{l}» ya está en la lista de arriba: cambia sus valores ahí.",
    add_enable_protocol: "Para seguir «{l}» se activará el protocolo «{p}» en esta cámara. ¿Continuar?",
    add_enable_people: " También debes marcar «Permitir seguir personas».",
    add_unknown: "«{l}» no está en ningún protocolo. Se fijará la lista de objetivos de esta cámara (dejará de heredarse de los protocolos). ¿Continuar?",
    added_protocol: "Protocolo «{p}» activado para seguir «{l}».", added_target: "«{l}» agregado a la lista de objetivos de la cámara.",
    frigate_unknown: "No se pudo leer qué detecta Frigate (integración de Frigate no disponible); no se muestran avisos de etiquetas.",
    // calendar
    cal_help: "Cambia el modo por horario sin tocar nada. Gana el primer horario activo. «Hasta» no se incluye; un rango puede pasar la medianoche. Sin días = todos los días.",
    cal_manual: "Un cambio de modo hecho a mano dentro de un horario gana solo hasta que el horario termina (si no está bloqueado). Al empezar un horario se olvidan los cambios manuales anteriores.",
    cal_lock: "Bloquear: no permitir cambios manuales durante esta ventana",
    cal_lock_help: "Mientras esta ventana esté activa manda el calendario: se rechaza cualquier cambio de modo hecho a mano (Home Assistant, este panel o MQTT). Pausar la cámara sigue funcionando y una ventana silenciosa nunca suena.",
    cal_locked: "(bloqueada)", ov_locked: "🔒 Bloqueado hasta {t}", ov_locked_title: "Ventana de calendario bloqueada: no se puede cambiar el modo a mano hasta {t}. Pausar sí funciona.",
    ov_refused: "Último cambio rechazado: {m} ({r})",
    cal_empty: "Esta cámara no tiene horarios: usa siempre su modo configurado ({m}).",
    cal_inherited: "Horarios heredados de los valores del sitio:", cal_add: "Agregar horario", cal_del: "Quitar",
    cal_from: "Desde", cal_to: "Hasta", cal_days: "Días", cal_dates: "Fechas concretas (opcional, AAAA-MM-DD)",
    cal_note: "Nota (opcional, solo para ti)", every_day: "Todos los días", weekdays: "Lun–Vie", weekend: "Fin de semana", all: "Todos",
    cal_next_day: "(termina al día siguiente)", cal_err_same: "«Desde» y «Hasta» no pueden ser iguales.",
    cal_err_time: "Hora inválida (usa HH:MM).", cal_err_date: "Fecha inválida: {v}", cal_on_dates: "el {d}",
    cal_more: "Más opciones",
    day_mon: "Lunes", day_tue: "Martes", day_wed: "Miércoles", day_thu: "Jueves", day_fri: "Viernes", day_sat: "Sábado", day_sun: "Domingo",
    dshort_mon: "Lun", dshort_tue: "Mar", dshort_wed: "Mié", dshort_thu: "Jue", dshort_fri: "Vie", dshort_sat: "Sáb", dshort_sun: "Dom",
    // forms
    search_ph: "Buscar ajuste…", search_aria: "Filtrar ajustes", only_own: "Solo los ajustados en este nivel",
    set: "Aplicar", reset: "Quitar ajuste", origin_here: "en este nivel", origin_from: "heredado: {o}",
    inherits: "si lo quitas vuelve a {v} ({o})", o_builtin: "predeterminado", o_defaults: "valores del sitio",
    o_camera: "cámara", o_zone: "zona", o_zone_defaults: "valores de zona", o_alert: "alerta", o_alert_defaults: "valores de alertas",
    o_unset: "sin valor", use_pose: "Copiar la pose actual", nothing_selected: "No hay nada seleccionado",
    widget_boolean: "sí/no", widget_number: "número", widget_integer: "entero", widget_pose: "dos números: pan (ángulo), tilt (elevación)",
    widget_string_list: "lista separada por comas", widget_time_list: "rangos HH:MM-HH:MM separados por comas", widget_json: "JSON",
    widget_select: "opción", widget_text: "texto",
    err_bool: "usa sí o no", err_int: "debe ser un número entero", err_num: "debe ser un número", err_pose: "escribe dos números: ángulo, elevación",
    err_range: "rango inválido: {v} (usa HH:MM-HH:MM)", err_json: "JSON inválido: {v}",
    defaults_help: "Valores comunes a todas las cámaras (protocolo < valores del sitio < cámara). Las filas resaltadas están fijadas a nivel del sitio.",
    camera_help: "Cada ajuste de la cámara: su valor, de dónde viene y a qué vuelve si quitas el ajuste. Lo resaltado es propio de esta cámara. Las estructuras (geocerca, puntos de patrulla, horarios) son campos JSON validados.",
    // PTZ pad
    ptz_title: "Control manual (PTZ)", ptz_nostate: "El tracker aún no publicó el estado de {cam}.",
    ptz_unsupported: "Esta versión del tracker no reporta el control manual (actualiza el tracker).",
    ptz_disabled: "Movimiento manual desactivado: {r}", ptz_info: "Modo {m} · estado {s} · pose {p} ({src}) · HOME {h}",
    ptz_held: "Seguimiento automático en espera hasta {t}", ptz_not_held: "Sin control manual activo",
    ptz_up: "Mirar arriba", ptz_down: "Mirar abajo", ptz_left: "Mirar a la izquierda", ptz_right: "Mirar a la derecha",
    ptz_home: "Ir a HOME", ptz_step: "Paso", ptz_default_step: "predeterminado", ptz_one_cmd: "1 comando",
    ptz_stop: "Detener", ptz_resume: "Reanudar automático", ptz_goto: "Ir a la pose", ptz_go: "Ir", ptz_wp: "Punto de patrulla",
    ptz_waiting: "{a}: esperando al tracker…", ptz_ok: "aceptado", ptz_refused: "rechazado",
    ptz_help: "Las direcciones son las de la imagen. Cada movimiento termina con un stop y se limita a la geocerca. Tras un comando manual el tracker espera {h} s (cada comando la alarga) y luego vuelve a su modo; «Reanudar automático» termina la espera ya.",
    ptz_need_pose: "«Ir» necesita una pose: ángulo, elevación", ptz_need_wp: "elige un punto de patrulla", ptz_no_answer: "el tracker no respondió",
    // zones
    zones_empty: "No hay zonas. Una zona dispara una alerta cuando un objeto se queda dentro de un área.",
    zone: "Zona", zone_new_ph: "nombre de la zona nueva", zone_add: "Agregar zona", delete: "Eliminar",
    zone_del_confirm: "¿Eliminar la zona {n}?", tpl: "Plantilla", tpl_new_ph: "nombre de la plantilla nueva", tpl_add: "Agregar plantilla",
    tpl_del_confirm: "¿Eliminar la plantilla {n}?", tpls_title: "Plantillas de zona (protocolos)", zdefaults: "Valores de todas las zonas",
    zone_layers: "Orden: valores de zona < plantilla < zona.",
    zone_sum: "Zona «{z}» en {cam}: {alert} cuando ve {labels} (score ≥ {s}) durante {d} s.",
    zone_sum_alert: "avisa con «{a}»", zone_sum_noalert: "no tiene alerta asignada", zone_sum_sched: " Horario: {h}.",
    zone_sum_known: " Personas reconocidas que no disparan la alarma: {p}.", zone_sum_welcome: " Bienvenida: «{w}».",
    zone_sum_scope: " Exención: {e}.", zone_sum_off: " (desactivada)",
    scope_title: "Alcance de la exención (exempt_scope)", scope_zone: "zona: mientras hay alguien reconocido, la zona entera queda en silencio; un solo saludo por zona (una segunda persona puede quedarse sin saludo).",
    scope_hybrid: "híbrido: la zona queda en silencio como en «zona», pero saluda una vez a cada persona reconocida.",
    scope_person: "persona: solo la persona reconocida queda exenta; un desconocido hace sonar la alarma aunque haya alguien reconocido.",
    scope_person_warn: "«persona» es el más estricto: haz antes un backtest con eventos pasados. Si no se reconoce la cara de alguien de la casa mientras otro sí, «persona» le hace sonar la alarma; «híbrido» se queda callado.",
    scope_n_zone: "zona", scope_n_hybrid: "híbrido", scope_n_person: "persona",
    // alerts
    alerts_empty: "No hay alertas definidas.", alert: "Alerta", alert_new_ph: "nombre de la alerta nueva", alert_add: "Agregar alerta",
    alert_del_confirm: "¿Eliminar la alerta {n}?", alert_layers: "Valores de alertas < alerta; «notify» y «clip» se combinan un nivel; null los desactiva. Un horario aquí también detiene el mensaje.",
    al_speakers: "Suena en", al_nospk: "ninguna bocina", al_sched: "Horario", al_always: "siempre",
    al_sched_txt: "de {a} a {b}", al_sched_note: "(fuera de ese horario no suena ni manda mensaje)", al_msg: "Mensaje",
    al_clip: "Clip de video", al_cool: "Espera entre alertas", al_on: "sí", al_off: "no", al_defaults: "Valores de todas las alertas",
    al_silent_notify: "En modo silencioso, las alertas igual mandan mensaje (silent_notify)",
    al_speakers_title: "Formato de cada bocina",
    // raw
    raw_help: "Para cualquier ajuste sin formulario. Los valores [REDACTED] son secretos: déjalos igual. «Aplicar a la copia» solo valida el JSON; luego «Revisar cambios».",
    raw_apply: "Aplicar a la copia de trabajo", raw_applied: "copia de trabajo reemplazada (revisa antes de guardar)", raw_bad: "JSON inválido: {v}",
    // backups
    bk_help: "Cada vez que se guarda se crea un respaldo. Restaurar también respalda antes la configuración actual.",
    bk_empty: "Todavía no hay respaldos.", bk_when: "Fecha", bk_file: "Archivo", bk_origin: "Origen", restore: "Restaurar",
    bk_tracker: "Seguimiento y zonas (tracker.json)", bk_alerts: "Alertas (alerts.json)", bk_panel: "guardado desde el panel",
    bk_restore_confirm: "¿Restaurar el respaldo del {d} ({f})? Antes se respalda la configuración actual.",
    bk_discard_confirm: "Tienes cambios sin guardar que se perderán. ¿Continuar?", restored: "Respaldo restaurado (rev {rev})",
    restore_failed: "No se pudo restaurar",
    // journal
    j_kind: "Tipo", j_alerts: "Alertas", j_decisions: "Decisiones del tracker", j_cam: "Cámara", j_all: "todas",
    j_event: "Evento", j_any: "cualquiera", j_since: "Desde", j_limit: "Máximo", j_load: "Cargar",
    j_empty: "No hay filas con esos filtros.", j_hint: "Elige filtros y pulsa «Cargar». Lo más reciente primero.",
    j_time: "Hora", j_what: "Qué pasó", j_details: "detalle", j_noanswer: "sin respuesta",
    ev_alert_played: "Sonó la alerta «{a}»", ev_alert_notified: "Se envió el mensaje de «{a}»", ev_alert_clip: "Clip de «{a}» exportado",
    ev_alert_silenced: "Alerta «{a}» en silencio (modo silencioso)", ev_alert_skipped: "Alerta «{a}» omitida: {r}",
    ev_silent_on: "Modo silencioso activado", ev_silent_off: "Modo silencioso desactivado", ev_config_reload: "Configuración recargada",
    ev_config_write: "Configuración guardada {r}", ev_zone_hit: "Zona «{z}»: {l} {s}", ev_manual_ptz: "Movimiento manual «{a}»: {r}",
    ev_manual_step: "Paso manual del motor", ev_manual_hold_end: "Fin del control manual ({r})", ev_mode_set: "Modo cambiado a {m}",
    ev_mode: "Modo efectivo: {m}", ev_pause_set: "Pausa {v}", ev_home_reached: "Llegó a HOME", ev_home_step: "Camino a HOME",
    ev_privacy_reached: "Llegó a la pose de privacidad", ev_privacy_step: "Camino a la pose de privacidad",
    ev_patrol_step: "Paso de patrulla", ev_wp_reached: "Llegó al punto {d}", ev_probe: "Lectura de pose",
    ev_executed: "Movimiento {a}", ev_search_episode: "Búsqueda terminada: {o}", ev_start: "Arranque del tracker",
    ev_decision: "{s}: {r}", ev_alert: "Aviso del tracker: {a}", ev_recovered: "Volvió a la zona permitida",
    ev_patrol_interrupted: "Patrulla interrumpida: {r}", on: "activada", off: "quitada",
    // unavailable
    unavail_title: "Servicio de configuración no disponible.", unavail_body: "El tracker publica su configuración en {t} cuando el servicio está activo. El resumen, los modos y la pausa funcionan sin él.",
    retry: "Reintentar",
    // diff texts
    d_add: "agregado: {v}", d_remove: "quitado (vuelve a lo heredado)", d_change: "{o} → {n}", d_nofollow: "no seguir",
    d_cam_added: "cámara agregada", d_cam_removed: "cámara eliminada", d_defaults: "Valores del sitio", d_zone: "Zona {n}",
    d_tpl: "Plantilla {n}", d_alert: "Alerta {n}", d_adefaults: "Valores de alertas", d_zdefaults: "Valores de zona",
    d_overrides: "Ajustes de objetivos", d_windows: "Calendario", d_window_n: "horario {n}", d_speakers: "Bocinas",
    empty_value: "(vacío)",
    // ---- round 2: save flow
    sb_none: "Sin cambios", review_btn: "Revisar", save_btn: "Guardar", discard_btn: "Descartar",
    sb_steps: "Paso 1: «Revisar» comprueba tu cambio con el tracker (todavía no guarda nada). Paso 2: «Guardar» lo aplica.",
    why_nochanges: "No hay cambios: edita algo primero.", why_review_first: "Primero pulsa «Revisar»: el tracker comprueba el cambio antes de guardarlo.",
    why_review_again: "Cambiaste algo después de revisar: vuelve a pulsar «Revisar».", why_fix_errors: "Corrige primero lo marcado en rojo ({n}).",
    why_busy: "Espera: hay una operación en curso.", why_ro: "Solo lectura: el servicio no permite guardar (config_service.allow_write).",
    why_stale: "Resuelve primero el aviso de versión de arriba.", why_rejected: "El tracker rechazó el cambio: corrige lo indicado y vuelve a revisar.",
    saving: "Guardando…", review_ok2: "Revisado: el tracker acepta el cambio. Pulsa «Guardar» para aplicarlo.",
    info_title: "Avisos informativos (no impiden guardar)", saved_toast: "Guardado · respaldo {b} · aplicado sin reiniciar",
    saved_deferred: " · {c}: se aplica al terminar el movimiento en curso", ws_timeout: "El tracker no respondió en {s} s. Revisa que esté en línea y vuelve a intentar.",
    reason_label: "Motivo del cambio (opcional; queda en la bitácora junto al respaldo)", show_changes: "Ver los cambios",
    stale_title: "La configuración cambió en otro lado (versión {rev}).", stale_applied: "Tus cambios ya están en la versión actual: no hace falta guardar nada.",
    stale_partial: "Tu borrador se hizo sobre una versión anterior. Puedes reaplicar tus cambios sobre la versión nueva (luego «Revisar» y «Guardar») o descartarlos.",
    stale_legacy: "Tu borrador se hizo sobre una versión anterior. Frente a la versión actual cambiaría esto:",
    stale_ok: "Entendido", stale_rebase: "Reaplicar mis cambios sobre la versión nueva", stale_discard: "Descartar mi borrador",
    stale_keep: "Usar mi borrador de todas formas (revísalo antes de guardar)", auto_reloaded: "La configuración cambió en otro lado; se cargó la versión nueva.",
    err_fields: "Hay {n} campo(s) con error: revisa lo marcado en rojo.", srv_err_at: "El tracker dice: {m}",
    cal_note_help: "Un recordatorio para ti (p. ej. «limpieza»). No cambia el funcionamiento.", cal_alldays: "Sin días marcados = se aplica todos los días.",
    cal_err_need: "Falta la hora de inicio o de fin.",
    // ---- zones
    zones_intro: "Una zona es un área de una cámara: si un objeto (persona, perro…) se queda ahí el tiempo indicado, se dispara una alerta (sonido y/o mensaje).",
    zone_new: "Nueva zona", zone_edit: "Editar", zones_list: "Zonas configuradas",
    zs_if: "si {who} (score ≥ {s}) está {d} s {where}", zs_sounds: "suena «{a}»", zs_silent: "no suena nada (sin alerta asignada)",
    zs_known: "personas conocidas: {p}", zs_welcome: " → «{w}»", zs_sched: "solo {h}", zs_off: "DESACTIVADA",
    zs_unknown_person: "una persona desconocida", zs_or: " o ", zs_where_whole: "en cualquier parte de la imagen",
    zs_where_area: "en el área marcada", zs_where_fz: "en la zona de Frigate {z}",
    zone_where: "Dónde vigila", zone_what: "Qué detecta", zone_howlong: "Cuánto tiempo", zone_alertq: "Qué alerta suena",
    zone_when: "Cuándo (horario)", zone_people: "Personas reconocidas", zone_welcome: "Bienvenida", zone_scope: "Alcance de la exención",
    zone_enabled: "Zona activa", preview_live: "Así quedará:",
    h_labels: "Qué objetos de Frigate disparan la zona.", h_min_score: "Confianza mínima de Frigate (0–1). Más alto = menos falsas alarmas.",
    h_dwell: "Segundos que el objeto debe seguir dentro antes de avisar (filtra cruces rápidos).", h_alert: "La alerta de la pestaña «Alertas» que suena/manda mensaje.",
    h_sched: "Vacío = siempre. Rangos HH:MM-HH:MM separados por comas (p. ej. 08:00-22:00).",
    h_people: "Nombres que reconoce Frigate (sub_label): nunca disparan la alarma. Separados por comas.",
    h_welcome: "Alerta (saludo) que suena cuando llega una persona reconocida.",
    wz_title: "Nueva zona — paso {i} de {n}", wz_next: "Siguiente", wz_back: "Atrás", wz_cancel: "Cancelar", wz_finish: "Crear zona",
    wz_name: "Nombre de la zona", wz_name_help: "Corto, sin espacios: p. ej. «barra» o «entrada».", wz_camera: "Cámara",
    wz_labels: "¿Qué debe detectar?", wz_dwell: "¿Cuántos segundos dentro antes de avisar?", wz_alert: "¿Qué alerta suena?", wz_noalert: "(ninguna por ahora)",
    wz_sched: "Horario (opcional)", wz_area: "¿Dónde?", wz_area_whole: "Toda la imagen de la cámara", wz_area_draw: "Un área concreta (la dibujas en el editor al crear la zona)",
    wz_created: "Zona «{n}» creada en tu borrador. Ajusta lo que falte y luego «Revisar» → «Guardar».",
    e_name_req: "Escribe un nombre.", e_name_dup: "Ya existe una zona con ese nombre.", e_name_fmt: "Usa solo letras, números, _ o -.",
    e_labels: "Elige al menos una etiqueta.", e_score: "El score debe estar entre 0 y 1.", e_dwell: "El tiempo debe ser mayor que 0.",
    e_label_unknown: "Etiqueta desconocida: {v} (Frigate no la conoce).", e_range: "Rango inválido: escribe mínimo, máximo (mínimo ≤ máximo).",
    e_pan_tilt_both: "Da pan y tilt juntos, o ninguno (toda la imagen).", e_nocal: "La cámara {c} no tiene calibración: un área la necesita (o elige «Toda la imagen»).",
    e_time_list: "Usa HH:MM-HH:MM, p. ej. 08:00-22:00.", e_camera: "Elige una cámara.",
    adv_title: "Opciones avanzadas ({n})", adv_help: "Normalmente no hace falta tocarlas. Cada una muestra su valor y de dónde lo hereda.",
    adv_zones: "Opciones avanzadas de todas las zonas (plantillas, valores comunes, calibración)",
    area_whole: "Toda la imagen de la cámara", area_rect: "Un área concreta (coordenadas del motor)",
    area_explain: "En cámaras PTZ la zona se guarda en coordenadas del motor (pan/tilt), no en píxeles: así sigue pegada al mismo lugar real aunque la cámara gire, y puede estar en cualquier parte de su rango de movimiento, no solo en la vista actual.",
    area_draw_help: "Arrastra sobre la foto para dibujar el área. Se convierte a pan/tilt con la calibración y la pose actual ({p}).",
    area_out: "La zona está fuera de la vista actual de la cámara.", area_goto: "Ir a esta zona",
    area_goto_help: "Mueve la cámara (control manual) al centro de la zona. Solo se mueve si pulsas.",
    area_nopose: "Todavía no hay una pose leída de la cámara: no se puede dibujar sobre la foto.", area_nosnap: "No hay foto de la cámara (entidad camera.{c} de Frigate).",
    pan_l: "Pan (horizontal)", tilt_l: "Tilt (vertical)", range_help: "[mínimo, máximo] en unidades absolutas del motor. Ej.: 86, 95.",
    minimap_title: "Mapa del rango de movimiento (unidades del motor)",
    mm_legend: "Verde: zona de seguimiento · rojo: prohibida · azul: esta zona · punteado: vista actual · punto: pose actual",
    fz_label: "Solo dentro de estas zonas de Frigate (opcional)", fz_help: "Zonas dibujadas en Frigate (útil en cámaras fijas). Vacío = toda la imagen.",
    fz_avail: "Zonas de Frigate en esta cámara: {l}", widget_range: "[mínimo, máximo] en unidades del motor (ej. 86, 95)",
    // ---- manual PTZ
    act_home: "Regresando a HOME", act_left: "Moviendo a la izquierda", act_right: "Moviendo a la derecha", act_up: "Moviendo hacia arriba",
    act_down: "Moviendo hacia abajo", act_goto: "Yendo a la pose", act_waypoint: "Yendo al punto de patrulla", act_stop: "Deteniendo", act_resume: "Reanudando el modo automático",
    ptz_run: "{a}… paso {i}{n}{eta}", ptz_run_eta: " (~{s} s)", ptz_run_wait: "{a}: esperando a que se detenga el movimiento anterior…",
    ptz_busy_note: "Hay un movimiento en curso: cualquier botón lo reemplaza; «Detener» lo cancela.",
    ptz_replaced: "La cámara aún se estaba moviendo; tu orden reemplazó a la anterior.", ptz_done: "Listo", ptz_fail: "No se pudo",
    ptz_timeout: "El tracker no respondió en {s} s.", ptz_sent: "{a}: orden enviada…",
  },
  en: {
    title: "PTZ Tracker", tracker: "tracker", online: "online", offline: "offline", unknown: "?",
    config_rev: "config rev {rev}", config_unavailable: "config unavailable", read_only: "read-only (allow_write false)",
    reload: "Reload", lang_toggle: "Español", lang_toggle_aria: "Switch the panel language to Spanish",
    tab_overview: "Overview", tab_protocols: "Targets", tab_calendar: "Calendar", tab_camera: "Camera",
    tab_zones: "Zones", tab_alerts: "Alerts", tab_defaults: "Site defaults", tab_backups: "Backups",
    tab_journal: "Journal", tab_raw: "Advanced JSON", tabs_aria: "Panel sections",
    loading: "loading…", reloaded: "configuration reloaded", camera: "Camera",
    draft_restored: "Your unsaved changes from the previous visit were restored.",
    kept_changes: "Your changes are kept when you switch tabs: save them with “Review changes” → “Save”.",
    unsaved: "{n} unsaved change(s)", no_changes: "No pending changes",
    reason_ph: "Reason (optional, stored with the backup)", review: "Review changes", save: "Save", discard: "Discard",
    discard_confirm: "Discard all unsaved changes?", reviewing: "Checking with the tracker (dry run)…",
    review_ok: "Review passed: you can save", review_bad: "The tracker rejected the change", review_unavail: "Service unavailable",
    review_timeout: "The tracker did not answer in time", what_changes: "What changes ({n})", effect: "Effect per camera ({n})",
    tech_detail: "Technical detail (JSON paths)", no_effect: "(no effective tracking change)",
    save_confirm: "Apply these changes to the tracker? A backup is made first and they apply without a restart.",
    saved: "Saved (rev {rev}). A backup was made; the changes are active now.", save_failed: "Could not save",
    review_first: "Review exactly these changes first", conflict: "Somebody else changed the configuration: press “Reload” and redo your change.",
    ro_note: "The config service is read-only: you can review, but not save or restore (config_service.allow_write).",
    service: "service",
    mode_off: "Off", mode_dry_run: "Dry run (no moves)", mode_live: "Normal", mode_privacy: "Privacy",
    mode_silent: "Silent surveillance", mode_default: "Back to configured",
    mode_help_off: "Never moves the camera, follows nobody.", mode_help_dry_run: "Decides but never moves the motor (for testing).",
    mode_help_live: "Follows its targets; alerts sound.", mode_help_privacy: "Parks looking away and follows nobody.",
    mode_help_silent: "Same as Normal (follows, alerts, messages and clips) but no speaker sounds.",
    mode_help_default: "Drops the manual change: back to the configured mode or the calendar.",
    modes_help_title: "What does each mode mean?",
    st_SEGUIR: "Following", st_BUSCAR: "Searching", st_PATRULLA: "Patrolling", st_HOME: "Resting (HOME)",
    st_RECUPERAR: "Returning inside the allowed area", st_PRIVACY: "Privacy", st_MANUAL: "Manual control",
    ov_mode: "Mode", ov_configured: "configured: {m}", ov_manual_override: "changed by hand", ov_state: "State",
    ov_pose: "pose {p}", ov_window: "Calendar", ov_window_none: "no active window", ov_window_na: "n/a",
    ov_hold: "Manual control", ov_hold_until: "active until {t}", ov_hold_none: "no", ov_pause: "Pause",
    ov_paused_yes: "paused ({r})", ov_paused_no: "no", ov_follows: "Follows", apply: "Apply",
    silent_on: "Silent on", silent_off: "Silent off", pause: "Pause", resume: "Resume",
    move_camera: "Move camera", no_cameras: "The tracker has not published any camera yet.",
    mode_sent: "Mode sent to {cam}", pause_sent: "Pause sent to {cam}", needs_config: "needs the config service",
    pause_r_global: "global", pause_r_manual: "manual", pause_r_auto: "automatic (pose safety)", pause_r_file: "file",
    summary_follows: "This camera follows: {list}", summary_nothing: "This camera follows nothing (no active target).",
    summary_not: "Not followed: {list}", summary_saved: "from the saved configuration",
    summary_draft: "with your unsaved changes (the review confirms it)",
    tgt_item: "{label} (priority {p}, score ≥ {s})", priority: "Priority", min_score: "Min score", min_area: "Min area",
    identity: "Identity (sub_labels)", identity_required: "Identity required",
    help_priority: "Priority: when several targets are in view, the HIGHEST number is followed.",
    help_min_score: "Min score: Frigate confidence (0–1) a detection needs to be followed. Higher = fewer false alarms, but the target may be lost at night.",
    help_follow: "“Follow: No” disables the target on this camera only. “Remove adjustment” deletes what you changed here and goes back to the inherited value (grey).",
    protocols: "Protocols", protocols_help: "The first is the base (all its keys apply); the others only add their targets.",
    inherited_site: "Inherited from site defaults: {v}", base: "base", up: "Move up", down: "Move down",
    catalog_ro: "Definitions ship with the tracker (read-only); tune them per camera below.",
    no_catalog: "The tracker published no protocol catalog.",
    person_tracking: "Person tracking", allow_person: "Allow following people on this camera",
    allow_person_help: "Explicit consent; required by the “people” protocol.",
    person_needs_opt: "The “people” protocol is on but following people is not allowed: the tracker will reject the configuration.",
    targets: "Targets", target: "Target", follow: "Follow", yes: "Yes", no: "No", remove_adj: "Remove adjustment",
    remove_adj_aria: "Remove the adjustment of {l} and go back to the inherited values", adjusted: "adjusted here", inherited: "inherited",
    from_protocol: "from protocol {p}", from_camera_list: "from the camera's own list",
    frigate_missing: "Frigate does not detect this label on this camera; it has no effect.",
    orphan: "Not a target of any active protocol: the tracker will reject this adjustment. Remove it or enable a protocol that includes it.",
    no_targets: "This camera has no targets. Enable a protocol above (for example “pets”).",
    add_target: "Add target/adjustment", add_target_btn: "Add", add_choose: "Choose a label…",
    add_group_other: "From other protocols (enables the protocol)", add_group_frigate: "Detected by Frigate on this camera",
    add_group_known: "Other known labels", add_free_ph: "or another label (free text)",
    add_free_aria: "Label typed by hand", add_help: "Targets you already inherit are listed above: change their values there. Here you add a new one.",
    add_already: "“{l}” is already in the list above: change its values there.",
    add_enable_protocol: "To follow “{l}” the protocol “{p}” will be enabled on this camera. Continue?",
    add_enable_people: " You must also tick “Allow following people”.",
    add_unknown: "“{l}” is in no protocol. The camera's target list will be pinned (no longer inherited from the protocols). Continue?",
    added_protocol: "Protocol “{p}” enabled to follow “{l}”.", added_target: "“{l}” added to the camera's target list.",
    frigate_unknown: "Could not read what Frigate detects (Frigate integration not available); label warnings are not shown.",
    cal_help: "Switches the mode by time without anyone pressing a button. The first active window wins. “To” is exclusive; a range may wrap midnight. No days = every day.",
    cal_manual: "A manual mode change made inside a window wins only until the window closes (unless it is locked). When a window starts, earlier manual changes are forgotten.",
    cal_empty: "This camera has no windows: it always uses its configured mode ({m}).",
    cal_inherited: "Windows inherited from site defaults:", cal_add: "Add window", cal_del: "Remove",
    cal_from: "From", cal_to: "To", cal_days: "Days", cal_dates: "Specific dates (optional, YYYY-MM-DD)",
    cal_note: "Note (optional, just for you)", every_day: "Every day", weekdays: "Mon–Fri", weekend: "Weekend", all: "All",
    cal_next_day: "(ends the next day)", cal_err_same: "“From” and “To” cannot be equal.",
    cal_err_time: "Invalid time (use HH:MM).", cal_err_date: "Invalid date: {v}", cal_on_dates: "on {d}",
    cal_more: "More options",
    day_mon: "Monday", day_tue: "Tuesday", day_wed: "Wednesday", day_thu: "Thursday", day_fri: "Friday", day_sat: "Saturday", day_sun: "Sunday",
    dshort_mon: "Mon", dshort_tue: "Tue", dshort_wed: "Wed", dshort_thu: "Thu", dshort_fri: "Fri", dshort_sat: "Sat", dshort_sun: "Sun",
    search_ph: "Search setting…", search_aria: "Filter settings", only_own: "Only values set at this level",
    set: "Apply", reset: "Remove adjustment", origin_here: "set at this level", origin_from: "inherited: {o}",
    inherits: "removing it goes back to {v} ({o})", o_builtin: "built-in default", o_defaults: "site defaults",
    o_camera: "camera", o_zone: "zone", o_zone_defaults: "zone defaults", o_alert: "alert", o_alert_defaults: "alert defaults",
    o_unset: "unset", use_pose: "Copy the live pose", nothing_selected: "Nothing selected",
    widget_boolean: "yes/no", widget_number: "number", widget_integer: "integer", widget_pose: "two numbers: pan (angle), tilt (elevation)",
    widget_string_list: "comma-separated list", widget_time_list: "HH:MM-HH:MM ranges, comma-separated", widget_json: "JSON",
    widget_select: "option", widget_text: "text",
    err_bool: "use yes or no", err_int: "must be a whole number", err_num: "must be a number", err_pose: "type two numbers: angle, elevation",
    err_range: "bad range: {v} (use HH:MM-HH:MM)", err_json: "invalid JSON: {v}",
    defaults_help: "Values shared by every camera (protocol < site defaults < camera). Highlighted rows are set at site level.",
    camera_help: "Every camera setting: its value, where it comes from and what it falls back to when you remove the adjustment. Highlighted = this camera's own value. Structures (geofence, waypoints, schedules) are validated JSON fields.",
    ptz_title: "Manual control (PTZ)", ptz_nostate: "No state from the tracker for {cam} yet.",
    ptz_unsupported: "This tracker version does not report manual PTZ (update the tracker).",
    ptz_disabled: "Manual moves disabled: {r}", ptz_info: "Mode {m} · state {s} · pose {p} ({src}) · HOME {h}",
    ptz_held: "Automatic tracking held until {t}", ptz_not_held: "No manual hold active",
    ptz_up: "View up", ptz_down: "View down", ptz_left: "View left", ptz_right: "View right",
    ptz_home: "Walk to HOME", ptz_step: "Step", ptz_default_step: "default", ptz_one_cmd: "1 command",
    ptz_stop: "Stop", ptz_resume: "Resume automatic", ptz_goto: "Go to pose", ptz_go: "Go", ptz_wp: "Waypoint",
    ptz_waiting: "{a}: waiting for the tracker…", ptz_ok: "ok", ptz_refused: "refused",
    ptz_help: "Directions are what the image shows. Every move ends with a stop and is clamped to the geofence. After a manual command the tracker waits {h} s (each command extends it) and then resumes its mode; “Resume automatic” ends the wait now.",
    ptz_need_pose: "“Go” needs a pose: angle, elevation", ptz_need_wp: "choose a waypoint", ptz_no_answer: "no answer from the tracker",
    zones_empty: "No zones. A zone raises an alert when an object stays inside an area.",
    zone: "Zone", zone_new_ph: "new zone name", zone_add: "Add zone", delete: "Delete",
    zone_del_confirm: "Delete zone {n}?", tpl: "Template", tpl_new_ph: "new template name", tpl_add: "Add template",
    tpl_del_confirm: "Delete template {n}?", tpls_title: "Zone templates (protocols)", zdefaults: "Values for every zone",
    zone_layers: "Order: zone defaults < template < zone.",
    zone_sum: "Zone “{z}” on {cam}: {alert} when it sees {labels} (score ≥ {s}) for {d} s.",
    zone_sum_alert: "raises “{a}”", zone_sum_noalert: "has no alert", zone_sum_sched: " Schedule: {h}.",
    zone_sum_known: " Recognised people who never fire the alarm: {p}.", zone_sum_welcome: " Welcome: “{w}”.",
    zone_sum_scope: " Exemption: {e}.", zone_sum_off: " (disabled)",
    scope_title: "Exemption scope (exempt_scope)", scope_zone: "zone: while someone recognised is present the whole zone stays quiet; one greeting per zone (a second person may get none).",
    scope_hybrid: "hybrid: the zone stays quiet as with “zone”, but greets every recognised identity once.",
    scope_person: "person: only the recognised person is exempt; a stranger fires the alarm even with someone recognised on screen.",
    scope_person_warn: "“person” is the strictest: backtest it on past events first. When a household member's face is not recognised while another's is, “person” alarms on them; “hybrid” stays quiet.",
    scope_n_zone: "zone", scope_n_hybrid: "hybrid", scope_n_person: "person",
    alerts_empty: "No alerts defined.", alert: "Alert", alert_new_ph: "new alert name", alert_add: "Add alert",
    alert_del_confirm: "Delete alert {n}?", alert_layers: "Alert defaults < alert; “notify” and “clip” merge one level; null opts out. A schedule here also stops the message.",
    al_speakers: "Sounds on", al_nospk: "no speaker", al_sched: "Schedule", al_always: "always",
    al_sched_txt: "from {a} to {b}", al_sched_note: "(outside it there is no sound and no message)", al_msg: "Message",
    al_clip: "Video clip", al_cool: "Gap between alerts", al_on: "yes", al_off: "no", al_defaults: "Values for every alert",
    al_silent_notify: "In silent mode, alerts still send their message (silent_notify)",
    al_speakers_title: "Speaker formats",
    raw_help: "For any setting without a form. [REDACTED] values are secrets: leave them unchanged. “Apply to working copy” only parses; then “Review changes”.",
    raw_apply: "Apply to working copy", raw_applied: "working copy replaced (review before saving)", raw_bad: "invalid JSON: {v}",
    bk_help: "Every save makes a backup. Restoring also backs up the current configuration first.",
    bk_empty: "No backups yet.", bk_when: "Date", bk_file: "File", bk_origin: "Origin", restore: "Restore",
    bk_tracker: "Tracking and zones (tracker.json)", bk_alerts: "Alerts (alerts.json)", bk_panel: "saved from the panel",
    bk_restore_confirm: "Restore the backup of {d} ({f})? The current configuration is backed up first.",
    bk_discard_confirm: "You have unsaved changes that will be lost. Continue?", restored: "Backup restored (rev {rev})",
    restore_failed: "Could not restore",
    j_kind: "Kind", j_alerts: "Alerts", j_decisions: "Tracker decisions", j_cam: "Camera", j_all: "all",
    j_event: "Event", j_any: "any", j_since: "Since", j_limit: "Max rows", j_load: "Load",
    j_empty: "No rows match these filters.", j_hint: "Choose filters and press “Load”. Newest first.",
    j_time: "Time", j_what: "What happened", j_details: "details", j_noanswer: "no answer",
    ev_alert_played: "Alert “{a}” played", ev_alert_notified: "Message of “{a}” sent", ev_alert_clip: "Clip of “{a}” exported",
    ev_alert_silenced: "Alert “{a}” muted (silent mode)", ev_alert_skipped: "Alert “{a}” skipped: {r}",
    ev_silent_on: "Silent mode on", ev_silent_off: "Silent mode off", ev_config_reload: "Configuration reloaded",
    ev_config_write: "Configuration saved {r}", ev_zone_hit: "Zone “{z}”: {l} {s}", ev_manual_ptz: "Manual move “{a}”: {r}",
    ev_manual_step: "Manual motor step", ev_manual_hold_end: "Manual control ended ({r})", ev_mode_set: "Mode changed to {m}",
    ev_mode: "Effective mode: {m}", ev_pause_set: "Pause {v}", ev_home_reached: "Reached HOME", ev_home_step: "Walking to HOME",
    ev_privacy_reached: "Reached the privacy pose", ev_privacy_step: "Walking to the privacy pose",
    ev_patrol_step: "Patrol step", ev_wp_reached: "Reached waypoint {d}", ev_probe: "Pose read",
    ev_executed: "Move {a}", ev_search_episode: "Search finished: {o}", ev_start: "Tracker start",
    ev_decision: "{s}: {r}", ev_alert: "Tracker warning: {a}", ev_recovered: "Back inside the allowed area",
    ev_patrol_interrupted: "Patrol interrupted: {r}", on: "on", off: "off",
    unavail_title: "Config service unavailable.", unavail_body: "The tracker publishes its configuration on {t} once the service runs. Overview, modes and pause work without it.",
    retry: "Retry",
    d_add: "added: {v}", d_remove: "removed (back to the inherited value)", d_change: "{o} → {n}", d_nofollow: "do not follow",
    d_cam_added: "camera added", d_cam_removed: "camera removed", d_defaults: "Site defaults", d_zone: "Zone {n}",
    d_tpl: "Template {n}", d_alert: "Alert {n}", d_adefaults: "Alert defaults", d_zdefaults: "Zone defaults",
    d_overrides: "Target adjustments", d_windows: "Calendar", d_window_n: "window {n}", d_speakers: "Speakers",
    empty_value: "(empty)",
    sb_none: "No changes", review_btn: "Review", save_btn: "Save", discard_btn: "Discard",
    sb_steps: "Step 1: “Review” checks your change with the tracker (nothing is saved yet). Step 2: “Save” applies it.",
    why_nochanges: "No changes: edit something first.", why_review_first: "Press “Review” first: the tracker checks the change before it is saved.",
    why_review_again: "You changed something after the review: press “Review” again.", why_fix_errors: "Fix what is marked in red first ({n}).",
    why_busy: "Wait: an operation is running.", why_ro: "Read-only: the service does not allow saving (config_service.allow_write).",
    why_stale: "Resolve the version notice above first.", why_rejected: "The tracker rejected the change: fix what it says and review again.",
    saving: "Saving…", review_ok2: "Reviewed: the tracker accepts the change. Press “Save” to apply it.",
    info_title: "Informational notes (they do not block saving)", saved_toast: "Saved · backup {b} · applied without a restart",
    saved_deferred: " · {c}: applies when its current move ends", ws_timeout: "The tracker did not answer in {s} s. Check that it is online and try again.",
    reason_label: "Reason for the change (optional; kept in the journal next to the backup)", show_changes: "Show the changes",
    stale_title: "The configuration changed elsewhere (version {rev}).", stale_applied: "Your changes are already in the current version: nothing to save.",
    stale_partial: "Your draft was made on an older version. Re-apply your changes on the new version (then “Review” and “Save”) or discard them.",
    stale_legacy: "Your draft was made on an older version. Against the current version it would change:",
    stale_ok: "OK", stale_rebase: "Re-apply my changes on the new version", stale_discard: "Discard my draft",
    stale_keep: "Use my draft anyway (review it before saving)", auto_reloaded: "The configuration changed elsewhere; the new version was loaded.",
    err_fields: "{n} field(s) have errors: check what is marked in red.", srv_err_at: "The tracker says: {m}",
    cal_lock: "Lock: refuse manual changes while this window is active",
    cal_lock_help: "While this window is active the calendar rules: any manual mode change (Home Assistant, this panel or MQTT) is refused. Pausing the camera still works and a silent window never sounds.",
    cal_locked: "(locked)", ov_locked: "🔒 Locked until {t}", ov_locked_title: "Locked calendar window: the mode cannot be changed by hand until {t}. Pause still works.",
    ov_refused: "Last change refused: {m} ({r})",
    cal_note_help: "A reminder for you (e.g. “cleaning”). It changes nothing.", cal_alldays: "No day selected = applies every day.",
    cal_err_need: "Start or end time missing.",
    zones_intro: "A zone is an area of one camera: when an object (person, dog…) stays there for the set time, an alert fires (sound and/or message).",
    zone_new: "New zone", zone_edit: "Edit", zones_list: "Configured zones",
    zs_if: "if {who} (score ≥ {s}) stays {d} s {where}", zs_sounds: "“{a}” plays", zs_silent: "nothing plays (no alert set)",
    zs_known: "known people: {p}", zs_welcome: " → “{w}”", zs_sched: "only {h}", zs_off: "DISABLED",
    zs_unknown_person: "an unknown person", zs_or: " or ", zs_where_whole: "anywhere in the image",
    zs_where_area: "in the marked area", zs_where_fz: "in the Frigate zone {z}",
    zone_where: "Where it watches", zone_what: "What it detects", zone_howlong: "How long", zone_alertq: "Which alert plays",
    zone_when: "When (schedule)", zone_people: "Recognised people", zone_welcome: "Welcome", zone_scope: "Exemption scope",
    zone_enabled: "Zone enabled", preview_live: "Result:",
    h_labels: "Which Frigate objects fire the zone.", h_min_score: "Minimum Frigate confidence (0–1). Higher = fewer false alarms.",
    h_dwell: "Seconds the object must stay inside before the alert (filters quick crossings).", h_alert: "The alert from the “Alerts” tab that plays / sends a message.",
    h_sched: "Empty = always. HH:MM-HH:MM ranges, comma-separated (e.g. 08:00-22:00).",
    h_people: "Names Frigate recognises (sub_label): they never fire the alarm. Comma-separated.",
    h_welcome: "Alert (greeting) played when a recognised person arrives.",
    wz_title: "New zone — step {i} of {n}", wz_next: "Next", wz_back: "Back", wz_cancel: "Cancel", wz_finish: "Create zone",
    wz_name: "Zone name", wz_name_help: "Short, no spaces: e.g. “counter” or “entrance”.", wz_camera: "Camera",
    wz_labels: "What must it detect?", wz_dwell: "How many seconds inside before the alert?", wz_alert: "Which alert plays?", wz_noalert: "(none for now)",
    wz_sched: "Schedule (optional)", wz_area: "Where?", wz_area_whole: "The whole camera image", wz_area_draw: "A specific area (draw it in the editor once created)",
    wz_created: "Zone “{n}” created in your draft. Adjust what is missing, then “Review” → “Save”.",
    e_name_req: "Type a name.", e_name_dup: "A zone with that name already exists.", e_name_fmt: "Use only letters, digits, _ or -.",
    e_labels: "Choose at least one label.", e_score: "The score must be between 0 and 1.", e_dwell: "The time must be greater than 0.",
    e_label_unknown: "Unknown label: {v} (Frigate does not know it).", e_range: "Invalid range: type min, max (min ≤ max).",
    e_pan_tilt_both: "Give pan and tilt together, or neither (whole image).", e_nocal: "Camera {c} has no calibration: an area needs it (or choose “Whole image”).",
    e_time_list: "Use HH:MM-HH:MM, e.g. 08:00-22:00.", e_camera: "Choose a camera.",
    adv_title: "Advanced options ({n})", adv_help: "Usually no need to touch these. Each shows its value and where it is inherited from.",
    adv_zones: "Advanced options for every zone (templates, shared values, calibration)",
    area_whole: "The whole camera image", area_rect: "A specific area (motor coordinates)",
    area_explain: "On PTZ cameras a zone is stored in motor coordinates (pan/tilt), not pixels: it stays on the same real spot whatever the camera does, and it can be anywhere in the camera's range of movement, not only in the current view.",
    area_draw_help: "Drag on the picture to draw the area. It is converted to pan/tilt with the calibration and the current pose ({p}).",
    area_out: "The zone is outside the camera's current view.", area_goto: "Go to this zone",
    area_goto_help: "Moves the camera (manual control) to the centre of the zone. It only moves when you press.",
    area_nopose: "No pose read from the camera yet: cannot draw on the picture.", area_nosnap: "No camera picture (Frigate entity camera.{c}).",
    pan_l: "Pan (horizontal)", tilt_l: "Tilt (vertical)", range_help: "[min, max] in absolute motor units. E.g. 86, 95.",
    minimap_title: "Map of the range of movement (motor units)",
    mm_legend: "Green: tracking area · red: forbidden · blue: this zone · dashed: current view · dot: current pose",
    fz_label: "Only inside these Frigate zones (optional)", fz_help: "Zones drawn in Frigate (useful on fixed cameras). Empty = whole image.",
    fz_avail: "Frigate zones on this camera: {l}", widget_range: "[min, max] in motor units (e.g. 86, 95)",
    act_home: "Returning to HOME", act_left: "Moving left", act_right: "Moving right", act_up: "Moving up", act_down: "Moving down",
    act_goto: "Going to the pose", act_waypoint: "Going to the waypoint", act_stop: "Stopping", act_resume: "Resuming automatic mode",
    ptz_run: "{a}… step {i}{n}{eta}", ptz_run_eta: " (~{s} s)", ptz_run_wait: "{a}: waiting for the previous move to stop…",
    ptz_busy_note: "A move is running: any button replaces it; “Stop” cancels it.",
    ptz_replaced: "The camera was still moving; your command replaced the previous one.", ptz_done: "Done", ptz_fail: "Could not",
    ptz_timeout: "The tracker did not answer in {s} s.", ptz_sent: "{a}: command sent…",
  },
};
// ---- texts of the JSON guidance and the alert editors (steps, speakers, notify, clip, names)
Object.assign(I18N.es, {
  "g_e_num": "{f}: debe ser un número.",
  "g_e_range": "{f}: usa un valor entre {min} y {max}{u}.",
  "g_e_sign": "{f}: solo puede ser 1 o -1.",
  "g_e_str": "{f}: debe ser texto.",
  "g_e_unknown": "«{k}» no es una clave válida aquí. Permitidas: {list}.",
  "g_e_req": "{f}: es obligatorio.",
  "g_e_obj": "debe ser un objeto { … }.",
  "g_e_obj_null": "debe ser un objeto { … } o null.",
  "g_e_list": "debe ser una lista [ … ].",
  "g_e_strlist": "{f}: debe ser una lista de textos.",
  "g_e_nonneg": "{f}: debe ser un número mayor o igual a 0.",
  "g_e_type": "debe ser {want}, pero es {got}.",
  "st_e_type": "el tipo de paso debe ser uno de: {list}.",
  "st_e_text": "text: escribe lo que debe decir la voz (no puede estar vacío).",
  "st_e_brace": "Llaves mal cerradas. Solo {name} se sustituye; para escribir una llave literal usa {{ o }}.",
  "st_w_placeholder": "Aviso: {v} no tiene valor y se leerá vacío; solo {name} existe.",
  "st_w_anon_name": "Aviso: text_anon se usa cuando NO hay nombre; {name} saldría vacío.",
  "st_e_notes": "notes: escribe al menos una nota con formato frecuencia:segundos (p. ej. 880:0.2, 0:0.1).",
  "st_e_notes_item": "nota {i}: debe ser [frecuencia, segundos].",
  "st_e_notes_range": "nota {i}: frecuencia 0–8000 Hz (0 = silencio) y duración 0.02–5 s.",
  "st_e_notes_fmt": "Nota no válida: «{v}». Usa frecuencia:segundos separadas por comas (p. ej. 880:0.2, 0:0.1).",
  "al_e_steps_req": "steps: una alerta con bocinas necesita sus pasos (aunque sea una lista vacía).",
  "al_e_speaker": "la bocina «{c}» no está definida en «Formato de cada bocina»: agrégala allí o quítala de la alerta.",
  "ex_tts_text": "Hola {name}, bienvenido.",
  "ex_tts_anon": "Hola, bienvenido.",
  "sum_beeps_1": "1 pitido ({f} Hz)",
  "sum_beeps_n": "{n} pitidos ({f} Hz)",
  "sum_siren": "sirena {lo}–{hi} Hz durante {s} s",
  "sum_tone": "tono de {f} Hz durante {s} s",
  "sum_melody": "melodía de {n} notas",
  "sum_pause": "pausa de {s} s",
  "sum_tts": "dice «{t}»",
  "sum_then": ", luego ",
  "sum_none": "Sin pasos: la alerta no hará ruido.",
  "sum_label": "Resumen",
  "stype_beeps": "Pitidos",
  "stdesc_beeps": "Pitidos repetidos a una frecuencia fija.",
  "stype_siren": "Sirena",
  "stdesc_siren": "Sonido que sube y baja entre dos frecuencias.",
  "stype_tone": "Tono",
  "stdesc_tone": "Un tono continuo.",
  "stype_melody": "Melodía",
  "stdesc_melody": "Notas cortas tipo campana (0 Hz = silencio).",
  "stype_pause": "Pausa",
  "stdesc_pause": "Silencio entre dos pasos.",
  "stype_tts": "Voz",
  "stdesc_tts": "Dice un texto con la voz local (TTS).",
  "kl_freq": "Frecuencia",
  "kd_freq": "Tono en hertz (grave ≈ 200, agudo ≈ 2000). Por defecto 1200 en pitidos, 440 en tono.",
  "kl_on": "Pitido suena",
  "kd_on": "Segundos que suena cada pitido. Por defecto 0.15.",
  "kl_off": "Silencio entre pitidos",
  "kd_off": "Segundos de silencio entre pitidos. Por defecto 0.15.",
  "kl_seconds": "Duración",
  "kd_seconds": "Duración total del paso en segundos. Por defecto 1.",
  "kl_low": "Frecuencia baja",
  "kd_low": "Frecuencia más grave de la sirena (Hz). Por defecto 600.",
  "kl_high": "Frecuencia alta",
  "kd_high": "Frecuencia más aguda de la sirena (Hz). Por defecto 1000.",
  "kl_period": "Ciclo de la sirena",
  "kd_period": "Segundos que tarda en subir y bajar una vez. Por defecto 1.4.",
  "kl_level": "Volumen del paso",
  "kd_level": "De 0 (mudo) a 1 (máximo). Por defecto 0.7 (sonidos) y 1 (voz).",
  "kl_decay": "Caída de cada nota",
  "kd_decay": "Qué tan rápido se apaga cada nota: más alto = más seco. Por defecto 4.",
  "kl_notes": "Notas",
  "kd_notes": "Lista de frecuencia:segundos separadas por comas. Frecuencia 0 = silencio. Ej.: 880:0.2, 0:0.1, 1175:0.4.",
  "kl_text": "Texto que dice la voz",
  "kd_text": "Frase en texto normal. Escribe {name} donde debe ir el nombre de la persona reconocida (ver «Nombres»). Para una llave literal usa {{ y }}.",
  "kl_text_anon": "Texto si no hay nombre (opcional)",
  "kd_text_anon": "Se usa en lugar de «Texto» cuando no hay una persona reconocida con nombre, así {name} no sale vacío. Sin este campo se usa «Texto» y {name} se lee vacío.",
  "kl_notify_to": "Enviar a (notificadores)",
  "kd_notify_to": "Nombres de los notificadores (definidos en «notifiers» de alerts.json), separados por comas. Sin ninguno no se envía nada.",
  "kl_notify_min_gap_s": "Espera entre mensajes (s)",
  "kd_notify_min_gap_s": "Un mensaje por objeto cada tanto tiempo. Por defecto 120.",
  "kl_notify_title": "Título del mensaje",
  "kd_notify_title": "Texto en negrita al inicio del mensaje. Vacío = el nombre de la alerta.",
  "kl_notify_unknown_label": "Texto si no se conoce a la persona",
  "kd_notify_unknown_label": "Se muestra como identidad cuando Frigate no reconoce a nadie. Vacío = «unknown».",
  "kl_notify_retries": "Intentos de buscar la foto",
  "kd_notify_retries": "Veces que se pregunta a Frigate por la foto del evento (puede tardar). Por defecto 5.",
  "kl_notify_retry_s": "Espera entre intentos (s)",
  "kd_notify_retry_s": "Segundos entre intentos de buscar la foto. Por defecto 2.",
  "kl_pre_s": "Segundos antes de la alarma",
  "kd_pre_s": "Cuánto video previo incluye el clip. Por defecto 10.",
  "kl_post_s": "Segundos después de la alarma",
  "kd_post_s": "Cuánto video posterior incluye el clip. Por defecto 10.",
  "kl_delay_s": "Espera extra antes de exportar (s)",
  "kd_delay_s": "Frigate necesita tiempo para guardar los segmentos. Por defecto 60.",
  "kl_clip_retries": "Intentos de exportar",
  "kd_clip_retries": "Veces que se pide la exportación a Frigate si falla. Por defecto 3.",
  "kl_clip_retry_s": "Espera entre intentos (s)",
  "kd_clip_retry_s": "Segundos entre intentos de exportar. Por defecto 30.",
  "kl_sp_codec": "Códec de audio",
  "kd_sp_codec": "Formato que go2rtc envía a la bocina: opus (típico) o pcma (Xiaomi MISS). Por defecto opus.",
  "kl_sp_rate": "Frecuencia de muestreo real (Hz)",
  "kd_sp_rate": "A cuántas muestras por segundo reproduce realmente la bocina (48000 opus, 16000 Xiaomi). Por defecto 16000.",
  "kl_sp_header_rate": "Frecuencia anunciada en el archivo (Hz, opcional)",
  "kd_sp_header_rate": "Solo para engañar a go2rtc cuando la cámara anuncia otra frecuencia (Xiaomi MISS: 8000). Vacío = igual a la real.",
  "kl_sp_input": "Plantilla de entrada de go2rtc (opcional)",
  "kd_sp_input": "Nombre de una plantilla ffmpeg definida en go2rtc.yaml (p. ej. speaker2x). Vacío = file.",
  "kl_cal_pan_units_per_frame": "Unidades de paneo por imagen",
  "kd_cal_pan_units_per_frame": "Cuántas unidades del motor de paneo abarca la imagen completa (obligatorio, mayor que 0). Se mide con tools/ptz_panorama.py.",
  "kl_cal_tilt_units_per_frame": "Unidades de inclinación por imagen",
  "kd_cal_tilt_units_per_frame": "Cuántas unidades del motor de inclinación abarca la imagen completa (obligatorio, mayor que 0).",
  "kl_cal_pan_sign": "Sentido del paneo",
  "kd_cal_pan_sign": "-1 si el contenido se desplaza a la derecha cuando el paneo crece; 1 en el caso contrario. Por defecto -1.",
  "kl_cal_tilt_sign": "Sentido de la inclinación",
  "kd_cal_tilt_sign": "1 o -1, igual que el paneo. Por defecto 1.",
  "ed_steps_title": "Pasos (sonidos y voz)",
  "ed_steps_help": "La alerta ejecuta los pasos en orden, de arriba abajo. Agrega, reordena o quita pasos; no necesitas escribir JSON.",
  "st_add": "Agregar paso",
  "st_pick_aria": "Tipo de paso nuevo",
  "st_up": "Subir",
  "st_down": "Bajar",
  "st_del": "Quitar paso",
  "st_first": "Ya es el primer paso: no se puede subir más.",
  "st_last": "Ya es el último paso: no se puede bajar más.",
  "st_example": "Insertar ejemplo",
  "st_example_tip": "Agrega al final tres pasos de ejemplo (pitidos, pausa, voz).",
  "st_clear": "Restaurar valor por defecto",
  "st_clear_tip": "Quita todos los pasos (el valor por defecto es una lista vacía).",
  "st_clear_off": "No hay pasos que quitar.",
  "st_clear_confirm": "¿Quitar todos los pasos de la alerta {n}?",
  "st_over": "Los pasos suman unos {used} s sin contar la voz, pero el límite es {cap} s (max_seconds − lead_s − tail_s): el final se recortará.",
  "st_budget": "Sin contar la voz: unos {used} s de {cap} s disponibles.",
  "st_no_default": "Sin valor",
  "g_title": "Formato y valores permitidos",
  "g_keys": "Claves permitidas",
  "g_key": "Clave",
  "g_type": "Tipo",
  "g_default": "Por defecto",
  "g_desc": "Significado",
  "g_example": "Ejemplo",
  "g_insert": "Insertar ejemplo",
  "g_restore": "Restaurar valor por defecto",
  "g_then_set": "Después de editar pulsa «{b}» para llevarlo a la copia de trabajo.",
  "g_valid": "Formato válido.",
  "g_empty_ok": "Vacío = sin valor (hereda).",
  "g_range": "{min} a {max}",
  "g_required": "obligatorio",
  "g_kind_object": "objeto { }",
  "g_kind_list": "lista [ ]",
  "g_kind_string": "texto",
  "g_kind_number": "número",
  "g_kind_boolean": "sí/no",
  "g_kind_null": "vacío",
  "g_kind_any": "libre",
  "t_number": "número",
  "t_integer": "entero",
  "t_text": "texto",
  "t_list": "lista separada por comas",
  "t_notes": "frecuencia:segundos, …",
  "t_sign": "1 o -1",
  "g_generic_desc": "Sin descripción en el esquema; el formato es el del valor actual.",
  "g_remove_hint": "Para quitar el ajuste y volver al valor heredado usa «Volver al heredado».",
  "g_inherit_btn": "Volver al heredado",
  "sp_tip_ed": "Cada cámara con bocina necesita su formato: cómo se envía el audio a esa bocina (ver docs/speaker.md).",
  "sp_none": "Aún no hay bocinas definidas. Agrega una para poder usarla en las alertas.",
  "sp_add": "Agregar bocina",
  "sp_new_ph": "cámara (p. ej. cam1)",
  "sp_new_aria": "Nombre de la cámara de la bocina nueva",
  "sp_preset_aria": "Formato inicial",
  "sp_preset_opus_48k": "Opus 48 kHz (típico)",
  "sp_preset_pcma_16k": "Xiaomi MISS 16 kHz (rate 16000, header 8000)",
  "sp_del": "Quitar bocina",
  "sp_in_use": "No se puede quitar: la usan las alertas {l}. Quítala primero de esas alertas.",
  "sp_used_by": "Usada por: {l}",
  "sp_unused": "No la usa ninguna alerta.",
  "sp_need_name": "Escribe primero el nombre de la cámara de la bocina.",
  "sp_dup": "La bocina «{c}» ya existe.",
  "sp_unknown_cam": "«{c}» no es una cámara del tracker; revisa el nombre (debe coincidir con la clave que usan las alertas).",
  "sp_added": "Bocina «{c}» agregada (revisa su formato).",
  "sp_speakers_field_hint": "Bocinas disponibles: {l}. Una bocina nueva se agrega en «Formato de cada bocina».",
  "sp_speakers_none": "ninguna",
  "al_speakers_help": "Agrega o quita una bocina aquí; cada alerta elige cuáles usa en su campo «Suena en».",
  "ob_notify_title": "Mensaje con foto (notify)",
  "ob_clip_title": "Clip de video (clip)",
  "ob_notify_help": "Manda la foto del evento y quién es a los notificadores elegidos.",
  "ob_clip_help": "Pide a Frigate un clip de video alrededor de la alarma.",
  "ob_inherit": "Heredar de «Valores de todas las alertas»",
  "ob_off": "Desactivado para esta alerta",
  "ob_custom": "Ajustar aquí",
  "ob_none": "Desactivado",
  "ob_mode_aria": "Modo de {n}",
  "ob_blank_inherits": "Un campo vacío usa el valor heredado o el de fábrica (se muestra como sugerencia gris).",
  "ob_no_to": "Aviso: sin «Enviar a» no se manda ningún mensaje.",
  "ob_notifiers": "Notificadores definidos: {l}",
  "ob_no_notifiers": "No hay notificadores definidos en alerts.json (clave «notifiers», en JSON avanzado).",
  "ob_extra": "Otras claves guardadas que este formulario no edita: {l}",
  "nm_title": "Nombres para saludar",
  "nm_help": "Qué nombre dice la voz en lugar de {name}. Izquierda: la identidad registrada en Frigate (en minúsculas); derecha: cómo debe sonar. Si falta, se usa la identidad con la primera letra en mayúscula.",
  "nm_key": "Identidad (Frigate)",
  "nm_val": "Nombre que se dice",
  "nm_add": "Agregar nombre",
  "nm_del": "Quitar nombre (vuelve a la identidad)",
  "nm_need": "Escribe la identidad y el nombre que se dice.",
  "nm_dup": "Ya hay un nombre para «{k}».",
  "nm_empty": "Sin nombres: se dice la identidad con mayúscula inicial.",
  "nm_example": "Insertar ejemplo",
  "al_keys_help": "Cada ajuste vacío hereda de «Valores de todas las alertas» o del valor de fábrica.",
  "guide_hint_json": "Este campo es JSON: abre «Formato y valores permitidos» para ver las claves, un ejemplo y qué hace cada una.",
  "g_schema_type": "Tipo esperado: {t}",
  "raw_guide_title": "Qué claves existen en cada archivo",
  "raw_guide_help": "Se valida mientras escribes: aquí aparecen errores de JSON, claves que el tracker no conoce y valores fuera de rango, con la clave exacta. Los secretos se ven como [REDACTED]: déjalos igual.",
  "raw_ok": "JSON válido; no se encontró nada raro.",
  "raw_note": "Aviso en {w}: {m}",
  "raw_err": "Error en {w}: {m}",
  "calibration": "Calibración por cámara (zone_alerts.calibration)",
  "calz_help": "Para dibujar un área en una cámara hay que decir cuántas unidades del motor abarca su imagen. Es un objeto por cámara.",
  "area_nocal": "No se puede dibujar el área de la cámara {c} porque no tiene calibración (cuántas unidades del motor abarca su imagen). Qué hacer: mide la calibración (barrido con tools/ptz_sweep.py y tools/ptz_panorama.py, docs/zone-alerts.md §1) y escríbela en «Calibración por cámara». Mientras tanto elige «Toda la imagen» o escribe el rango a mano.",
  "cal_goto": "Ir a «Calibración por cámara»",
  "wz_ar_why": "No disponible: la cámara no tiene calibración (ver explicación abajo).",
  "st_n": "paso {i}",
  "ex_title": "Alerta",
  "ex_unknown": "desconocido",
  "sp_no_free": "Todas las cámaras del tracker ya tienen bocina.",
  "rk_help": "Claves de primer nivel",
  "rk_alerts_topics": "Tópicos MQTT donde escucha el reproductor de alertas.",
  "rk_alerts_state_topics": "Tópicos de estado del tracker (para el modo silencioso).",
  "rk_alerts_silent_notify": "true/false: en modo silencioso se manda el mensaje aunque no suene.",
  "rk_alerts_alert_defaults": "Valores de todas las alertas (notify y clip se combinan; null desactiva).",
  "rk_alerts_go2rtc": "URL de la API de go2rtc que envía el audio a las bocinas.",
  "rk_alerts_journal": "Archivo donde se anota cada alerta (ruta dentro del contenedor).",
  "rk_alerts_http": "Servidor local {bind, port} desde el que go2rtc descarga los audios.",
  "rk_alerts_tts": "Voz local: {wyoming: \"host:puerto\", voice} o {http: url, voice, rate}.",
  "rk_alerts_notifiers": "Notificadores con nombre; los secretos van solo como NOMBRES de variables de entorno.",
  "rk_alerts_speakers": "Formato de audio de la bocina de cada cámara (se edita en la pestaña Alertas).",
  "rk_alerts_alerts": "Las alertas: bocinas, pasos, horario, mensaje, clip (pestaña Alertas).",
  "rk_tracker_cameras": "Lista de cámaras; cada una con su «name» igual al de Frigate.",
  "rk_tracker_defaults": "Valores de todas las cámaras (pestaña Valores del sitio).",
  "rk_tracker_zone_alerts": "Zonas, plantillas, valores de zona y calibración por cámara.",
  "rk_tracker_topic_prefix": "Prefijo MQTT de este servicio (cambiarlo requiere reiniciar).",
  "rk_tracker_tracker_topic_prefix": "Alias antiguo de topic_prefix.",
  "rk_tracker_frigate_topic_prefix": "Prefijo MQTT de Frigate (cambiarlo requiere reiniciar).",
  "rk_tracker_profiles_dir": "Carpeta extra con protocolos (perfiles) JSON.",
  "rk_tracker_map_dir": "Carpeta del mapa PTZ (para geofence from_map).",
  "rk_tracker_watchdog": "Bloque del vigilante de streams.",
  "rk_tracker_site": "Notas libres del sitio.",
  "rk_tracker_config_service": "Interruptores del servicio de configuración (solo se cambian en el host)."
});
Object.assign(I18N.en, {
  "g_e_num": "{f}: must be a number.",
  "g_e_range": "{f}: use a value between {min} and {max}{u}.",
  "g_e_sign": "{f}: can only be 1 or -1.",
  "g_e_str": "{f}: must be text.",
  "g_e_unknown": "“{k}” is not a valid key here. Allowed: {list}.",
  "g_e_req": "{f}: is required.",
  "g_e_obj": "must be an object { … }.",
  "g_e_obj_null": "must be an object { … } or null.",
  "g_e_list": "must be a list [ … ].",
  "g_e_strlist": "{f}: must be a list of text values.",
  "g_e_nonneg": "{f}: must be a number ≥ 0.",
  "g_e_type": "must be {want}, but it is {got}.",
  "st_e_type": "the step type must be one of: {list}.",
  "st_e_text": "text: write what the voice should say (cannot be empty).",
  "st_e_brace": "Unbalanced braces. Only {name} is replaced; to write a literal brace use {{ or }}.",
  "st_w_placeholder": "Notice: {v} has no value and will be read as empty; only {name} exists.",
  "st_w_anon_name": "Notice: text_anon is used when there is NO name; {name} would be empty.",
  "st_e_notes": "notes: write at least one note as frequency:seconds (e.g. 880:0.2, 0:0.1).",
  "st_e_notes_item": "note {i}: must be [frequency, seconds].",
  "st_e_notes_range": "note {i}: frequency 0–8000 Hz (0 = rest) and length 0.02–5 s.",
  "st_e_notes_fmt": "Invalid note: “{v}”. Use frequency:seconds separated by commas (e.g. 880:0.2, 0:0.1).",
  "al_e_steps_req": "steps: an alert with speakers needs its steps (even an empty list).",
  "al_e_speaker": "speaker “{c}” is not defined under “Speaker formats”: add it there or remove it from the alert.",
  "ex_tts_text": "Hello {name}, welcome.",
  "ex_tts_anon": "Hello, welcome.",
  "sum_beeps_1": "1 beep ({f} Hz)",
  "sum_beeps_n": "{n} beeps ({f} Hz)",
  "sum_siren": "siren {lo}–{hi} Hz for {s} s",
  "sum_tone": "{f} Hz tone for {s} s",
  "sum_melody": "melody of {n} notes",
  "sum_pause": "pause of {s} s",
  "sum_tts": "says “{t}”",
  "sum_then": ", then ",
  "sum_none": "No steps: the alert will make no sound.",
  "sum_label": "Summary",
  "stype_beeps": "Beeps",
  "stdesc_beeps": "Repeated beeps at a fixed pitch.",
  "stype_siren": "Siren",
  "stdesc_siren": "Sound sweeping up and down between two pitches.",
  "stype_tone": "Tone",
  "stdesc_tone": "One continuous tone.",
  "stype_melody": "Melody",
  "stdesc_melody": "Short bell-like notes (0 Hz = rest).",
  "stype_pause": "Pause",
  "stdesc_pause": "Silence between two steps.",
  "stype_tts": "Voice",
  "stdesc_tts": "Says a text with the local voice (TTS).",
  "kl_freq": "Pitch",
  "kd_freq": "Pitch in hertz (low ≈ 200, high ≈ 2000). Default 1200 for beeps, 440 for a tone.",
  "kl_on": "Beep on",
  "kd_on": "Seconds each beep sounds. Default 0.15.",
  "kl_off": "Gap between beeps",
  "kd_off": "Seconds of silence between beeps. Default 0.15.",
  "kl_seconds": "Length",
  "kd_seconds": "Total length of the step in seconds. Default 1.",
  "kl_low": "Low pitch",
  "kd_low": "Lowest pitch of the siren (Hz). Default 600.",
  "kl_high": "High pitch",
  "kd_high": "Highest pitch of the siren (Hz). Default 1000.",
  "kl_period": "Siren cycle",
  "kd_period": "Seconds for one up-and-down sweep. Default 1.4.",
  "kl_level": "Step volume",
  "kd_level": "From 0 (mute) to 1 (full). Default 0.7 (sounds) and 1 (voice).",
  "kl_decay": "Note decay",
  "kd_decay": "How fast each note fades: higher = drier. Default 4.",
  "kl_notes": "Notes",
  "kd_notes": "List of frequency:seconds separated by commas. Frequency 0 = rest. E.g.: 880:0.2, 0:0.1, 1175:0.4.",
  "kl_text": "Text the voice says",
  "kd_text": "Plain sentence. Write {name} where the recognised person's name goes (see “Names”). For a literal brace use {{ and }}.",
  "kl_text_anon": "Text when there is no name (optional)",
  "kd_text_anon": "Used instead of “Text” when no named person was recognised, so {name} is not read empty. Without it “Text” is used and {name} reads empty.",
  "kl_notify_to": "Send to (notifiers)",
  "kd_notify_to": "Names of the notifiers (defined under “notifiers” in alerts.json), comma-separated. With none, nothing is sent.",
  "kl_notify_min_gap_s": "Gap between messages (s)",
  "kd_notify_min_gap_s": "One message per object per this many seconds. Default 120.",
  "kl_notify_title": "Message title",
  "kd_notify_title": "Bold text at the top of the message. Empty = the alert name.",
  "kl_notify_unknown_label": "Text when the person is unknown",
  "kd_notify_unknown_label": "Shown as the identity when Frigate recognises nobody. Empty = “unknown”.",
  "kl_notify_retries": "Snapshot attempts",
  "kd_notify_retries": "Times Frigate is asked for the event snapshot (it can lag). Default 5.",
  "kl_notify_retry_s": "Wait between attempts (s)",
  "kd_notify_retry_s": "Seconds between snapshot attempts. Default 2.",
  "kl_pre_s": "Seconds before the alarm",
  "kd_pre_s": "How much video before the alarm the clip includes. Default 10.",
  "kl_post_s": "Seconds after the alarm",
  "kd_post_s": "How much video after the alarm the clip includes. Default 10.",
  "kl_delay_s": "Extra wait before export (s)",
  "kd_delay_s": "Frigate needs time to write the recording segments. Default 60.",
  "kl_clip_retries": "Export attempts",
  "kd_clip_retries": "Times the export is requested from Frigate if it fails. Default 3.",
  "kl_clip_retry_s": "Wait between attempts (s)",
  "kd_clip_retry_s": "Seconds between export attempts. Default 30.",
  "kl_sp_codec": "Audio codec",
  "kd_sp_codec": "Format go2rtc sends to the speaker: opus (typical) or pcma (Xiaomi MISS). Default opus.",
  "kl_sp_rate": "Real sample rate (Hz)",
  "kd_sp_rate": "Samples per second the speaker really plays at (48000 opus, 16000 Xiaomi). Default 16000.",
  "kl_sp_header_rate": "Rate written in the file (Hz, optional)",
  "kd_sp_header_rate": "Only to fool go2rtc when the camera announces another rate (Xiaomi MISS: 8000). Empty = same as the real one.",
  "kl_sp_input": "go2rtc input template (optional)",
  "kd_sp_input": "Name of an ffmpeg template defined in go2rtc.yaml (e.g. speaker2x). Empty = file.",
  "kl_cal_pan_units_per_frame": "Pan units per frame",
  "kd_cal_pan_units_per_frame": "How many pan motor units the whole image spans (required, > 0). Measure it with tools/ptz_panorama.py.",
  "kl_cal_tilt_units_per_frame": "Tilt units per frame",
  "kd_cal_tilt_units_per_frame": "How many tilt motor units the whole image spans (required, > 0).",
  "kl_cal_pan_sign": "Pan direction",
  "kd_cal_pan_sign": "-1 if the content moves right as pan grows; 1 otherwise. Default -1.",
  "kl_cal_tilt_sign": "Tilt direction",
  "kd_cal_tilt_sign": "1 or -1, like pan. Default 1.",
  "ed_steps_title": "Steps (sounds and voice)",
  "ed_steps_help": "The alert runs the steps in order, top to bottom. Add, reorder or remove steps; you do not need to write JSON.",
  "st_add": "Add step",
  "st_pick_aria": "New step type",
  "st_up": "Move up",
  "st_down": "Move down",
  "st_del": "Remove step",
  "st_first": "Already the first step: cannot move up.",
  "st_last": "Already the last step: cannot move down.",
  "st_example": "Insert example",
  "st_example_tip": "Appends three example steps (beeps, pause, voice).",
  "st_clear": "Restore default",
  "st_clear_tip": "Removes every step (the default is an empty list).",
  "st_clear_off": "There are no steps to remove.",
  "st_clear_confirm": "Remove every step of alert {n}?",
  "st_over": "Steps add up to about {used} s without the voice, but the limit is {cap} s (max_seconds − lead_s − tail_s): the end will be cut.",
  "st_budget": "Not counting the voice: about {used} s of {cap} s available.",
  "st_no_default": "No value",
  "g_title": "Format and allowed values",
  "g_keys": "Allowed keys",
  "g_key": "Key",
  "g_type": "Type",
  "g_default": "Default",
  "g_desc": "Meaning",
  "g_example": "Example",
  "g_insert": "Insert example",
  "g_restore": "Restore default",
  "g_then_set": "After editing press “{b}” to move it to the working copy.",
  "g_valid": "Valid format.",
  "g_empty_ok": "Empty = no value (inherits).",
  "g_range": "{min} to {max}",
  "g_required": "required",
  "g_kind_object": "object { }",
  "g_kind_list": "list [ ]",
  "g_kind_string": "text",
  "g_kind_number": "number",
  "g_kind_boolean": "yes/no",
  "g_kind_null": "empty",
  "g_kind_any": "free",
  "t_number": "number",
  "t_integer": "integer",
  "t_text": "text",
  "t_list": "comma-separated list",
  "t_notes": "frequency:seconds, …",
  "t_sign": "1 or -1",
  "g_generic_desc": "No description in the schema; the format is that of the current value.",
  "g_remove_hint": "To remove the adjustment and go back to the inherited value use “Back to inherited”.",
  "g_inherit_btn": "Back to inherited",
  "sp_tip_ed": "Every camera with a speaker needs its format: how the audio is sent to that speaker (see docs/speaker.md).",
  "sp_none": "No speakers defined yet. Add one to use it in alerts.",
  "sp_add": "Add speaker",
  "sp_new_ph": "camera (e.g. cam1)",
  "sp_new_aria": "Camera name of the new speaker",
  "sp_preset_aria": "Starting format",
  "sp_preset_opus_48k": "Opus 48 kHz (typical)",
  "sp_preset_pcma_16k": "Xiaomi MISS 16 kHz (rate 16000, header 8000)",
  "sp_del": "Remove speaker",
  "sp_in_use": "Cannot remove: used by alerts {l}. Remove it from those alerts first.",
  "sp_used_by": "Used by: {l}",
  "sp_unused": "No alert uses it.",
  "sp_need_name": "Type the camera name of the speaker first.",
  "sp_dup": "Speaker “{c}” already exists.",
  "sp_unknown_cam": "“{c}” is not a tracker camera; check the name (it must match the key alerts use).",
  "sp_added": "Speaker “{c}” added (check its format).",
  "sp_speakers_field_hint": "Available speakers: {l}. Add a new speaker under “Speaker formats”.",
  "sp_speakers_none": "none",
  "al_speakers_help": "Add or remove a speaker here; each alert picks which ones it uses in its “Plays on” field.",
  "ob_notify_title": "Message with photo (notify)",
  "ob_clip_title": "Video clip (clip)",
  "ob_notify_help": "Sends the event photo and who it is to the chosen notifiers.",
  "ob_clip_help": "Asks Frigate for a video clip around the alarm.",
  "ob_inherit": "Inherit from “Values for all alerts”",
  "ob_off": "Off for this alert",
  "ob_custom": "Adjust here",
  "ob_none": "Off",
  "ob_mode_aria": "Mode of {n}",
  "ob_blank_inherits": "An empty field uses the inherited or factory value (shown as grey hint).",
  "ob_no_to": "Notice: without “Send to” no message is sent.",
  "ob_notifiers": "Defined notifiers: {l}",
  "ob_no_notifiers": "No notifiers defined in alerts.json (key “notifiers”, in Advanced JSON).",
  "ob_extra": "Other stored keys this form does not edit: {l}",
  "nm_title": "Names to greet",
  "nm_help": "Which name the voice says in place of {name}. Left: the identity registered in Frigate (lowercase); right: how it should sound. If missing, the identity with a capital first letter is used.",
  "nm_key": "Identity (Frigate)",
  "nm_val": "Name spoken",
  "nm_add": "Add name",
  "nm_del": "Remove name (back to the identity)",
  "nm_need": "Type the identity and the name to speak.",
  "nm_dup": "There is already a name for “{k}”.",
  "nm_empty": "No names: the identity is spoken with a capital first letter.",
  "nm_example": "Insert example",
  "al_keys_help": "Every empty setting inherits from “Values for all alerts” or the factory value.",
  "guide_hint_json": "This field is JSON: open “Format and allowed values” to see the keys, an example and what each one does.",
  "g_schema_type": "Expected type: {t}",
  "raw_guide_title": "Which keys each file has",
  "raw_guide_help": "It is validated as you type: JSON errors, keys the tracker does not know and out-of-range values appear here with the exact key. Secrets show as [REDACTED]: leave them as they are.",
  "raw_ok": "Valid JSON; nothing unusual found.",
  "raw_note": "Notice in {w}: {m}",
  "raw_err": "Error in {w}: {m}",
  "calibration": "Calibration per camera (zone_alerts.calibration)",
  "calz_help": "To draw an area on a camera we need to know how many motor units its image spans. One object per camera.",
  "area_nocal": "The area of camera {c} cannot be drawn because it has no calibration (how many motor units its image spans). What to do: measure it (sweep with tools/ptz_sweep.py and tools/ptz_panorama.py, docs/zone-alerts.md §1) and enter it under “Calibration per camera”. Meanwhile choose “Whole image” or type the range by hand.",
  "cal_goto": "Go to “Calibration per camera”",
  "wz_ar_why": "Unavailable: the camera has no calibration (see the explanation below).",
  "st_n": "step {i}",
  "ex_title": "Alert",
  "ex_unknown": "unknown",
  "sp_no_free": "Every tracker camera already has a speaker.",
  "rk_help": "Top-level keys",
  "rk_alerts_topics": "MQTT topics the alert player listens on.",
  "rk_alerts_state_topics": "Tracker state topics (for silent mode).",
  "rk_alerts_silent_notify": "true/false: in silent mode the message is still sent.",
  "rk_alerts_alert_defaults": "Values under every alert (notify and clip merge; null opts out).",
  "rk_alerts_go2rtc": "go2rtc API URL that sends audio to the speakers.",
  "rk_alerts_journal": "File where every alert is logged (path inside the container).",
  "rk_alerts_http": "Local server {bind, port} go2rtc downloads the audio from.",
  "rk_alerts_tts": "Local voice: {wyoming: \"host:port\", voice} or {http: url, voice, rate}.",
  "rk_alerts_notifiers": "Named notifiers; secrets only as environment variable NAMES.",
  "rk_alerts_speakers": "Audio format of each camera's speaker (edited in the Alerts tab).",
  "rk_alerts_alerts": "The alerts: speakers, steps, schedule, message, clip (Alerts tab).",
  "rk_tracker_cameras": "List of cameras; each with its “name” equal to Frigate's.",
  "rk_tracker_defaults": "Values under every camera (Site defaults tab).",
  "rk_tracker_zone_alerts": "Zones, templates, zone defaults and per-camera calibration.",
  "rk_tracker_topic_prefix": "MQTT prefix of this service (changing it needs a restart).",
  "rk_tracker_tracker_topic_prefix": "Legacy alias of topic_prefix.",
  "rk_tracker_frigate_topic_prefix": "Frigate's MQTT prefix (changing it needs a restart).",
  "rk_tracker_profiles_dir": "Extra folder with protocol (profile) JSON files.",
  "rk_tracker_map_dir": "PTZ map folder (for geofence from_map).",
  "rk_tracker_watchdog": "Stream watchdog block.",
  "rk_tracker_site": "Free-form site notes.",
  "rk_tracker_config_service": "Config service switches (changed on the host only)."
});


const H_I18N = {
  es: {
    tab_history: "Historial", tab_journal: "Bitácora técnica", tab_alerts: "Configurar alertas",
    h_title: "Historial de alertas", h_sub: "Qué detectaron tus cámaras, quién era y el video.",
    h_updated: "Actualizado hace {s} s", h_refresh: "Actualizar ahora", h_loading: "Cargando alertas…",
    h_slow: "Sigue cargando… Esto puede tardar unos segundos la primera vez.", h_searching: "Buscando…",
    h_today: "Hoy", h_yesterday: "Ayer", h_just_now: "hace un momento", h_min_ago: "hace {n} min",
    h_range: "Rango", h_r_today: "Hoy", h_r_yesterday: "Ayer", h_r_7d: "Últimos 7 días", h_r_30d: "Últimos 30 días", h_r_custom: "Elegir fechas…",
    h_from: "Desde", h_to: "Hasta", h_filters: "Filtros", h_filters_n: "Filtros ({n})",
    h_camera: "Cámara", h_all_cams: "Todas las cámaras", h_alert: "Alerta", h_all_alerts: "Todas las alertas",
    h_person: "Persona", h_all_people: "Todas", h_unknowns: "Desconocidos", h_unknown_only: "Solo desconocidos",
    h_show_skipped: "Mostrar las que no sonaron", h_blur: "Difuminar fotos hasta tocar",
    h_blur_help: "Si lo activas, las fotos de la lista se ven borrosas hasta que abres la alerta. Útil si miras el teléfono delante de otras personas. Se guarda solo en este dispositivo.",
    h_clear: "Limpiar filtros", h_remove_filters: "Quitar filtros", h_count1: "1 alerta", h_count: "{n} alertas", h_count_more: "{n}+ alertas",
    h_more: "Ver alertas anteriores", h_no_more: "No hay más alertas en este rango.",
    h_new1: "1 alerta nueva · Ver", h_new: "{n} alertas nuevas · Ver", h_new_aria: "Nueva alerta: {who} en {place}.",
    h_poll_err: "No se pudo actualizar", h_offline: "Sin conexión. Mostrando lo último que se cargó.",
    h_empty_f_t: "No hay alertas con estos filtros", h_empty_f_b: "Prueba con un rango más largo o quita algún filtro.",
    h_empty_t: "Todo tranquilo", h_empty_b: "No ha sonado ninguna alerta en este rango.", h_see_30: "Ver últimos 30 días",
    h_err_t: "No se pudo cargar el historial", h_err_b: "El sistema no respondió a tiempo. Tus alertas no se perdieron.",
    h_err_detail: "Detalle", h_unavail_t: "El historial no está activado",
    h_unavail_b: "Falta activar el servicio de configuración del tracker. Pide a quien instaló el sistema que lo active.",
    h_admin_t: "Solo administradores", h_admin_b: "Esta sección está disponible solo para usuarios administradores de Home Assistant.",
    h_no_frigate: "Las fotos y los clips necesitan la integración de Frigate en Home Assistant.",
    h_test: "Prueba", h_no_photo_test: "Sin foto: esta alerta no tiene un evento de Frigate asociado.",
    h_no_photo: "Foto no disponible", h_photo_gone: "Frigate ya no guarda esta foto.", h_tap_photo: "Toca para ver la foto",
    h_photo_alt: "Foto de la alerta: {what}, {when}",
    h_known: "{name} · seguridad {c}", h_known_nc: "{name}", h_cand: "Posible {name} · sin confirmar", h_later: "Posible {name} · reconocido después",
    h_unknown: "Desconocido", c_very_high: "muy alta", c_high: "alta", c_medium: "media",
    h_known_long: "Es {name}. Seguridad {c} ({p}).", h_known_long_nc: "Es {name}.",
    h_cand_long: "Parece {name}, pero el sistema no está seguro ({p}). Se trató como desconocido.",
    h_cand_long_np: "Parece {name}, pero el sistema no está seguro. Se trató como desconocido.",
    h_later_long: "Frigate reconoció a {name} después de que sonó la alerta; la alerta se trató como desconocido.",
    h_unknown_long: "No coincide con ninguna persona registrada.",
    h_played: "Sonó", h_played_n: "Sonó {n} veces", h_silenced: "En silencio", h_skipped: "No sonó: fuera de horario",
    h_notified: "Aviso enviado", h_notify_fail: "No se pudo enviar el aviso", h_notify_pending: "Aviso pendiente",
    h_clip_ready: "Clip listo · {d}", h_clip_ready_nd: "Clip listo", h_clip_pending: "Preparando clip…", h_clip_processing: "Procesando clip…",
    h_clip_checking: "Comprobando clip…", h_clip_failed: "No se pudo crear el clip", h_clip_none: "Sin clip", h_clip_lost: "Clip no disponible",
    h_clip_expired: "Clip ya no disponible",
    h_d_pending: "Preparando el clip. Suele tardar unos minutos. Puedes salir: seguirá preparándose.", h_d_processing: "Frigate está terminando el video.",
    h_d_checking: "Comprobando si el clip ya está listo…",
    h_d_failed: "Frigate no pudo crear el clip.", h_d_norec: "Frigate no tenía grabación de ese momento.",
    h_d_lost: "El clip no se generó. Puede deberse a un reinicio del sistema.", h_d_expired: "Frigate ya borró este clip por antigüedad.",
    h_d_none: "Esta alerta no está configurada para guardar clips.", h_d_none_skipped: "La alerta no sonó (fuera de horario), así que no se guardó clip.",
    h_play: "Ver clip", h_play_hint: "{n} s · se descarga al tocar", h_play_hint_nd: "se descarga al tocar",
    h_event_clip: "Ver grabación del evento", h_event_clip_hint: "Grabación del evento: puede ser más larga o distinta del clip de la alarma.",
    h_dl_clip: "Descargar clip", h_dl_photo: "Descargar foto", h_dl_help: "El archivo se guarda en tu dispositivo.",
    h_dl_clip_off: "El clip todavía no está listo.", h_clip: "Clip", h_what_happened: "Qué pasó", h_more_details: "Más detalles", h_tech: "Ver detalles técnicos",
    h_back: "‹ Atrás", h_prev: "‹ Anterior", h_next: "Siguiente ›", h_detail_aria: "Detalle de la alerta", h_also: "También: «{a}» ({t})",
    h_tl_detected: "Detectado", h_tl_played: "Sonó en: {c}", h_tl_played_nc: "Sonó", h_tl_silenced: "En silencio (modo silencioso)",
    h_tl_skipped: "No sonó: fuera de horario", h_tl_notified: "Aviso enviado", h_tl_notify_fail: "No se pudo enviar el aviso",
    h_tl_sched: "Clip programado", h_tl_clip_ok: "Clip pedido a Frigate", h_tl_clip_fail: "No se pudo crear el clip",
    h_f_camera: "Cámara", h_f_zone: "Zona", h_f_alert: "Alerta", h_f_object: "Objeto", h_f_det: "Frigate lo vio con {p} de certeza",
    h_alert_q: "Alerta «{a}»", h_card_aria: "Alerta: {what}, {when}. {sound}. {clip}. Pulsa para ver el detalle.",
    h_list_aria: "Lista de alertas", h_choose: "Elige una alerta de la lista para ver la foto y el clip.",
    h_codec: "Este navegador no puede mostrar el video de este clip (formato H.265/HEVC): se oye pero no se ve. Descárgalo o ábrelo en el teléfono (la app de Home Assistant en iPhone y la mayoría de los Android sí lo reproducen).",
    ev_alert_clip_scheduled: "Clip de «{a}» programado", ev_alert_clip_failed: "No se pudo crear el clip de «{a}»",
  },
  en: {
    tab_history: "History", tab_journal: "Technical log", tab_alerts: "Alert settings",
    h_title: "Alert history", h_sub: "What your cameras detected, who it was, and the video.",
    h_updated: "Updated {s} s ago", h_refresh: "Refresh now", h_loading: "Loading alerts…",
    h_slow: "Still loading… This can take a few seconds the first time.", h_searching: "Searching…",
    h_today: "Today", h_yesterday: "Yesterday", h_just_now: "just now", h_min_ago: "{n} min ago",
    h_range: "Range", h_r_today: "Today", h_r_yesterday: "Yesterday", h_r_7d: "Last 7 days", h_r_30d: "Last 30 days", h_r_custom: "Pick dates…",
    h_from: "From", h_to: "To", h_filters: "Filters", h_filters_n: "Filters ({n})",
    h_camera: "Camera", h_all_cams: "All cameras", h_alert: "Alert", h_all_alerts: "All alerts",
    h_person: "Person", h_all_people: "Everyone", h_unknowns: "Unknown people", h_unknown_only: "Unknown people only",
    h_show_skipped: "Show the ones that did not sound", h_blur: "Blur photos until tapped",
    h_blur_help: "When on, list photos stay blurred until you open the alert. Useful when others can see your screen. Saved on this device only.",
    h_clear: "Clear filters", h_remove_filters: "Remove filters", h_count1: "1 alert", h_count: "{n} alerts", h_count_more: "{n}+ alerts",
    h_more: "Show older alerts", h_no_more: "No more alerts in this range.",
    h_new1: "1 new alert · Show", h_new: "{n} new alerts · Show", h_new_aria: "New alert: {who} at {place}.",
    h_poll_err: "Could not update", h_offline: "Offline. Showing what was last loaded.",
    h_empty_f_t: "No alerts match these filters", h_empty_f_b: "Try a longer range or remove a filter.",
    h_empty_t: "All quiet", h_empty_b: "No alert went off in this range.", h_see_30: "Show last 30 days",
    h_err_t: "Could not load the history", h_err_b: "The system did not answer in time. Your alerts are not lost.",
    h_err_detail: "Details", h_unavail_t: "The history is not enabled",
    h_unavail_b: "The tracker config service is not enabled. Ask whoever installed the system to enable it.",
    h_admin_t: "Administrators only", h_admin_b: "This section is only available to Home Assistant administrators.",
    h_no_frigate: "Photos and clips need the Frigate integration in Home Assistant.",
    h_test: "Test", h_no_photo_test: "No photo: this alert has no Frigate event.",
    h_no_photo: "Photo not available", h_photo_gone: "Frigate no longer keeps this photo.", h_tap_photo: "Tap to see the photo",
    h_photo_alt: "Alert photo: {what}, {when}",
    h_known: "{name} · {c} confidence", h_known_nc: "{name}", h_cand: "Maybe {name} · not confirmed", h_later: "Maybe {name} · recognised later",
    h_unknown: "Unknown", c_very_high: "very high", c_high: "high", c_medium: "medium",
    h_known_long: "It is {name}. Confidence: {c} ({p}).", h_known_long_nc: "It is {name}.",
    h_cand_long: "Looks like {name}, but the system is not sure ({p}). Treated as unknown.",
    h_cand_long_np: "Looks like {name}, but the system is not sure. Treated as unknown.",
    h_later_long: "Frigate recognised {name} after the alert went off; the alert treated the person as unknown.",
    h_unknown_long: "Does not match anybody registered.",
    h_played: "Sounded", h_played_n: "Sounded {n} times", h_silenced: "Silent", h_skipped: "Did not sound: outside its hours",
    h_notified: "Message sent", h_notify_fail: "Message could not be sent", h_notify_pending: "Message pending",
    h_clip_ready: "Clip ready · {d}", h_clip_ready_nd: "Clip ready", h_clip_pending: "Preparing clip…", h_clip_processing: "Processing clip…",
    h_clip_checking: "Checking clip…", h_clip_failed: "Clip could not be created", h_clip_none: "No clip", h_clip_lost: "Clip not available",
    h_clip_expired: "Clip no longer available",
    h_d_pending: "Preparing the clip. It usually takes a few minutes. You can leave: it keeps going.", h_d_processing: "Frigate is finishing the video.",
    h_d_checking: "Checking whether the clip is ready…",
    h_d_failed: "Frigate could not create the clip.", h_d_norec: "Frigate had no recording of that moment.",
    h_d_lost: "The clip was not created. The system may have restarted.", h_d_expired: "Frigate already deleted this clip (retention).",
    h_d_none: "This alert is not set up to keep clips.", h_d_none_skipped: "The alert did not sound (outside its hours), so no clip was kept.",
    h_play: "Play clip", h_play_hint: "{n} s · downloads when tapped", h_play_hint_nd: "downloads when tapped",
    h_event_clip: "Play the event recording", h_event_clip_hint: "Event recording: may be longer or different from the alarm clip.",
    h_dl_clip: "Download clip", h_dl_photo: "Download photo", h_dl_help: "The file is saved on your device.",
    h_dl_clip_off: "The clip is not ready yet.", h_clip: "Clip", h_what_happened: "What happened", h_more_details: "More details", h_tech: "Technical details",
    h_back: "‹ Back", h_prev: "‹ Previous", h_next: "Next ›", h_detail_aria: "Alert detail", h_also: "Also: “{a}” ({t})",
    h_tl_detected: "Detected", h_tl_played: "Sounded on: {c}", h_tl_played_nc: "Sounded", h_tl_silenced: "Silent (silent mode)",
    h_tl_skipped: "Did not sound: outside its hours", h_tl_notified: "Message sent", h_tl_notify_fail: "Message could not be sent",
    h_tl_sched: "Clip scheduled", h_tl_clip_ok: "Clip requested from Frigate", h_tl_clip_fail: "Clip could not be created",
    h_f_camera: "Camera", h_f_zone: "Zone", h_f_alert: "Alert", h_f_object: "Object", h_f_det: "Frigate saw it with {p} certainty",
    h_alert_q: "Alert “{a}”", h_card_aria: "Alert: {what}, {when}. {sound}. {clip}. Press to see the detail.",
    h_list_aria: "Alert list", h_choose: "Pick an alert from the list to see the photo and the clip.",
    h_codec: "This browser cannot show this clip's video (H.265/HEVC format): you hear it but see nothing. Download it or open it on your phone (the Home Assistant app on iPhone and most Android phones play it).",
    ev_alert_clip_scheduled: "Clip of “{a}” scheduled", ev_alert_clip_failed: "Clip of “{a}” could not be created",
  },
};
Object.assign(I18N.es, H_I18N.es); Object.assign(I18N.en, H_I18N.en);

// ---- Alerts tab UX (au_*): ES + EN, inline (one file, no import)
const AU_I18N = {
  es: {
  "au_intro": "Elige una alerta para ver qué hace y cambiarla. Los cambios no se aplican hasta que los guardes con la barra de abajo.",
  "au_list_aria": "Lista de alertas",
  "au_list_back": "↑ Lista de alertas",
  "au_editing": "Editando",
  "au_sum_title": "Qué hace esta alerta",
  "au_s_sound": "suena en {s}",
  "au_s_nosound": "no suena (sin bocinas)",
  "au_s_always": "a cualquier hora",
  "au_s_only": "solo de {w}",
  "au_s_msg": "manda mensaje",
  "au_s_nomsg": "no manda mensaje",
  "au_s_clip": "guarda un clip de video",
  "au_s_noclip": "sin clip de video",
  "au_s_cool": "espera {s} s antes de repetirse",
  "au_range": "{a} a {b}",
  "au_and": " y ",
  "au_used_by": "La activan las zonas: {l}.",
  "au_unused": "Ninguna zona usa esta alerta todavía: no sonará hasta que una zona la nombre en «Alerta».",
  "au_sec_what": "1. Qué suena",
  "au_sec_where": "2. Dónde suena",
  "au_sec_when": "3. Cuándo",
  "au_sec_msg": "4. Mensaje al teléfono",
  "au_sec_clip": "5. Clip de video",
  "au_sec_adv": "Opciones avanzadas",
  "au_adv_help": "Casi nunca hace falta tocarlas.",
  "au_where_help": "Marca las bocinas donde sonará. Si no marcas ninguna, la alerta no suena (el mensaje y el clip siguen funcionando).",
  "au_spk_inherited": "Ahora usa lo de «Valores de todas las alertas». Marca o desmarca para fijar una lista propia.",
  "au_spk_missing": "Esta bocina ya no está configurada: desmárcala o agrégala en «Formato de cada bocina».",
  "au_spk_none": "Aún no hay bocinas configuradas. Agrega una en «Formato de cada bocina» y vuelve aquí.",
  "au_spk_goto": "Ir a «Formato de cada bocina»",
  "au_spk_fmt": "{c} · {r} Hz",
  "au_inherit_btn": "Volver a lo heredado",
  "au_not_own": "Ya usa lo heredado: no hay nada que quitar.",
  "au_when_help": "Fuera de estas horas la alerta no suena ni manda mensaje. Si «hasta» es menor que «desde», el horario cruza la medianoche.",
  "au_when_inherit": "Igual que todas las alertas ({v})",
  "au_when_always": "Siempre (a cualquier hora)",
  "au_when_windows": "Solo en estas horas",
  "au_when_aria": "Cuándo puede sonar",
  "au_when_none": "siempre",
  "au_win_from": "Desde",
  "au_win_to": "Hasta",
  "au_win_add": "Agregar horario",
  "au_win_del": "Quitar",
  "au_win_del_aria": "Quitar el horario {n}: {w}",
  "au_win_n": "Horario {n}",
  "au_win_next": "termina al día siguiente",
  "au_win_raw": "Este horario no se puede editar aquí; puedes quitarlo.",
  "au_w_same": "«Desde» y «Hasta» son iguales: este horario nunca se activa.",
  "au_e_time": "Hora inválida: usa el selector de hora.",
  "au_num_inherit": "heredado: {v}",
  "au_cool_label": "Espera entre avisos",
  "au_cool_help": "Si la alerta se vuelve a activar antes de este tiempo, no suena otra vez.",
  "au_max_label": "Duración máxima del sonido",
  "au_max_help": "Corta el sonido a este largo. Vacío = sin tope.",
  "au_lead_label": "Segundos de clip antes del aviso",
  "au_lead_help": "Silencio antes del sonido (despierta la bocina). Vacío = ninguno.",
  "au_tail_label": "Segundos de silencio al final",
  "au_tail_help": "Silencio después del sonido. Vacío = ninguno.",
  "au_sec_unit": "segundos",
  "au_note_label": "Nota (solo un recordatorio, no cambia nada)",
  "au_note_help": "Escribe lo que quieras recordar sobre esta alerta.",
  "au_test_title": "Cómo probar esta alerta",
  "au_test_body": "Todavía no hay un botón de prueba: la alerta suena cuando una zona que la use detecta algo. Para probarla, pasa frente a la cámara de esa zona (respeta el horario y la espera). El resultado aparece en «Bitácora técnica» como «alert_played» (sonó) o «alert_skipped» (no sonó, con el motivo).",
  "au_test_btn": "Abrir la bitácora técnica",
  "au_del":"Eliminar esta alerta","au_del_aria":"Eliminar la alerta {n}",
  "au_empty": "Aún no hay alertas. Escribe un nombre abajo y pulsa «Agregar alerta».",
  "au_new_label": "Nombre de la alerta nueva",
  "au_pick_hint": "Elige una alerta de la lista para editarla.",
  "au_name_dup": "Ya existe una alerta con ese nombre.",
  "au_sound_help": "Los sonidos que se reproducen, en orden."
  },
  en: {
  "au_intro": "Pick an alert to see what it does and change it. Changes are not applied until you save them with the bar below.",
  "au_list_aria": "Alert list",
  "au_list_back": "↑ Alert list",
  "au_editing": "Editing",
  "au_sum_title": "What this alert does",
  "au_s_sound": "plays on {s}",
  "au_s_nosound": "does not play (no speakers)",
  "au_s_always": "at any time",
  "au_s_only": "only from {w}",
  "au_s_msg": "sends a message",
  "au_s_nomsg": "sends no message",
  "au_s_clip": "saves a video clip",
  "au_s_noclip": "no video clip",
  "au_s_cool": "waits {s} s before repeating",
  "au_range": "{a} to {b}",
  "au_and": " and ",
  "au_used_by": "Triggered by zones: {l}.",
  "au_unused": "No zone uses this alert yet: it will not play until a zone names it in “Alert”.",
  "au_sec_what": "1. What plays",
  "au_sec_where": "2. Where it plays",
  "au_sec_when": "3. When",
  "au_sec_msg": "4. Phone message",
  "au_sec_clip": "5. Video clip",
  "au_sec_adv": "Advanced options",
  "au_adv_help": "You almost never need these.",
  "au_where_help": "Tick the speakers where it will play. If you tick none, the alert is silent (the message and clip still work).",
  "au_spk_inherited": "It now uses “Values for all alerts”. Tick or untick to set its own list.",
  "au_spk_missing": "This speaker is no longer configured: untick it or add it under “Speaker formats”.",
  "au_spk_none": "No speakers are configured yet. Add one under “Speaker formats”, then come back.",
  "au_spk_goto": "Go to “Speaker formats”",
  "au_spk_fmt": "{c} · {r} Hz",
  "au_inherit_btn": "Back to inherited",
  "au_not_own": "Already inherited: nothing to remove.",
  "au_when_help": "Outside these hours the alert neither plays nor sends a message. If “to” is earlier than “from”, the window crosses midnight.",
  "au_when_inherit": "Same as all alerts ({v})",
  "au_when_always": "Always (any time)",
  "au_when_windows": "Only during these hours",
  "au_when_aria": "When it may play",
  "au_when_none": "always",
  "au_win_from": "From",
  "au_win_to": "To",
  "au_win_add": "Add time window",
  "au_win_del": "Remove",
  "au_win_del_aria": "Remove time window {n}: {w}",
  "au_win_n": "Time window {n}",
  "au_win_next": "ends the next day",
  "au_win_raw": "This window cannot be edited here; you can remove it.",
  "au_w_same": "“From” and “To” are equal: this window never matches.",
  "au_e_time": "Invalid time: use the time picker.",
  "au_num_inherit": "inherited: {v}",
  "au_cool_label": "Gap between alerts",
  "au_cool_help": "If the alert fires again before this time, it does not play again.",
  "au_max_label": "Maximum sound length",
  "au_max_help": "Cuts the sound at this length. Empty = no cap.",
  "au_lead_label": "Seconds of lead-in before the alert",
  "au_lead_help": "Silence before the sound (wakes the speaker). Empty = none.",
  "au_tail_label": "Seconds of silence at the end",
  "au_tail_help": "Silence after the sound. Empty = none.",
  "au_sec_unit": "seconds",
  "au_note_label": "Note (just a reminder, changes nothing)",
  "au_note_help": "Write anything you want to remember about this alert.",
  "au_test_title": "How to test this alert",
  "au_test_body": "There is no test button yet: the alert plays when a zone that uses it detects something. To test it, walk in front of that zone's camera (schedule and gap apply). The result shows in “Technical log” as “alert_played” (it played) or “alert_skipped” (it did not, with the reason).",
  "au_test_btn": "Open the technical log",
  "au_del":"Delete this alert","au_del_aria":"Delete alert {n}",
  "au_empty": "No alerts yet. Type a name below and press “Add alert”.",
  "au_new_label": "New alert name",
  "au_pick_hint": "Pick an alert from the list to edit it.",
  "au_name_dup": "An alert with that name already exists.",
  "au_sound_help": "The sounds that play, in order."
  },
};
Object.assign(I18N.es, AU_I18N.es); Object.assign(I18N.en, AU_I18N.en);

// ---- Alerts tab, second pass (au_*): guided controls, sound catalogue, presets, browser preview
const AU2_I18N = {
  es: {
  "au_cat_title": "Agregar un sonido",
  "au_cat_help": "Elige un tipo de sonido. «Escuchar» reproduce un ejemplo aproximado en este dispositivo; «Agregar» lo pone al final de la alerta y luego ajustas sus valores.",
  "au_cat_beeps_desc": "Pitidos repetidos, todos con el mismo tono. Ideal para llamar la atención.",
  "au_cat_beeps_like": "Suena como: {n} pitidos cortos a {f} Hz (≈ {d} s).",
  "au_cat_siren_desc": "Un sonido que sube y baja entre un tono grave y uno agudo. Es el más fuerte para disuadir.",
  "au_cat_siren_like": "Suena como: una sirena que sube y baja entre {lo} y {hi} Hz (≈ {d} s).",
  "au_cat_tone_desc": "Un solo tono continuo, sin cortes.",
  "au_cat_tone_like": "Suena como: un tono continuo a {f} Hz (≈ {d} s).",
  "au_cat_melody_desc": "Una melodía corta de notas tipo campanita. Eliges cada nota por su nombre.",
  "au_cat_melody_like": "Suena como: {n} notas tipo campanita (≈ {d} s).",
  "au_cat_pause_desc": "Silencio entre dos sonidos, para que no se pisen.",
  "au_cat_pause_like": "Suena como: {d} s de silencio.",
  "au_cat_tts_desc": "Una voz que dice el texto que escribas. Se genera en el servidor de voz, no en este navegador.",
  "au_cat_tts_like": "Suena como: una voz diciendo el texto (≈ {d} s con el texto de ejemplo). Para oírla, agrégala y usa «Probar esta voz».",
  "au_cat_hear_aria": "Escuchar un ejemplo de: {t}",
  "au_cat_add": "Agregar",
  "au_cat_add_aria": "Agregar al final: {t}",
  "au_pre_title": "Sonidos listos para usar",
  "au_pre_help": "Combinaciones ya armadas y válidas. «Agregar» las pone al final; después puedes cambiar cualquier valor.",
  "au_pre_short_name": "Alerta corta",
  "au_pre_short_desc": "Tres pitidos cortos y agudos. Llama la atención sin asustar.",
  "au_pre_siren_name": "Sirena",
  "au_pre_siren_desc": "Sirena que sube y baja durante unos 3 segundos.",
  "au_pre_bell_name": "Campanita",
  "au_pre_bell_desc": "Cuatro notas ascendentes (C5, E5, G5, C6). Suave y amable.",
  "au_pre_voice_name": "Aviso con voz",
  "au_pre_voice_desc": "Dos pitidos, una pausa y una frase dicha por la voz.",
  "au_pre_voice_text": "Atención, por favor.",
  "au_pre_add": "Agregar",
  "au_pre_add_aria": "Agregar al final el sonido listo: {t}",
  "au_prev_note": "La vista previa la genera este navegador y solo es aproximada: la bocina real suena más delgada (algunas cámaras reproducen a 8 kHz y no pasan los tonos agudos) y su volumen lo fija la cámara. La voz se prueba aparte con «Probar esta voz».",
  "au_prev_sim": "Simular una bocina pequeña (sin agudos)",
  "au_prev_sim_help": "Apaga los tonos agudos, como una cámara que reproduce a 8 kHz. Es una aproximación, no el sonido exacto.",
  "au_prev_play": "Escuchar",
  "au_prev_stop": "Detener",
  "au_prev_all": "Escuchar toda la alerta",
  "au_prev_all_aria": "Escuchar toda la alerta {n}",
  "au_prev_stop_aria": "Detener la reproducción",
  "au_prev_step_aria": "Escuchar el paso {i}",
  "au_prev_note_aria": "Escuchar la nota {n}",
  "au_prev_none": "Agrega un sonido primero para poder escucharlo.",
  "au_prev_only_voice": "Esta alerta solo tiene voz y silencios: no hay nada que este navegador pueda reproducir.",
  "au_prev_unsupported": "Este navegador no puede reproducir la vista previa (falta WebAudio).",
  "au_prev_nothing": "No hay sonido que reproducir en este paso.",
  "au_prev_voice_step": "La voz la genera el servidor de voz. Dirá: «{t}» · ≈ {d} s.",
  "au_prev_voice_silent": "En «Escuchar toda la alerta» la voz se representa con un silencio de la misma duración estimada.",
  "au_prev_status": "Reproduciendo la vista previa…",
  "au_step_dur": "≈ {d} s",
  "au_step_dur_aria": "Duración estimada: {d} segundos",
  "au_step_hi": "Un tono sobre 3800 Hz casi no se oye en una bocina que reproduce a 8 kHz.",
  "au_step_voice_empty": "Escribe el texto: sin él, la voz no dice nada.",
  "au_meter_label": "Duración total de la alerta",
  "au_meter_text": "≈ {used} s de {cap} s disponibles (máximo {max} s menos {lead} s de silencio al inicio y {tail} s al final).",
  "au_meter_voice": "Incluye una estimación de la voz (≈ 14 caracteres por segundo); la real depende de la voz.",
  "au_meter_over": "El sonido dura ≈ {used} s y caben {cap} s: el final se cortará con un desvanecido. Acorta los pasos o sube la «Duración máxima» en Opciones avanzadas.",
  "au_tts_ph": "Ejemplo: Hola {name}, bienvenido.",
  "au_tts_ph_anon": "Ejemplo: Hola, bienvenido.",
  "au_tts_count": "{c} caracteres · ≈ {d} s de voz",
  "au_tts_count_empty": "Aún sin texto.",
  "au_tts_help": "Lo que dirá la voz, escrito como se habla. {name} se cambia por el nombre de la persona reconocida.",
  "au_tts_anon_help": "Lo que dice si no se reconoce a la persona (o si el reconocimiento es dudoso). No uses {name} aquí. Vacío = se usa el texto de arriba.",
  "tp_btn": "Probar esta voz",
  "tp_btn_anon": "Probar el texto sin nombre",
  "tp_stop": "Detener",
  "tp_loading": "Generando la voz en el servidor de voz…",
  "tp_playing": "Reproduciendo la voz (≈ {d} s).",
  "tp_sample": "En la prueba, {name} se dice como «{s}».",
  "tp_note": "La voz la genera el servidor de voz y suena en este navegador. La bocina real puede sonar distinto: algunas cámaras reproducen a 8 kHz (más delgada) y su volumen lo fija la cámara.",
  "tp_sim_on": "Se aplica la simulación de bocina pequeña (casilla de arriba).",
  "tp_sim_off": "Para acercarte a una cámara de 8 kHz marca «Simular una bocina pequeña» (arriba).",
  "tp_trunc": "El audio se cortó a {s} s para la prueba; en la alerta real el límite es el tiempo máximo de la alerta.",
  "tp_off_empty": "Escribe un texto para poder probarlo.",
  "tp_off_long": "La prueba admite hasta {n} caracteres.",
  "tp_e_unreachable": "No se pudo conectar con el servidor de voz desde Home Assistant (solo informativo). Revisa que esté encendido y la dirección en «tts» (Avanzado). La alerta real lo usa desde el tracker, que puede ver otra red.",
  "tp_e_timeout": "El servidor de voz no respondió a tiempo (solo informativo). Prueba de nuevo en un momento.",
  "tp_e_text_too_long": "El texto es demasiado largo para la prueba (máximo {n} caracteres).",
  "tp_e_rate_limited": "Demasiadas pruebas seguidas: espera {s} s.",
  "tp_e_busy": "Ya se está generando otra prueba de voz: espera un momento.",
  "tp_e_bad_audio": "El servidor de voz respondió algo que no es audio válido (solo informativo).",
  "tp_e_http": "El servidor de voz respondió con un error (solo informativo).",
  "tp_e_config": "La configuración «tts» no es válida (usa host:puerto o una URL http).",
  "tp_e_empty": "No hay texto que decir.",
  "tp_e_unavailable": "El tracker aún no publicó su configuración, así que no se sabe qué servidor de voz usar.",
  "tp_e_ws": "No se pudo pedir la voz: {v}",
  "tp_e_decode": "Este navegador no pudo reproducir el audio recibido.",
  "tp_e_other": "No se pudo generar la voz: {v}",
  "au_level_val": "Volumen: {v}",
  "au_mel_title": "Notas de la melodía",
  "au_mel_help": "Cada nota tiene un nombre (C4 = do central, hasta B6) y una duración. «Silencio» deja un espacio entre notas.",
  "au_mel_oct": "Octava {o}",
  "au_mel_n": "Nota {n}",
  "au_mel_pick": "Nota",
  "au_mel_rest": "Silencio",
  "au_mel_custom": "≈ {hz} Hz (valor propio)",
  "au_mel_dur": "Duración (segundos)",
  "au_mel_dur_aria": "Duración de la nota {n}",
  "au_mel_add": "Agregar nota",
  "au_mel_del_aria": "Quitar la nota {n}",
  "au_mel_empty": "La melodía no tiene notas: agrega al menos una.",
  "au_mel_raw": "Avanzado: notas como JSON",
  "au_mel_raw_help": "Lista de pares [frecuencia en Hz, segundos]; 0 Hz = silencio; cada nota dura entre 0.02 y 5 s. Ejemplo: [[523, 0.2], [0, 0.1], [784, 0.4]]",
  "au_mel_raw_err": "Ese JSON no se puede leer: {v}. No se guardó ningún cambio.",
  "au_def_intro": "Estos valores los usan todas las alertas, salvo las que pongan los suyos. Lo que dejes vacío usa el valor de fábrica que se indica en cada campo.",
  "au_def_where_help": "Bocinas que usan todas las alertas que no eligen las suyas.",
  "au_def_when_help": "Horario de todas las alertas que no ponen el suyo.",
  "au_def_audio": "Duración del sonido",
  "au_def_clear": "Quitar este valor",
  "au_def_not_set": "No hay valor puesto aquí: ya se usa el de fábrica",
  "au_def_when_always": "Siempre (sin horario)",
  "au_num_range": "Entre {min} y {max} {u}.",
  "au_num_inh_def": "Vacío = usa {v} {u} (el de «Valores de todas las alertas»).",
  "au_num_inh_builtin": "Vacío = usa {v} {u} (valor de fábrica).",
  "au_e_range": "Pon un valor entre {min} y {max} {u}.",
  "au_obj_inherit": "Vacío = usa {v}.",
  "au_obj_inherit_none": "Vacío = no se usa.",
  "au_to_help": "Marca a quién llega el mensaje. Sin ninguno marcado se usan los de «Valores de todas las alertas».",
  "au_to_missing": "«{n}» ya no está definido en los notificadores.",
  "au_title_ph": "Ejemplo: Perro en la mesa",
  "au_title_help": "Primera línea del mensaje, en negrita. Texto simple de una línea, unos 60 caracteres como máximo. Vacío = el nombre de la alerta.",
  "au_unknown_ph": "Ejemplo: desconocido",
  "au_unknown_help": "Palabra que sale como identidad cuando Frigate no reconoce a nadie. Una o dos palabras. Vacío = «unknown».",
  "au_sp_codec_opus": "opus — la mayoría de las cámaras",
  "au_sp_codec_pcma": "pcma — Xiaomi MISS y similares",
  "au_sp_codec_other": "{v} (no está en la lista)",
  "au_sp_codec_help": "Formato de audio que go2rtc envía a la bocina. Si no sabes cuál, prueba opus.",
  "au_sp_rate_auto": "Automático (16000 Hz)",
  "au_sp_rate_help": "Frecuencia a la que la bocina reproduce de verdad. Más alta = más agudos (8000 Hz suena «telefónico»).",
  "au_sp_hr_none": "La misma que la real",
  "au_sp_hr_help": "Solo para Xiaomi MISS que reproducen a 16 kHz con un canal anunciado a 8 kHz: pon 8000. Si no, déjalo igual a la real.",
  "au_sp_in_file": "file — velocidad normal (predeterminado)",
  "au_sp_in_2x": "speaker2x — doble velocidad (Xiaomi MISS a 16 kHz)",
  "au_sp_in_other": "Otro nombre…",
  "au_sp_in_help": "Plantilla de entrada de go2rtc. «file» sirve para casi todas las cámaras.",
  "au_sp_in_name": "Nombre de la plantilla",
  "au_sp_in_ph": "Ejemplo: speaker2x",
  "au_sp_in_name_help": "Nombre exacto de una plantilla definida en go2rtc.yaml, bajo ffmpeg: (por ejemplo speaker2x: «-readrate 2 -i {input}»). Solo letras, números, guion y guion bajo.",
  "au_sp_in_bad": "Usa solo letras, números, guion o guion bajo.",
  "au_sp_new_none": "Todas las cámaras configuradas ya tienen bocina.",
  "au_sp_new_nocam": "No hay cámaras configuradas: agrega una primero en la pestaña Cámara.",
  "au_sp_new_pick": "Elige una cámara…",
  "au_sp_new_help": "La bocina es la de una cámara; solo salen las cámaras que aún no tienen una.",
  "au_new_ph": "Ejemplo: entrada_noche",
  "au_new_help": "Nombre corto para reconocerla; las zonas se refieren a la alerta por este nombre.",
  "au_note_ph": "Ejemplo: Para el perro del mostrador; revisar en invierno.",
  "au_note_count": "{c} caracteres",
  "au_nm_key_ph": "Ejemplo: person1",
  "au_nm_val_ph": "Ejemplo: Persona 1",
  "au_nm_key_help": "La identidad exactamente como está registrada en Frigate.",
  "au_nm_val_help": "Cómo debe decirlo la voz (puedes usar acentos).",
  "au_lead_label": "Silencio antes del sonido",
  "au_lead_help": "Segundos de silencio antes de que empiece el sonido (despierta la bocina). Vacío = 0.2 s.",
  "au_tail_label": "Silencio al final",
  "au_tail_help": "Segundos de silencio al final (evita que se corte la cola). Vacío = 0.6 s.",
  "au_max_help": "Largo total máximo del audio, silencios incluidos. Si los pasos duran más, el final se corta. Vacío = 8 s."
  },
  en: {
  "au_cat_title": "Add a sound",
  "au_cat_help": "Pick a sound type. “Hear” plays a rough example on this device; “Add” puts it at the end of the alert and then you adjust its values.",
  "au_cat_beeps_desc": "Repeated beeps, all at the same pitch. Good for getting attention.",
  "au_cat_beeps_like": "Sounds like: {n} short beeps at {f} Hz (≈ {d} s).",
  "au_cat_siren_desc": "A sound that rises and falls between a low and a high pitch. The strongest deterrent.",
  "au_cat_siren_like": "Sounds like: a siren sweeping between {lo} and {hi} Hz (≈ {d} s).",
  "au_cat_tone_desc": "A single continuous tone, with no gaps.",
  "au_cat_tone_like": "Sounds like: one steady tone at {f} Hz (≈ {d} s).",
  "au_cat_melody_desc": "A short tune of bell-like notes. You pick each note by name.",
  "au_cat_melody_like": "Sounds like: {n} bell-like notes (≈ {d} s).",
  "au_cat_pause_desc": "Silence between two sounds so they do not run together.",
  "au_cat_pause_like": "Sounds like: {d} s of silence.",
  "au_cat_tts_desc": "A voice reading the text you type. It is generated by the voice server, not in this browser.",
  "au_cat_tts_like": "Sounds like: a voice reading the text (≈ {d} s with the example text). To hear it, add it and use “Try this voice”.",
  "au_cat_hear_aria": "Hear an example of: {t}",
  "au_cat_add": "Add",
  "au_cat_add_aria": "Add to the end: {t}",
  "au_pre_title": "Ready-made sounds",
  "au_pre_help": "Ready, valid combinations. “Add” puts them at the end; afterwards you can change any value.",
  "au_pre_short_name": "Short alert",
  "au_pre_short_desc": "Three short, high beeps. Gets attention without being scary.",
  "au_pre_siren_name": "Siren",
  "au_pre_siren_desc": "A siren rising and falling for about 3 seconds.",
  "au_pre_bell_name": "Little bell",
  "au_pre_bell_desc": "Four rising notes (C5, E5, G5, C6). Soft and friendly.",
  "au_pre_voice_name": "Notice with voice",
  "au_pre_voice_desc": "Two beeps, a pause and a sentence read by the voice.",
  "au_pre_voice_text": "Attention, please.",
  "au_pre_add": "Add",
  "au_pre_add_aria": "Add the ready-made sound to the end: {t}",
  "au_prev_note": "The preview is made by this browser and is only approximate: the real speaker sounds thinner (some cameras play at 8 kHz and cannot reproduce high pitches) and its volume is set by the camera. The voice is tried separately with “Try this voice”.",
  "au_prev_sim": "Simulate a small speaker (no highs)",
  "au_prev_sim_help": "Cuts the high pitches, like a camera that plays at 8 kHz. An approximation, not the exact sound.",
  "au_prev_play": "Hear",
  "au_prev_stop": "Stop",
  "au_prev_all": "Hear the whole alert",
  "au_prev_all_aria": "Hear the whole alert {n}",
  "au_prev_stop_aria": "Stop playback",
  "au_prev_step_aria": "Hear step {i}",
  "au_prev_note_aria": "Hear note {n}",
  "au_prev_none": "Add a sound first so you can hear it.",
  "au_prev_only_voice": "This alert has only voice and silences: this browser has nothing to play.",
  "au_prev_unsupported": "This browser cannot play the preview (WebAudio is missing).",
  "au_prev_nothing": "There is no sound to play in this step.",
  "au_prev_voice_step": "The voice is generated by the voice server. It will say: “{t}” · ≈ {d} s.",
  "au_prev_voice_silent": "In “Hear the whole alert” the voice is shown as a silence of the same estimated length.",
  "au_prev_status": "Playing the preview…",
  "au_step_dur": "≈ {d} s",
  "au_step_dur_aria": "Estimated length: {d} seconds",
  "au_step_hi": "A tone above 3800 Hz is almost inaudible on a speaker that plays at 8 kHz.",
  "au_step_voice_empty": "Type the text: without it the voice says nothing.",
  "au_meter_label": "Total length of the alert",
  "au_meter_text": "≈ {used} s of {cap} s available (max {max} s minus {lead} s of silence at the start and {tail} s at the end).",
  "au_meter_voice": "Includes an estimate for the voice (≈ 14 characters per second); the real length depends on the voice.",
  "au_meter_over": "The sound lasts ≈ {used} s and only {cap} s fit: the end will be cut with a fade-out. Shorten the steps or raise “Maximum duration” in Advanced options.",
  "au_tts_ph": "Example: Hello {name}, welcome.",
  "au_tts_ph_anon": "Example: Hello, welcome.",
  "au_tts_count": "{c} characters · ≈ {d} s of speech",
  "au_tts_count_empty": "No text yet.",
  "au_tts_help": "What the voice will say, written the way it is spoken. {name} is replaced by the recognised person's name.",
  "au_tts_anon_help": "What it says when the person is not recognised (or recognition is doubtful). Do not use {name} here. Empty = the text above is used.",
  "tp_btn": "Try this voice",
  "tp_btn_anon": "Try the text without a name",
  "tp_stop": "Stop",
  "tp_loading": "Generating the voice on the voice server…",
  "tp_playing": "Playing the voice (≈ {d} s).",
  "tp_sample": "In the test, {name} is read as “{s}”.",
  "tp_note": "The voice is generated by the voice server and plays in this browser. The real speaker may sound different: some cameras play at 8 kHz (thinner) and their volume is set by the camera.",
  "tp_sim_on": "The small-speaker simulation is applied (checkbox above).",
  "tp_sim_off": "To get closer to an 8 kHz camera tick “Simulate a small speaker” (above).",
  "tp_trunc": "The audio was cut at {s} s for the test; in the real alert the limit is the alert's maximum time.",
  "tp_off_empty": "Type a text to be able to try it.",
  "tp_off_long": "The test accepts up to {n} characters.",
  "tp_e_unreachable": "Home Assistant could not reach the voice server (informational only). Check that it is running and the address in “tts” (Advanced). The real alert uses it from the tracker, which may see a different network.",
  "tp_e_timeout": "The voice server did not answer in time (informational only). Try again in a moment.",
  "tp_e_text_too_long": "The text is too long for the test (at most {n} characters).",
  "tp_e_rate_limited": "Too many tests in a row: wait {s} s.",
  "tp_e_busy": "Another voice test is already being generated: wait a moment.",
  "tp_e_bad_audio": "The voice server answered something that is not valid audio (informational only).",
  "tp_e_http": "The voice server answered with an error (informational only).",
  "tp_e_config": "The “tts” setting is not valid (use host:port or an http URL).",
  "tp_e_empty": "There is no text to say.",
  "tp_e_unavailable": "The tracker has not published its configuration yet, so the voice server to use is unknown.",
  "tp_e_ws": "The voice could not be requested: {v}",
  "tp_e_decode": "This browser could not play the audio it received.",
  "tp_e_other": "The voice could not be generated: {v}",
  "au_level_val": "Volume: {v}",
  "au_mel_title": "Melody notes",
  "au_mel_help": "Each note has a name (C4 = middle C, up to B6) and a length. “Rest” leaves a gap between notes.",
  "au_mel_oct": "Octave {o}",
  "au_mel_n": "Note {n}",
  "au_mel_pick": "Note",
  "au_mel_rest": "Rest",
  "au_mel_custom": "≈ {hz} Hz (custom value)",
  "au_mel_dur": "Length (seconds)",
  "au_mel_dur_aria": "Length of note {n}",
  "au_mel_add": "Add note",
  "au_mel_del_aria": "Remove note {n}",
  "au_mel_empty": "The melody has no notes: add at least one.",
  "au_mel_raw": "Advanced: notes as JSON",
  "au_mel_raw_help": "A list of [frequency in Hz, seconds] pairs; 0 Hz = rest; each note lasts between 0.02 and 5 s. Example: [[523, 0.2], [0, 0.1], [784, 0.4]]",
  "au_mel_raw_err": "That JSON cannot be read: {v}. Nothing was changed.",
  "au_def_intro": "These values are used by every alert unless an alert sets its own. Anything left empty uses the factory value shown on each field.",
  "au_def_where_help": "Speakers used by every alert that does not choose its own.",
  "au_def_when_help": "Schedule of every alert that does not set its own.",
  "au_def_audio": "Sound length",
  "au_def_clear": "Remove this value",
  "au_def_not_set": "Nothing is set here: the factory value is already used",
  "au_def_when_always": "Always (no schedule)",
  "au_num_range": "Between {min} and {max} {u}.",
  "au_num_inh_def": "Empty = uses {v} {u} (the one in “Values for all alerts”).",
  "au_num_inh_builtin": "Empty = uses {v} {u} (factory value).",
  "au_e_range": "Enter a value between {min} and {max} {u}.",
  "au_obj_inherit": "Empty = uses {v}.",
  "au_obj_inherit_none": "Empty = not used.",
  "au_to_help": "Tick who receives the message. With none ticked, the ones in “Values for all alerts” are used.",
  "au_to_missing": "“{n}” is no longer defined in the notifiers.",
  "au_title_ph": "Example: Dog on the table",
  "au_title_help": "First line of the message, in bold. Plain one-line text, about 60 characters at most. Empty = the alert name.",
  "au_unknown_ph": "Example: unknown",
  "au_unknown_help": "Word shown as the identity when Frigate recognises nobody. One or two words. Empty = “unknown”.",
  "au_sp_codec_opus": "opus — most cameras",
  "au_sp_codec_pcma": "pcma — Xiaomi MISS and similar",
  "au_sp_codec_other": "{v} (not in the list)",
  "au_sp_codec_help": "Audio format go2rtc sends to the speaker. If unsure, try opus.",
  "au_sp_rate_auto": "Automatic (16000 Hz)",
  "au_sp_rate_help": "Rate at which the speaker really plays. Higher = more high pitches (8000 Hz sounds “telephone-like”).",
  "au_sp_hr_none": "Same as the real one",
  "au_sp_hr_help": "Only for Xiaomi MISS cameras that play at 16 kHz on a channel announced as 8 kHz: use 8000. Otherwise leave it the same as the real one.",
  "au_sp_in_file": "file — normal speed (default)",
  "au_sp_in_2x": "speaker2x — double speed (Xiaomi MISS at 16 kHz)",
  "au_sp_in_other": "Another name…",
  "au_sp_in_help": "go2rtc input template. “file” works for almost every camera.",
  "au_sp_in_name": "Template name",
  "au_sp_in_ph": "Example: speaker2x",
  "au_sp_in_name_help": "Exact name of a template defined in go2rtc.yaml under ffmpeg: (for example speaker2x: “-readrate 2 -i {input}”). Letters, numbers, dash and underscore only.",
  "au_sp_in_bad": "Use only letters, numbers, dash or underscore.",
  "au_sp_new_none": "Every configured camera already has a speaker.",
  "au_sp_new_nocam": "No cameras are configured: add one first in the Camera tab.",
  "au_sp_new_pick": "Pick a camera…",
  "au_sp_new_help": "A speaker belongs to a camera; only cameras that do not have one yet are listed.",
  "au_new_ph": "Example: night_door",
  "au_new_help": "A short name you will recognise; zones refer to the alert by this name.",
  "au_note_ph": "Example: For the counter dog; review in winter.",
  "au_note_count": "{c} characters",
  "au_nm_key_ph": "Example: person1",
  "au_nm_val_ph": "Example: Person 1",
  "au_nm_key_help": "The identity exactly as it is registered in Frigate.",
  "au_nm_val_help": "How the voice should say it (accents are fine).",
  "au_lead_label": "Silence before the sound",
  "au_lead_help": "Seconds of silence before the sound starts (wakes the speaker). Empty = 0.2 s.",
  "au_tail_label": "Silence at the end",
  "au_tail_help": "Seconds of silence at the end (stops the tail from being cut). Empty = 0.6 s.",
  "au_max_help": "Maximum total length of the audio, silences included. If the steps last longer, the end is cut. Empty = 8 s."
  },
};
Object.assign(I18N.es, AU2_I18N.es); Object.assign(I18N.en, AU2_I18N.en);

// ---- HOME and privacy poses (po_*), automatic walks (wk_*), manual mode override (mo_*): ES + EN
const PO_I18N = {
  es: {
    tab_poses: "HOME y privacidad", po_open: "HOME y privacidad",
    po_intro: "Dónde descansa cada cámara y a dónde mira en Privacidad. Mueve la cámara a donde quieras y pulsa «Usar la pose actual»: no hay que escribir coordenadas.",
    po_now: "Ahora", po_now_pose: "La cámara está en {p}", po_src_estimated: "posición estimada", po_nopose_now: "No se conoce la posición de la cámara.",
    po_move: "Mover cámara", po_photo: "Actualizar foto",
    po_s_home: "HOME normal", po_s_sch: "HOME «{n}»", po_s_privacy: "Pose de privacidad",
    po_saved: "Guardada", po_cam_now: "Cámara ahora", po_uses: "La usa", po_none: "sin pose", po_unknown: "desconocida",
    po_here: "está aquí", po_away: "a unos {n} paso(s)",
    po_own: "propia de esta cámara", po_inh: "heredada: {o}", po_inh_home: "heredada: usa la HOME normal", po_map: "del mapa PTZ", po_active: "en uso ahora",
    po_u_home: "Normal y Vigilancia silenciosa", po_u_home_rest: "Normal y Vigilancia silenciosa, fuera de los horarios de abajo",
    po_u_sch: "Normal y Vigilancia silenciosa, de {a} a {b}", po_u_privacy: "Privacidad",
    po_home_none: "Sin HOME: cuando no hay nada que seguir, la cámara se queda donde esté.",
    po_nopriv: "Sin pose de privacidad: al activar Privacidad la cámara deja de seguir, pero NO se mueve: sigue mirando a donde estaba.",
    po_nopriv_now: "Privacidad está activa, pero esta cámara no tiene pose de privacidad: dejó de seguir y NO se movió. Sigue mirando a donde estaba.",
    po_nopriv_fix: "Elegir la pose de privacidad",
    po_use: "Usar la pose actual", po_go: "Ir a", po_use_aria: "Usar la pose actual como {s} de {c}", po_go_aria: "Ir a: {s} ({c})",
    po_go_clamp: "Esta pose queda fuera de la zona permitida para el control manual: «Ir a» se queda en el borde.",
    po_w_pose: "Todavía no se conoce la posición real de la cámara: muévela un paso y vuelve a intentarlo.", po_w_moving: "La cámara se está moviendo: espera a que termine.",
    po_w_dirty: "Tienes otros cambios sin guardar: guárdalos o descártalos primero.", po_w_same: "Ya es la pose guardada.",
    po_w_gone: "La configuración cambió mientras tanto: revisa la fila y vuelve a intentarlo.", po_w_novalue: "No hay una pose guardada a dónde ir.",
    po_w_go: "«Ir a» no está disponible: {r}.",
    po_ask: "¿Guardar la pose actual como «{s}» de {c}?", po_ask_ok: "El tracker ya revisó este cambio. Al guardar se crea un respaldo y se aplica sin reiniciar.",
    po_n_geo: "La geocerca de esta cámara es heredada ({o}). Al guardar se copia completa a esta cámara: los cambios futuros en la heredada ya no le llegarán.",
    po_n_sch: "Los horarios de HOME son heredados ({o}). Al guardar se copian completos a esta cámara: los cambios futuros en los heredados ya no le llegarán.",
    po_n_est: "La posición es estimada: puede diferir un poco de la real.", po_n_also: "También cambia en: {l} (usan la HOME normal).",
    po_warn: "Aviso del tracker: {m}", po_detail: "Qué cambia exactamente", po_save: "Guardar en {c}", po_cancel: "Cancelar",
    po_done: "«{s}» de {c} quedó en {p}.", act_goto_to: "Yendo a: {d}", act_dest: "Destino: {d}",
    wk_home: "HOME", wk_privacy: "la pose de privacidad", wk_go: "Yendo a {d}", wk_left: "faltan unos {n} paso(s)", wk_almost: "llegando", wk_bar: "Avance hacia {d}",
    wk_there: "En su pose de privacidad ({p}).", wk_held: "Privacidad está activa, pero la cámara todavía no va a su pose: espera a que termine el control manual ({t}).",
    wk_blocked: "Privacidad está activa, pero el tracker no puede llevar la cámara a su pose ({p}). Revisa la geocerca.",
    wk_pending: "Privacidad está activa, pero la cámara todavía no está en su pose ({p}).", wk_resume: "Ir ya",
    mo_diff: "Modo cambiado a mano: está en {a}; lo configurado es {b}.", mo_diff_cal: "Modo cambiado a mano: está en {a}; el calendario marca {b}.",
    mo_back: "Volver a {b}",
  },
  en: {
    tab_poses: "HOME and privacy", po_open: "HOME and privacy",
    po_intro: "Where each camera rests and where it looks in Privacy. Move the camera where you want it and press “Use the current pose”: no coordinates to type.",
    po_now: "Now", po_now_pose: "The camera is at {p}", po_src_estimated: "estimated position", po_nopose_now: "The camera's position is unknown.",
    po_move: "Move camera", po_photo: "Refresh photo",
    po_s_home: "Normal HOME", po_s_sch: "HOME “{n}”", po_s_privacy: "Privacy pose",
    po_saved: "Saved", po_cam_now: "Camera now", po_uses: "Used by", po_none: "no pose", po_unknown: "unknown",
    po_here: "it is here", po_away: "about {n} step(s) away",
    po_own: "this camera's own", po_inh: "inherited: {o}", po_inh_home: "inherited: uses the normal HOME", po_map: "from the PTZ map", po_active: "in use now",
    po_u_home: "Normal and Silent surveillance", po_u_home_rest: "Normal and Silent surveillance, outside the schedules below",
    po_u_sch: "Normal and Silent surveillance, from {a} to {b}", po_u_privacy: "Privacy",
    po_home_none: "No HOME: with nothing to follow, the camera stays wherever it is.",
    po_nopriv: "No privacy pose: when you turn Privacy on the camera stops following, but does NOT move: it keeps looking where it was.",
    po_nopriv_now: "Privacy is on, but this camera has no privacy pose: it stopped following and did NOT move. It is still looking where it was.",
    po_nopriv_fix: "Choose the privacy pose",
    po_use: "Use the current pose", po_go: "Go to", po_use_aria: "Use the current pose as {s} of {c}", po_go_aria: "Go to: {s} ({c})",
    po_go_clamp: "This pose is outside the area allowed for manual control: “Go to” stops at the edge.",
    po_w_pose: "The camera's real position is not known yet: move it one step and try again.", po_w_moving: "The camera is moving: wait until it finishes.",
    po_w_dirty: "You have other unsaved changes: save or discard them first.", po_w_same: "It is already the saved pose.",
    po_w_gone: "The configuration changed meanwhile: check the row and try again.", po_w_novalue: "There is no saved pose to go to.",
    po_w_go: "“Go to” is not available: {r}.",
    po_ask: "Save the current pose as “{s}” of {c}?", po_ask_ok: "The tracker already checked this change. Saving creates a backup and applies it without a restart.",
    po_n_geo: "This camera's geofence is inherited ({o}). Saving copies all of it to this camera: later changes to the inherited one will no longer reach it.",
    po_n_sch: "The HOME schedules are inherited ({o}). Saving copies all of them to this camera: later changes to the inherited ones will no longer reach it.",
    po_n_est: "The position is estimated: it may differ slightly from the real one.", po_n_also: "It also changes in: {l} (they use the normal HOME).",
    po_warn: "Tracker notice: {m}", po_detail: "Exactly what changes", po_save: "Save on {c}", po_cancel: "Cancel",
    po_done: "“{s}” of {c} is now {p}.", act_goto_to: "Going to: {d}", act_dest: "Destination: {d}",
    wk_home: "HOME", wk_privacy: "the privacy pose", wk_go: "Going to {d}", wk_left: "about {n} step(s) left", wk_almost: "arriving", wk_bar: "Progress towards {d}",
    wk_there: "At its privacy pose ({p}).", wk_held: "Privacy is on, but the camera is not going to its pose yet: it waits for manual control to end ({t}).",
    wk_blocked: "Privacy is on, but the tracker cannot take the camera to its pose ({p}). Check the geofence.",
    wk_pending: "Privacy is on, but the camera is not at its pose yet ({p}).", wk_resume: "Go now",
    mo_diff: "Mode changed by hand: it is in {a}; the configured one is {b}.", mo_diff_cal: "Mode changed by hand: it is in {a}; the calendar says {b}.",
    mo_back: "Back to {b}",
  },
};
Object.assign(I18N.es, PO_I18N.es); Object.assign(I18N.en, PO_I18N.en);

// Frigate/COCO labels shown in plain words (the key itself stays visible as small text)
const LABELS = {
  es: { dog: "perro", cat: "gato", person: "persona", car: "auto", bicycle: "bicicleta", motorcycle: "moto", bird: "pájaro",
    horse: "caballo", bear: "oso", deer: "venado", fox: "zorro", raccoon: "mapache", squirrel: "ardilla", rabbit: "conejo",
    package: "paquete", truck: "camión", bus: "autobús", boat: "lancha", cow: "vaca", sheep: "borrego", face: "cara",
    license_plate: "placa" },
  en: {},
};

// human names of the most used config keys (others show the key itself)
const FIELDS = {
  es: { mode: "Modo configurado", allow_live: "Permitir mover la cámara", min_score: "Score mínimo", min_area: "Área mínima",
    cooldown: "Espera entre movimientos (s)", home_after: "Volver a HOME tras (s)", privacy_pose: "Pose de privacidad",
    assumed_pose: "Pose supuesta al arrancar", manual_step: "Paso manual", manual_hold_s: "Espera tras control manual (s)",
    allow_manual_in_privacy: "Permitir control manual en privacidad", geofence: "Geocerca", waypoints: "Puntos de patrulla",
    schedule: "Horario", person_policy: "Política con personas", profile: "Protocolos", targets: "Objetivos (lista completa)",
    target_overrides: "Ajustes de objetivos", mode_windows: "Calendario de modos", allow_person_tracking: "Permitir seguir personas",
    labels: "Etiquetas que disparan", dwell_s: "Tiempo dentro (s)", cooldown_s: "Espera entre alertas (s)",
    exclude_sub_labels: "Personas reconocidas (no disparan)", exempt_scope: "Alcance de la exención", welcome_alert: "Alerta de bienvenida",
    alert: "Alerta", enabled: "Activa", camera: "Cámara", template: "Plantilla", pan: "Rango horizontal (pan)", tilt: "Rango vertical (tilt)",
    speakers: "Bocinas", notify: "Mensaje (WhatsApp u otro)", clip: "Clip de video", steps: "Pasos (sonidos/voz)",
    max_seconds: "Duración máxima (s)", names: "Nombres para saludar", priority: "Prioridad", identity: "Identidad",
    max_moves_per_min: "Movimientos máximos por minuto", patrol_dwell: "Tiempo en cada punto de patrulla (s)", note: "Nota",
    frigate_zones: "Zonas de Frigate", days: "Días", dates: "Fechas", from: "Desde", to: "Hasta", home: "HOME" },
  en: { mode: "Configured mode", allow_live: "Allow moving the camera", min_score: "Min score", min_area: "Min area",
    cooldown: "Gap between moves (s)", home_after: "Back to HOME after (s)", privacy_pose: "Privacy pose",
    assumed_pose: "Assumed pose at start", manual_step: "Manual step", manual_hold_s: "Wait after manual control (s)",
    allow_manual_in_privacy: "Allow manual control in privacy", geofence: "Geofence", waypoints: "Waypoints",
    schedule: "Schedule", person_policy: "Person policy", profile: "Protocols", targets: "Targets (full list)",
    target_overrides: "Target adjustments", mode_windows: "Mode calendar", allow_person_tracking: "Allow following people",
    labels: "Labels that fire", dwell_s: "Time inside (s)", cooldown_s: "Gap between alerts (s)",
    exclude_sub_labels: "Recognised people (never fire)", exempt_scope: "Exemption scope", welcome_alert: "Welcome alert",
    alert: "Alert", enabled: "Enabled", camera: "Camera", template: "Template", pan: "Pan range", tilt: "Tilt range",
    speakers: "Speakers", notify: "Message (WhatsApp or other)", clip: "Video clip", steps: "Steps (sounds/voice)",
    max_seconds: "Max duration (s)", names: "Greeting names", priority: "Priority", identity: "Identity",
    max_moves_per_min: "Max moves per minute", patrol_dwell: "Time at each waypoint (s)", note: "Note",
    frigate_zones: "Frigate zones", days: "Days", dates: "Dates", from: "From", to: "To", home: "HOME" },
};

const MODES = ["off", "dry_run", "live", "privacy", "silent"];
const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const TABS = ["overview", "history", "poses", "protocols", "calendar", "camera", "zones", "alerts", "defaults", "backups", "journal", "raw"];
const ALERT_KEYS = [
  ["speakers", "string_list"], ["schedule", "time_list"], ["cooldown_s", "number"], ["max_seconds", "number"],
  ["notify", "json"], ["clip", "json"], ["steps", "json"], ["names", "json"], ["lead_s", "number"], ["tail_s", "number"],
];
const TARGET_FIELDS = { priority: "integer", min_score: "number", min_area: "number", identity: "string_list" };
const J_EVENTS = {
  alerts: ["alert_played", "alert_notified", "alert_clip_scheduled", "alert_clip", "alert_silenced", "alert_skipped", "silent_on", "silent_off", "config_reload"],
  decisions: ["decision", "zone_hit", "manual_ptz", "mode_set", "pause_set", "config_write", "home_reached", "search_episode",
    "patrol_step", "executed", "alert", "start"],
};

const esc = (v) => String(v === undefined || v === null ? "" : v).replace(/[&<>"']/g, (c) => (
  { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const clone = (o) => (o === undefined ? undefined : JSON.parse(JSON.stringify(o)));
const show = (v) => (v === undefined ? "" : typeof v === "string" ? v : JSON.stringify(v));
const isObj = (o) => o && typeof o === "object" && !Array.isArray(o);
const fmtScore = (v) => (v === null || v === undefined || v === "" || Number.isNaN(Number(v)) ? "?" : Number(v).toFixed(2));

// ---------------------------------------------------------------------------------------- JSON guidance + alert editors
// Built-in catalogue for the settings the schema only describes as free text. Formats come from tracker/alert_player.py
// (render / tone_steps / notify / schedule_clip), tracker/zones.py (CAL_KEYS) and docs/zone-alerts.md. A field is
// {k key, id i18n id (kl_<id> label, kd_<id> description), t number|integer|text|list, unit, min, max, def}.
// min/max are the panel's "sane" limits (the tracker itself only needs numbers); `def` is what the tracker uses when the key is absent.
const STEP_TYPES = ["beeps", "siren", "tone", "melody", "pause", "tts"];
const nf = (k, unit, min, max, def, extra) => ({ k, id: k, t: "number", unit, min, max, def, ...(extra || {}) });
const LVL = (def) => nf("level", "", 0, 1, def);
const STEP_CAT = {
  beeps: [nf("freq", "Hz", 100, 8000, 1200), nf("on", "s", 0.02, 5, 0.15), nf("off", "s", 0, 5, 0.15), nf("seconds", "s", 0.1, 30, 1), LVL(0.7)],
  siren: [nf("low", "Hz", 100, 4000, 600), nf("high", "Hz", 100, 4000, 1000), nf("period", "s", 0.2, 10, 1.4), nf("seconds", "s", 0.1, 30, 1), LVL(0.7)],
  tone: [nf("freq", "Hz", 50, 8000, 440), nf("seconds", "s", 0.1, 30, 1), LVL(0.7)],
  melody: [{ k: "notes", id: "notes", t: "notes", unit: "", req: true }, nf("decay", "", 0.5, 20, 4), LVL(0.7)],
  pause: [nf("seconds", "s", 0.05, 10, 1)],
  tts: [{ k: "text", id: "text", t: "text", req: true }, { k: "text_anon", id: "text_anon", t: "text" }, LVL(1)],
};
const stepExample = (type, lang) => clone({
  beeps: { type: "beeps", freq: 1200, on: 0.15, off: 0.15, seconds: 1.2 },
  siren: { type: "siren", low: 600, high: 1000, period: 1.4, seconds: 2.8 },
  tone: { type: "tone", freq: 440, seconds: 0.6 },
  melody: { type: "melody", notes: [[880, 0.2], [0, 0.1], [1175, 0.4]] },
  pause: { type: "pause", seconds: 0.25 },
  tts: { type: "tts", text: tr(lang, "ex_tts_text"), text_anon: tr(lang, "ex_tts_anon") },
}[type]);
const stepsExample = (lang) => [stepExample("beeps", lang), stepExample("pause", lang), stepExample("tts", lang)];
const CAP = 8;   // alert_player default max_seconds
const NOTIFY_F = [{ k: "to", id: "notify_to", t: "list" }, nf("min_gap_s", "s", 0, 86400, 120, { id: "notify_min_gap_s" }),
  { k: "title", id: "notify_title", t: "text" }, { k: "unknown_label", id: "notify_unknown_label", t: "text" },
  { ...nf("retries", "", 1, 20, 5, { id: "notify_retries" }), t: "integer" }, nf("retry_s", "s", 0, 300, 2, { id: "notify_retry_s" })];
const CLIP_F = [nf("pre_s", "s", 0, 600, 10), nf("post_s", "s", 0, 600, 10), nf("delay_s", "s", 0, 3600, 60),
  { ...nf("retries", "", 1, 10, 3, { id: "clip_retries" }), t: "integer" }, nf("retry_s", "s", 1, 600, 30, { id: "clip_retry_s" })];
const SPEAKER_F = [{ k: "codec", id: "sp_codec", t: "text", def: "opus", sugg: ["opus", "pcma"] },
  { ...nf("rate", "Hz", 8000, 48000, 16000, { id: "sp_rate" }), t: "integer" },
  { ...nf("header_rate", "Hz", 8000, 48000, undefined, { id: "sp_header_rate" }), t: "integer" },
  { k: "input", id: "sp_input", t: "text", def: "file" }];
const CAL_F = [nf("pan_units_per_frame", "", 0.1, 1000, undefined, { id: "cal_pan_units_per_frame", req: true }),
  nf("tilt_units_per_frame", "", 0.1, 1000, undefined, { id: "cal_tilt_units_per_frame", req: true }),
  { k: "pan_sign", id: "cal_pan_sign", t: "sign", def: -1 }, { k: "tilt_sign", id: "cal_tilt_sign", t: "sign", def: 1 }];
const SPEAKER_EXAMPLES = { opus_48k: { codec: "opus", rate: 48000 }, pcma_16k: { codec: "pcma", rate: 16000, header_rate: 8000, input: "speaker2x" } };
const ALERT_KEYSET = new Set(["speakers", "steps", "cooldown_s", "max_seconds", "lead_s", "tail_s", "schedule", "clip", "notify", "names", "comment", "note"]);
const ALERTS_TOP_KEYS = ["topics", "state_topics", "silent_notify", "alert_defaults", "go2rtc", "journal", "http", "tts", "notifiers", "speakers", "alerts"];
const TRACKER_TOP_KEYS = ["cameras", "defaults", "zone_alerts", "topic_prefix", "tracker_topic_prefix", "frigate_topic_prefix", "profiles_dir", "map_dir", "watchdog", "site", "config_service"];
const EDITOR_KEYS = ["steps", "notify", "clip", "names"];

const fieldsOf = (kind, type) => (kind === "steps" ? STEP_CAT[type] : kind === "notify" ? NOTIFY_F : kind === "clip" ? CLIP_F : kind === "speaker" ? SPEAKER_F : kind === "calibration" ? CAL_F : []);

// Python str.format_map as the player uses it on `text` / `text_anon`: only {name} has a value; {{ }} are literal braces
function fmtIssue(text) {
  const unknown = []; let i = 0;
  while (i < text.length) {
    const c = text[i];
    if (c === "{") {
      if (text[i + 1] === "{") { i += 2; continue; }
      const j = text.indexOf("}", i + 1); if (j < 0) return { bad: true, unknown };
      const f = text.slice(i + 1, j);
      if (!/^[A-Za-z_]\w*$/.test(f)) return { bad: true, unknown };
      if (f !== "name") unknown.push(f);
      i = j + 1; continue;
    }
    if (c === "}") { if (text[i + 1] === "}") { i += 2; continue; } return { bad: true, unknown }; }
    i++;
  }
  return { bad: false, unknown };
}
function notesText(n) { return Array.isArray(n) ? n.map((x) => (Array.isArray(x) ? x.join(":") : String(x))).join(", ") : ""; }
function notesParse(s) {   // "880:0.2, 0:0.1" -> [[880, 0.2], [0, 0.1]] (0 Hz = rest)
  const t = (s || "").trim(); if (!t) return null;
  return t.split(/[,;\n]+/).map((x) => x.trim()).filter(Boolean).map((p) => {
    const m = /^(\d+(?:\.\d+)?)\s*[:\s]\s*(\d+(?:\.\d+)?)$/.exec(p); if (!m) throw err("st_e_notes_fmt", p);
    return [Number(m[1]), Number(m[2])];
  });
}
// one issue = { path, key (i18n error), v (vars) }; the same shape for steps, speakers, notify, clip, calibration
const issue = (path, key, v) => ({ path, key, v: v || {} });
function numIssues(obj, fields, base, out) {
  for (const f of fields) {
    const v = obj[f.k]; if (v === undefined) continue;
    const p = base ? `${base}.${f.k}` : f.k;
    if (f.t === "number" || f.t === "integer") {
      if (typeof v !== "number" || !Number.isFinite(v)) out.push(issue(p, "g_e_num", { f: f.k }));
      else if (f.t === "integer" && !Number.isInteger(v)) out.push(issue(p, "err_int", { f: f.k }));
      else if (v < f.min || v > f.max) out.push(issue(p, "g_e_range", { f: f.k, min: f.min, max: f.max, u: f.unit ? ` ${f.unit}` : "" }));
    } else if (f.t === "sign") { if (v !== 1 && v !== -1) out.push(issue(p, "g_e_sign", { f: f.k })); }
    else if (f.t === "text") { if (typeof v !== "string") out.push(issue(p, "g_e_str", { f: f.k })); }
  }
}
function stepIssues(st, base) {
  const out = [];
  if (!isObj(st) || !STEP_TYPES.includes(st.type)) return [issue(base || "type", "st_e_type", { list: STEP_TYPES.join(", ") })];
  const b = base || ""; const P = (k) => (b ? `${b}.${k}` : k);
  numIssues(st, STEP_CAT[st.type].filter((f) => f.t === "number"), b, out);
  const known = new Set(["type", ...STEP_CAT[st.type].map((f) => f.k), "comment", "note"]);
  for (const k of Object.keys(st)) if (!known.has(k) && !k.startsWith("_")) out.push(issue(P(k), "g_e_unknown", { k, list: [...known].filter((x) => x !== "comment" && x !== "note").join(", ") }));
  if (st.type === "tts") {
    if (typeof st.text !== "string" || !st.text.trim()) out.push(issue(P("text"), "st_e_text"));
    for (const k of ["text", "text_anon"]) {
      if (st[k] === undefined) continue;
      if (typeof st[k] !== "string") { if (k !== "text") out.push(issue(P(k), "g_e_str", { f: k })); continue; }
      const fi = fmtIssue(st[k]);
      if (fi.bad) out.push(issue(P(k), "st_e_brace")); else if (fi.unknown.length) out.push(issue(P(k), "st_w_placeholder", { v: fi.unknown.join(", "), w: 1 }));
      if (k === "text_anon" && /\{name\}/.test(st[k])) out.push(issue(P(k), "st_w_anon_name", { w: 1 }));
    }
  }
  if (st.type === "melody") {
    if (!Array.isArray(st.notes) || !st.notes.length) out.push(issue(P("notes"), "st_e_notes"));
    else st.notes.forEach((n, i) => {
      if (!Array.isArray(n) || n.length !== 2 || typeof n[0] !== "number" || typeof n[1] !== "number") out.push(issue(`${P("notes")}[${i}]`, "st_e_notes_item", { i: i + 1 }));
      else if (n[0] < 0 || n[0] > 8000 || n[1] < 0.02 || n[1] > 5) out.push(issue(`${P("notes")}[${i}]`, "st_e_notes_range", { i: i + 1 }));
    });
  }
  return out;
}
const stepSeconds = (st) => (!isObj(st) ? 0 : st.type === "melody" ? (Array.isArray(st.notes) ? st.notes.reduce((a, n) => a + (Array.isArray(n) ? Number(n[1]) || 0 : 0), 0) : 0)
  : st.type === "tts" ? 0 : Number(st.seconds !== undefined ? st.seconds : 1) || 0);
function beepCount(st) {
  const s = Number(st.seconds !== undefined ? st.seconds : 1), per = Number(st.on !== undefined ? st.on : 0.15) + Number(st.off !== undefined ? st.off : 0.15);
  if (!(per > 0) || !(s > 0)) return 0;
  const full = Math.floor(s / per + 1e-9); return full + (s - full * per > 0.0005 ? 1 : 0);
}
const fmtN = (n) => String(Math.round(Number(n) * 100) / 100);
function stepSummary(lang, st) {
  if (!isObj(st)) return "?";
  switch (st.type) {
    case "beeps": { const n = beepCount(st); return tr(lang, n === 1 ? "sum_beeps_1" : "sum_beeps_n", { n, f: fmtN(st.freq !== undefined ? st.freq : 1200) }); }
    case "siren": return tr(lang, "sum_siren", { lo: fmtN(st.low !== undefined ? st.low : 600), hi: fmtN(st.high !== undefined ? st.high : 1000), s: fmtN(stepSeconds(st)) });
    case "tone": return tr(lang, "sum_tone", { f: fmtN(st.freq !== undefined ? st.freq : 440), s: fmtN(stepSeconds(st)) });
    case "melody": return tr(lang, "sum_melody", { n: Array.isArray(st.notes) ? st.notes.length : 0 });
    case "pause": return tr(lang, "sum_pause", { s: fmtN(stepSeconds(st)) });
    case "tts": { const t = String(st.text || ""); return tr(lang, "sum_tts", { t: t.length > 60 ? `${t.slice(0, 57)}…` : t }); }
    default: return String(st.type);
  }
}
function stepsSummary(lang, steps) {
  const l = (Array.isArray(steps) ? steps : []).filter(isObj); if (!l.length) return tr(lang, "sum_none");
  return l.map((s) => stepSummary(lang, s)).join(tr(lang, "sum_then"));
}
function speakerIssues(sp, base) {
  if (!isObj(sp)) return [issue(base, "g_e_obj")];
  const out = []; numIssues(sp, SPEAKER_F, base, out);
  const known = SPEAKER_F.map((f) => f.k);
  for (const k of Object.keys(sp)) if (!known.includes(k) && !k.startsWith("_") && k !== "comment") out.push(issue(`${base}.${k}`, "g_e_unknown", { k, list: known.join(", ") }));
  return out;
}
function objIssues(kind, o, base) {   // notify / clip
  if (o === null) return [];
  if (!isObj(o)) return [issue(base, "g_e_obj_null")];
  const out = []; const fs = fieldsOf(kind);
  numIssues(o, fs, base, out);
  if (kind === "notify" && o.to !== undefined && (!Array.isArray(o.to) || o.to.some((x) => typeof x !== "string"))) out.push(issue(`${base}.to`, "g_e_strlist", { f: "to" }));
  const known = fs.map((f) => f.k);
  for (const k of Object.keys(o)) if (!known.includes(k) && !k.startsWith("_") && k !== "comment") out.push(issue(`${base}.${k}`, "g_e_unknown", { k, list: known.join(", ") }));
  return out;
}
function namesIssues(n, base) {
  if (!isObj(n)) return [issue(base, "g_e_obj")];
  return Object.entries(n).filter(([, v]) => typeof v !== "string").map(([k]) => issue(`${base}.${k}`, "g_e_str", { f: k }));
}
function calibrationIssues(c, base) {
  if (!isObj(c)) return [issue(base || "calibration", "g_e_obj")];
  const out = [];
  for (const [cam, v] of Object.entries(c)) {
    const b = `${cam}`;
    if (!isObj(v)) { out.push(issue(b, "g_e_obj")); continue; }
    const known = [...CAL_F.map((f) => f.k), "comment", "_comment"];
    for (const f of CAL_F) if (f.req && v[f.k] === undefined) out.push(issue(`${b}.${f.k}`, "g_e_req", { f: f.k }));
    numIssues(v, CAL_F, b, out);
    for (const k of Object.keys(v)) if (!known.includes(k)) out.push(issue(`${b}.${k}`, "g_e_unknown", { k, list: CAL_F.map((f) => f.k).join(", ") }));
  }
  return out;
}
function alertIssues(a, speakers, name) {   // one alert (resolved or not): what the tracker/alert player would reject, plus numeric sanity
  if (!isObj(a)) return [issue(name, "g_e_obj")];
  const out = []; const b = (k) => k;
  for (const k of Object.keys(a)) if (!ALERT_KEYSET.has(k) && !k.startsWith("_")) out.push(issue(b(k), "g_e_unknown", { k, list: [...ALERT_KEYSET].filter((x) => x !== "comment" && x !== "note").join(", ") }));
  if (a.steps === undefined && Array.isArray(a.speakers) && a.speakers.length) out.push(issue("steps", "al_e_steps_req"));
  else if (a.steps !== undefined && !Array.isArray(a.steps)) out.push(issue("steps", "g_e_list"));
  else (a.steps || []).forEach((s, i) => out.push(...stepIssues(s, `steps[${i + 1}]`).map((x) => ({ ...x, step: i + 1 }))));
  for (const c of Array.isArray(a.speakers) ? a.speakers : []) if (!speakers || !(c in speakers)) out.push(issue("speakers", "al_e_speaker", { c }));
  if (a.speakers !== undefined && !Array.isArray(a.speakers)) out.push(issue("speakers", "g_e_strlist", { f: "speakers" }));
  if (a.schedule !== undefined && a.schedule !== null) {
    if (!Array.isArray(a.schedule)) out.push(issue("schedule", "g_e_list"));
    else for (const r of a.schedule) { if (typeof r !== "string" || !TIME_RANGE_RX.test(r)) out.push(issue("schedule", "e_time_list")); else if (r.slice(0, 5) === r.slice(6)) out.push(issue("schedule", "au_w_same", { w: 1 })); }
  }
  if (a.notify !== undefined) out.push(...objIssues("notify", a.notify, "notify"));
  if (a.clip !== undefined) out.push(...objIssues("clip", a.clip, "clip"));
  if (a.names !== undefined) out.push(...namesIssues(a.names, "names"));
  for (const k of ["cooldown_s", "max_seconds", "lead_s", "tail_s"]) if (a[k] !== undefined && a[k] !== null && (typeof a[k] !== "number" || a[k] < 0)) out.push(issue(k, "g_e_nonneg", { f: k }));
  return out;
}
// ---- Alerts tab: time-window editor model (alerts.json `schedule` = ["HH:MM-HH:MM", ...], local time, end < start crosses
// midnight, empty/absent = always: tracker/alert_player.window_ok). The JSON stays the single source of truth.
const SCHED_PICK_RX = /^([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)$/;
function schedRows(list) {   // strings -> editable rows; anything the pickers cannot show (24:00, junk) is kept verbatim
  return (Array.isArray(list) ? list : []).map((x) => { const m = SCHED_PICK_RX.exec(String(x)); return m ? { from: `${m[1]}:${m[2]}`, to: `${m[3]}:${m[4]}` } : { raw: String(x) }; });
}
function schedSerialize(rows) { return rows.map((r) => (r.raw !== undefined ? r.raw : `${r.from}-${r.to}`)); }
function schedWraps(r) { return r.raw === undefined && r.to < r.from; }
function schedMode(al) { return !("schedule" in al) ? "inherit" : Array.isArray(al.schedule) && al.schedule.length ? "windows" : "always"; }
function allAlertIssues(alerts) {   // [{where: "alert:a1"|"speaker:cam1"|"alerts", ...issue}]
  const out = []; if (!isObj(alerts)) return out;
  const spk = isObj(alerts.speakers) ? alerts.speakers : {};
  for (const [c, v] of Object.entries(spk)) out.push(...speakerIssues(v, c).map((x) => ({ where: `speaker:${c}`, ...x })));
  for (const k of Object.keys(alerts)) if (!ALERTS_TOP_KEYS.includes(k) && !k.startsWith("_") && k !== "comment") out.push({ where: "alerts", ...issue(k, "g_e_unknown", { k, list: ALERTS_TOP_KEYS.join(", ") }) });
  for (const k of ["notify", "clip"]) if (isObj(alerts.alert_defaults) && alerts.alert_defaults[k] !== undefined) out.push(...objIssues(k, alerts.alert_defaults[k], k).map((x) => ({ where: "alert_defaults", ...x })));
  for (const [n, a] of Object.entries(isObj(alerts.alerts) ? alerts.alerts : {})) out.push(...alertIssues(a, spk, n).map((x) => ({ where: `alert:${n}`, ...x })));
  return out;
}
// the steps of a play are cut at max_seconds - lead_s - tail_s (alert_player.render): say so before it happens
function stepsBudget(a, d) {
  const g = (k, def) => { const v = a[k] !== undefined && a[k] !== null ? a[k] : d && d[k] !== undefined && d[k] !== null ? d[k] : def; return Number(v) || 0; };
  const cap = g("max_seconds", CAP) - g("lead_s", 0.2) - g("tail_s", 0.6);
  const used = (Array.isArray(a.steps) ? a.steps : []).reduce((s, x) => s + stepSeconds(x), 0);
  const est = (Array.isArray(a.steps) ? a.steps : []).reduce((s, x) => s + stepEst(x), 0);
  const hasVoice = (Array.isArray(a.steps) ? a.steps : []).some((x) => isObj(x) && x.type === "tts");
  return { cap: Math.round(cap * 100) / 100, used: Math.round(used * 100) / 100, over: used > cap, est: Math.round(est * 100) / 100, overEst: est > cap + 1e-9, hasVoice,
    max: g("max_seconds", CAP), lead: g("lead_s", 0.2), tail: g("tail_s", 0.6) };
}

// ---- Alerts tab, sounds: note table, presets, duration estimates and the WebAudio plan.
// The plan mirrors tracker/alert_player.tone_steps (same envelopes) so the browser preview is a fair sketch of what the
// speaker gets; the speaker itself is band-limited (8 kHz PCMA on some cameras) and the voice (TTS) is rendered server-side.
const AU_DEF = "@defaults";   // pseudo alert name: the same editors also edit `alert_defaults`
const AU_EMPTY = Object.freeze({});
const AU_BUILTIN = { cooldown_s: 60, max_seconds: 8, lead_s: 0.2, tail_s: 0.6 };   // alert_player defaults when nothing is set
const AU_NUM = { cooldown_s: { unit: "s", min: 0, max: 86400, step: 1 }, max_seconds: { unit: "s", min: 1, max: 120, step: 0.5 },
  lead_s: { unit: "s", min: 0, max: 10, step: 0.1 }, tail_s: { unit: "s", min: 0, max: 10, step: 0.1 } };
const NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const NOTES = [];   // C4..B6 (equal temperament, A4 = 440 Hz), rounded to whole hertz like the examples in alert_player
for (let o = 4; o <= 6; o++) NOTE_NAMES.forEach((nm, i) => NOTES.push({ name: `${nm}${o}`, hz: Math.round(440 * Math.pow(2, (12 * (o + 1) + i - 69) / 12)) }));
const noteHz = (name) => { const n = NOTES.find((x) => x.name === name); return n ? n.hz : undefined; };
const hzNote = (hz) => { const h = Number(hz); if (!(h > 0)) return null; const n = NOTES.find((x) => Math.abs(x.hz - h) <= 1); return n ? n.name : null; };
const NOTE_DURS = [0.1, 0.2, 0.4, 0.8];
const TTS_CPS = 14;   // spoken characters per second (normal speed): an estimate, the real length depends on the voice
function ttsSeconds(text) {
  const t = String(text || "").replace(/\{name\}/g, "Maria").trim();
  return t ? Math.round((t.length / TTS_CPS + 0.4) * 10) / 10 : 0;
}
const stepEst = (st) => (isObj(st) && st.type === "tts" ? ttsSeconds(st.text) : stepSeconds(st));
const SOUND_PRESETS = [
  { id: "short", steps: () => [{ type: "beeps", freq: 1000, on: 0.15, off: 0.15, seconds: 0.9 }] },
  { id: "siren", steps: () => [{ type: "siren", low: 600, high: 1000, period: 1.4, seconds: 2.8 }] },
  { id: "bell", steps: () => [{ type: "melody", notes: [[noteHz("C5"), 0.15], [noteHz("E5"), 0.15], [noteHz("G5"), 0.15], [noteHz("C6"), 0.6]] }] },
  { id: "voice", steps: (lang) => [{ type: "beeps", freq: 1000, on: 0.15, off: 0.15, seconds: 0.6 }, { type: "pause", seconds: 0.25 }, { type: "tts", text: tr(lang, "au_pre_voice_text") }] },
];
function makeAudioCtx() { const AC = globalThis.AudioContext || globalThis.webkitAudioContext; if (!AC) return null; try { return new AC(); } catch (e) { return null; } }   // the ONLY place a context is created (always inside a click)
const TP_MAX_TEXT = 300;   // tts_preview.MAX_TEXT
const TP_SAMPLE = "Maria";   // tts_preview.SAMPLE_NAME
const AU_PREV_PEAK = 0.84;   // alert_player.PEAK
function soundPlan(st) {   // one step -> { dur, ev: [events], voice? } in seconds from the start of the step
  const g = (k, d) => { const v = st[k]; return v !== undefined && v !== null && v !== "" && Number.isFinite(Number(v)) ? Number(v) : d; };
  const lvl = g("level", st.type === "tts" ? 1 : 0.7) * AU_PREV_PEAK; const secs = Math.max(0, g("seconds", 1));
  switch (st.type) {
    case "pause": return { dur: secs, ev: [] };
    case "tts": return { dur: ttsSeconds(st.text), ev: [], voice: true };
    case "beeps": {
      const f = g("freq", 1200), on = Math.max(0.005, g("on", 0.15)), off = Math.max(0, g("off", 0.15)); const ev = [];
      for (let s = 0; s < secs - 1e-9 && ev.length < 400; s += on + off) ev.push({ k: "tone", t: s, d: Math.min(on, secs - s), f, g: lvl, a: 0.005, r: 0.005 });
      return { dur: secs, ev };
    }
    case "siren": return { dur: secs, ev: secs > 0 ? [{ k: "sweep", t: 0, d: secs, lo: g("low", 600), hi: g("high", 1000), per: Math.max(0.05, g("period", 1.4)), g: lvl }] : [] };
    case "tone": return { dur: secs, ev: secs > 0 ? [{ k: "tone", t: 0, d: secs, f: g("freq", 440), g: lvl, a: 0.01, r: 0.05 }] : [] };
    case "melody": {
      let t = 0; const ev = [];
      for (const n of Array.isArray(st.notes) ? st.notes : []) { const f = Array.isArray(n) ? Number(n[0]) || 0 : 0, d = Array.isArray(n) ? Number(n[1]) || 0 : 0; if (f > 0 && d > 0) ev.push({ k: "note", t, d, f, dec: g("decay", 4), g: lvl }); t += d; }
      return { dur: t, ev };
    }
    default: return { dur: 0, ev: [] };
  }
}
function planSteps(steps, cap) {   // whole alert: events cut at `cap` (alert_player cuts at max_seconds - lead_s - tail_s)
  const ev = [], items = []; let t = 0;
  for (const st of Array.isArray(steps) ? steps : []) {
    if (!isObj(st) || !STEP_CAT[st.type]) { items.push({ t0: t, dur: 0 }); continue; }
    const p = soundPlan(st); items.push({ t0: t, dur: p.dur, voice: !!p.voice });
    for (const e of p.ev) ev.push({ ...e, t: e.t + t });
    t += p.dur;
  }
  const lim = cap > 0 ? cap : Infinity; const out = [];
  for (const e of ev) { if (e.t >= lim) continue; out.push(e.t + e.d > lim ? { ...e, d: lim - e.t } : e); }
  return { ev: out, total: Math.min(t, lim), full: t, cut: t > lim + 1e-9, items };
}
const hiHz = (st) => (!isObj(st) ? 0 : Math.max(Number(st.freq) || 0, Number(st.high) || 0, Number(st.low) || 0, ...(Array.isArray(st.notes) ? st.notes.map((n) => (Array.isArray(n) ? Number(n[0]) || 0 : 0)) : [0])));

// guidance for the JSON text areas that stay (and for the editors' help): keys, types, defaults, example, check(text)
function jsonKind(v) { return v === null ? "null" : Array.isArray(v) ? "list" : typeof v === "object" ? "object" : typeof v; }
function parseErrLine(text, msg) {
  const m = /position (\d+)/.exec(msg || "") || /line (\d+)/.exec(msg || ""); if (!m) return "";
  if (/line/.test(m[0])) return ` (L${m[1]})`;
  const pos = Number(m[1]); return ` (L${text.slice(0, pos).split("\n").length})`;
}
function checkJsonText(key, text, expect, cams) {   // -> { ok, issues: [{path,key,v}], parsed }
  let v; const s = (text || "").trim();
  if (!s) return { ok: true, issues: [], parsed: null, empty: true };
  try { v = JSON.parse(s); } catch (e) { return { ok: false, issues: [issue("", "err_json", { v: `${e.message}${parseErrLine(s, e.message)}` })] }; }
  let is = [];
  if (key === "calibration") is = calibrationIssues(v);
  else if (key === "speakers") is = isObj(v) ? Object.entries(v).flatMap(([c, sp]) => speakerIssues(sp, c)) : [issue("speakers", "g_e_obj")];
  else if (key === "notify" || key === "clip") is = objIssues(key, v, key);
  else if (key === "names") is = namesIssues(v, key);
  else if (key === "steps") is = !Array.isArray(v) ? [issue("steps", "g_e_list")] : v.flatMap((st, i) => stepIssues(st, `steps[${i + 1}]`));
  else if (expect && expect !== "any" && jsonKind(v) !== expect && !(v === null)) is = [issue(key, "g_e_type", { want: expect, got: jsonKind(v) })];
  return { ok: !is.some((x) => !x.v.w), issues: is, parsed: v };
}
const JSON_EXAMPLES = {   // only formats documented in docs/configuration.md (reference) or the config docstrings
  waypoints: [{ name: "door", pose: [50, 10] }, { name: "sofa", pose: [20, 5] }],
  view_aliases: [{ names: ["wp1", "wp2"], keep: "wp1" }],
  target_overrides: { dog: { priority: 5, min_score: 0.5 }, cat: null },
  schedule: [{ name: "night", from: "22:00", to: "08:00", home: [1, 55], geofence: "off" }],
};
const JSON_EXPECT = { waypoints: "list", exit_hints: "list", view_aliases: "list", schedule: "list", targets: "list", mode_windows: "list", geofence: "object", ptz: "object", target_overrides: "object" };

function tr(lang, key, vars) {
  const d = I18N[lang] || I18N.es;
  let s = d[key] !== undefined ? d[key] : I18N.en[key] !== undefined ? I18N.en[key] : key;
  if (vars) s = s.replace(/\{(\w+)\}/g, (m, k) => (vars[k] === undefined ? m : String(vars[k])));
  return s;
}
const labelName = (lang, l) => (LABELS[lang] && LABELS[lang][l]) || l;
const fieldName = (lang, k) => (FIELDS[lang] && FIELDS[lang][k]) || null;

function langOf(hass) {
  let pref = null;
  try { pref = globalThis.localStorage && globalThis.localStorage.getItem("ptz_tracker_lang"); } catch (e) { pref = null; }
  if (pref === "es" || pref === "en") return pref;
  const l = String((hass && ((hass.locale && hass.locale.language) || hass.language)) || "es").toLowerCase();
  return l.startsWith("en") ? "en" : "es";
}

function err(key, v) { const e = new Error(tr("en", key, { v })); e.key = key; e.v = v; return e; }

function toInput(widget, v) {
  if (v === undefined || v === null) return "";
  if (widget === "pose" || widget === "range") return Array.isArray(v) ? v.join(", ") : show(v);
  if (widget === "string_list" || widget === "time_list") return Array.isArray(v) ? v.join(", ") : show(v);
  if (widget === "json") return JSON.stringify(v, null, 1);
  return String(v);
}

// mirror of protocol.parse_field (the tracker dry run validates again)
function parseInput(widget, raw) {
  const s = (raw || "").trim();
  if (s === "" || s === "null" || s === "none") return null;
  switch (widget) {
    case "boolean": if (/^(true|1|on|yes|s[ií])$/i.test(s)) return true; if (/^(false|0|off|no)$/i.test(s)) return false;
      throw err("err_bool");
    case "integer": { const n = Number(s); if (!Number.isInteger(n)) throw err("err_int"); return n; }
    case "number": { const n = Number(s.replace(",", ".")); if (Number.isNaN(n)) throw err("err_num"); return n; }
    case "pose": { const p = s.replace(/[[\]()]/g, "").split(/[,\s]+/).filter(Boolean).map(Number);
      if (p.length !== 2 || p.some(Number.isNaN)) throw err("err_pose"); return p; }
    case "range": { const p = s.replace(/[[\]()]/g, "").split(/[,\s]+/).filter(Boolean).map(Number);
      if (p.length !== 2 || p.some(Number.isNaN) || p[0] > p[1]) throw err("e_range"); return p; }
    case "string_list": return s.split(",").map((x) => x.trim()).filter(Boolean);
    case "time_list": { const l = s.split(",").map((x) => x.trim()).filter(Boolean);
      for (const r of l) if (!/^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-4]):[0-5]\d$/.test(r)) throw err("err_range", r);
      return l; }
    case "json": try { return JSON.parse(s); } catch (e) { throw err("err_json", e.message); }
    default: return s;
  }
}

// ---------------------------------------------------------------------------------------- protocol mirrors
function profileBody(entry) {   // mirror of protocol._profile_body
  if (!isObj(entry)) return {};
  const body = isObj(entry.camera) ? entry.camera : entry;
  const out = {};
  for (const [k, v] of Object.entries(body)) if (!["_comment", "comment", "why", "description", "name"].includes(k)) out[k] = v;
  return out;
}
const profileNames = (v) => (typeof v === "string" ? (v ? [v] : []) : Array.isArray(v) ? v.filter((x) => typeof x === "string") : []);
function catalogOf(cur) {
  const c = cur && cur.profiles;
  if (Array.isArray(c)) return Object.fromEntries(c.map((x) => (typeof x === "string" ? [x, {}] : [x.name, x])));
  return isObj(c) ? c : {};
}
// mirror of protocol.compose_profiles: first = base, the rest only add targets (with their min_score/min_area)
function composeProfiles(names, catalog) {
  if (!names.length) return {};
  const base = { ...profileBody(catalog[names[0]]) };
  const targets = (base.targets || []).map((t) => (typeof t === "string" ? { label: t } : { ...t }));
  const src = Object.fromEntries(targets.map((t) => [t.label, names[0]]));
  for (const n of names.slice(1)) {
    const extra = profileBody(catalog[n]);
    for (let t of extra.targets || []) {
      t = typeof t === "string" ? { label: t } : { ...t };
      if (t.label in src) continue;
      for (const k of ["min_score", "min_area"]) if ((t[k] === undefined || t[k] === null) && extra[k] !== undefined && extra[k] !== null) t[k] = extra[k];
      targets.push(t); src[t.label] = n;
    }
    if (extra.person_policy === "follow") base.person_policy = "follow";
  }
  base.targets = targets; base._src = src;
  return base;
}

// mirror of protocol.json_diff (named lists diff by name)
function jsonDiff(a, b, path = "") {
  const named = (l) => Array.isArray(l) && l.every((x) => isObj(x) && typeof x.name === "string") &&
    new Set(l.map((x) => x.name)).size === l.length;
  if (isObj(a) && isObj(b)) {
    const out = [];
    for (const k of [...new Set([...Object.keys(a), ...Object.keys(b)])].sort()) {
      const p = path ? `${path}.${k}` : k;
      if (!(k in a)) out.push({ path: p, op: "add", new: b[k] });
      else if (!(k in b)) out.push({ path: p, op: "remove", old: a[k] });
      else out.push(...jsonDiff(a[k], b[k], p));
    }
    return out;
  }
  if (Array.isArray(a) && Array.isArray(b)) {
    if (named(a) && named(b)) return jsonDiff(Object.fromEntries(a.map((x) => [x.name, x])), Object.fromEntries(b.map((x) => [x.name, x])), path);
    if (a.length === b.length && [...a, ...b].every((x) => typeof x === "object" && x !== null)) {
      const out = []; a.forEach((x, i) => out.push(...jsonDiff(x, b[i], `${path}[${i}]`))); return out;
    }
  }
  if (JSON.stringify(a) === JSON.stringify(b)) return [];
  return [{ path, op: "change", old: a, new: b }];
}

// ---- HOME / privacy pose slots. Layers replace whole keys (tracker/config.resolve_camera): protocol < site < camera, so a
// camera with an inherited geofence or schedule can only get its own HOME by owning a copy of that whole key.
const hasOwn = (o, k) => !!isObj(o) && Object.prototype.hasOwnProperty.call(o, k);
const asPose = (v) => (Array.isArray(v) && v.length === 2 && v.every((x) => typeof x === "number" && Number.isFinite(x)) ? v : null);
const fmtPose = (p) => p.map((x) => Math.round(x * 10) / 10).join(", ");
function layerOf(tracker, cur, cam, key) {   // {value, origin: camera | defaults | profile:<a+b> | builtin}
  const c = (tracker.cameras || []).find((x) => x.name === cam) || {}; const d = tracker.defaults || {};
  if (hasOwn(c, key)) return { value: c[key], origin: "camera" };
  if (hasOwn(d, key)) return { value: d[key], origin: "defaults" };
  const names = profileNames(c.profile || d.profile); const comp = composeProfiles(names, catalogOf(cur));
  if (hasOwn(comp, key)) return { value: comp[key], origin: `profile:${names.join("+")}` };
  const sch = ((((cur || {}).schema || {}).camera) || {})[key];
  return { value: isObj(sch) ? sch.default : undefined, origin: "builtin" };
}
// One slot = one place where the tracker reads a parking pose. Mirrors controller._profile_gf: a schedule entry without
// `home` uses the base geofence's HOME, unless it brings its own geofence ("off" has no HOME at all).
function poseSlots(tracker, cur, cam, st) {
  const lay = (k) => layerOf(tracker, cur, cam, k); const s = st || {};
  const moving = s.mode === "live" || s.mode === "silent";
  const geoHome = (geo, prof) => {
    if (hasOwn(geo, "home")) return { value: asPose(geo.home), map: false };
    const map = !!(geo.from_map && geo.home_from_map !== false);      // only the tracker reads the map file
    return { value: map && s.profile === prof ? asPose(s.home) : null, map };
  };
  const g = lay("geofence"); const geo = isObj(g.value) ? g.value : {}; const sl = lay("schedule"); const list = Array.isArray(sl.value) ? sl.value : [];
  const prof = s.profile || (list.length ? null : "base");
  const inh = (o) => o !== "camera" && o !== "builtin";
  const b = geoHome(geo, "base");
  const out = [{ id: "home", kind: "home", name: "", value: b.value, map: b.map, origin: g.origin, own: g.origin === "camera" && !b.map && !!b.value,
    copies: inh(g.origin) ? "geo" : null, active: moving && prof === "base", rest: list.length > 0 }];
  list.forEach((p, i) => {
    if (!isObj(p)) return;
    const direct = Array.isArray(p.home) && p.home.length ? asPose(p.home) : null; const pg = p.geofence;
    const own = !!direct || pg === "off" || !!isObj(pg); const h = direct ? { value: direct, map: false } : pg === "off" ? { value: null, map: false } : isObj(pg) ? geoHome(pg, p.name) : b;
    out.push({ id: `sch:${i}`, kind: "schedule", name: String(p.name || i + 1), from: p.from, to: p.to, value: h.value, map: h.map, fromBase: !own, origin: sl.origin,
      own: sl.origin === "camera" && own && !h.map && !!h.value, copies: inh(sl.origin) ? "sch" : null, active: moving && prof === p.name });
  });
  const pv = lay("privacy_pose");
  out.push({ id: "privacy", kind: "privacy", name: "", value: asPose(pv.value), map: false, origin: pv.origin, own: pv.origin === "camera" && !!asPose(pv.value), copies: null, active: s.mode === "privacy" });
  return out;
}
function applySlotPose(tracker, cur, cam, id, pose) {   // writes ONLY this camera
  const c = (tracker.cameras || []).find((x) => x.name === cam); if (!c) return false;
  if (id === "privacy") { c.privacy_pose = pose; return true; }
  if (id === "home") { const g = layerOf(tracker, cur, cam, "geofence").value; c.geofence = { ...(isObj(g) ? clone(g) : {}), home: pose }; return true; }
  const l = clone(layerOf(tracker, cur, cam, "schedule").value); const i = Number(id.slice(4));
  if (!Array.isArray(l) || !isObj(l[i])) return false;
  l[i].home = pose; c.schedule = l; return true;
}
// a manual override that hides another mode: what runs now and what the camera returns to (calendar window or `mode`)
function overrideInfo(s, w) {
  if (!s || !s.override) return null;
  const back = (w && w.mode) || s.configured_mode;
  return back && back !== s.override ? { now: s.override, back, cal: !!(w && w.mode) } : null;
}

// "Monday, Tuesday 09:00–12:00: silent surveillance"
function windowText(lang, w) {
  const days = (w.days || []).filter((d) => DAYS.includes(d));
  let when;
  if (days.length === 7 || (!days.length && !(w.dates || []).length)) when = tr(lang, "every_day");
  else if (days.length) when = days.map((d) => tr(lang, `day_${d}`)).join(", ");
  else when = "";
  if ((w.dates || []).length) when = `${when ? `${when}, ` : ""}${tr(lang, "cal_on_dates", { d: w.dates.join(", ") })}`;
  const wraps = w.from && w.to && w.to <= w.from && w.to !== "24:00";
  const mode = tr(lang, `mode_${w.mode}`);
  const lock = w.lock === true || w.locked === true ? ` ${tr(lang, "cal_locked")}` : "";
  return `${when} ${w.from || "?"}–${w.to || "?"}${wraps ? ` ${tr(lang, "cal_next_day")}` : ""}: ${lang === "es" ? mode.toLowerCase() : mode}${lock}`;
}
function windowErrors(w) {
  const errs = []; const hhmm = /^([01]\d|2[0-3]):[0-5]\d$/;
  if (!w.from || !w.to) errs.push(["cal_err_need"]);
  else if (!hhmm.test(w.from || "") || !(hhmm.test(w.to || "") || w.to === "24:00")) errs.push(["cal_err_time"]);
  else if (w.from === w.to) errs.push(["cal_err_same"]);
  for (const d of w.dates || []) if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) errs.push(["cal_err_date", d]);
  return errs;
}

// "tracker.json.bak-20260101-120000-panel" -> {file, date, origin}
function backupInfo(name) {
  const m = /^(tracker|alerts)\.json\.bak-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})(?:-(.+))?$/.exec(name || "");
  if (!m) return { file: null, date: null, origin: null };
  return { file: m[1], date: new Date(+m[2], +m[3] - 1, +m[4], +m[5], +m[6], +m[7]), origin: m[8] || "" };
}
function fmtDate(lang, d) {
  if (!(d instanceof Date) || Number.isNaN(d.getTime())) return "";
  try {
    return d.toLocaleString(lang === "es" ? "es-MX" : "en-US", { weekday: "short", day: "numeric", month: "short", year: "numeric",
      hour: "2-digit", minute: "2-digit" });
  } catch (e) { return d.toISOString(); }
}
const fmtTime = (lang, epoch) => (epoch ? new Date(epoch * 1000).toLocaleTimeString(lang === "es" ? "es-MX" : "en-US", { hour: "2-digit", minute: "2-digit" }) : "");

// one human sentence per journal row
function journalText(lang, it) {
  const T = (k, v) => tr(lang, k, v);
  const hit = it.hit || {};
  const a = it.alert || hit.alert || "";
  switch (it.event) {
    case "alert_played": case "alert_notified": case "alert_clip": case "alert_silenced": case "alert_clip_scheduled":
      // a failed export must never read as "exported"
      return T(it.event === "alert_clip" && !((it.http === 200 || it.http === 202) && it.export_id) ? "ev_alert_clip_failed" : `ev_${it.event}`, { a }) + (hit.zone ? ` · ${T("zone").toLowerCase()} ${hit.zone}` : "") +
        (hit.label ? ` · ${labelName(lang, hit.label)}${hit.score ? ` ${fmtScore(hit.score)}` : ""}` : "") +
        (it.identity ? ` · ${it.identity}` : "");
    case "alert_skipped": return T("ev_alert_skipped", { a, r: it.reason || "" });
    case "config_write": return T("ev_config_write", { r: it.reason ? `(${it.reason})` : "" });
    case "zone_hit": return T("ev_zone_hit", { z: it.zone || "", l: labelName(lang, it.label || ""), s: it.score ? fmtScore(it.score) : "" });
    case "manual_ptz": return T("ev_manual_ptz", { a: it.action || "", r: it.ok ? T("ptz_ok") : `${T("ptz_refused")} ${it.reason || ""}` });
    case "manual_hold_end": return T("ev_manual_hold_end", { r: it.reason || "" });
    case "mode_set": return T("ev_mode_set", { m: T(`mode_${it.requested || it.mode}`) });
    case "mode": return T("ev_mode", { m: T(`mode_${it.mode}`) });
    case "pause_set": return T("ev_pause_set", { v: it.paused ? T("on") : T("off") });
    case "wp_reached": return T("ev_wp_reached", { d: show(it.dest) });
    case "executed": return T("ev_executed", { a: show(it.action) });
    case "search_episode": return T("ev_search_episode", { o: show(it.outcome) });
    case "patrol_interrupted": return T("ev_patrol_interrupted", { r: it.reason || "" });
    case "alert": return T("ev_alert", { a: show(it.alert) });
    case "decision": { const d = it.decision || {};
      return T("ev_decision", { s: d.state ? tr(lang, `st_${d.state}`) : "", r: d.reason || d.action || "" }); }
    default: {
      const k = `ev_${it.event}`; const s = tr(lang, k);
      return s === k ? String(it.event || "") : s;
    }
  }
}

// ---- paths of jsonDiff ("tracker.cameras.cam1.mode_windows[0].note"; named lists are addressed by `name`)
function pathTokens(path) {
  const out = [];
  for (const part of String(path).split(".")) {
    const m = /^(.*?)((?:\[\d+\])*)$/.exec(part);
    if (m[1] !== "") out.push(m[1]);
    for (const ix of (m[2].match(/\d+/g) || [])) out.push(Number(ix));
  }
  return out;
}
function childOf(o, k) {
  if (o === undefined || o === null || typeof o !== "object") return undefined;
  if (Array.isArray(o) && typeof k === "string") return o.find((x) => isObj(x) && x.name === k);
  return o[k];
}
function getPath(o, path) { let x = o; for (const k of pathTokens(path)) { x = childOf(x, k); if (x === undefined) return undefined; } return x; }
function setPath(o, path, v, remove = false) {
  const ks = pathTokens(path); let x = o;
  for (let i = 0; i < ks.length - 1; i++) {
    let n = childOf(x, ks[i]);
    if (n === undefined) { if (Array.isArray(x) && typeof ks[i] === "string") return false; n = typeof ks[i + 1] === "number" ? [] : {}; x[ks[i]] = n; }
    x = n;
  }
  const k = ks[ks.length - 1];
  if (Array.isArray(x) && typeof k === "string") {
    const idx = x.findIndex((e) => isObj(e) && e.name === k);
    if (remove) { if (idx >= 0) x.splice(idx, 1); } else if (idx >= 0) x[idx] = clone(v); else x.push(clone(v));
    return true;
  }
  if (remove) { if (Array.isArray(x)) x.splice(k, 1); else delete x[k]; } else x[k] = clone(v);
  return true;
}
// A draft made on an older config version, against the new one. With its base: re-apply only MY edits (ops of
// base -> draft) that the new version does not already contain. Without a base (older panel): "applied" when the
// new version only ADDS to the draft (somebody saved the same change, maybe with extras).
function staleDraft(base, draft, cur) {
  if (base) {
    const ops = jsonDiff(base, draft); const work = clone(cur); let pending = 0;
    for (const op of ops) {
      const now = getPath(cur, op.path);
      const done = op.op === "remove" ? now === undefined : JSON.stringify(now) === JSON.stringify(op.new);
      if (done) continue;
      pending += 1; setPath(work, op.path, op.new, op.op === "remove");
    }
    return { kind: pending ? "partial" : "applied", ops, pending, work };
  }
  const ops = jsonDiff(cur, draft);
  if (!ops.length || jsonDiff(draft, cur).every((d) => d.op === "add")) return { kind: "applied", ops: [], pending: 0, work: clone(cur) };
  return { kind: "legacy", ops, pending: ops.length, work: clone(draft) };
}

// tracker / hub messages in plain Spanish (English UI shows them as they are)
const ERR_ES = [
  [/config changed (?:elsewhere|meanwhile)/i, () => "la configuración cambió en otro lado: tu borrador es de una versión anterior"],
  [/conflict/i, () => "la configuración cambió en otro lado mientras revisabas"],
  [/preview this exact change/i, () => "primero pulsa «Revisar» con estos mismos cambios"],
  [/mode_windows\[(\d+)\]: from and to are equal/i, (m) => `horario ${+m[1] + 1}: «Desde» y «Hasta» son iguales`],
  [/mode_windows\[(\d+)\]: (from|to) must be HH:MM/i, (m) => `horario ${+m[1] + 1}: hora inválida (usa HH:MM)`],
  [/mode_windows\[(\d+)\]: days must be/i, (m) => `horario ${+m[1] + 1}: días inválidos`],
  [/zone (\S+): give both pan and tilt/i, (m) => `zona ${m[1]}: da pan y tilt juntos, o ninguno (toda la imagen)`],
  [/zone (\S+): camera '?([^' ]+)'? has no calibration/i, (m) => `zona ${m[1]}: la cámara ${m[2]} no tiene calibración (elige «Toda la imagen» o calibra la cámara)`],
  [/zone (\S+): unknown camera '?([^' ]+)'?/i, (m) => `zona ${m[1]}: cámara desconocida ${m[2]}`],
  [/zone (\S+): unknown template '?([^' ]+)'?/i, (m) => `zona ${m[1]}: plantilla desconocida ${m[2]}`],
  [/zone (\S+): unknown keys (.*)/i, (m) => `zona ${m[1]}: claves desconocidas ${m[2]}`],
  [/zone (\S+): frigate_zones must be/i, (m) => `zona ${m[1]}: «zonas de Frigate» debe ser una lista de nombres`],
  [/duplicate zone names/i, () => "hay dos zonas con el mismo nombre"],
  [/did not answer|timed out|timeout/i, () => "el tracker no respondió a tiempo"],
  [/writes disabled|read-only/i, () => "el servicio de configuración es de solo lectura (config_service.allow_write)"],
];
function humanErr(lang, msg) {
  const s = show(msg);
  if (lang !== "es") return s;
  for (const [rx, f] of ERR_ES) { const m = rx.exec(s); if (m) return `${f(m)} (${s})`; }
  return s;
}
const PTZ_ES = [
  [/^at HOME$/i, () => "en HOME"], [/^moved (\d+) command/i, (m) => `se movió ${m[1]} paso(s)`], [/^moved$/i, () => "se movió"],
  [/^stop sent; running '(\w+)' cancelled/i, () => "detenida; se canceló el movimiento en curso"], [/^stop sent/i, () => "detenida"],
  [/hold ended/i, () => "vuelve al modo automático"], [/no manual hold active/i, () => "no había control manual activo"],
  [/replaced by a newer (?:manual )?command/i, () => "reemplazada por tu orden nueva"],
  [/mode privacy: privacy wins/i, () => "se activó el modo privacidad: gana la privacidad"],
  [/mode privacy/i, () => "la cámara está en modo privacidad"], [/camera paused/i, () => "la cámara está en pausa"],
  [/mode dry_run/i, () => "modo prueba: no mueve el motor"], [/mode off/i, () => "modo apagado"],
  [/already at target/i, () => "ya estaba en esa pose"], [/^at target/i, () => "en la pose pedida"],
  [/as close as the geofence allows/i, () => "lo más cerca que permite la geocerca"],
  [/forbidden/i, () => "cae en una zona prohibida"], [/refused by the geofence|geofence/i, () => "fuera de la geocerca (zona permitida)"],
  [/unknown waypoint/i, () => "punto de patrulla desconocido"], [/camera busy/i, () => "la cámara estaba ocupada con un movimiento automático"],
  [/pose unknown/i, () => "no se conoce la pose de la cámara"], [/motor error/i, () => "error del motor"],
  [/no answer|did not answer|timeout/i, () => "el tracker no respondió"],
];
function ptzReason(lang, r) {
  let s = show(r);
  if (lang !== "es" || !s) return s;
  let pre = "";
  const hm = /^HOME not reached: (.*)$/i.exec(s); if (hm) { pre = "no llegó a HOME: "; s = hm[1]; }
  const clamp = /clamped/i.test(s) && !/forbidden|refused/i.test(s) ? "; limitado por la geocerca" : "";
  for (const [rx, f] of PTZ_ES) { const m = rx.exec(s); if (m) return `${pre}${f(m)}${clamp}`; }
  return pre + s;
}
const ZONE_NAME_RX = /^[A-Za-z0-9_-]+$/;
const TIME_RANGE_RX = /^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-4]):[0-5]\d$/;
function rangeErr(v) {
  if (v === undefined || v === null) return null;
  if (!Array.isArray(v) || v.length !== 2 || v.some((x) => typeof x !== "number" || Number.isNaN(x)) || v[0] > v[1]) return "e_range";
  return null;
}

// ==================================================================================================== alert history
// The "History" tab: one card per INCIDENT (Frigate object + alert), built from the alert journal rows
// (alert_played / alert_silenced / alert_skipped / alert_notified / alert_clip_scheduled / alert_clip). Pure functions
// (no DOM) so the Node tests exercise them directly. Design reference: docs/alert-history.es.md.
const H_MERGE_S = 900;                 // same object + same alert within 15 min = one incident ("Sonó 3 veces")
const H_TEST_MERGE_S = 60;             // rows without a Frigate object (manual tests) merge within 1 min
// identity wording, calibrated on a real journal: named identities scored 0.90-1.00 (median 0.93), anonymous
// candidates 0.85-0.89 (Frigate never sub-labels below its recognition_threshold, here 0.85), so bands under 0.85
// never occur. Known: >= 0.95 "muy alta", >= 0.90 "alta", below (a zone with a lower welcome_named_min) "media";
// a candidate is never presented as known: "sin confirmar". One place to tune.
const H_CONF_VERY_HIGH = 0.95, H_CONF_HIGH = 0.90;
const H_PAGE_ROWS = 150, H_POLL_ROWS = 100, H_MIN_RESULTS = 10, H_AUTO_PAGES = 5;
const H_EVENTS = new Set(["alert_played", "alert_silenced", "alert_skipped", "alert_notified", "alert_clip_scheduled", "alert_clip"]);
const H_TRIGGERS = new Set(["alert_played", "alert_silenced", "alert_skipped"]);
const H_SIGN_MARGIN_MS = 30000;        // re-sign a media link this long before it expires

const num = (v) => (typeof v === "number" && Number.isFinite(v) ? v : null);
function hRowTs(r) { const h = r.hit || {}; return num(r.ts) !== null ? r.ts : num(h.ts) !== null ? h.ts : num(r.end); }
function hEventTs(r) { const h = r.hit || {}; return num(h.ts) !== null ? h.ts : hRowTs(r); }
function hRowId(r) {
  const h = r.hit || {};
  return [r.event, r.ts !== undefined ? r.ts : "", h.obj_id || "", r.export_id || "", r.message_id || "", r.alert || "", r.start || ""].join("|");
}
function humanName(s) { s = String(s || "").replace(/[_-]+/g, " ").trim(); return s ? s[0].toUpperCase() + s.slice(1) : ""; }
const capName = (s) => { s = String(s || "").trim(); return s ? s[0].toUpperCase() + s.slice(1) : ""; };

// the alert's effective notify / clip (alert_defaults merged one level deep, like the alert player does)
function alertInfo(alertsDoc, name) {
  const a = (alertsDoc && alertsDoc.alerts && alertsDoc.alerts[name]) || null;
  const d = (alertsDoc && alertsDoc.alert_defaults) || {};
  if (!a) return { known: false, clip: isObj(d.clip) ? d.clip : null, notify: isObj(d.notify) ? d.notify : null, title: "" };
  const merge = (k) => (a[k] === null || a[k] === false ? null : isObj(a[k]) || isObj(d[k]) ? { ...(isObj(d[k]) ? d[k] : {}), ...(isObj(a[k]) ? a[k] : {}) } : null);
  const notify = merge("notify");
  return { known: true, clip: merge("clip"), notify, title: (notify && notify.title) || "" };
}
function clipWaitS(clip) {
  const c = clip || {};
  const f = (k, dflt) => (num(Number(c[k])) !== null && c[k] !== undefined && c[k] !== null ? Number(c[k]) : dflt);
  return f("delay_s", 60) + f("post_s", 10) + f("retries", 3) * (f("retry_s", 30) + 20);
}

// rows (any order, may repeat) -> incidents (oldest first; callers sort)
function groupIncidents(rows) {
  const seen = new Set(); const list = [];
  for (const r of rows || []) {
    if (!r || !H_EVENTS.has(r.event)) continue;
    const id = hRowId(r); if (seen.has(id)) continue; seen.add(id);
    const t = hEventTs(r); if (t === null) continue;
    list.push({ r, t });
  }
  list.sort((a, b) => a.t - b.t);
  const open = new Map(); const out = []; const count = new Map();
  for (const { r, t } of list) {
    const h = r.hit || {}; const oid = h.obj_id || ""; const alert = r.alert || h.alert || "";
    const cam = h.camera || r.camera || "";
    const base = oid ? `${oid}|${alert}` : `t|${alert}|${cam}`;
    let inc = open.get(base);
    const gap = oid ? H_MERGE_S : H_TEST_MERGE_S;
    if (inc && H_TRIGGERS.has(r.event) && t - inc.last > gap) inc = null;
    if (inc && !oid && !H_TRIGGERS.has(r.event) && t - inc.last > H_MERGE_S) inc = null;
    if (!inc) {
      const n = (count.get(base) || 0) + 1; count.set(base, n);
      inc = { key: n > 1 ? `${base}#${n}` : base, obj_id: oid, alert, camera: cam, first: t, last: t, rows: [] };
      open.set(base, inc); out.push(inc);
    }
    inc.rows.push(r); inc.last = Math.max(inc.last, t);
    if (!inc.camera && cam) inc.camera = cam;
  }
  return out;
}

function identityOf(rows, label) {
  let known = null, cand = null, later = null;
  for (const r of rows) {
    const h = r.hit || {};
    if (h.identity && !known) known = { name: String(h.identity), score: num(h.identity_score) };
    else if (h.candidate && !cand) cand = { name: String(h.candidate), score: num(h.identity_score) };
    if (r.event === "alert_notified" && typeof r.identity === "string" && r.identity && !later) later = r.identity;
  }
  if (known) return { kind: "known", ...known };
  if (cand) return { kind: "candidate", ...cand };
  if (label && label !== "person") return { kind: "na" };
  if (later) { const nm = later.replace(/\?.*$/, "").trim(); if (nm) return { kind: "later", name: nm, score: null }; }
  return { kind: "unknown" };
}
function confWord(score) {
  if (score === null || score === undefined) return "";
  return score >= H_CONF_VERY_HIGH ? "very_high" : score >= H_CONF_HIGH ? "high" : "medium";
}

// clip of an incident: none | pending | checking | processing | ready | failed | lost | expired
function clipState(rows, ctx) {
  const now = ctx.now; const info = ctx.info || {};
  const sounded = rows.some((r) => r.event === "alert_played" || r.event === "alert_silenced");
  const clips = rows.filter((r) => r.event === "alert_clip");
  const sched = rows.filter((r) => r.event === "alert_clip_scheduled");
  const ok = clips.filter((c) => (c.http === 200 || c.http === 202) && c.export_id);
  if (ok.length) {
    const c = ok[ok.length - 1]; const st = (ctx.exportStates || {})[c.export_id];
    const dur = num(c.end) !== null && num(c.start) !== null ? Math.round(c.end - c.start) : null;
    const state = st === "ready" ? "ready" : st === "processing" ? "processing" : st === "expired" ? "expired" : "checking";
    return { state, export_id: c.export_id, dur, start: c.start, end: c.end };
  }
  if (clips.length) {
    const c = clips[clips.length - 1];
    return { state: "failed", reason: /no recordings/i.test(String(c.message || "")) ? "norec" : "error" };
  }
  if (!sounded && !sched.length) return { state: "none", why: rows.some((r) => r.event === "alert_skipped") ? "skipped" : "noclip" };
  if (!sched.length && !info.clip) return { state: "none", why: "noclip" };
  const t0 = Math.min(...rows.map((r) => hEventTs(r)).filter((x) => x !== null));
  const due = sched.length ? Math.max(...sched.map((s) => num(s.due) || (hRowTs(s) || t0) + clipWaitS(info.clip))) : t0 + 2 * clipWaitS(info.clip);
  return now <= due + 60 ? { state: "pending", due } : { state: "lost" };
}

function deriveIncident(inc, ctx) {
  const rows = inc.rows; const trig = rows.find((r) => H_TRIGGERS.has(r.event)) || rows[0];
  const h = trig.hit || rows.map((r) => r.hit).find(Boolean) || {};
  const info = alertInfo(ctx.alerts, inc.alert);
  const label = h.label || "";
  const sound = { played: 0, silenced: 0, skipped: 0, speakers: [] };
  for (const r of rows) {
    if (r.event === "alert_played") { sound.played++; for (const x of r.results || []) if (x && x.camera && !sound.speakers.includes(x.camera)) sound.speakers.push(x.camera); }
    if (r.event === "alert_silenced") sound.silenced++;
    if (r.event === "alert_skipped") sound.skipped++;
  }
  const sounded = sound.played + sound.silenced > 0;
  const nrows = rows.filter((r) => r.event === "alert_notified");
  let notify = "none";
  if (nrows.length) notify = nrows.some((n) => n.http === 200 || n.http === 201) ? "sent" : "failed";
  else if (sounded && info.notify && ctx.now - inc.first < 180) notify = "pending";
  const detected = inc.obj_id && num(parseFloat(inc.obj_id)) !== null && parseFloat(inc.obj_id) > 1e9 ? parseFloat(inc.obj_id) : null;
  return { key: inc.key, obj_id: inc.obj_id, alert: inc.alert, camera: inc.camera || h.camera || "", zone: h.zone || "", label,
    score: num(h.score), ts: inc.first, last: inc.last, detected, test: !inc.obj_id || !!h.test, rows,
    identity: identityOf(rows, label), sound, sounded, notify, clip: clipState(rows, { ...ctx, info }), info };
}

function buildIncidents(rows, ctx) {
  const list = groupIncidents(rows).map((i) => deriveIncident(i, ctx));
  const byObj = new Map();
  for (const i of list) if (i.obj_id) byObj.set(i.obj_id, [...(byObj.get(i.obj_id) || []), i.key]);
  for (const i of list) i.also = i.obj_id ? byObj.get(i.obj_id).filter((k) => k !== i.key) : [];
  return list.sort((a, b) => b.ts - a.ts || String(a.obj_id).localeCompare(String(b.obj_id)));
}

const hIsUnknown = (i) => i.label === "person" && i.identity.kind !== "known";
function filterIncidents(list, f) {
  f = f || {};
  return list.filter((i) => (!f.camera || i.camera === f.camera) && (!f.alert || i.alert === f.alert)
    && (!f.person || (f.person === "__unknown" ? hIsUnknown(i) : i.identity.kind === "known" && i.identity.name === f.person))
    && (!f.unknownOnly || hIsUnknown(i)) && (f.showSkipped || i.sounded)
    && (f.from === null || f.from === undefined || i.ts >= f.from) && (f.to === null || f.to === undefined || i.ts < f.to));
}
// range preset -> {from, to} epoch seconds (local days)
function hRange(f, nowMs) {
  const d0 = new Date(nowMs); d0.setHours(0, 0, 0, 0); const mid = d0.getTime() / 1000;
  switch (f.range) {
    case "today": return { from: mid, to: null };
    case "yesterday": { const y = new Date(d0); y.setDate(y.getDate() - 1); return { from: y.getTime() / 1000, to: mid }; }
    case "30d": return { from: nowMs / 1000 - 30 * 86400, to: null };
    case "custom": {
      const p = (s) => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || ""); return m ? new Date(+m[1], +m[2] - 1, +m[3]).getTime() / 1000 : null; };
      const a = p(f.dateFrom), b = p(f.dateTo);
      return { from: a !== null ? a : nowMs / 1000 - 7 * 86400, to: b !== null ? b + 86400 : null };
    }
    default: return { from: nowMs / 1000 - 7 * 86400, to: null };
  }
}
function hClientFilterCount(f) {
  return ["camera", "alert", "person"].filter((k) => f[k]).length + (f.unknownOnly ? 1 : 0) + (f.showSkipped ? 1 : 0);
}
function hTime(lang, epoch) {
  return new Date(epoch * 1000).toLocaleTimeString(lang === "es" ? "es-MX" : "en-GB", { hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
}
function hDayLabel(lang, epoch, nowMs) {
  const d = new Date(epoch * 1000); const t = new Date(nowMs); t.setHours(0, 0, 0, 0);
  const dd = new Date(d); dd.setHours(0, 0, 0, 0);
  const days = Math.round((t - dd) / 86400000);
  if (days === 0) return tr(lang, "h_today");
  if (days === 1) return tr(lang, "h_yesterday");
  return d.toLocaleDateString(lang === "es" ? "es-MX" : "en-GB", { weekday: "short", day: "numeric", month: "short" });
}
function hWhen(lang, epoch, nowMs) {
  const age = nowMs / 1000 - epoch;
  const rel = age < 60 ? tr(lang, "h_just_now") : age < 3600 ? tr(lang, "h_min_ago", { n: Math.floor(age / 60) }) : "";
  const abs = `${hDayLabel(lang, epoch, nowMs)} ${hTime(lang, epoch)}`;
  return rel ? `${abs} · ${rel}` : abs;
}
function hAbs(lang, epoch) {
  try {
    return new Date(epoch * 1000).toLocaleString(lang === "es" ? "es-MX" : "en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric",
      hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
  } catch (e) { return new Date(epoch * 1000).toISOString(); }
}
const pct = (s) => `${Math.round(s * 100)} %`;

class PtzTrackerPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.tab = "overview";
    this.ov = null; this.cur = null; this.work = null; this.unavailable = null; this.frigate = null;
    this.preview = null; this.msg = ""; this.err = ""; this.sel = {}; this.forms = {}; this.journal = null;
    this.reason = ""; this.fieldErr = {}; this.filter = {}; this.onlyOwn = {};
    this.phase = null; this.stale = null; this.srvErr = {}; this.toast = ""; this.wz = null; this.ptzRun = null;
    this.advOpen = {}; this.snapTs = 0;
    this.prev = null; this.ttsState = {}; this.ttsCache = new Map(); this.prevSim = false; this.prevMsg = ""; this.poseAsk = null; this.walks = {}; this.spkOther = {};   // sound preview state (nothing plays by itself)
  }

  set hass(h) {
    this._hass = h;
    const l = langOf(h);
    if (!this._booted) { this._booted = true; this.lang = l; this.boot(); } else if (l !== this.lang && !this._langForced) { this.lang = l; this.render(); }
  }
  get hass() { return this._hass; }
  set panel(p) { this._panel = p; }
  set narrow(n) { this._narrow = n; }
  t(k, v) { return tr(this.lang || "es", k, v); }
  L(l) { return labelName(this.lang, l); }

  // every websocket call has a visible timeout (default 30 s): a silent hang is what makes a button look broken
  ws(type, extra = {}, timeoutMs = 30000) {
    const entry = this._panel && this._panel.config && this._panel.config.entry_id;
    const p = this._hass.callWS({ type: `ptz_tracker/${type}`, ...(entry ? { entry_id: entry } : {}), ...extra });
    if (!timeoutMs) return p;
    return new Promise((resolve, reject) => {
      const t = setTimeout(() => { const e = new Error(this.t("ws_timeout", { s: Math.round(timeoutMs / 1000) })); e.timeout = true; reject(e); }, timeoutMs);
      p.then((v) => { clearTimeout(t); resolve(v); }, (e) => { clearTimeout(t); reject(e); });
    });
  }

  async boot() {
    this.shadowRoot.addEventListener("click", (e) => this.onClick(e));
    this.shadowRoot.addEventListener("change", (e) => this.onChange(e));
    this.shadowRoot.addEventListener("input", (e) => this.onInput(e));
    this.shadowRoot.addEventListener("toggle", (e) => { const k = e.target && e.target.dataset && e.target.dataset.adv; if (k) this.advOpen[k] = e.target.open;
      if (e.target && e.target.dataset && e.target.dataset.hfopen && this.h) this.h.fOpen = e.target.open; }, true);
    this.shadowRoot.addEventListener("error", (e) => this.onMediaError(e), true);   // media errors do not bubble: capture
    this.shadowRoot.addEventListener("loadedmetadata", (e) => this.onVideoMeta(e), true);
    this.shadowRoot.addEventListener("keydown", (e) => { if (e.key === "Escape" && this.tab === "history" && this.h && this.h.sel) this.hClose(false); });
    this.shadowRoot.addEventListener("pointerdown", (e) => this.onDraw(e, "down"));
    this.shadowRoot.addEventListener("pointermove", (e) => this.onDraw(e, "move"));
    this.shadowRoot.addEventListener("pointerup", (e) => this.onDraw(e, "up"));
    if (typeof window !== "undefined" && window.addEventListener) {
      this._bu = (e) => { if (this.dirty) { e.preventDefault(); e.returnValue = ""; } };
      window.addEventListener("beforeunload", this._bu);
      // the phone's back button closes the alert detail instead of leaving the panel
      this._pop = () => { if (this._hIgnorePop) { this._hIgnorePop = false; return; } if (this.h && this.h.sel && this.h.pushed) { this.h.pushed = false; this.hClose(true); } };
      window.addEventListener("popstate", this._pop);
    }
    await this.refresh();
    this.loadFrigate();
    this._timer = setInterval(() => { this.refreshOverview(); if (this.tab === "history") this.hPoll(); }, 10000);
  }

  disconnectedCallback() {
    clearInterval(this._timer); clearTimeout(this._walkT); if (this.poseAsk) this.dropPoseDraft(); this.saveDraft(); this.previewStop();
    if (this.h) this.hStopVideo();
    if (this._hio) { this._hio.disconnect(); this._hio = null; }
    if (this._bu && typeof window !== "undefined") window.removeEventListener("beforeunload", this._bu);
    if (this._pop && typeof window !== "undefined") window.removeEventListener("popstate", this._pop);
  }

  async loadFrigate() {
    try { this.frigate = await this.ws("frigate_labels"); } catch (e) { this.frigate = { available: false }; }
    if (this.tab === "protocols") this.render();
  }

  // working copy survives leaving the panel (HA navigation) in sessionStorage, keyed by entry + config rev
  draftKey() { return `ptz_tracker_draft_${(this._panel && this._panel.config && this._panel.config.entry_id) || "x"}`; }
  saveDraft() {
    try {
      const s = globalThis.sessionStorage; if (!s || !this.cur) return;
      if (this.dirty) s.setItem(this.draftKey(), JSON.stringify({ rev: this.cur.rev, work: this.work, base: { tracker: this.cur.tracker, alerts: this.cur.alerts } }));
      else s.removeItem(this.draftKey());
    } catch (e) { /* storage full or blocked: drafts are best effort */ }
  }
  takeDraft() {
    try {
      const s = globalThis.sessionStorage; if (!s) return null;
      const d = JSON.parse(s.getItem(this.draftKey()) || "null"); s.removeItem(this.draftKey());
      return d && d.work ? d : null;
    } catch (e) { return null; }
  }

  async refreshOverview(quiet = false) {
    try { this.ov = await this.ws("overview", {}, 15000); } catch (e) { if (!quiet) this.err = e.message || String(e); }
    if (this.ov && this.cur && this.ov.rev && this.ov.rev !== this.cur.rev && !this.phase) await this.onRevChange();
    this.scheduleWalkPoll();
    if (quiet) return;
    if (this.tab === "overview") this.render();
    else if (this.tab === "camera" || this.tab === "poses") this.renderPtz();
  }

  // The config changed elsewhere (another browser, the config service, a restore): without unsaved changes just
  // load it; with a draft, keep the draft aside and let the user choose (never a silent overwrite either way).
  async onRevChange() {
    if (this._revBusy) return;
    this._revBusy = true;
    try {
      const old = this.cur; const dirty = this.dirty; const work = this.work;
      const r = await this.ws("config");
      if (!r || !r.ok || !r.current || r.current.rev === old.rev) return;
      this.cur = r.current;
      if (!dirty) {
        this.work = { tracker: clone(this.cur.tracker), alerts: clone(this.cur.alerts) }; this.preview = null;
        this.msg = this.t("auto_reloaded"); this.render(); if (["camera", "zones", "alerts"].includes(this.tab)) this.loadForm();
        return;
      }
      if (this.poseAsk) { this.dropPoseDraft(); this.err = this.t("po_w_gone"); this.render(); return; }   // an unconfirmed pose is not a draft worth keeping
      this.setStale({ tracker: old.tracker, alerts: old.alerts }, work, old.rev);
    } catch (e) { /* next poll retries */ } finally { this._revBusy = false; }
  }
  setStale(base, draft, draftRev) {
    const st = staleDraft(base, draft, { tracker: this.cur.tracker, alerts: this.cur.alerts });
    this.stale = { ...st, draftRev, draft };
    this.work = { tracker: clone(this.cur.tracker), alerts: clone(this.cur.alerts) };
    this.preview = null; this.saveDraft(); this.render();
  }
  resolveStale(how) {
    const s = this.stale; if (!s) return;
    this.stale = null;
    if (how === "rebase") this.work = clone(s.work);
    else if (how === "keep") this.work = clone(s.draft);
    else this.work = { tracker: clone(this.cur.tracker), alerts: clone(this.cur.alerts) };
    this.changed(); if (["camera", "zones", "alerts"].includes(this.tab)) this.loadForm();
  }

  async refresh(keepWork = false) {
    this.phase = "loading";
    try { await this.refreshOverview(true); } finally { this.phase = null; }
    try {
      const r = await this.ws("config");
      if (r.ok) {
        this.cur = r.current; this.unavailable = null;
        if (!keepWork || !this.work) {
          this.poseAsk = null;
          this.work = { tracker: clone(r.current.tracker), alerts: clone(r.current.alerts) };
          const d = this._draftChecked ? null : this.takeDraft(); this._draftChecked = true;
          if (d && d.rev !== r.current.rev) this.setStale(d.base || null, d.work, d.rev);
          else if (d && (JSON.stringify(d.work.tracker) !== JSON.stringify(this.work.tracker) || JSON.stringify(d.work.alerts) !== JSON.stringify(this.work.alerts))) {
            this.work = d.work; this.msg = this.t("draft_restored");
          }
        }
      } else { this.unavailable = (r.errors || []).join("; ") || "config service unavailable"; }
    } catch (e) { this.unavailable = e.message || String(e); }
    this.render();
  }

  // ------------------------------------------------------------------ working copy helpers
  get dirty() {
    if (!this.cur || !this.work) return false;
    return JSON.stringify(this.work.tracker) !== JSON.stringify(this.cur.tracker) ||
      JSON.stringify(this.work.alerts) !== JSON.stringify(this.cur.alerts);
  }
  localChanges() {
    if (!this.cur || !this.work) return [];
    return [...jsonDiff(this.cur.tracker || {}, this.work.tracker || {}).map((d) => ({ ...d, path: `tracker.${d.path}` })),
      ...jsonDiff(this.cur.alerts || {}, this.work.alerts || {}).map((d) => ({ ...d, path: `alerts.${d.path}` }))];
  }
  cameras() { return ((this.work && this.work.tracker && this.work.tracker.cameras) || []).map((c) => c.name); }
  camObj(name) { return (this.work.tracker.cameras || []).find((c) => c.name === name); }
  za(create = false) { const t = this.work.tracker; if (create && !t.zone_alerts) t.zone_alerts = {}; return t.zone_alerts || {}; }   // create only to write
  target(ctx) {
    const [kind, ...rest] = ctx.split(":"); const name = rest.join(":");
    const t = this.work.tracker, a = this.work.alerts;
    switch (kind) {
      case "camera": return this.camObj(name);
      case "defaults": t.defaults = t.defaults || {}; return t.defaults;
      case "zone": return (this.za().zones || []).find((z) => z.name === name);
      case "template": { const za = this.za(true); za.templates = za.templates || {}; za.templates[name] = za.templates[name] || {}; return za.templates[name]; }
      case "zdefaults": { const za = this.za(true); za.defaults = za.defaults || {}; return za.defaults; }
      case "alert": a.alerts = a.alerts || {}; return a.alerts[name];
      case "adefaults": a.alert_defaults = a.alert_defaults || {}; return a.alert_defaults;
      case "atop": return a;
      case "zcal": { const me = this; return { set calibration(v) { me.za(true).calibration = v; }, get calibration() { return me.za().calibration; } }; }
      case "speakers": a.speakers = a.speakers || {}; return a.speakers;
      default: return null;
    }
  }
  defPrune() { const a = this.work && this.work.alerts; if (a && isObj(a.alert_defaults) && !Object.keys(a.alert_defaults).length && !(this.cur && this.cur.alerts && "alert_defaults" in this.cur.alerts)) delete a.alert_defaults; }
  changed() { this.defPrune(); this.preview = null; this.forms = {}; this.saveDraft(); this.render(); }
  schema(sec) { return ((this.cur && this.cur.schema) || {})[sec] || {}; }

  // ------------------------------------------------------------------ targets (protocols + overrides), deterministic
  camBase(cam) {
    const c = this.camObj(cam) || {}; const d = (this.work.tracker.defaults) || {};
    const catalog = catalogOf(this.cur);
    const names = profileNames(c.profile !== undefined ? c.profile : d.profile);
    const comp = composeProfiles(names, catalog);
    const own = c.targets !== undefined ? "camera" : d.targets !== undefined ? "defaults" : null;
    const raw = c.targets !== undefined ? c.targets : d.targets !== undefined ? d.targets : comp.targets || [];
    const targets = raw.map((t) => (typeof t === "string" ? { label: t } : { ...t }));
    const pick = (k) => { for (const o of [c, d, comp]) if (o && o[k] !== undefined && o[k] !== null) return o[k];
      const s = this.schema("camera")[k]; return s ? s.default : null; };
    return { names, comp, targets, own, src: comp._src || {}, minScore: pick("min_score"), minArea: pick("min_area"),
      catalog, allowPerson: !!c.allow_person_tracking };
  }
  targetRows(cam) {
    const c = this.camObj(cam) || {}; const ov = c.target_overrides || {}; const b = this.camBase(cam);
    const rows = b.targets.map((t) => {
      const has = Object.prototype.hasOwnProperty.call(ov, t.label); const o = has ? ov[t.label] : undefined;
      const follow = o !== null;
      const eff = { ...t, ...(isObj(o) ? o : {}) };
      return { label: t.label, base: t, ov: o, has, follow, orphan: false,
        src: b.own ? null : b.src[t.label], ownList: !!b.own,
        priority: eff.priority !== undefined && eff.priority !== null ? eff.priority : 0,
        minScore: eff.min_score !== undefined && eff.min_score !== null ? eff.min_score : b.minScore,
        inhScore: t.min_score !== undefined && t.min_score !== null ? t.min_score : b.minScore,
        inhArea: t.min_area !== undefined && t.min_area !== null ? t.min_area : b.minArea };
    });
    for (const l of Object.keys(ov)) if (!b.targets.some((t) => t.label === l)) rows.push({ label: l, ov: ov[l], has: true, follow: ov[l] !== null, orphan: true });
    return { rows, base: b };
  }
  // "This camera follows: dog (priority 0, score ≥ 0.40), person (priority 5, score ≥ 0.55)"
  summary(cam) {
    const useEff = !this.dirty && this.cur && isObj(this.cur.effective) && isObj(this.cur.effective[cam]) && Array.isArray(this.cur.effective[cam].targets);
    const { rows, base } = this.targetRows(cam);
    let on;
    if (useEff) on = this.cur.effective[cam].targets.map((t) => ({ label: t.label, priority: t.priority || 0,
      minScore: t.min_score !== null && t.min_score !== undefined ? t.min_score : base.minScore }));
    else on = rows.filter((r) => !r.orphan && r.follow);
    const off = rows.filter((r) => !r.orphan && !r.follow).map((r) => this.L(r.label));
    const list = on.map((r) => this.t("tgt_item", { label: this.L(r.label), p: r.priority, s: fmtScore(r.minScore) })).join(", ");
    return { text: on.length ? this.t("summary_follows", { list }) : this.t("summary_nothing"),
      off: off.length ? this.t("summary_not", { list: off.join(", ") }) : "", source: this.t(this.dirty ? "summary_draft" : "summary_saved") };
  }
  frigateLabels(cam) {
    const f = this.frigate; if (!f || !f.available || !isObj(f.cameras) || !Array.isArray(f.cameras[cam])) return null;
    return f.cameras[cam];
  }
  setOverride(cam, label, fn) {
    const c = this.camObj(cam); c.target_overrides = c.target_overrides || {};
    fn(c.target_overrides);
    const o = c.target_overrides[label];
    if (isObj(o) && !Object.keys(o).length) delete c.target_overrides[label];
    if (!Object.keys(c.target_overrides).length) delete c.target_overrides;
  }
  addTarget(cam, label) {
    label = (label || "").trim(); if (!label) return;
    const { rows, base } = this.targetRows(cam);
    if (rows.some((r) => r.label === label)) { this.msg = this.t("add_already", { l: this.L(label) }); this.render(); return; }
    const prov = Object.entries(base.catalog).find(([, p]) => (profileBody(p).targets || []).some((t) => (typeof t === "string" ? t : t.label) === label));
    const c = this.camObj(cam);
    if (prov && !base.own) {
      const p = prov[0];
      const q = this.t("add_enable_protocol", { l: this.L(label), p }) + (label === "person" && !c.allow_person_tracking ? this.t("add_enable_people") : "");
      if (!confirm(q)) return;
      const names = base.names.includes(p) ? base.names : [...base.names, p];
      c.profile = names.length === 1 ? names[0] : names;
      this.changed(); this.msg = this.t("added_protocol", { p, l: this.L(label) }); this.render(); return;
    }
    if (!confirm(this.t("add_unknown", { l: label }))) return;
    c.targets = [...base.targets.map((t) => clone(t)), { label, priority: 0 }];
    this.changed(); this.msg = this.t("added_target", { l: this.L(label) }); this.render();
  }

  // ------------------------------------------------------------------ events
  async onClick(e) {
    const b = e.target.closest("[data-a]"); if (!b) return;
    const a = b.dataset.a, d = b.dataset;
    this.err = ""; this.msg = "";
    try {
      if (a.startsWith("h-")) return await this.onHistClick(a, d);
      if (a === "tab") { if (this.poseAsk && !this.phase && d.v !== "poses") this.dropPoseDraft(); this.previewStop(); const was = this.tab; if (was === "history" && d.v !== "history" && this.h) { this.hStopVideo(); if (this.h.sel) this.hClose(false); } this.tab = d.v; if (this.dirty && was !== d.v) this.msg = this.t("kept_changes");
        this.render(); if (["camera", "zones", "alerts"].includes(d.v)) this.loadForm(); return; }
      if (a === "lang") { this.lang = this.lang === "es" ? "en" : "es"; this._langForced = true;
        try { globalThis.localStorage && globalThis.localStorage.setItem("ptz_tracker_lang", this.lang); } catch (ex) { /* ignore */ }
        this.render(); return; }
      if (a === "reload") { if (this.dirty && !confirm(this.t("discard_confirm"))) return; await this.refresh(false); this.msg = this.t("reloaded"); this.render(); return; }
      if (a === "discard") { if (!confirm(this.t("discard_confirm"))) return; this.work = { tracker: clone(this.cur.tracker), alerts: clone(this.cur.alerts) }; this.fieldErr = {}; this.changed(); return; }
      if (a === "mode") { await this.ws("set_mode", { camera: d.cam, mode: this.q(`#mode-${d.cam}`).value }); this.msg = this.t("mode_sent", { cam: d.cam }); setTimeout(() => this.refreshOverview(), 1500); this.render(); return; }
      if (a === "silent") { await this.ws("set_mode", { camera: d.cam, mode: d.on === "1" ? "silent" : "default" }); this.msg = this.t("mode_sent", { cam: d.cam }); setTimeout(() => this.refreshOverview(), 1500); this.render(); return; }
      if (a === "pause") { await this.ws("pause", { camera: d.cam, paused: d.on === "1" }); this.msg = this.t("pause_sent", { cam: d.cam }); setTimeout(() => this.refreshOverview(), 1500); this.render(); return; }
      if (a === "goto-cam") { this.sel.cam = d.cam; this.tab = "camera"; this.render(); this.loadForm(); return; }
      if (a === "goto-poses") { this.sel.cam = d.cam; this.tab = "poses"; this.render(); return; }
      if (a === "mode-back") { await this.ws("set_mode", { camera: d.cam, mode: "default" }); this.msg = this.t("mode_sent", { cam: d.cam }); setTimeout(() => this.refreshOverview(), 1500); this.render(); return; }
      if (a === "pose-use") return await this.usePose(d.cam, d.s, d.n);
      if (a === "pose-save") return await this.savePose();
      if (a === "pose-cancel") { this.dropPoseDraft(); this.render(); return; }
      if (a === "pose-go") { const sl = this.slots(d.cam).find((x) => x.id === d.s && x.name === d.n); if (!sl || !sl.value) throw new Error(this.t("po_w_novalue"));
        return await this.doPtz(d.cam, "goto", { pose: sl.value, dest: `${this.slotName(sl)} (${fmtPose(sl.value)})` }); }
      if (a === "stale") { this.resolveStale(d.how); return; }
      if (a === "toast-x") { this.toast = ""; this.render(); return; }
      if (a === "zone-new") { this.wz = { step: 1, name: "", camera: this.sel.zcam || this.cameras()[0], labels: [], min_score: "", dwell_s: "", alert: "", schedule: "", area: "whole", errs: {} }; this.render(); return; }
      if (a === "wz-cancel") { this.wz = null; this.render(); return; }
      if (a === "wz-back") { this.wz.step = Math.max(1, this.wz.step - 1); this.wz.errs = {}; this.render(); return; }
      if (a === "wz-next") { this.wzNext(); return; }
      if (a === "wz-label") { const l = new Set(this.wz.labels); l.has(d.l) ? l.delete(d.l) : l.add(d.l); this.wz.labels = [...l]; this.render(); return; }
      if (a === "zl-toggle") { const z = this.zoneObj(d.z); const cur = this.zoneResolved(z).labels || []; const l = new Set(cur); l.has(d.l) ? l.delete(d.l) : l.add(d.l); z.labels = [...l]; this.changed(); this.loadForm(); return; }
      if (a === "zf-reset") { const z = this.zoneObj(d.z); delete z[d.k]; this.changed(); this.loadForm(); return; }
      if (a === "area-mode") { const z = this.zoneObj(d.z);
        if (d.v === "whole") { const v = this.zoneResolved(z); this.areaMemo = { pan: v.pan, tilt: v.tilt }; delete z.pan; delete z.tilt; }
        else { const m = this.areaMemo || {}; const st = this.camState(z.camera) || {}; const p = st.pose || [50, 50];
          z.pan = m.pan || [Math.round(p[0] - 3), Math.round(p[0] + 3)]; z.tilt = m.tilt || [Math.round(p[1] - 10), Math.round(p[1] + 10)]; delete z.frigate_zones; }
        this.changed(); this.loadForm(); return; }
      if (a === "area-goto") { const z = this.zoneObj(d.z); const v = this.zoneResolved(z); return this.doPtz(z.camera, "goto", { pose: [(v.pan[0] + v.pan[1]) / 2, (v.tilt[0] + v.tilt[1]) / 2] }); }
      if (a === "snap-refresh") { this.snapTs = Date.now(); this.render(); return; }
      if (a === "preview") return this.doPreview();
      if (a === "save") return this.doSave();
      if (a === "set") return this.setField(d.ctx, d.key, d.w, d.id);
      if (a === "reset") { const o = this.target(d.ctx); if (o) delete o[d.key]; delete this.fieldErr[d.id]; this.changed(); this.loadForm(); return; }
      if (a === "usepose") { const st = this.camState(d.cam); if (st && st.pose) { this.q(`#in-${d.id}`).value = st.pose.join(", "); } return; }
      if (a === "win-add") { const c = this.camObj(d.cam); c.mode_windows = c.mode_windows || []; c.mode_windows.push({ mode: "silent", from: "09:00", to: "12:00", days: ["mon"] }); this.changed(); return; }
      if (a === "win-del") { const c = this.camObj(d.cam); c.mode_windows.splice(Number(d.i), 1); if (!c.mode_windows.length) delete c.mode_windows; this.changed(); return; }
      if (a === "win-day" || a === "win-days") {
        const w = this.camObj(d.cam).mode_windows[Number(d.i)];
        let set = new Set(w.days || []);
        if (a === "win-day") { set.has(d.day) ? set.delete(d.day) : set.add(d.day); }
        else set = new Set(d.set === "work" ? DAYS.slice(0, 5) : d.set === "weekend" ? DAYS.slice(5) : []);
        w.days = DAYS.filter((x) => set.has(x)); if (!w.days.length) delete w.days; this.changed(); return;
      }
      if (a === "prof-up" || a === "prof-down") { this.moveProfile(d.cam, d.p, a === "prof-up" ? -1 : 1); return; }
      if (a === "tov-follow") { this.setOverride(d.cam, d.l, (ov) => { if (d.v === "0") ov[d.l] = null; else if (ov[d.l] === null) delete ov[d.l]; }); this.changed(); return; }
      if (a === "tov-del") { this.setOverride(d.cam, d.l, (ov) => { delete ov[d.l]; }); this.changed(); return; }
      if (a === "tov-add") { const free = this.q("#tov-free").value.trim(); const pick = this.q("#tov-new").value; this.addTarget(d.cam, free || pick); return; }
      if (a === "zone-del") { if (!confirm(this.t("zone_del_confirm", { n: d.n }))) return; const za = this.za(); za.zones = za.zones.filter((z) => z.name !== d.n); if (this.sel.zone === d.n) this.sel.zone = null; this.changed(); return; }
      if (a === "zone-pick") { this.sel.zone = this.sel.zone === d.n && d.toggle ? null : d.n; this.wz = null; this.forms = {}; this.render(); this.loadForm(); return; }
      if (a === "tpl-add") { const n = this.q("#tpl-new").value.trim(); if (!n) return; this.target(`template:${n}`); this.sel.tpl = n; this.changed(); return; }
      if (a === "tpl-del") { if (!confirm(this.t("tpl_del_confirm", { n: d.n }))) return; delete this.za().templates[d.n]; this.sel.tpl = null; this.changed(); return; }
      if (a.startsWith("st-") && this.stepClick(a, d)) return;
      if (a.startsWith("nm-") && this.namesClick(a, d)) return;
      if (a.startsWith("spk-") && this.speakerClick(a, d)) return;
      if (a === "g-ins" || a === "g-def") { const t = this.q(`#in-${d.id}`); if (t) { t.value = a === "g-ins" ? d.ex : d.df; const g = t.dataset || {}; this.liveGuide(g.g, g.gid, t.value, g.ge); } return; }
      if (a === "g-obex") { const h = this.target(d.ctx); if (h) { h[d.key] = this.guideExample(d.key); this.changed(); } return; }
      if (a === "g-obdef") { const h = this.target(d.ctx); if (h) { delete h[d.key]; this.changed(); } return; }
      if (a === "cal-goto") { this.advOpen.zones_all = true; this.advOpen.cal = true; this.render(); return; }
      if (a.startsWith("au-") && this.alertUxClick(a, d)) return;
      if (a === "alert-add") { const n = this.q("#alert-new").value.trim(); if (!n) return; const al = this.work.alerts; if (al.alerts && n in al.alerts) { this.err = this.t("au_name_dup"); this.render(); return; } al.alerts = al.alerts || {}; al.alerts[n] = { speakers: [], steps: [] }; this.sel.alert = n; this.changed(); this.loadForm(); return; }
      if (a === "alert-del") { if (!confirm(this.t("alert_del_confirm", { n: d.n }))) return; delete this.work.alerts.alerts[d.n]; this.sel.alert = null; this.changed(); return; }
      if (a === "alert-pick") { this.previewStop(); this.sel.alert = d.n; this.forms = {}; this.render(); this.loadForm(); const ed = this.q("#au-editor"); if (ed && typeof ed.scrollIntoView === "function") ed.scrollIntoView({ block: "start" }); return; }
      if (a === "raw-apply") return this.rawApply();
      if (a === "restore") return this.doRestore(d.n);
      if (a === "journal") return this.loadJournal();
      if (a === "retry") { await this.refresh(true); return; }
      if (a === "ptz") return this.doPtz(d.cam, d.act);
      if (a === "noop") return;
    } catch (ex) { this.err = ex.key ? this.t(ex.key, { v: ex.v }) : ex.message || String(ex); this.render(); }
  }

  onChange(e) {
    const el = e.target, d = el.dataset || {};
    if (d.hf) { this.onHistChange(el); return; }
    if (el.id === "reason") { this.reason = el.value; return; }
    if (d.c === "wz") { this.wz[d.k] = el.type === "radio" ? el.value : el.value; if (d.k === "camera" || d.k === "area") this.render(); return; }
    if (d.c === "zf") { this.zoneField(d.z, d.k, d.t, el); return; }
    if (d.filter) { this.filter[d.filter] = el.value; this.render(); return; }
    if (d.own) { this.onlyOwn[d.own] = el.checked; this.render(); return; }
    if (d.sel) { if (this.poseAsk && !this.phase) this.dropPoseDraft(); this.sel[d.sel] = el.value; this.forms = {}; this.render(); this.loadForm(); return; }
    if (!d.c) return;
    try {
      if (d.c === "win") {
        const c = this.camObj(d.cam), w = c.mode_windows[Number(d.i)];
        if (d.f === "dates") { const l = el.value.split(",").map((x) => x.trim()).filter(Boolean); if (l.length) w.dates = l; else delete w.dates; }
        else if (d.f === "note") { if (el.value) w.note = el.value; else delete w.note; }
        else if (d.f === "lock") { if (el.checked) w.lock = true; else delete w.lock; }
        else w[d.f] = el.value;
        this.changed(); return;
      }
      if (d.c === "prof") {
        const c = this.camObj(d.cam); let l = Array.isArray(c.profile) ? [...c.profile] : c.profile ? [c.profile] : [];
        l = el.checked ? [...l, d.p] : l.filter((x) => x !== d.p);
        if (!l.length) delete c.profile; else c.profile = l.length === 1 ? l[0] : l;
        this.changed(); return;
      }
      if (d.c === "apt") { const c = this.camObj(d.cam); c.allow_person_tracking = el.checked; this.changed(); return; }
      if (d.c === "tov") {
        const id = `tov-${d.l}-${d.f}`; delete this.fieldErr[id];
        let v;
        try { v = d.f === "identity_required" ? el.checked : parseInput(TARGET_FIELDS[d.f], el.value); }
        catch (ex) { this.fieldErr[id] = this.t(ex.key || "err_num", { v: ex.v }); this.render(); return; }
        if (d.f === "min_score" && v !== null && (v < 0 || v > 1)) { this.fieldErr[id] = "0–1"; this.render(); return; }
        this.setOverride(d.cam, d.l, (ov) => {
          const o = isObj(ov[d.l]) ? ov[d.l] : (ov[d.l] = {});
          if (v === null || v === false || (Array.isArray(v) && !v.length)) delete o[d.f]; else o[d.f] = v;
        });
        this.changed(); return;
      }
      if (this.alertUxChange(d, el)) return;
      if (d.c === "stf" || d.c === "stnote" || d.c === "stndur" || d.c === "stnj") { this.stepChange(d, el); return; }
      if (d.c === "obf" || d.c === "obmode" || d.c === "obto") { this.objChange(d, el); return; }
      if (d.c === "nmk" || d.c === "nmv") { this.namesChange(d, el); return; }
      if (d.c === "spf") { this.speakerChange(d, el); return; }
      if (d.c === "snotify") { this.work.alerts.silent_notify = el.checked; this.changed(); return; }
    } catch (ex) { this.err = ex.key ? this.t(ex.key, { v: ex.v }) : ex.message; this.render(); }
  }

  isNarrow() { return !!this._narrow || (typeof window !== "undefined" && window.innerWidth && window.innerWidth < 700); }
  zoneObj(name) { return (this.za().zones || []).find((z) => z.name === name); }
  // parse one essential zone field; empty = remove the zone's own value (back to the inherited one)
  parseZoneValue(t, el) {
    const s = (el.value || "").trim();
    if (t === "bool") return el.checked;
    if (s === "") return undefined;
    if (t === "num") { const n = Number(s.replace(",", ".")); return Number.isNaN(n) ? s : n; }
    if (t === "list") return s.split(",").map((x) => x.trim()).filter(Boolean);
    if (t === "range") { const p = s.replace(/[[\]()]/g, "").split(/[,\s]+/).filter(Boolean).map((x) => Number(x)); return p; }
    return s;
  }
  zoneField(zn, k, t, el) {
    const z = this.zoneObj(zn); if (!z) return;
    const v = this.parseZoneValue(t, el);
    if (k === "name") { if (!v) return; z.name = v; this.sel.zone = v; this.changed(); this.loadForm(); return; }
    if (v === undefined || (Array.isArray(v) && !v.length && t !== "range")) delete z[k]; else z[k] = v;
    this.changed(); this.loadForm();
  }
  // live preview sentence while typing (no full re-render: the cursor stays where it is)
  onInput(e) {
    const el = e.target, d = el.dataset || {};
    if (d.g) { this.liveGuide(d.g, d.gid, el.value, d.ge); return; }
    if (d.raw) { const box = this.q(`#rv-${d.raw}`); if (box) box.innerHTML = this.rawHtml(d.raw, el.value); return; }
    if (d.c === "stf" && d.k === "level") { const o = this.q(`#lv-st-${this.sid(d.n)}-${d.i}-level`); if (o) o.textContent = this.t("au_level_val", { v: el.value }); return; }
    if (d.c === "stf" && (d.k === "text" || d.k === "text_anon")) { const o = this.q(`#c-st-${this.sid(d.n)}-${d.i}-${d.k}`); if (o) o.textContent = this.ttsCount(el.value); return; }
    if (d.c === "anote") { const o = this.q(`#c-au-note-${this.sid(d.n)}`); if (o) o.textContent = this.t("au_note_count", { c: (el.value || "").length }); return; }
    if (d.c !== "zf") return;
    const z = this.zoneObj(d.z); const box = this.q("#zone-preview"); if (!z || !box) return;
    const tmp = { ...z }; const v = this.parseZoneValue(d.t, el);
    if (v === undefined) delete tmp[d.k]; else tmp[d.k] = v;
    box.textContent = this.zoneSentence(tmp);
  }
  // draw a rectangle on the snapshot -> absolute pan/tilt with the calibration and the current pose
  onDraw(e, phase) {
    const pad = e.target && e.target.closest && e.target.closest("#area-draw");
    if (!pad && phase !== "up") return;
    if (!pad && phase === "up" && !this._draw) return;
    const el = pad || this._draw.el; const r = el.getBoundingClientRect();
    const x = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), y = Math.min(1, Math.max(0, (e.clientY - r.top) / r.height));
    if (phase === "down") { this._draw = { el, x0: x, y0: y, x1: x, y1: y }; if (el.setPointerCapture && e.pointerId !== undefined) try { el.setPointerCapture(e.pointerId); } catch (ex) { /* ignore */ } e.preventDefault(); return; }
    if (!this._draw) return;
    this._draw.x1 = x; this._draw.y1 = y;
    const rect = el.querySelector(".drawrect");
    const [ax, bx] = [this._draw.x0, x].sort((p, q) => p - q), [ay, by] = [this._draw.y0, y].sort((p, q) => p - q);
    if (rect) Object.assign(rect.style, { left: `${ax * 100}%`, top: `${ay * 100}%`, width: `${(bx - ax) * 100}%`, height: `${(by - ay) * 100}%`, display: "block" });
    if (phase !== "up") return;
    const dr = this._draw; this._draw = null;
    if (Math.abs(dr.x1 - dr.x0) < 0.02 || Math.abs(dr.y1 - dr.y0) < 0.02) return;   // a click, not a drag
    this.applyDrawn(el.dataset.z, dr);
  }
  applyDrawn(zn, dr) {
    const z = this.zoneObj(zn); if (!z) return;
    const g = this.areaGeom(z); if (!g.cal || !g.pose) return;
    const pans = [g.panAt(dr.x0), g.panAt(dr.x1)].sort((p, q) => p - q), tilts = [g.tiltAt(dr.y0), g.tiltAt(dr.y1)].sort((p, q) => p - q);
    const r1 = (v) => Math.round(v * 2) / 2;
    z.pan = pans.map(r1); z.tilt = tilts.map(r1); delete z.frigate_zones;
    this.changed(); this.loadForm();
  }
  areaGeom(z) {
    const cal = (this.za().calibration || {})[z.camera]; const st = this.camState(z.camera) || {}; const pose = st.pose;
    const g = { cal, pose, st };
    if (cal && pose) {
      const pu = Number(cal.pan_units_per_frame), tu = Number(cal.tilt_units_per_frame);
      const ps = cal.pan_sign === undefined ? -1 : Number(cal.pan_sign), ts = cal.tilt_sign === undefined ? 1 : Number(cal.tilt_sign);
      Object.assign(g, { pu, tu, ps, ts,
        panAt: (x) => pose[0] + ps * (x - 0.5) * pu, tiltAt: (y) => pose[1] + ts * (0.5 - y) * tu,
        xOf: (pan) => 0.5 + (pan - pose[0]) / (ps * pu), yOf: (tilt) => 0.5 - (tilt - pose[1]) / (ts * tu) });
    }
    return g;
  }
  wzNext() {
    const w = this.wz; const e = {};
    if (w.step === 1) {
      const n = (w.name || "").trim();
      if (!n) e.name = this.t("e_name_req"); else if (!ZONE_NAME_RX.test(n)) e.name = this.t("e_name_fmt");
      else if ((this.za().zones || []).some((z) => z.name === n)) e.name = this.t("e_name_dup");
      if (!this.cameras().includes(w.camera)) e.camera = this.t("e_camera");
    }
    if (w.step === 2) {
      if (!w.labels.length) e.labels = this.t("e_labels");
      if (w.min_score !== "" && !(Number(w.min_score) >= 0 && Number(w.min_score) <= 1)) e.min_score = this.t("e_score");
    }
    if (w.step === 3 && w.dwell_s !== "" && !(Number(w.dwell_s) > 0)) e.dwell_s = this.t("e_dwell");
    if (w.step === 5) {
      const l = (w.schedule || "").split(",").map((x) => x.trim()).filter(Boolean);
      if (l.some((r) => !TIME_RANGE_RX.test(r))) e.schedule = this.t("e_time_list");
    }
    w.errs = e;
    if (Object.keys(e).length) { this.render(); return; }
    if (w.step < 5) { w.step += 1; this.render(); return; }
    const z = { name: w.name.trim(), camera: w.camera, labels: [...w.labels] };
    if (w.min_score !== "") z.min_score = Number(w.min_score);
    if (w.dwell_s !== "") z.dwell_s = Number(w.dwell_s);
    if (w.alert) z.alert = w.alert;
    const sch = (w.schedule || "").split(",").map((x) => x.trim()).filter(Boolean); if (sch.length) z.schedule = sch;
    if (w.area === "rect") { const st = this.camState(w.camera) || {}; const p = st.pose || [50, 50]; z.pan = [Math.round(p[0] - 3), Math.round(p[0] + 3)]; z.tilt = [Math.round(p[1] - 10), Math.round(p[1] + 10)]; }
    const za = this.za(true); za.zones = za.zones || []; za.zones.push(z);
    this.wz = null; this.sel.zone = z.name; this.changed(); this.msg = this.t("wz_created", { n: z.name }); this.render(); this.loadForm();
  }

  q(sel) { return this.shadowRoot.querySelector(sel); }
  camState(cam) { return this.ov && this.ov.cameras && this.ov.cameras[cam] && this.ov.cameras[cam].state; }

  setField(ctx, key, widget, id) {
    const el = this.q(`#in-${id}`);
    const raw = el.type === "checkbox" ? String(el.checked) : el.value;
    let v;
    delete this.fieldErr[id];
    try { v = parseInput(widget, raw); } catch (ex) { this.fieldErr[id] = this.t(ex.key || "err_json", { v: ex.v || ex.message }); this.render(); return; }
    const o = this.target(ctx); if (!o) { this.err = this.t("nothing_selected"); this.render(); return; }
    if (key === "name" && ctx.startsWith("zone:")) this.sel.zone = v;
    o[key] = v; this.changed(); this.loadForm();
  }

  moveProfile(cam, p, delta) {
    const c = this.camObj(cam); const l = Array.isArray(c.profile) ? [...c.profile] : [c.profile];
    const i = l.indexOf(p), j = i + delta; if (i < 0 || j < 0 || j >= l.length) return;
    [l[i], l[j]] = [l[j], l[i]]; c.profile = l; this.changed();
  }

  async loadForm() {
    if (!this.work) return;
    try {
      if (this.tab === "camera") {
        const cam = this.sel.cam || this.cameras()[0]; if (!cam) return; this.sel.cam = cam;
        const r = await this.ws("form", { kind: "camera", name: cam, tracker: this.work.tracker });
        this.forms.camera = r.fields;
      } else if (this.tab === "zones" && this.sel.zone) {
        const r = await this.ws("form", { kind: "zone", name: this.sel.zone, tracker: this.work.tracker });
        this.forms.zone = r.fields; this.forms.zoneWarn = r.warnings || [];
      } else if (this.tab === "alerts" && this.sel.alert) {
        const r = await this.ws("form", { kind: "alert", name: this.sel.alert, alerts: this.work.alerts });
        this.forms.alert = r.fields;
      }
    } catch (ex) { this.err = ex.message || String(ex); }
    this.render();
  }

  payload() {
    const p = {};
    if (JSON.stringify(this.work.tracker) !== JSON.stringify(this.cur.tracker)) p.tracker = this.work.tracker;
    if (JSON.stringify(this.work.alerts) !== JSON.stringify(this.cur.alerts)) p.alerts = this.work.alerts;
    return p;
  }

  // ------------------------------------------------------------------ validation (client side, before any request)
  zoneResolved(z) {
    const za = this.za(); const tpl = (za.templates || {})[z.template] || {};
    const sch = this.schema("zone"); const builtin = {};
    for (const [k, v] of Object.entries(sch)) if (v && v.default !== undefined && v.default !== null) builtin[k] = v.default;
    return { ...builtin, ...(za.defaults || {}), ...tpl, ...Object.fromEntries(Object.entries(z).filter(([, x]) => x !== null && x !== undefined)) };
  }
  knownLabels() {
    const s = new Set(Object.keys(LABELS.es));
    const f = this.frigate; if (f && f.available && isObj(f.cameras)) for (const l of Object.values(f.cameras)) for (const x of l || []) s.add(x);
    return s;
  }
  zoneErrors(z) {   // {field: [key, var]}
    const e = {}; const v = this.zoneResolved(z); const za = this.za();
    if (!z.name) e.name = ["e_name_req"];
    else if ((za.zones || []).filter((x) => x.name === z.name).length > 1) e.name = ["e_name_dup"];
    if (!z.camera || !this.cameras().includes(z.camera)) e.camera = ["e_camera"];
    const labels = Array.isArray(v.labels) ? v.labels : [];
    if (!labels.length) e.labels = ["e_labels"];
    else { const known = this.knownLabels(); const bad = labels.filter((l) => !known.has(l)); if (bad.length) e.labels = ["e_label_unknown", bad.join(", ")]; }
    if (v.min_score !== undefined && v.min_score !== null && !(Number(v.min_score) >= 0 && Number(v.min_score) <= 1)) e.min_score = ["e_score"];
    if (v.dwell_s !== undefined && v.dwell_s !== null && !(Number(v.dwell_s) > 0)) e.dwell_s = ["e_dwell"];
    for (const k of ["pan", "tilt"]) if (rangeErr(v[k])) e[k] = ["e_range"];
    const hasP = v.pan !== undefined && v.pan !== null, hasT = v.tilt !== undefined && v.tilt !== null;
    if (hasP !== hasT) e.area = ["e_pan_tilt_both"];
    else if (hasP && !(za.calibration || {})[z.camera]) e.area = ["e_nocal", z.camera];
    for (const k of ["schedule"]) if (v[k] !== undefined && v[k] !== null && (!Array.isArray(v[k]) || v[k].some((r) => !TIME_RANGE_RX.test(r)))) e[k] = ["e_time_list"];
    return e;
  }
  clientErrors() {   // [{where, text}] — anything here disables "Review" (with the reason shown)
    if (!this.work) return [];
    const out = [];
    for (const c of this.work.tracker.cameras || []) for (const [i, w] of (c.mode_windows || []).entries()) for (const [k, v] of windowErrors(w)) out.push({ where: `${c.name} · ${this.t("d_windows")} ${i + 1}`, text: this.t(k, { v }) });
    const before = Object.fromEntries((((this.cur && this.cur.tracker && this.cur.tracker.zone_alerts) || {}).zones || []).map((z) => [z.name, JSON.stringify(z)]));
    for (const z of this.za().zones || []) {
      if (before[z.name] === JSON.stringify(z)) continue;   // only zones you added or edited can block your save
      for (const [, [k, v]] of Object.entries(this.zoneErrors(z))) out.push({ where: `${this.t("zone")} ${z.name || "?"}`, text: this.t(k, { v, c: v }) });
    }
    out.push(...this.guideErrors());
    for (const [id, t] of Object.entries(this.fieldErr)) out.push({ where: id, text: t });
    return out;
  }
  // server errors -> the field / card they belong to (shown there and in the save bar)
  mapServerErrors(errors) {
    this.srvErr = {};
    const add = (k, m) => { (this.srvErr[k] = this.srvErr[k] || []).push(humanErr(this.lang, m)); };
    for (const raw of errors || []) {
      const m = show(raw);
      let x = /zone (\S+?):/.exec(m); if (x) { add(`zone:${x[1]}`, m); continue; }
      x = /(?:^|: )([\w.-]+): mode_windows\[(\d+)\]/.exec(m); if (x) { add(`win:${x[1]}:${x[2]}`, m); continue; }
      x = /^(?:tracker: )?([\w.-]+):/.exec(m); if (x && this.cameras().includes(x[1])) { add(`cam:${x[1]}`, m); continue; }
      add("general", m);
    }
  }
  srvLines(key) { return (this.srvErr[key] || []).map((m) => `<div class="err" role="alert">⚠ ${esc(this.t("srv_err_at", { m }))}</div>`).join(""); }

  async doPreview() {
    const p = this.payload(); if (!Object.keys(p).length) { this.msg = this.t("no_changes"); this.render(); return; }
    const ce = this.clientErrors(); if (ce.length) { this.err = this.t("err_fields", { n: ce.length }); this.render(); return; }
    this.phase = "reviewing"; this.preview = { pending: true }; this.srvErr = {}; this.toast = ""; this.render();
    let r;
    try { r = await this.ws("preview", { ...p, reason: this.reason, base_rev: this.cur.rev }); }
    catch (e) { r = { ok: false, timeout: !!e.timeout, errors: [e.message || String(e)] }; }
    this.phase = null;
    if (r && (r.stale || r.conflict)) { this.preview = null; await this.reloadAsStale(); return; }
    this.preview = { ...r, sent: JSON.stringify(p) }; this.mapServerErrors(r.ok ? [] : r.errors); this.render();
  }

  async reloadAsStale() {
    const old = this.cur; const work = this.work;
    try {
      const r = await this.ws("config");
      if (r && r.ok && r.current) { this.cur = r.current; if (r.current.rev !== old.rev) { this.setStale({ tracker: old.tracker, alerts: old.alerts }, work, old.rev); return; } }
    } catch (e) { this.err = e.message || String(e); }
    this.render();
  }

  async doSave() {
    const p = this.payload();
    if (!this.preview || !this.preview.ok || this.preview.sent !== JSON.stringify(p)) { this.err = this.t("why_review_first"); this.render(); return; }
    this.phase = "saving"; this.toast = ""; this.render();
    let r;
    try { r = await this.ws("save", { ...p, base_rev: this.preview.base_rev, fingerprint: this.preview.fingerprint, reason: this.reason }); }
    catch (e) { r = { ok: false, timeout: !!e.timeout, errors: [e.message || String(e)] }; }
    this.phase = null;
    if (r.ok) {
      const bk = (r.backups || [])[0] || "—";
      const def = ((r.reload || {}).deferred || []).map((c) => this.t("saved_deferred", { c })).join("");
      this.toast = this.t("saved_toast", { b: bk }) + def; this.preview = null; this.reason = ""; this.srvErr = {};
      try { globalThis.sessionStorage && globalThis.sessionStorage.removeItem(this.draftKey()); } catch (e) { /* ignore */ }
      await this.refresh(false);
      return;
    }
    if (r.conflict) { this.preview = null; await this.reloadAsStale(); return; }
    this.mapServerErrors(r.errors); this.err = `${this.t("save_failed")}: ${(r.errors || []).map((x) => humanErr(this.lang, x)).join("; ")}`;
    this.render();
  }

  async doRestore(name) {
    if (this.dirty && !confirm(this.t("bk_discard_confirm"))) return;
    const bi = backupInfo(name);
    if (!confirm(this.t("bk_restore_confirm", { d: bi.date ? fmtDate(this.lang, bi.date) : name, f: bi.file ? `${bi.file}.json` : name }))) return;
    const r = await this.ws("restore", { name });
    if (r.ok) { this.msg = this.t("restored", { rev: String(r.rev ?? "?").slice(0, 10) }); setTimeout(() => this.refresh(false), 1500); }
    else this.err = `${this.t("restore_failed")}: ${(r.errors || []).join("; ")}`;
    this.render();
  }

  rawApply() {
    try {
      const t = JSON.parse(this.q("#raw-tracker").value), a = JSON.parse(this.q("#raw-alerts").value);
      this.work = { tracker: t, alerts: a }; this.changed(); this.msg = this.t("raw_applied"); this.render();
    } catch (ex) { this.err = this.t("raw_bad", { v: ex.message }); this.render(); }
  }

  // manual PTZ pad: every command goes to the tracker, which clamps it to the geofence. The request returns at once
  // (wait=false); the live progress comes from the camera state (manual_progress, pose every step) and the final
  // answer from the hub's recent ptz results. A command while another one runs REPLACES it (the tracker preempts).
  async doPtz(cam, act, extra = {}) {
    const args = { camera: cam, action: act };
    const stepEl = this.q("#ptz-step"); const step = stepEl ? Number(stepEl.value) : 0;
    if (["left", "right", "up", "down"].includes(act) && step > 0) args.step = step;
    if (act === "goto") { args.pose = extra.pose || parseInput("pose", (this.q("#ptz-pose") || {}).value); if (!args.pose) throw new Error(this.t("ptz_need_pose")); }
    if (act === "waypoint") { args.waypoint = (this.q("#ptz-wp") || {}).value; if (!args.waypoint) throw new Error(this.t("ptz_need_wp")); }
    if (args.pose) args.pose = args.pose.map((x) => Math.round(x * 10) / 10);
    this.ptzRun = { cam, act, dest: extra.dest, req: null, started: Date.now() }; this.ptzMsg = null; this.renderPtz();
    let r;
    try { r = await this.ws("ptz", { ...args, wait: false }, 15000); }
    catch (e) { this.ptzRun = null; this.ptzMsg = { ok: false, act, dest: extra.dest, camera: cam, reason: e.message || String(e), local: true }; this.renderPtz(); return; }
    if (!r || !r.req) {   // an older integration answers with the final result directly
      this.ptzRun = null; this.ptzMsg = { ...(r || {}), act, dest: extra.dest }; this.snapTs = Date.now(); await this.refreshOverview(true); this.renderPtz(); return;
    }
    if (this.ptzRun && this.ptzRun.cam === cam && this.ptzRun.act === act && !this.ptzRun.req) this.ptzRun.req = r.req;
    this.pollPtz();
  }
  ptzResultFor(cam, req) {
    const c = this.ov && this.ov.cameras && this.ov.cameras[cam]; if (!c) return null;
    return [...(c.ptz_recent || []), c.ptz_result].find((x) => x && x.req === req) || null;
  }
  pollPtz() {
    clearTimeout(this._ptzT);
    const run = this.ptzRun; if (!run || !run.req) return;
    this._ptzT = setTimeout(async () => {
      await this.refreshOverview(true);
      if (this.ptzRun !== run) return;
      const res = this.ptzResultFor(run.cam, run.req);
      if (res) { this.ptzRun = null; this.ptzMsg = { ...res, act: run.act, dest: run.dest }; this.snapTs = Date.now(); this.renderPtz(); return; }
      if (Date.now() - run.started > 150000) { this.ptzRun = null; this.ptzMsg = { ok: false, act: run.act, dest: run.dest, camera: run.cam, reason: this.t("ptz_timeout", { s: 150 }), local: true }; this.renderPtz(); return; }
      this.renderPtz(); this.pollPtz();
    }, 1200);
  }
  // re-render only the PTZ box (camera tab) / the zone-area status: forms elsewhere keep focus and typed text
  renderPtz() {
    const box = this.q("#ptzbox"); const ab = this.q("#area-ptz");
    if (this.tab === "camera" && box) {
      const ae = this.shadowRoot.activeElement; const st = this.q("#ptzstatus");
      if (ae && box.contains(ae) && ["INPUT", "SELECT"].includes(ae.tagName) && st) { st.innerHTML = this.ptzStatus(this.sel.cam); return; }
      box.innerHTML = this.rPtzInner(this.sel.cam); return;
    }
    if (this.tab === "zones" && ab) { ab.innerHTML = this.ptzStatus(ab.dataset.cam); return; }
    if (this.tab === "poses") {
      const pb = this.q("#posesbox"); if (!pb) { this.render(); return; }
      const f = this.shadowRoot.activeElement; const k = f && pb.contains(f) && f.dataset ? { ...f.dataset } : null;
      pb.innerHTML = this.rPosesInner(this.sel.cam);
      if (k && k.a) { const n = [...pb.querySelectorAll("[data-a]")].find((x) => x.dataset.a === k.a && x.dataset.s === k.s && x.dataset.act === k.act); if (n) n.focus({ preventScroll: true }); }
      return;
    }
    if (this.tab === "camera" || this.tab === "zones") this.render();
  }

  // ------------------------------------------------------------------ HOME / privacy poses
  slots(cam) { return poseSlots((this.cur && this.cur.tracker) || {}, this.cur, cam, this.camState(cam)); }   // what is SAVED, never a draft
  slotName(sl) { return sl.kind === "schedule" ? this.t("po_s_sch", { n: sl.name }) : this.t(`po_s_${sl.kind}`); }
  // motor steps between two poses (0 = the same place for the tracker, which accepts half a step)
  stepsTo(cam, a, b) {
    const doc = (this.cur && this.cur.tracker) || {}; const u = (k, d) => { const v = Number(layerOf(doc, this.cur, cam, k).value); return v > 0 ? v : d; };
    return Math.round(Math.abs(a[0] - b[0]) / u("step_pan", 3.38)) + Math.round(Math.abs(a[1] - b[1]) / u("step_tilt", 9));
  }
  // The walk the TRACKER is doing by itself (manual commands have manual_progress). It publishes no plan for those, but
  // it does publish `busy`, the last decision ("privacy|…", "home|…") and the pose after every motor step.
  autoWalk(cam) {
    const s = this.camState(cam); if (!s || s.manual_progress) return null;
    const pose = asPose(s.pose); const last = String(s.last || ""); let w = null;
    if (s.mode === "privacy") {
      const known = !!(this.cur && this.cur.tracker && (this.cur.tracker.cameras || []).some((c) => c.name === cam));
      const dest = known ? asPose(layerOf(this.cur.tracker, this.cur, cam, "privacy_pose").value) : null;
      const left = dest && pose ? this.stepsTo(cam, pose, dest) : null;
      if (known && !dest) w = { kind: "privacy", st: "nopose" };
      else if (s.busy && last.startsWith("privacy|")) w = { kind: "privacy", st: "moving", dest, left };
      else if (!dest) w = null;
      else if (left === 0) w = { kind: "privacy", st: "there", dest };
      else if (s.manual_until) w = { kind: "privacy", st: "held", dest, until: s.manual_until };
      else w = { kind: "privacy", st: /^none\|.*\|True$/.test(last) ? "blocked" : "pending", dest };
    } else if ((s.mode === "live" || s.mode === "silent") && s.busy && last.startsWith("home|")) {
      const dest = asPose(s.home); w = { kind: "home", st: "moving", dest, left: dest && pose ? this.stepsTo(cam, pose, dest) : null };
    }
    if (!w || w.st !== "moving") { delete this.walks[cam]; return w; }
    const key = `${w.kind}|${(w.dest || []).join()}`; const m = this.walks[cam];
    this.walks[cam] = { key, total: Math.max(w.left || 0, m && m.key === key ? m.total : 0) };
    w.total = this.walks[cam].total;
    return w;
  }
  walkHtml(cam) {
    const T = (k, v) => this.t(k, v); const w = this.autoWalk(cam); if (!w || w.st === "nopose") return "";
    const p = w.dest ? fmtPose(w.dest) : "";
    if (w.st === "moving") {
      const d = T(`wk_${w.kind}`);
      return `<div class="progress"><span class="spin" aria-hidden="true"></span> ${esc(T("wk_go", { d }))}${p ? ` (${esc(p)})` : ""}…${w.left === null ? "" : ` ${esc(w.left ? T("wk_left", { n: w.left }) : T("wk_almost"))}`}</div>
        ${w.total ? `<progress class="walk" max="${w.total}" value="${w.total - w.left}" aria-label="${esc(T("wk_bar", { d }))}"></progress>` : ""}`;
    }
    if (w.st === "there") return `<div class="msg">✓ ${esc(T("wk_there", { p }))}</div>`;
    if (w.st === "held") return `<div class="warn" role="status">⚠ ${esc(T("wk_held", { t: fmtTime(this.lang, w.until) }))} <button data-a="ptz" data-act="resume" data-cam="${esc(cam)}">${esc(T("wk_resume"))}</button></div>`;
    return `<div class="warn" role="status">⚠ ${esc(T(`wk_${w.st}`, { p }))}</div>`;
  }
  // while a camera walks by itself, follow it every 2 s and repaint only the progress (open selects keep their state)
  scheduleWalkPoll() {
    clearTimeout(this._walkT);
    if (this.isConnected === false || !["overview", "poses"].includes(this.tab)) return;
    const mv = Object.keys((this.ov && this.ov.cameras) || {}).filter((c) => { const w = this.autoWalk(c); return w && w.st === "moving"; });
    if (mv.length) this._walkT = setTimeout(() => this.walkTick(mv), 2000);
  }
  async walkTick(was) {
    await this.refreshOverview(true);
    const over = was.some((c) => { const w = this.autoWalk(c); return !w || w.st !== "moving"; });
    if (over) this.snapTs = Date.now();
    if (this.tab === "poses") { this.renderPtz(); return; }
    if (this.tab !== "overview") return;
    if (over) { this.render(); return; }
    for (const c of was) { const box = this.q(`#walk-${c}`); if (box) box.innerHTML = this.walkHtml(c); }
  }
  overrideHtml(cam, s, w) {
    const o = overrideInfo(s, w); if (!o) return "";
    const m = (x) => this.t(`mode_${x}`);
    return `<div class="card warnbox ovr" role="status">⚠ ${esc(this.t(o.cal ? "mo_diff_cal" : "mo_diff", { a: m(o.now), b: m(o.back) }))}
      <div class="row"><button class="primaryish" data-a="mode-back" data-cam="${esc(cam)}">↩ ${esc(this.t("mo_back", { b: m(o.back) }))}</button></div></div>`;
  }
  // why "use the current pose" cannot run now, for every slot ("" = it can)
  poseWhy(cam) {
    const s = this.camState(cam) || {};
    if (this.cur.allow_write === false) return this.t("why_ro");
    if (this.phase) return this.t("why_busy");
    if (this.stale) return this.t("why_stale");
    if (this.dirty) return this.t("po_w_dirty");
    if (s.busy || s.manual_progress || (this.ptzRun && this.ptzRun.cam === cam)) return this.t("po_w_moving");
    if (!asPose(s.pose) || !["read", "estimated"].includes(s.pose_source)) return this.t("po_w_pose");
    return "";
  }
  // Live pose -> this camera's slot, through the same review/save path as any other edit: the tracker's dry run first,
  // then a confirmation that names camera and slot, then the save (optimistic revision + backup).
  async usePose(cam, id, name) {
    await this.refreshOverview(true);                    // the pose of this moment, not the last poll's
    const why = this.poseWhy(cam); if (why) { this.err = why; this.render(); return; }
    const sl = this.slots(cam).find((x) => x.id === id && x.name === name); if (!sl) { this.err = this.t("po_w_gone"); this.render(); return; }
    const s = this.camState(cam); const pose = s.pose.map((x) => Math.round(x * 10) / 10);
    const also = id === "home" ? this.slots(cam).filter((x) => x.fromBase).map((x) => this.slotName(x)) : [];
    if (!applySlotPose(this.work.tracker, this.cur, cam, id, pose)) { this.err = this.t("po_w_gone"); this.render(); return; }
    if (!this.dirty) { this.msg = this.t("po_w_same"); this.render(); return; }
    this.poseAsk = { cam, slot: sl, pose, est: s.pose_source === "estimated", also };
    await this.doPreview();
    if (this.tab !== "poses" || this.sel.cam !== cam) { this.dropPoseDraft(); this.render(); return; }   // you left before confirming
    if (this.poseAsk && !this.poseReady()) {             // refused, timed out or stale: say why and leave nothing pending
      const p = this.preview; const stale = !!this.stale;
      const e = stale ? this.t("po_w_gone") : (p && (p.errors || []).map((x) => humanErr(this.lang, x)).join("; ")) || this.err || this.t("review_bad");
      this.dropPoseDraft(); this.err = stale ? e : `${this.t("save_failed")}: ${e}`; this.render();
    }
  }
  poseReady() { const p = this.preview; return !!(this.poseAsk && p && p.ok && p.sent === JSON.stringify(this.payload())); }
  dropPoseDraft() {
    this.poseAsk = null; this.stale = null; this.preview = null; this.srvErr = {}; this.forms = {};
    if (this.cur) this.work = { tracker: clone(this.cur.tracker), alerts: clone(this.cur.alerts) };
    this.saveDraft();
  }
  async savePose() {
    const q = this.poseAsk; if (!q || this.phase) return;
    if (!this.poseReady()) { this.dropPoseDraft(); this.err = this.t("po_w_gone"); this.render(); return; }
    await this.doSave();
    if (this.toast) { this.poseAsk = null; this.msg = this.t("po_done", { s: this.slotName(q.slot), c: q.cam, p: fmtPose(q.pose) }); this.render(); return; }
    const e = this.stale ? this.t("po_w_gone") : this.err || this.t("save_failed");
    this.dropPoseDraft(); this.err = e; this.render();
  }

  async loadJournal() {
    const args = { kind: this.q("#j-kind").value || "alerts", limit: Number(this.q("#j-limit").value) || 100 };
    const cam = this.q("#j-cam").value, ev = (this.q("#j-event").value || "").trim(), since = (this.q("#j-since").value || "").trim();
    if (cam) args.camera = cam; if (ev) args.event = ev;
    if (since) { const ms = Date.parse(since); args.since = Number.isNaN(ms) ? since : Math.floor(ms / 1000); }
    this.jf = { kind: args.kind, cam, ev, since, limit: args.limit };
    this.journal = { pending: true }; this.render();
    this.journal = await this.ws("journal", args); this.render();
  }

  // ------------------------------------------------------------------ rendering
  render() {
    const T = (k, v) => this.t(k, v);
    const tabs = TABS.map((k) => `<button role="tab" aria-selected="${this.tab === k}" class="tab ${this.tab === k ? "on" : ""}" data-a="tab" data-v="${k}">${esc(T(`tab_${k}`))}</button>`).join("");
    let body;
    if (this.tab === "overview") body = this.rOverview();
    else if (this.tab === "history") body = this.r_history();
    else if (!this.cur || !this.work) body = this.rUnavailable();
    else body = this[`r_${this.tab}`]();
    const n = this.dirty ? this.localChanges().length : 0;
    const online = this.ov ? (this.ov.online === null ? T("unknown") : this.ov.online ? T("online") : T("offline")) : "…";
    const oldPl = this.tab === "history" ? this.q("#hplayer") : null;   // a playing clip survives a global re-render
    this.shadowRoot.innerHTML = `<style>${CSS}</style>
      <div class="top"><h1>${esc(T("title"))} <small>${esc(this.ov ? this.ov.prefix : "")}</small></h1>
        <span class="pill ${this.ov && this.ov.online ? "ok" : "bad"}">${esc(T("tracker"))} ${esc(online)}</span>
        <span class="pill ${this.cur ? "ok" : "warn"}" title="rev">${this.cur ? esc(T("config_rev", { rev: String(this.cur.rev).slice(0, 10) })) : esc(T("config_unavailable"))}</span>
        ${this.cur && this.cur.allow_write === false ? `<span class="pill warn">${esc(T("read_only"))}</span>` : ""}
        ${n ? `<span class="pill warn" role="status">● ${esc(T("unsaved", { n }))}</span>` : ""}
        <span class="grow"></span>
        <button data-a="lang" aria-label="${esc(T("lang_toggle_aria"))}" lang="${this.lang === "es" ? "en" : "es"}">${esc(T("lang_toggle"))}</button>
        <button data-a="reload">${esc(T("reload"))}</button></div>
      <nav class="tabs" role="tablist" aria-label="${esc(T("tabs_aria"))}">${tabs}</nav>
      ${this.rStale()}
      <div aria-live="polite">${this.toast ? `<div class="toast" role="status">✓ ${esc(this.toast)} <button class="icon" data-a="toast-x" aria-label="OK">✕</button></div>` : ""}${this.err ? `<div class="err" role="alert">${esc(this.err)}</div>` : ""}${this.msg ? `<div class="msg">${esc(this.msg)}</div>` : ""}</div>
      <main class="body">${body}</main>
      ${this.cur && this.work && this.tab !== "history" && !this.poseAskShown() ? this.rSaveBar() : ""}`;
    if (this.tab === "history") {
      const np = this.q("#hplayer");
      if (oldPl && np && typeof np.replaceWith === "function" && oldPl.dataset && np.dataset && oldPl.dataset.k === np.dataset.k && oldPl.querySelector("video")) np.replaceWith(oldPl);
      this.hObserve();
    }
  }

  rUnavailable() {
    return `<div class="card warnbox"><b>${esc(this.t("unavail_title"))}</b> ${esc(this.unavailable || "")}<br>
      ${esc(this.t("unavail_body", { t: `${this.ov ? this.ov.prefix : "<prefix>"}/config/current` }))}
      <br><button data-a="retry">${esc(this.t("retry"))}</button></div>`;
  }

  humanPath(path) {   // tracker.cameras.cam1.target_overrides.person.min_score -> ["cam1", "Target adjustments", "person", "Min score"]
    const T = (k, v) => this.t(k, v);
    const tok = path.split(".");
    const out = []; let i = 0; let ctx = "";
    const file = tok[i++];
    if (file === "tracker") {
      if (tok[i] === "cameras") { i++; if (tok[i] !== undefined) out.push(tok[i++]); ctx = "camera"; }
      else if (tok[i] === "defaults") { i++; out.push(T("d_defaults")); ctx = "camera"; }
      else if (tok[i] === "zone_alerts") {
        i++;
        if (tok[i] === "zones") { i++; if (tok[i] !== undefined) out.push(T("d_zone", { n: tok[i++] })); }
        else if (tok[i] === "templates") { i++; if (tok[i] !== undefined) out.push(T("d_tpl", { n: tok[i++] })); }
        else if (tok[i] === "defaults") { i++; out.push(T("d_zdefaults")); }
      }
    } else if (file === "alerts") {
      if (tok[i] === "alerts") { i++; if (tok[i] !== undefined) out.push(T("d_alert", { n: tok[i++] })); }
      else if (tok[i] === "alert_defaults") { i++; out.push(T("d_adefaults")); }
      else if (tok[i] === "speakers") { i++; out.push(T("d_speakers")); }
    }
    for (; i < tok.length; i++) {
      const k = tok[i]; const m = /^(\w+)\[(\d+)\]$/.exec(k);
      if (k === "target_overrides") { out.push(T("d_overrides")); ctx = "tov"; continue; }
      if (ctx === "tov") { out.push(this.L(k)); ctx = "tovl"; continue; }
      if (m && m[1] === "mode_windows") { out.push(`${T("d_windows")} (${T("d_window_n", { n: +m[2] + 1 })})`); continue; }
      if (k === "mode_windows") { out.push(T("d_windows")); continue; }
      out.push(fieldName(this.lang, k) || k);
    }
    return { parts: out, tov: ctx === "tov" || ctx === "tovl" };
  }
  fmtVal(v, tov) {
    if (v === null && tov) return this.t("d_nofollow");
    if (v === undefined || v === null || v === "") return this.t("empty_value");
    if (typeof v === "boolean") return v ? this.t("yes") : this.t("no");
    if (typeof v === "string") return MODES.includes(v) ? `${this.t(`mode_${v}`)}` : v;
    if (Array.isArray(v) && v.every((x) => typeof x !== "object")) return v.join(", ");
    if (isObj(v) && "mode" in v && "from" in v) return windowText(this.lang, v) + (v.note ? ` («${v.note}»)` : "");
    if (Array.isArray(v) && v.length && v.every((x) => isObj(x) && "mode" in x && "from" in x)) return v.map((x) => this.fmtVal(x)).join("; ");
    return JSON.stringify(v);
  }
  humanChange(d) {
    const h = this.humanPath(d.path);
    const what = d.op === "add" ? this.t("d_add", { v: this.fmtVal(d.new, h.tov) }) :
      d.op === "remove" ? this.t("d_remove") : this.t("d_change", { o: this.fmtVal(d.old, h.tov), n: this.fmtVal(d.new, h.tov) });
    return { text: `${h.parts.join(" · ")}: ${what}`, path: d.path };
  }
  effLines(diff) {   // config service diff: {camera: {key: {old, new}} | {_added|_removed: true}}
    if (!diff) return [];
    if (Array.isArray(diff)) return diff.map(show);
    if (typeof diff !== "object") return [show(diff)];
    const out = [];
    for (const [cam, ch] of Object.entries(diff)) {
      if (ch && ch._added) { out.push(`${cam}: ${this.t("d_cam_added")}`); continue; }
      if (ch && ch._removed) { out.push(`${cam}: ${this.t("d_cam_removed")}`); continue; }
      for (const [k, v] of Object.entries(ch || {})) {
        const name = fieldName(this.lang, k) || k;
        const camMin = this.work && this.camObj(cam) ? this.camBase(cam).minScore : null;
        const f = (x) => (k === "targets" && Array.isArray(x) ? x.map((t) => this.t("tgt_item", { label: this.L(t.label), p: t.priority || 0,
          s: fmtScore(t.min_score !== null && t.min_score !== undefined ? t.min_score : camMin) })).join(", ") || this.t("empty_value") : this.fmtVal(x));
        out.push(v && typeof v === "object" && "old" in v ? `${cam} · ${name}: ${f(v.old)} → ${f(v.new)}` : `${cam} · ${name}: ${show(v)}`);
      }
    }
    return out;
  }

  rStale() {
    const s = this.stale; if (!s || !this.cur) return "";
    const T = (k, v) => this.t(k, v);
    const rev = String(this.cur.rev || "").slice(0, 10);
    const ops = (s.kind === "legacy" ? jsonDiff(this.cur ? { tracker: this.cur.tracker, alerts: this.cur.alerts } : {}, s.draft) : s.ops || [])
      .slice(0, 12).map((d) => this.humanChange(d).text);
    let body, btns;
    if (s.kind === "applied") { body = T("stale_applied"); btns = `<button class="primary" data-a="stale" data-how="ok">${esc(T("stale_ok"))}</button>`; }
    else if (s.kind === "partial") {
      body = T("stale_partial");
      btns = `<button class="primary" data-a="stale" data-how="rebase">${esc(T("stale_rebase"))}</button> <button data-a="stale" data-how="discard">${esc(T("stale_discard"))}</button>`;
    } else {
      body = T("stale_legacy");
      btns = `<button data-a="stale" data-how="discard" class="primary">${esc(T("stale_discard"))}</button> <button data-a="stale" data-how="keep">${esc(T("stale_keep"))}</button>`;
    }
    return `<div class="card stalebox" role="alert"><b>${esc(T("stale_title", { rev }))}</b> ${esc(body)}
      ${s.kind !== "applied" && ops.length ? `<ul>${ops.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}<div class="row">${btns}</div></div>`;
  }

  // One save bar, always visible (sticky at the bottom, also on phones), with explicit states and the reason
  // every disabled button is disabled: no changes -> N changes -> Review (dry run) -> Save -> toast or error.
  rSaveBar() {
    const T = (k, v) => this.t(k, v);
    const p = this.preview; const ro = this.cur.allow_write === false;
    const changes = this.dirty ? this.localChanges().map((d) => this.humanChange(d)) : [];
    const ce = this.dirty ? this.clientErrors() : [];
    const busy = !!this.phase;
    const sentNow = p && !p.pending && p.sent === JSON.stringify(this.payload());
    let whyReview = "", whySave = "";
    if (busy) whyReview = whySave = T("why_busy");
    else if (this.stale) whyReview = whySave = T("why_stale");
    else if (!this.dirty) whyReview = whySave = T("why_nochanges");
    else if (ce.length) whyReview = whySave = T("why_fix_errors", { n: ce.length });
    if (!whySave) {
      if (ro) whySave = T("why_ro");
      else if (!p || p.pending) whySave = T("why_review_first");
      else if (!sentNow) whySave = T("why_review_again");
      else if (!p.ok) whySave = T("why_rejected");
    }
    const canReview = !whyReview, canSave = !whySave;
    const state = this.phase === "reviewing" ? `<span class="spin" aria-hidden="true"></span> ${esc(T("reviewing"))}`
      : this.phase === "saving" ? `<span class="spin" aria-hidden="true"></span> ${esc(T("saving"))}`
      : this.dirty ? `● ${esc(T("unsaved", { n: changes.length }))}` : esc(T("sb_none"));
    let pv = "";
    if (p && !p.pending && sentNow) {
      const eff = this.effLines(p.diff);
      const errs = (p.errors || []).map((x) => `<li>${esc(humanErr(this.lang, x))}</li>`).join("");
      const infos = [...(p.warnings || [])].map((x) => `<li>${esc(show(x))}</li>`).join("");
      const title = p.ok ? T("review_ok2") : p.unavailable ? T("review_unavail") : p.timeout ? T("review_timeout") : T("review_bad");
      pv = `<div class="${p.ok ? "okbox" : "badbox"}" role="status"><b>${esc(title)}</b>
        ${errs ? `<ul class="errlist">${errs}</ul>` : ""}
        ${p.ok ? `<div><b>${esc(T("effect", { n: eff.length }))}</b><ul>${eff.map((x) => `<li>${esc(x)}</li>`).join("") || `<li>${esc(T("no_effect"))}</li>`}</ul></div>` : ""}
        ${infos ? `<details class="infobox"><summary>ℹ ${esc(T("info_title"))} (${(p.warnings || []).length})</summary><ul>${infos}</ul></details>` : ""}
        ${p.ok ? `<label class="block">${esc(T("reason_label"))}<input id="reason" value="${esc(this.reason)}" placeholder="${esc(T("reason_ph"))}"></label>` : ""}
        <details><summary>${esc(T("tech_detail"))}</summary><pre>${esc((p.local_diff || []).map((x) => `${x.op.padEnd(6)} ${x.path}: ${x.op !== "add" ? show(x.old) : ""}${x.op === "change" ? " → " : ""}${x.op !== "remove" ? show(x.new) : ""}`).join("\n"))}</pre></details></div>`;
    }
    const why = (txt) => (txt ? `<div class="why">${esc(txt)}</div>` : "");
    const ceList = ce.length ? `<ul class="errlist">${ce.slice(0, 8).map((x) => `<li>${esc(x.where)}: ${esc(x.text)}</li>`).join("")}</ul>` : "";
    const general = this.srvLines("general");
    return `<section class="savebar ${this.dirty ? "dirty" : "clean"}" aria-label="${esc(T("review"))}">
      ${ro ? `<div class="warn">${esc(T("ro_note"))}</div>` : ""}
      <div class="sbrow"><b class="sbstate" role="status">${state}</b><span class="grow"></span>
        <button data-a="preview" class="${canReview && !sentNow ? "primary" : ""}" ${canReview ? "" : "disabled"} title="${esc(whyReview || T("sb_steps"))}">${esc(T("review_btn"))}</button>
        <button data-a="save" class="${canSave ? "primary" : ""}" ${canSave ? "" : "disabled"} title="${esc(whySave)}">${esc(T("save_btn"))}</button>
        <button data-a="discard" ${this.dirty && !busy ? "" : "disabled"} title="${esc(this.dirty ? T("discard_confirm") : T("why_nochanges"))}">${esc(T("discard_btn"))}</button></div>
      ${this.dirty && !canSave && whySave && !busy ? why(whyReview ? whyReview : whySave) : ""}
      ${this.dirty && !p ? `<div class="hint sbsteps">${esc(T("sb_steps"))}</div>` : ""}
      ${ceList}${general}
      ${changes.length ? `<details class="changes" ${p || this.isNarrow() ? "" : "open"}><summary>${esc(T("what_changes", { n: changes.length }))}</summary><ul>${changes.map((c) => `<li>${esc(c.text)} <code class="key">${esc(c.path)}</code></li>`).join("")}</ul></details>` : ""}
      ${this.phase === "reviewing" ? "" : pv}</section>`;
  }

  camSelect(key = "cam") {
    const cams = this.cameras(); if (!this.sel[key] || !cams.includes(this.sel[key])) this.sel[key] = cams[0];
    return `<label class="camsel">${esc(this.t("camera"))} <select data-sel="${key}">${cams.map((c) => `<option ${c === this.sel[key] ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></label>`;
  }
  modeOptions(selected, withDefault = false) {
    return [...MODES, ...(withDefault ? ["default"] : [])].map((m) => `<option value="${m}" ${m === selected ? "selected" : ""}>${esc(this.t(`mode_${m}`))} (${m})</option>`).join("");
  }
  stateName(s) { const k = `st_${s}`; const v = this.t(k); return v === k ? s || "?" : v; }

  rOverview() {
    const T = (k, v) => this.t(k, v);
    if (!this.ov) return esc(T("loading"));
    const cams = Object.entries(this.ov.cameras || {});
    if (!cams.length) return `<div class="card empty">${esc(T("no_cameras"))}</div>`;
    const slot = Math.floor(Date.now() / 30000);
    const cards = cams.map(([cam, { state: s, window: w }]) => {
      const ent = this._hass && this._hass.states && this._hass.states[`camera.${cam}`];
      const pic = ent && ent.attributes && ent.attributes.entity_picture;
      const snap = pic ? `<img class="snap" alt="${esc(cam)}" loading="lazy" src="${esc(pic)}${pic.includes("?") ? "&" : "?"}t=${slot}">` : "";
      const sum = this.work && this.camObj(cam) ? this.summary(cam) : null;
      const pr = s.pause_reason ? T(`pause_r_${s.pause_reason}`) : "";
      const locked = !!(s.override_blocked && w && w.locked);
      const lockAttr = locked ? `disabled title="${esc(T("ov_locked_title", { t: w.to }))}"` : "";
      const refused = s.last_refusal && s.last_refusal.ts && Date.now() / 1000 - s.last_refusal.ts < 3600 ? s.last_refusal : null;
      const noPriv = this.cur && this.work && this.camObj(cam) && !asPose(layerOf(this.cur.tracker, this.cur, cam, "privacy_pose").value);
      return `<article class="card cam" aria-label="${esc(cam)}">
        <header><h2>${esc(cam)}</h2><span class="pill mode-${esc(s.mode)}">${esc(T(`mode_${s.mode}`))}</span>${s.paused ? `<span class="pill warn">${esc(T("pause"))}</span>` : ""}${locked ? `<span class="pill lock" title="${esc(T("ov_locked_title", { t: w.to }))}">${esc(T("ov_locked", { t: w.to }))}</span>` : ""}</header>
        ${snap}
        <dl>
          <dt>${esc(T("ov_mode"))}</dt><dd>${esc(T(`mode_${s.mode}`))} <code class="key">${esc(s.mode)}</code><div class="hint">${esc(T("ov_configured", { m: T(`mode_${s.configured_mode}`) }))}${overrideInfo(s, w) ? ` · ${esc(T("ov_manual_override"))}` : ""}</div></dd>
          <dt>${esc(T("ov_state"))}</dt><dd>${esc(this.stateName(s.state))}<div class="hint">${esc(T("ov_pose", { p: (s.pose || []).join(", ") || "?" }))}</div></dd>
          <dt>${esc(T("ov_window"))}</dt><dd>${w ? esc(windowText(this.lang, w)) : esc(this.ov.config_available ? T("ov_window_none") : T("ov_window_na"))}</dd>
          <dt>${esc(T("ov_hold"))}</dt><dd>${s.manual_until ? esc(T("ov_hold_until", { t: fmtTime(this.lang, s.manual_until) })) : esc(T("ov_hold_none"))}</dd>
          <dt>${esc(T("ov_pause"))}</dt><dd>${s.paused ? esc(T("ov_paused_yes", { r: pr })) : esc(T("ov_paused_no"))}</dd>
          ${sum ? `<dt>${esc(T("ov_follows"))}</dt><dd>${esc(sum.text)}</dd>` : ""}
        </dl>
        ${this.overrideHtml(cam, s, w)}<div id="walk-${esc(cam)}">${this.walkHtml(cam)}</div>
        ${noPriv ? `<div class="${s.mode === "privacy" ? "err" : "warn"}">⚠ ${esc(T(s.mode === "privacy" ? "po_nopriv_now" : "po_nopriv"))} <button class="linkish" data-a="goto-poses" data-cam="${esc(cam)}">${esc(T("po_nopriv_fix"))}</button></div>` : ""}
        <div class="ctl">
          <label>${esc(T("ov_mode"))} <select id="mode-${esc(cam)}" ${lockAttr}>${this.modeOptions(s.mode, true)}</select></label>
          <button data-a="mode" data-cam="${esc(cam)}" ${lockAttr}>${esc(T("apply"))}</button>
          <button data-a="silent" data-cam="${esc(cam)}" data-on="${s.mode === "silent" ? 0 : 1}" aria-pressed="${s.mode === "silent"}" ${lockAttr}>${esc(s.mode === "silent" ? T("silent_off") : T("silent_on"))}</button>
          <button data-a="pause" data-cam="${esc(cam)}" data-on="${s.paused ? 0 : 1}" aria-pressed="${!!s.paused}" ${this.ov.config_available || "pause_reason" in s ? "" : `disabled title="${esc(T("needs_config"))}"`}>${esc(s.paused ? T("resume") : T("pause"))}</button>
          <button data-a="goto-cam" data-cam="${esc(cam)}">${esc(T("move_camera"))}</button>
          ${this.cur && this.work && this.camObj(cam) ? `<button data-a="goto-poses" data-cam="${esc(cam)}">${esc(T("po_open"))}</button>` : ""}
          ${locked ? `<div class="hint">${esc(T("ov_locked_title", { t: w.to }))}</div>` : ""}
          ${refused ? `<div class="hint">${esc(T("ov_refused", { m: T(`mode_${refused.requested}`), r: refused.reason }))}</div>` : ""}
        </div></article>`;
    }).join("");
    const help = `<details class="card"><summary>${esc(T("modes_help_title"))}</summary><ul>${[...MODES, "default"].map((m) => `<li><b>${esc(T(`mode_${m}`))}</b> <code class="key">${m}</code>: ${esc(T(`mode_help_${m}`))}</li>`).join("")}</ul></details>`;
    return `<div class="grid">${cards}</div>${help}`;
  }

  poseAskShown() { return this.tab === "poses" && !!this.poseAsk && (!!this.phase || this.poseReady()); }
  r_poses() {
    const cam = this.camSelect(); if (!this.sel.cam) return cam;
    return `<div class="poses">${cam}<p class="hint">${esc(this.t("po_intro"))}</p><div id="posesbox">${this.rPosesInner(this.sel.cam)}</div></div>`;
  }
  rPosesInner(cam) {
    const T = (k, v) => this.t(k, v); const s = this.camState(cam) || {}; const o = (this.ov && this.ov.cameras && this.ov.cameras[cam]) || {};
    const c = esc(cam); const pose = asPose(s.pose); const asking = this.poseAskShown() ? this.poseAsk : null; const why = asking ? "" : this.poseWhy(cam);
    const goWhy = !("manual_allowed" in s) ? T("ptz_unsupported") : s.manual_allowed ? "" : T("po_w_go", { r: ptzReason(this.lang, s.manual_refusal) || "?" });
    const url = this.snapUrl(cam); const busy = !!(s.manual_progress || (this.ptzRun && this.ptzRun.cam === cam));
    const top = `<section class="card" aria-label="${esc(T("po_now"))}">${this.overrideHtml(cam, s, o.window)}
      <div><b>${esc(pose ? T("po_now_pose", { p: fmtPose(pose) }) : T("po_nopose_now"))}</b>${s.pose_source === "estimated" ? ` <span class="hint">${esc(T("po_src_estimated"))}</span>` : ""}
        ${s.mode ? `<span class="pill mode-${esc(s.mode)}">${esc(T(`mode_${s.mode}`))}</span>` : ""}</div>
      ${url ? `<img class="snap" alt="${c}" src="${esc(url)}">` : ""}
      ${this.walkHtml(cam)}<div aria-live="polite">${this.ptzStatus(cam)}</div>
      <div class="row"><button data-a="goto-cam" data-cam="${c}">${esc(T("po_move"))}</button>${url ? `<button data-a="snap-refresh">${esc(T("po_photo"))}</button>` : ""}
        ${busy ? `<button class="danger" data-a="ptz" data-act="stop" data-cam="${c}">${esc(T("ptz_stop"))}</button>` : ""}
        ${s.manual_until && !busy ? `<button data-a="ptz" data-act="resume" data-cam="${c}">${esc(T("ptz_resume"))}</button>` : ""}</div>
      ${s.manual_until && !busy ? `<div class="hint">${esc(T("ptz_held", { t: fmtTime(this.lang, s.manual_until) }))}</div>` : ""}
      ${why ? `<div class="warn">${esc(T("po_use"))}: ${esc(why)}</div>` : ""}${goWhy ? `<div class="hint">${esc(goWhy)}</div>` : ""}</section>`;
    const rows = this.slots(cam).map((x) => {
      const nm = this.slotName(x); const at = pose && x.value ? this.stepsTo(cam, pose, x.value) : null;
      const same = x.own && pose && fmtPose(pose) === fmtPose(x.value);
      const from = x.map ? T("po_map") : !x.value ? "" : x.fromBase ? T("po_inh_home") : x.own ? T("po_own") : T("po_inh", { o: this.originText(x.origin) });
      const uses = x.kind === "privacy" ? T("po_u_privacy") : x.kind === "schedule" ? T("po_u_sch", { a: x.from || "?", b: x.to || "?" }) : T(x.rest ? "po_u_home_rest" : "po_u_home");
      const r = s.range; const inBox = (b) => x.value[0] >= b[0] && x.value[0] <= b[1] && x.value[1] >= b[2] && x.value[1] <= b[3];
      const clamp = x.value && !goWhy && r && Array.isArray(r.track) && (!r.track.some(inBox) || (r.forbidden || []).some(inBox));
      const data = `data-cam="${c}" data-s="${esc(x.id)}" data-n="${esc(x.name)}"`;
      const uw = asking ? T("why_busy") : why || (same ? T("po_w_same") : ""); const gw = goWhy || (x.value ? "" : T("po_w_novalue"));
      const mine = asking && asking.slot.id === x.id;
      return `<article class="card slot ${x.active ? "on" : ""}" aria-label="${esc(nm)}"><header><h3>${esc(nm)}</h3>${from ? `<span class="pill ${x.own ? "ok" : ""}">${esc(from)}</span>` : ""}${x.active ? `<span class="pill lit">${esc(T("po_active"))}</span>` : ""}</header>
        <dl><dt>${esc(T("po_saved"))}</dt><dd><b>${esc(x.value ? fmtPose(x.value) : x.map ? T("po_unknown") : T("po_none"))}</b></dd>
          <dt>${esc(T("po_cam_now"))}</dt><dd>${esc(pose ? fmtPose(pose) : T("po_unknown"))}${at === null ? "" : ` · ${esc(at ? T("po_away", { n: at }) : T("po_here"))}`}</dd>
          <dt>${esc(T("po_uses"))}</dt><dd>${esc(uses)}</dd></dl>
        ${x.kind === "privacy" && !x.value ? `<div class="${x.active ? "err" : "warn"}">⚠ ${esc(T(x.active ? "po_nopriv_now" : "po_nopriv"))}</div>` : ""}
        ${x.kind !== "privacy" && !x.value && !x.map ? `<div class="hint">${esc(T("po_home_none"))}</div>` : ""}
        ${mine ? this.rPoseAsk() : `<div class="row"><button class="primaryish" data-a="pose-use" ${data} ${uw ? `disabled title="${esc(uw)}"` : ""} aria-label="${esc(T("po_use_aria", { s: nm, c: cam }))}">${esc(T("po_use"))}</button>
          <button data-a="pose-go" ${data} ${gw ? `disabled title="${esc(gw)}"` : ""} aria-label="${esc(T("po_go_aria", { s: nm, c: cam }))}">${esc(T("po_go"))}</button></div>
          ${same && !why ? `<div class="hint">${esc(T("po_w_same"))}</div>` : ""}${clamp ? `<div class="hint">${esc(T("po_go_clamp"))}</div>` : ""}`}</article>`;
    }).join("");
    return top + rows;
  }
  // the confirmation, inside the slot's own row: camera, slot, old -> new, side effects and the tracker's new notices
  rPoseAsk() {
    const T = (k, v) => this.t(k, v); const q = this.poseAsk; const x = q.slot;
    if (this.phase) return `<div class="progress" role="status"><span class="spin" aria-hidden="true"></span> ${esc(T(this.phase === "reviewing" ? "reviewing" : "saving"))}</div>`;
    const known = new Set(((this.cur && this.cur.warnings) || []).map(show)); const news = (this.preview.warnings || []).map(show).filter((m) => !known.has(m));
    const notes = [x.copies === "geo" ? T("po_n_geo", { o: this.originText(x.origin) }) : x.copies === "sch" ? T("po_n_sch", { o: this.originText(x.origin) }) : "",
      q.also.length ? T("po_n_also", { l: q.also.join(", ") }) : "", q.est ? T("po_n_est") : ""].filter(Boolean);
    const title = T("po_ask", { s: this.slotName(x), c: q.cam });
    return `<div class="okbox ask" role="group" aria-label="${esc(title)}"><b role="status">${esc(title)}</b>
      <div class="big">${esc(x.value ? fmtPose(x.value) : T("po_none"))} → ${esc(fmtPose(q.pose))}</div>
      ${notes.map((n) => `<div class="info">ℹ ${esc(n)}</div>`).join("")}${news.map((m) => `<div class="warn">⚠ ${esc(T("po_warn", { m }))}</div>`).join("")}
      <div class="hint">${esc(T("po_ask_ok"))}</div>
      <details><summary>${esc(T("po_detail"))}</summary><ul>${this.localChanges().map((d) => this.humanChange(d)).map((h) => `<li>${esc(h.text)} <code class="key">${esc(h.path)}</code></li>`).join("")}</ul></details>
      <div class="row"><button class="primary" data-a="pose-save">${esc(T("po_save", { c: q.cam }))}</button><button data-a="pose-cancel">${esc(T("po_cancel"))}</button></div></div>`;
  }

  r_calendar() {
    const T = (k, v) => this.t(k, v);
    const cam = this.camSelect(), c = this.camObj(this.sel.cam); if (!c) return cam;
    const wins = c.mode_windows || [];
    const inh = !c.mode_windows && this.work.tracker.defaults && this.work.tracker.defaults.mode_windows;
    const at = (i, f) => `data-cam="${esc(c.name)}" data-i="${i}" data-f="${f}"`;
    const rows = wins.map((w, i) => {
      const errs = windowErrors(w);
      return `<div class="card win"><div class="wintext">${esc(windowText(this.lang, w))}${w.note ? ` · <i>${esc(w.note)}</i>` : ""}</div>
        <div class="winrow">
          <label>${esc(T("ov_mode"))} <select data-c="win" ${at(i, "mode")}>${this.modeOptions(w.mode)}</select></label>
          <label>${esc(T("cal_from"))} <input type="time" value="${esc(w.from)}" data-c="win" ${at(i, "from")}></label>
          <label>${esc(T("cal_to"))} <input type="time" value="${esc(w.to)}" data-c="win" ${at(i, "to")}></label>
          <button class="danger" data-a="win-del" data-cam="${esc(c.name)}" data-i="${i}">${esc(T("cal_del"))}</button></div>
        <div class="chips" role="group" aria-label="${esc(T("cal_days"))}">${DAYS.map((d) => `<button class="chip ${(w.days || []).includes(d) ? "on" : ""}" aria-pressed="${(w.days || []).includes(d)}" aria-label="${esc(T(`day_${d}`))}" data-a="win-day" data-cam="${esc(c.name)}" data-i="${i}" data-day="${d}">${esc(T(`dshort_${d}`))}</button>`).join("")}
          <span class="sep"></span>
          <button class="chip" data-a="win-days" data-set="work" data-cam="${esc(c.name)}" data-i="${i}">${esc(T("weekdays"))}</button>
          <button class="chip" data-a="win-days" data-set="weekend" data-cam="${esc(c.name)}" data-i="${i}">${esc(T("weekend"))}</button>
          <button class="chip" data-a="win-days" data-set="all" data-cam="${esc(c.name)}" data-i="${i}">${esc(T("every_day"))}</button></div>
        ${!(w.days || []).length && !(w.dates || []).length ? `<div class="info">ℹ ${esc(T("cal_alldays"))}</div>` : ""}
        ${errs.map(([k, v]) => `<div class="err" role="alert">${esc(T(k, { v }))}</div>`).join("")}${this.srvLines(`win:${c.name}:${i}`)}
        <label class="block lock"><input type="checkbox" ${w.lock === true ? "checked" : ""} data-c="win" ${at(i, "lock")} aria-describedby="lock-h-${i}"> 🔒 ${esc(T("cal_lock"))} <code class="key">lock</code>
          <span class="hint" id="lock-h-${i}">${esc(T("cal_lock_help"))}</span></label>
        <label class="block note">${esc(T("cal_note"))} <input value="${esc(w.note || "")}" placeholder="…" data-c="win" ${at(i, "note")} aria-describedby="note-h-${i}">
          <span class="hint" id="note-h-${i}">${esc(T("cal_note_help"))}</span></label>
        <details><summary>${esc(T("cal_more"))}</summary>
          <label>${esc(T("cal_dates"))} <input value="${esc((w.dates || []).join(", "))}" placeholder="2026-01-05, …" data-c="win" ${at(i, "dates")}></label></details></div>`;
    }).join("");
    const conf = c.mode || (this.work.tracker.defaults || {}).mode || "dry_run";
    return `${cam}<p class="hint">${esc(T("cal_help"))} ${esc(T("cal_manual"))} <code class="key">mode_windows</code></p>
      ${inh ? `<div class="card"><b>${esc(T("cal_inherited"))}</b><ul>${inh.map((w) => `<li>${esc(windowText(this.lang, w))}</li>`).join("")}</ul></div>` : ""}
      ${rows || `<div class="card empty">${esc(T("cal_empty", { m: T(`mode_${conf}`) }))}</div>`}
      <button class="primaryish" data-a="win-add" data-cam="${esc(c.name)}">＋ ${esc(T("cal_add"))}</button>`;
  }

  r_protocols() {
    const T = (k, v) => this.t(k, v);
    const cam = this.camSelect(), c = this.camObj(this.sel.cam); if (!c) return cam;
    const { rows, base } = this.targetRows(c.name);
    const catalog = base.catalog; const names = Object.keys(catalog);
    const dflt = (this.work.tracker.defaults || {}).profile;
    const cur = base.names;
    const desc = (n) => { const p = catalog[n]; return p && p.description ? p.description : ""; };
    const sum = this.summary(c.name);
    const fl = this.frigateLabels(c.name);
    const plist = names.map((n) => `<div class="prof"><label><input type="checkbox" ${cur.includes(n) ? "checked" : ""} data-c="prof" data-cam="${esc(c.name)}" data-p="${esc(n)}"> <b>${esc(n)}</b></label>
      ${cur.includes(n) && cur.length > 1 ? `<button class="icon" aria-label="${esc(T("up"))} ${esc(n)}" data-a="prof-up" data-cam="${esc(c.name)}" data-p="${esc(n)}">↑</button><button class="icon" aria-label="${esc(T("down"))} ${esc(n)}" data-a="prof-down" data-cam="${esc(c.name)}" data-p="${esc(n)}">↓</button>` : ""}
      ${cur[0] === n ? `<span class="pill ok">${esc(T("base"))}</span>` : ""}<div class="hint clamp">${esc(desc(n))}</div></div>`).join("");
    const cs = `data-cam="${esc(c.name)}"`;
    const trows = rows.map((r) => {
      const l = esc(r.label); const o = isObj(r.ov) ? r.ov : {};
      const dis = r.follow && !r.orphan ? "" : "disabled";
      const inp = (f, ph, size = 5) => {
        const id = `tov-${r.label}-${f}`;
        return `<input size="${size}" ${dis} aria-label="${esc(T(f))} ${l}" value="${esc(o[f] !== undefined ? toInput(TARGET_FIELDS[f], o[f]) : "")}" placeholder="${esc(ph)}" data-c="tov" ${cs} data-l="${l}" data-f="${f}">${this.fieldErr[id] ? `<div class="err">${esc(this.fieldErr[id])}</div>` : ""}`;
      };
      const warn = [];
      if (r.orphan) warn.push(`<div class="err">${esc(T("orphan"))}</div>`);
      if (fl && !fl.includes(r.label)) warn.push(`<div class="info">ⓘ ${esc(T("frigate_missing"))}</div>`);
      const srcTxt = r.orphan ? "" : r.ownList ? T("from_camera_list") : r.src ? T("from_protocol", { p: r.src }) : "";
      return `<tr class="${r.has ? "own" : ""} ${r.follow ? "" : "off"}">
        <td data-h="${esc(T("target"))}"><b>${esc(this.L(r.label))}</b> <code class="key">${l}</code>${r.has ? ` <span class="pill ok">${esc(T("adjusted"))}</span>` : ""}<div class="hint">${esc(srcTxt)}</div>${warn.join("")}</td>
        <td data-h="${esc(T("follow"))}">${r.orphan ? "" : `<div class="seg" role="group" aria-label="${esc(T("follow"))} ${l}">
          <button data-a="tov-follow" ${cs} data-l="${l}" data-v="1" aria-pressed="${r.follow}" class="${r.follow ? "on" : ""}">${esc(T("yes"))}</button>
          <button data-a="tov-follow" ${cs} data-l="${l}" data-v="0" aria-pressed="${!r.follow}" class="${r.follow ? "" : "on offbtn"}">${esc(T("no"))}</button></div>`}</td>
        <td data-h="${esc(T("priority"))}">${r.orphan ? "" : inp("priority", r.base.priority !== undefined ? r.base.priority : 0)}</td>
        <td data-h="${esc(T("min_score"))}">${r.orphan ? "" : inp("min_score", fmtScore(r.inhScore))}</td>
        <td data-h="${esc(T("min_area"))}">${r.orphan ? "" : inp("min_area", r.inhArea === null || r.inhArea === undefined ? "" : r.inhArea)}</td>
        <td data-h="${esc(T("identity"))}">${r.orphan ? "" : inp("identity", (r.base.identity || []).join(", "), 10)}</td>
        <td data-h="${esc(T("identity_required"))}">${r.orphan ? "" : `<input type="checkbox" ${dis} aria-label="${esc(T("identity_required"))} ${l}" ${o.identity_required ? "checked" : ""} data-c="tov" ${cs} data-l="${l}" data-f="identity_required">`}</td>
        <td>${r.has ? `<button data-a="tov-del" ${cs} data-l="${l}" aria-label="${esc(T("remove_adj_aria", { l: this.L(r.label) }))}">✕ ${esc(T("remove_adj"))}</button>` : ""}</td></tr>`;
    }).join("");
    // add control: labels not in the list, from other protocols, from Frigate, then other known ones
    const present = new Set(rows.map((r) => r.label));
    const fromProt = {};
    for (const [n, p] of Object.entries(catalog)) for (const t of profileBody(p).targets || []) { const lb = typeof t === "string" ? t : t.label; if (!present.has(lb) && !fromProt[lb]) fromProt[lb] = n; }
    const fr = (fl || []).filter((x) => !present.has(x) && !fromProt[x]);
    const known = Object.keys(LABELS.es).filter((x) => !present.has(x) && !fromProt[x] && !fr.includes(x));
    const opt = (x, extra = "") => `<option value="${esc(x)}">${esc(this.L(x))} (${esc(x)})${extra}</option>`;
    const addSel = `<select id="tov-new" aria-label="${esc(T("add_target"))}"><option value="">${esc(T("add_choose"))}</option>
      ${Object.keys(fromProt).length ? `<optgroup label="${esc(T("add_group_other"))}">${Object.entries(fromProt).map(([x, n]) => opt(x, ` — ${n}`)).join("")}</optgroup>` : ""}
      ${fr.length ? `<optgroup label="${esc(T("add_group_frigate"))}">${fr.map((x) => opt(x)).join("")}</optgroup>` : ""}
      <optgroup label="${esc(T("add_group_known"))}">${known.map((x) => opt(x)).join("")}</optgroup></select>`;
    const peopleOn = cur.includes("people");
    return `${cam}
      <div class="card summary" role="status"><div class="big">${esc(sum.text)}</div>${sum.off ? `<div>${esc(sum.off)}</div>` : ""}<div class="hint">${esc(sum.source)}</div></div>
      <h2>${esc(T("targets"))} <code class="key">target_overrides</code></h2>
      <ul class="help"><li>${esc(T("help_follow"))}</li><li>${esc(T("help_priority"))}</li><li>${esc(T("help_min_score"))}</li></ul>
      ${this.frigate && this.frigate.available === false ? `<p class="hint">${esc(T("frigate_unknown"))}</p>` : ""}
      ${rows.length ? `<table class="stack tgt"><thead><tr><th>${esc(T("target"))}</th><th>${esc(T("follow"))}</th><th>${esc(T("priority"))} <code class="key">priority</code></th><th>${esc(T("min_score"))} <code class="key">min_score</code></th><th>${esc(T("min_area"))} <code class="key">min_area</code></th><th>${esc(T("identity"))} <code class="key">identity</code></th><th>${esc(T("identity_required"))}</th><th></th></tr></thead><tbody>${trows}</tbody></table>` : `<div class="card empty">${esc(T("no_targets"))}</div>`}
      <div class="card add"><b>${esc(T("add_target"))}</b><div class="hint">${esc(T("add_help"))}</div>
        <div class="row">${addSel} <input id="tov-free" list="tov-labels" aria-label="${esc(T("add_free_aria"))}" placeholder="${esc(T("add_free_ph"))}">
        <button class="primaryish" data-a="tov-add" ${cs}>＋ ${esc(T("add_target_btn"))}</button></div></div>
      <h2>${esc(T("protocols"))} <code class="key">profile</code></h2>
      <p class="hint">${esc(T("protocols_help"))} ${dflt && !c.profile ? esc(T("inherited_site", { v: JSON.stringify(dflt) })) : ""} ${esc(T("catalog_ro"))}</p>
      ${plist || `<i>${esc(T("no_catalog"))}</i>`}
      <h2>${esc(T("person_tracking"))}</h2><label><input type="checkbox" ${c.allow_person_tracking ? "checked" : ""} data-c="apt" ${cs}> ${esc(T("allow_person"))} <code class="key">allow_person_tracking</code></label>
      <div class="hint">${esc(T("allow_person_help"))}</div>
      ${peopleOn && !c.allow_person_tracking ? `<div class="err" role="alert">${esc(T("person_needs_opt"))}</div>` : ""}`;
  }

  originText(o) {
    if (!o) return this.t("o_unset");
    const k = `o_${o}`; const v = this.t(k);
    if (v !== k) return v;
    if (o.startsWith("profile")) return `${this.t("protocols").toLowerCase()} ${o.replace(/^profile:?/, "")}`;
    if (o.startsWith("template")) return `${this.t("tpl").toLowerCase()} ${o.replace(/^template:?/, "")}`;
    return o;
  }

  fieldRow(ctx, f, opts = {}) {
    const T = (k, v) => this.t(k, v);
    const id = `${ctx}-${f.key}`.replace(/[^A-Za-z0-9_-]/g, "_");
    const lab = `aria-label="${esc(fieldName(this.lang, f.key) || f.key)}"`;
    let input;
    const optName = (o) => (MODES.includes(o) ? `${T(`mode_${o}`)} (${o})` : f.key === "exempt_scope" ? `${T(`scope_n_${o}`)} (${o})` : o);
    if (f.widget === "select") input = `<select id="in-${id}" ${lab}>${["", ...(f.options || [])].map((o) => `<option value="${esc(o)}" ${o === f.value ? "selected" : ""}>${esc(optName(o))}</option>`).join("")}</select>`;
    else if (f.widget === "boolean") input = `<select id="in-${id}" ${lab}><option value="true" ${f.value === true ? "selected" : ""}>${esc(T("yes"))}</option><option value="false" ${f.value === false ? "selected" : ""}>${esc(T("no"))}</option></select>`;
    else if (f.widget === "json") input = `<textarea id="in-${id}" ${lab} data-g="${esc(f.key)}" data-gid="${esc(id)}" data-ge="${esc(JSON_EXPECT[f.key] || (f.key === "calibration" || f.key === "speakers" ? "object" : f.inherited !== undefined && f.inherited !== null ? jsonKind(f.inherited) : "any"))}" rows="${Math.min(12, toInput("json", f.value).split("\n").length + 1)}">${esc(toInput("json", f.value))}</textarea>${this.jsonGuideHtml(f, id)}`;
    else input = `<input id="in-${id}" ${lab} value="${esc(toInput(f.widget, f.value))}">`;
    const own = opts.own !== undefined ? opts.own : f.overridden;
    const pose = f.widget === "pose" && opts.cam ? `<button class="icon" data-a="usepose" data-cam="${esc(opts.cam)}" data-id="${id}" title="${esc(T("use_pose"))}" aria-label="${esc(T("use_pose"))}">⌖</button>` : "";
    const human = fieldName(this.lang, f.key);
    const fe = this.fieldErr[id];
    return `<tr class="${own ? "own" : ""}"><td data-h=""><b>${esc(human || f.key)}</b>${human ? ` <code class="key">${esc(f.key)}</code>` : ""}<div class="hint">${esc(f.description || "")}</div></td>
      <td>${input}${pose}<div class="hint">${esc(T(`widget_${f.widget}`))}</div>${fe ? `<div class="err" role="alert">${esc(fe)}</div>` : ""}</td>
      <td>${own ? `<span class="pill ok">${esc(T("origin_here"))}</span>` : `<span class="pill">${esc(T("origin_from", { o: this.originText(f.origin || "builtin") }))}</span>`}
        ${own && f.inherited_origin && f.inherited !== null && f.inherited !== undefined ? `<div class="hint">${esc(T("inherits", { v: show(f.inherited), o: this.originText(f.inherited_origin) }))}</div>` : ""}</td>
      <td class="acts"><button data-a="set" data-ctx="${esc(ctx)}" data-key="${esc(f.key)}" data-w="${f.widget}" data-id="${id}">${esc(T("set"))}</button>
        ${own && f.key !== "name" ? `<button data-a="reset" data-ctx="${esc(ctx)}" data-key="${esc(f.key)}" data-id="${id}">${esc(T("reset"))}</button>` : ""}</td></tr>`;
  }

  filterBar(key) {
    return `<div class="filter"><input type="search" data-filter="${key}" aria-label="${esc(this.t("search_aria"))}" placeholder="${esc(this.t("search_ph"))}" value="${esc(this.filter[key] || "")}">
      <label><input type="checkbox" data-own="${key}" ${this.onlyOwn[key] ? "checked" : ""}> ${esc(this.t("only_own"))}</label></div>`;
  }
  filtered(key, fields) {
    const q = (this.filter[key] || "").toLowerCase();
    return fields.filter((f) => (!this.onlyOwn[key] || f.overridden) &&
      (!q || [f.key, f.description, fieldName(this.lang, f.key)].some((x) => x && String(x).toLowerCase().includes(q))));
  }

  schemaFields(sec, obj, extraKeys = []) {
    const sch = this.schema(sec); const keys = [...new Set([...Object.keys(sch), ...Object.keys(obj || {}).filter((k) => !k.startsWith("_")), ...extraKeys])];
    return keys.map((k) => {
      const spec = sch[k] || {}; const has = obj && k in obj; const v = has ? obj[k] : spec.default;
      return { key: k, value: v, description: spec.description, widget: guessWidget(k, spec, v, sec), options: spec.enum || KNOWN_ENUMS[k],
        origin: has ? "here" : "builtin", overridden: has, inherited: spec.default, inherited_origin: "builtin" };
    });
  }

  // essential fields first, the rest collapsed under "Advanced options" (a search shows every match)
  splitRows(key, fields, essential, rowFn) {
    const list = this.filtered(key, fields);
    if ((this.filter[key] || "") || this.onlyOwn[key]) return `<table class="stack form">${list.map(rowFn).join("")}</table>`;
    const ess = essential.map((k) => list.find((f) => f.key === k)).filter(Boolean);
    const adv = list.filter((f) => !essential.includes(f.key));
    return `<table class="stack form">${ess.map(rowFn).join("")}</table>
      ${adv.length ? `<details class="adv" data-adv="${key}" ${this.advOpen[key] ? "open" : ""}><summary>${esc(this.t("adv_title", { n: adv.length }))}</summary>
        <p class="hint">${esc(this.t("adv_help"))}</p><table class="stack form">${adv.map(rowFn).join("")}</table></details>` : ""}`;
  }
  r_defaults() {
    const d = this.work.tracker.defaults || {};
    const fields = this.schemaFields("camera", d).filter((f) => f.key !== "name");
    return `<p class="hint">${esc(this.t("defaults_help"))} <code class="key">defaults</code></p>${this.filterBar("defaults")}
      ${this.splitRows("defaults", fields, CAMERA_ESSENTIAL, (f) => this.fieldRow("defaults", f))}`;
  }

  snapUrl(cam) {
    const ent = this._hass && this._hass.states && this._hass.states[`camera.${cam}`];
    const pic = ent && ent.attributes && ent.attributes.entity_picture;
    return pic ? `${pic}${pic.includes("?") ? "&" : "?"}t=${this.snapTs || 0}` : null;
  }
  // "Regresando a HOME… paso 3/6 (~25 s)" from the tracker's manual_progress; then the final answer in words
  ptzStatus(cam) {
    const T = (k, v) => this.t(k, v);
    const st = this.camState(cam) || {}; const mp = st.manual_progress; const run = this.ptzRun && this.ptzRun.cam === cam ? this.ptzRun : null;
    let line = "";
    if (mp || run) {
      const act = (run && run.act) || (mp && mp.action) || "";
      const dest = run && run.dest; const a = dest ? T("act_goto_to", { d: dest }) : T(`act_${act}`);
      const mine = mp && (!run || !run.req || mp.req === run.req || mp.action === run.act);
      if (mine && mp.phase === "waiting") line = T("ptz_run_wait", { a });
      else if (mine && mp.phase === "moving") {   // step = steps done; the one running now is step + 1
        const i = mp.total ? Math.min(mp.step + 1, mp.total) : mp.step + 1;
        line = T("ptz_run", { a, i, n: mp.total ? `/${mp.total}` : "", eta: mp.eta_s ? T("ptz_run_eta", { s: Math.round(mp.eta_s) }) : "" });
      }
      else line = T("ptz_sent", { a });
      line = `<div class="progress" role="status"><span class="spin" aria-hidden="true"></span> ${esc(line)}</div>${act === "home" && asPose(st.home) ? `<div>${esc(T("act_dest", { d: `HOME (${fmtPose(st.home)})` }))}</div>` : ""}<div class="hint">${esc(T("ptz_busy_note"))}</div>`;
    }
    const res = this.ptzMsg && (!run) && (!this.ptzMsg.camera || this.ptzMsg.camera === cam) ? this.ptzMsg : null;
    let out = "";
    if (res) {
      const why = res.local ? show(res.reason) : ptzReason(this.lang, res.reason);
      const head = res.ok ? T("ptz_done") : T("ptz_fail");
      out = `<div class="${res.ok ? "msg" : "err"}" role="status">${esc(res.dest ? T("act_goto_to", { d: res.dest }) : T(`act_${res.act}`) || res.act)} — ${esc(head)}: ${esc(why || "")}${res.pose ? ` · pose ${esc(res.pose.join(", "))}` : ""}</div>
        ${res.replaced ? `<div class="info">ℹ ${esc(T("ptz_replaced"))}</div>` : ""}`;
    }
    return line + out;
  }
  rPtz(cam) { return `<div id="ptzbox">${this.rPtzInner(cam)}</div>`; }
  rPtzInner(cam) {
    const T = (k, v) => this.t(k, v);
    const st = this.camState(cam); if (!st) return `<div class="card"><b>${esc(T("ptz_title"))}</b>: ${esc(T("ptz_nostate", { cam }))}</div>`;
    const m = (this.ov.cameras[cam] || {}).manual || {};
    const supported = m.supported !== false && "manual_allowed" in st;
    const allowed = supported && !!st.manual_allowed;
    const dis = allowed ? "" : "disabled";
    const busy = !!(st.manual_progress || (this.ptzRun && this.ptzRun.cam === cam));
    const whyDis = !supported ? T("ptz_unsupported") : !allowed ? T("ptz_disabled", { r: st.manual_refusal || "-" }) : "";
    const b = (act, label, title) => `<button data-a="ptz" data-cam="${esc(cam)}" data-act="${act}" ${["stop", "resume"].includes(act) ? (supported ? "" : "disabled") : dis} class="${act === "stop" && busy ? "danger" : ""}" title="${esc(whyDis || title || act)}" aria-label="${esc(title || label)}">${label}</button>`;
    const wps = (st.waypoints || []).map((w) => `<option value="${esc(w.name)}">${esc(w.name)} (${esc((w.pose || []).join(", "))})</option>`).join("");
    const until = st.manual_until ? fmtTime(this.lang, st.manual_until) : null;
    const url = this.snapUrl(cam);
    const snap = url ? `<img class="snap" alt="${esc(cam)}" src="${esc(url)}">` : "";
    const mp = st.manual_progress;
    const stName = st.state === "MANUAL" && mp && mp.action === "home" ? T("act_home") : this.stateName(st.state);
    return `<section class="card ptz" aria-label="${esc(T("ptz_title"))}"><h2>${esc(T("ptz_title"))}</h2>
      <div class="ptzrow"><div>
        ${whyDis ? `<div class="warn">${esc(whyDis)}</div>` : ""}
        <div>${esc(T("ptz_info", { m: T(`mode_${st.mode}`), s: stName, p: (st.pose || []).join(", ") || "?", src: st.pose_source || "?", h: (st.home || []).join(", ") }))}</div>
        <div>${until ? esc(T("ptz_held", { t: until })) : esc(T("ptz_not_held"))}</div>
        <table class="pad" role="presentation"><tr><td></td><td>${b("up", "▲", T("ptz_up"))}</td><td></td></tr>
          <tr><td>${b("left", "◀", T("ptz_left"))}</td><td>${b("home", "⌂", T("ptz_home"))}</td><td>${b("right", "▶", T("ptz_right"))}</td></tr>
          <tr><td></td><td>${b("down", "▼", T("ptz_down"))}</td><td></td></tr></table>
        <label>${esc(T("ptz_step"))} <select id="ptz-step"><option value="0">${esc(T("ptz_default_step"))}${st.manual_step ? ` (${esc(st.manual_step)})` : ` (${esc(T("ptz_one_cmd"))})`}</option>${[2, 4, 8, 13, 26].map((x) => `<option value="${x}">${x} u</option>`).join("")}</select></label>
        ${b("stop", esc(T("ptz_stop")), T("ptz_stop"))} ${b("resume", esc(T("ptz_resume")), T("ptz_resume"))}
        <div><label>${esc(T("ptz_goto"))} <input id="ptz-pose" size="10" placeholder="pan, tilt" value="${esc((st.pose || []).join(", "))}"></label>${b("goto", esc(T("ptz_go")), T("ptz_goto"))}</div>
        ${wps ? `<div><label>${esc(T("ptz_wp"))} <select id="ptz-wp">${wps}</select></label>${b("waypoint", esc(T("ptz_go")), T("ptz_wp"))}</div>` : ""}
        <div id="ptzstatus" aria-live="polite">${this.ptzStatus(cam)}</div>
        <p class="hint">${esc(T("ptz_help", { h: st.manual_hold_s ?? "manual_hold_s" }))}</p>
      </div>${snap ? `<div>${snap}</div>` : ""}</div></section>`;
  }

  r_camera() {
    const cam = this.camSelect();
    const pad = this.rPtz(this.sel.cam);
    const fields = this.forms.camera;
    if (!fields) return `${cam}${pad}<p>${esc(this.t("loading"))}</p>`;
    return `${cam}${pad}${this.srvLines(`cam:${this.sel.cam}`)}<p class="hint">${esc(this.t("camera_help"))}</p>${this.filterBar("camera")}
      ${this.splitRows("camera", fields, CAMERA_ESSENTIAL, (f) => this.fieldRow(`camera:${this.sel.cam}`, f, { cam: this.sel.cam }))}`;
  }

  // "Restricted area: si una persona desconocida (score ≥ 0.75) está 3 s en cualquier parte de la imagen, suena
  // «area_restringida»; personas conocidas: a, b → «bienvenida»; híbrido"
  zoneSentence(z) {
    const T = (k, v) => this.t(k, v);
    const v = this.zoneResolved(z);
    const labels = Array.isArray(v.labels) ? v.labels : [];
    const people = Array.isArray(v.exclude_sub_labels) ? v.exclude_sub_labels : [];
    const art = (l) => (ARTICLE[this.lang] && ARTICLE[this.lang][l]) || `«${this.L(l)}»`;
    const who = labels.map((l) => (l === "person" && people.length ? T("zs_unknown_person") : art(l))).join(T("zs_or")) || "?";
    const whole = (v.pan === undefined || v.pan === null) && (v.tilt === undefined || v.tilt === null);
    const fz = Array.isArray(v.frigate_zones) ? v.frigate_zones : [];
    const where = !whole ? T("zs_where_area") : fz.length ? T("zs_where_fz", { z: fz.map((x) => `«${x}»`).join(T("zs_or")) }) : T("zs_where_whole");
    let s = `${z.name || "?"}: ${T("zs_if", { who, s: fmtScore(v.min_score), d: v.dwell_s ?? "?", where })}, ${v.alert ? T("zs_sounds", { a: v.alert }) : T("zs_silent")}`;
    const parts = [];
    if (people.length) parts.push(T("zs_known", { p: people.join(", ") }) + (v.welcome_alert ? T("zs_welcome", { w: v.welcome_alert }) : ""));
    if (people.length && v.exempt_scope) parts.push(T(`scope_n_${v.exempt_scope}`));
    if (Array.isArray(v.schedule) && v.schedule.length) parts.push(T("zs_sched", { h: v.schedule.join(", ") }));
    if (v.enabled === false) parts.push(T("zs_off"));
    return parts.length ? `${s}; ${parts.join("; ")}` : s;
  }
  zoneSummary(z) { return this.zoneSentence(z); }

  rWizard() {
    const T = (k, v) => this.t(k, v); const w = this.wz; const N = 5;
    const er = (k) => (w.errs[k] ? `<div class="err" role="alert">${esc(w.errs[k])}</div>` : "");
    const cams = this.cameras();
    const fl = this.frigateLabels(w.camera) || [];
    const cand = [...new Set([...fl, "person", "dog", "cat", ...w.labels])];
    const alerts = Object.keys(this.work.alerts.alerts || {});
    const zdef = { ...(this.za().defaults || {}) }; const sch = this.schema("zone");
    const dflt = (k) => (zdef[k] !== undefined ? zdef[k] : sch[k] ? sch[k].default : "");
    const cal = (this.za().calibration || {})[w.camera];
    let body = "";
    if (w.step === 1) body = `<label class="block">${esc(T("wz_name"))} <input data-c="wz" data-k="name" value="${esc(w.name)}" autocomplete="off"><span class="hint">${esc(T("wz_name_help"))}</span></label>${er("name")}
      <label class="block">${esc(T("wz_camera"))} <select data-c="wz" data-k="camera">${cams.map((c) => `<option ${c === w.camera ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></label>${er("camera")}`;
    if (w.step === 2) body = `<div><b>${esc(T("wz_labels"))}</b></div><div class="chips">${cand.map((l) => `<button class="chip ${w.labels.includes(l) ? "on" : ""}" aria-pressed="${w.labels.includes(l)}" data-a="wz-label" data-l="${esc(l)}">${esc(this.L(l))}</button>`).join("")}</div>${er("labels")}
      <label class="block">${esc(T("min_score"))} <input data-c="wz" data-k="min_score" inputmode="decimal" size="6" value="${esc(w.min_score)}" placeholder="${esc(fmtScore(dflt("min_score")))}"><span class="hint">${esc(T("h_min_score"))}</span></label>${er("min_score")}`;
    if (w.step === 3) body = `<label class="block">${esc(T("wz_dwell"))} <input data-c="wz" data-k="dwell_s" inputmode="decimal" size="6" value="${esc(w.dwell_s)}" placeholder="${esc(dflt("dwell_s"))}"> s<span class="hint">${esc(T("h_dwell"))}</span></label>${er("dwell_s")}`;
    if (w.step === 4) body = `<label class="block">${esc(T("wz_alert"))} <select data-c="wz" data-k="alert"><option value="">${esc(T("wz_noalert"))}</option>${alerts.map((a) => `<option ${a === w.alert ? "selected" : ""}>${esc(a)}</option>`).join("")}</select><span class="hint">${esc(T("h_alert"))}</span></label>`;
    if (w.step === 5) body = `<label class="block">${esc(T("wz_sched"))} <input data-c="wz" data-k="schedule" value="${esc(w.schedule)}" placeholder="08:00-22:00"><span class="hint">${esc(T("h_sched"))}</span></label>${er("schedule")}
      <fieldset><legend>${esc(T("wz_area"))}</legend>
        <label class="block"><input type="radio" name="wzarea" data-c="wz" data-k="area" value="whole" ${w.area !== "rect" ? "checked" : ""}> ${esc(T("wz_area_whole"))}</label>
        <label class="block"><input type="radio" name="wzarea" data-c="wz" data-k="area" value="rect" ${w.area === "rect" ? "checked" : ""} ${cal ? "" : `disabled title="${esc(T("wz_ar_why"))}"`}> ${esc(T("wz_area_draw"))}</label>
        ${cal ? "" : `<div class="info">ℹ ${esc(T("area_nocal", { c: w.camera }))} <button data-a="cal-goto">${esc(T("cal_goto"))}</button></div>`}</fieldset>`;
    return `<section class="card wizard" aria-label="${esc(T("zone_new"))}"><h2>${esc(T("wz_title", { i: w.step, n: N }))}</h2>${body}
      <div class="row">${w.step > 1 ? `<button data-a="wz-back">${esc(T("wz_back"))}</button>` : ""}
        <button class="primary" data-a="wz-next">${esc(w.step < N ? T("wz_next") : T("wz_finish"))}</button>
        <button data-a="wz-cancel">${esc(T("wz_cancel"))}</button></div></section>`;
  }

  // one essential field of the zone editor, with its inherited value and help
  zRow(z, k, label, help, input, own, inh, errs) {
    const T = (x, v) => this.t(x, v);
    const e = errs[k];
    return `<tr class="${own ? "own" : ""}"><td data-h=""><b>${esc(label)}</b> <code class="key">${esc(k)}</code><div class="hint">${esc(help)}</div></td>
      <td>${input}${e ? `<div class="err" role="alert">${esc(T(e[0], { v: e[1], c: e[1] }))}</div>` : ""}</td>
      <td>${own ? `<span class="pill ok">${esc(T("origin_here"))}</span>${inh !== undefined && inh !== null && inh !== "" ? `<div class="hint">${esc(T("inherited"))}: ${esc(this.fmtVal(inh))}</div>` : ""}${k !== "name" && k !== "camera" ? ` <button class="linkish" data-a="zf-reset" data-z="${esc(z.name)}" data-k="${k}">${esc(T("reset"))}</button>` : ""}`
        : `<span class="pill">${esc(T("inherited"))}: ${esc(inh === undefined || inh === null || inh === "" ? T("o_unset") : this.fmtVal(inh))}</span>`}</td></tr>`;
  }
  inheritedZone(z, k) {   // value this key would have without the zone's own setting
    const tmp = { ...z }; delete tmp[k]; return this.zoneResolved(tmp)[k];
  }

  rZoneEditor(z) {
    const T = (k, v) => this.t(k, v);
    const za = this.za(); const zn = z.name; const v = this.zoneResolved(z); const errs = this.zoneErrors(z);
    const at = (k, t) => `data-c="zf" data-z="${esc(zn)}" data-k="${k}" data-t="${t}"`;
    const own = (k) => Object.prototype.hasOwnProperty.call(z, k) && z[k] !== null && z[k] !== undefined;
    const inh = (k) => this.inheritedZone(z, k);
    const alerts = Object.keys(this.work.alerts.alerts || {});
    const sel = (k, opts, cur, none = true, names = null) => `<select ${at(k, "text")}>${none ? `<option value="">${esc(T("o_unset"))}</option>` : ""}${opts.map((o) => `<option value="${esc(o)}" ${o === cur ? "selected" : ""}>${esc(names ? names(o) : o)}</option>`).join("")}</select>`;
    const fl = this.frigateLabels(z.camera) || [];
    const labels = Array.isArray(v.labels) ? v.labels : [];
    const cand = [...new Set([...fl, "person", "dog", "cat", ...labels])];
    const chips = `<div class="chips" role="group">${cand.map((l) => `<button class="chip ${labels.includes(l) ? "on" : ""}" aria-pressed="${labels.includes(l)}" data-a="zl-toggle" data-z="${esc(zn)}" data-l="${esc(l)}">${esc(this.L(l))}</button>`).join("")}</div>`;
    const rows = [
      this.zRow(z, "name", T("wz_name"), T("wz_name_help"), `<input ${at("name", "text")} value="${esc(z.name)}">`, true, undefined, errs),
      this.zRow(z, "camera", T("wz_camera"), "", sel("camera", this.cameras(), z.camera, false), true, undefined, errs),
      this.zRow(z, "enabled", T("zone_enabled"), "", `<input type="checkbox" ${at("enabled", "bool")} ${v.enabled !== false ? "checked" : ""}>`, own("enabled"), inh("enabled"), errs),
      this.zRow(z, "labels", T("zone_what"), T("h_labels"), chips, own("labels"), (inh("labels") || []).map((l) => this.L(l)).join(", "), errs),
      this.zRow(z, "min_score", T("min_score"), T("h_min_score"), `<input ${at("min_score", "num")} inputmode="decimal" size="6" value="${esc(own("min_score") ? z.min_score : "")}" placeholder="${esc(fmtScore(inh("min_score")))}">`, own("min_score"), inh("min_score"), errs),
      this.zRow(z, "dwell_s", T("zone_howlong"), T("h_dwell"), `<input ${at("dwell_s", "num")} inputmode="decimal" size="6" value="${esc(own("dwell_s") ? z.dwell_s : "")}" placeholder="${esc(inh("dwell_s") ?? "")}"> s`, own("dwell_s"), inh("dwell_s"), errs),
      this.zRow(z, "alert", T("zone_alertq"), T("h_alert"), sel("alert", alerts, own("alert") ? z.alert : ""), own("alert"), inh("alert"), errs),
      this.zRow(z, "schedule", T("zone_when"), T("h_sched"), `<input ${at("schedule", "list")} value="${esc(own("schedule") ? z.schedule.join(", ") : "")}" placeholder="${esc((inh("schedule") || []).join(", ") || "08:00-22:00")}">`, own("schedule"), (inh("schedule") || []).join(", "), errs),
      this.zRow(z, "exclude_sub_labels", T("zone_people"), T("h_people"), `<input ${at("exclude_sub_labels", "list")} value="${esc(own("exclude_sub_labels") ? z.exclude_sub_labels.join(", ") : "")}" placeholder="${esc((inh("exclude_sub_labels") || []).join(", "))}">`, own("exclude_sub_labels"), (inh("exclude_sub_labels") || []).join(", "), errs),
      this.zRow(z, "welcome_alert", T("zone_welcome"), T("h_welcome"), sel("welcome_alert", alerts, own("welcome_alert") ? z.welcome_alert : ""), own("welcome_alert"), inh("welcome_alert"), errs),
      this.zRow(z, "exempt_scope", T("zone_scope"), "", `${sel("exempt_scope", ["zone", "hybrid", "person"], own("exempt_scope") ? z.exempt_scope : "", true, (o) => `${T(`scope_n_${o}`)} (${o})`)}
        <details><summary>${esc(T("scope_title"))}</summary><ul class="help"><li>${esc(T("scope_zone"))}</li><li>${esc(T("scope_hybrid"))}</li><li>${esc(T("scope_person"))}</li></ul></details>
        ${v.exempt_scope === "person" ? `<div class="warn">⚠ ${esc(T("scope_person_warn"))}</div>` : ""}`, own("exempt_scope"), inh("exempt_scope"), errs),
    ].join("");
    const advFields = (this.forms.zone || []).filter((f) => !ZONE_ESSENTIAL.includes(f.key));
    const tpls = Object.keys(za.templates || {});
    const adv = advFields.length ? `<details class="adv" data-adv="zone" ${this.advOpen.zone ? "open" : ""}><summary>${esc(T("adv_title", { n: advFields.length }))}</summary>
      <p class="hint">${esc(T("adv_help"))} ${esc(T("zone_layers"))}</p><table class="stack form">${advFields.map((f) => (f.key === "template"
        ? this.fieldRow(`zone:${zn}`, { ...f, widget: "select", options: tpls }) : this.fieldRow(`zone:${zn}`, f))).join("")}</table></details>` : "";
    return `<section class="card zedit" aria-label="${esc(T("zone"))} ${esc(zn)}">
      <h2>${esc(T("zone"))} ${esc(zn)} <button class="danger" data-a="zone-del" data-n="${esc(zn)}">${esc(T("delete"))}</button></h2>
      ${this.srvLines(`zone:${zn}`)}
      <div class="card summary"><div class="hint">${esc(T("preview_live"))}</div><div class="big" id="zone-preview" aria-live="polite">${esc(this.zoneSentence(z))}</div></div>
      ${(this.forms.zoneWarn || []).map((w) => `<div class="info">ℹ ${esc(w)}</div>`).join("")}
      <table class="stack form">${rows}</table>
      ${this.rArea(z, v, errs)}
      ${adv}</section>`;
  }

  rArea(z, v, errs) {
    const T = (k, x) => this.t(k, x);
    const zn = z.name; const whole = (v.pan === undefined || v.pan === null) && (v.tilt === undefined || v.tilt === null);
    const g = this.areaGeom(z); const at = (k, t) => `data-c="zf" data-z="${esc(zn)}" data-k="${k}" data-t="${t}"`;
    const st = g.st || {}; const isPtz = !!(st.range || g.cal);
    const fzAvail = this.frigate && this.frigate.zones ? (this.frigate.zones[z.camera] || []) : [];
    let inner = "";
    if (whole) {
      inner = `<label class="block">${esc(T("fz_label"))} <input ${at("frigate_zones", "list")} value="${esc((z.frigate_zones || []).join(", "))}" placeholder="${esc(fzAvail.join(", "))}">
        <span class="hint">${esc(T("fz_help"))}${fzAvail.length ? ` ${esc(T("fz_avail", { l: fzAvail.join(", ") }))}` : ""}</span></label>`;
    } else {
      const inputs = `<div class="row"><label>${esc(T("pan_l"))} <input ${at("pan", "range")} size="10" value="${esc((v.pan || []).join(", "))}"></label>
        <label>${esc(T("tilt_l"))} <input ${at("tilt", "range")} size="10" value="${esc((v.tilt || []).join(", "))}"></label></div><div class="hint">${esc(T("range_help"))}</div>
        ${errs.pan || errs.tilt ? `<div class="err">${esc(T("e_range"))}</div>` : ""}`;
      let pic = "";
      const url = this.snapUrl(z.camera);
      if (!g.cal) pic = `<div class="info">ℹ ${esc(T("area_nocal", { c: z.camera }))} <button data-a="cal-goto">${esc(T("cal_goto"))}</button></div>`;
      else if (!g.pose) pic = `<div class="info">ℹ ${esc(T("area_nopose"))}</div>`;
      else if (!url) pic = `<div class="info">ℹ ${esc(T("area_nosnap", { c: z.camera }))}</div>`;
      else {
        let rect = "", out = false;
        if (Array.isArray(v.pan) && Array.isArray(v.tilt) && !rangeErr(v.pan) && !rangeErr(v.tilt)) {
          const xs = v.pan.map(g.xOf).sort((a, b) => a - b), ys = v.tilt.map(g.yOf).sort((a, b) => a - b);
          const x0 = Math.max(0, xs[0]), x1 = Math.min(1, xs[1]), y0 = Math.max(0, ys[0]), y1 = Math.min(1, ys[1]);
          if (x1 > x0 && y1 > y0) rect = `<div class="zrect" style="left:${(x0 * 100).toFixed(1)}%;top:${(y0 * 100).toFixed(1)}%;width:${((x1 - x0) * 100).toFixed(1)}%;height:${((y1 - y0) * 100).toFixed(1)}%"></div>`;
          else out = true;
        }
        pic = `<div class="hint">${esc(T("area_draw_help", { p: g.pose.join(", ") }))} <button class="linkish" data-a="snap-refresh">↻</button></div>
          <div class="drawwrap"><img class="snap" alt="${esc(z.camera)}" src="${esc(url)}" draggable="false"><div id="area-draw" data-z="${esc(zn)}">${rect}<div class="drawrect"></div></div></div>
          ${out ? `<div class="warn">${esc(T("area_out"))} <button data-a="area-goto" data-z="${esc(zn)}" title="${esc(T("area_goto_help"))}">${esc(T("area_goto"))}</button></div><div class="hint">${esc(T("area_goto_help"))}</div>` : ""}
          <div id="area-ptz" data-cam="${esc(z.camera)}" aria-live="polite">${this.ptzStatus(z.camera)}</div>`;
      }
      inner = `${inputs}${pic}${this.rMinimap(z, v, g)}`;
    }
    return `<fieldset class="area"><legend>${esc(T("zone_where"))}</legend>
      ${isPtz ? `<p class="hint">${esc(T("area_explain"))}</p>` : ""}
      <div class="seg" role="group" aria-label="${esc(T("zone_where"))}">
        <button data-a="area-mode" data-z="${esc(zn)}" data-v="whole" class="${whole ? "on" : ""}" aria-pressed="${whole}">${esc(T("area_whole"))}</button>
        <button data-a="area-mode" data-z="${esc(zn)}" data-v="rect" class="${whole ? "" : "on"}" aria-pressed="${!whole}">${esc(T("area_rect"))}</button></div>
      ${errs.area ? `<div class="err" role="alert">${esc(T(errs.area[0], { c: errs.area[1] }))}</div>` : ""}
      ${inner}</fieldset>`;
  }

  // mini-map of the whole range of movement: tracking/forbidden boxes, this zone, the current view and pose
  rMinimap(z, v, g) {
    const st = g.st || {}; const rg = st.range; if (!rg || !Array.isArray(rg.limits)) return "";
    const [a0, a1, e0, e1] = rg.limits; if (!(a1 > a0 && e1 > e0)) return "";
    const W = 320, Hh = Math.max(80, Math.min(200, Math.round(W * (e1 - e0) / (a1 - a0))));
    const leftLarger = g.cal ? g.ps < 0 : !!st.left_increases_angle;
    const X = (p) => (leftLarger ? (a1 - p) / (a1 - a0) : (p - a0) / (a1 - a0)) * W;
    const Y = (t) => ((e1 - t) / (e1 - e0)) * Hh;
    const box = (b, cls) => { const xa = X(b[0]), xb = X(b[1]), ya = Y(b[2]), yb = Y(b[3]);
      return `<rect class="${cls}" x="${Math.min(xa, xb).toFixed(1)}" y="${Math.min(ya, yb).toFixed(1)}" width="${Math.abs(xb - xa).toFixed(1)}" height="${Math.abs(yb - ya).toFixed(1)}"/>`; };
    const clampB = (b) => [Math.max(a0, Math.min(a1, b[0])), Math.max(a0, Math.min(a1, b[1])), Math.max(e0, Math.min(e1, b[2])), Math.max(e0, Math.min(e1, b[3]))];
    let svg = (rg.track || []).map((b) => box(clampB(b), "mm-track")).join("") + (rg.forbidden || []).map((b) => box(clampB(b), "mm-forb")).join("");
    if (Array.isArray(v.pan) && Array.isArray(v.tilt) && !rangeErr(v.pan) && !rangeErr(v.tilt)) svg += box(clampB([v.pan[0], v.pan[1], v.tilt[0], v.tilt[1]]), "mm-zone");
    if (g.cal && g.pose) svg += box(clampB([g.pose[0] - g.pu / 2, g.pose[0] + g.pu / 2, g.pose[1] - g.tu / 2, g.pose[1] + g.tu / 2]), "mm-view");
    if (g.pose) svg += `<circle class="mm-pose" cx="${X(g.pose[0]).toFixed(1)}" cy="${Y(g.pose[1]).toFixed(1)}" r="4"/>`;
    const lab = (txt, x, y, anchor) => `<text x="${x}" y="${y}" text-anchor="${anchor}" class="mm-lab">${esc(txt)}</text>`;
    svg += lab(`${leftLarger ? a1 : a0}`, 2, Hh - 3, "start") + lab(`${leftLarger ? a0 : a1}`, W - 2, Hh - 3, "end") + lab(`${e1}`, 2, 11, "start");
    return `<figure class="minimap"><figcaption>${esc(this.t("minimap_title"))}</figcaption>
      <svg viewBox="0 0 ${W} ${Hh}" width="${W}" height="${Hh}" role="img" aria-label="${esc(this.t("minimap_title"))}"><rect class="mm-lim" x="0" y="0" width="${W}" height="${Hh}"/>${svg}</svg>
      <div class="hint">${esc(this.t("mm_legend"))}</div></figure>`;
  }

  r_zones() {
    const T = (k, v) => this.t(k, v);
    const za = this.za(); const zones = za.zones || []; const tpls = Object.keys(za.templates || {});
    const top = `<div class="zonehead"><p class="hint">${esc(T("zones_intro"))}</p>
      <button class="primary big" data-a="zone-new" ${this.wz ? "disabled" : ""}>＋ ${esc(T("zone_new"))}</button></div>`;
    const cards = zones.length ? `<h2>${esc(T("zones_list"))} (${zones.length})</h2><div class="grid">${zones.map((z) => {
      const e = Object.keys(this.zoneErrors(z)).length || (this.srvErr[`zone:${z.name}`] || []).length;
      return `<article class="card zcard ${z.name === this.sel.zone ? "on" : ""} ${e ? "haserr" : ""}"><header><b>${esc(z.name)}</b> <span class="pill">${esc(z.camera || "?")}</span>${z.enabled === false ? ` <span class="pill warn">${esc(T("zs_off"))}</span>` : ""}</header>
        <p>${esc(this.zoneSentence(z))}</p>${e ? `<div class="err">⚠ ${esc(T("err_fields", { n: e }))}</div>` : ""}${z.name === this.sel.zone ? "" : this.srvLines(`zone:${z.name}`)}
        <div class="row"><button data-a="zone-pick" data-n="${esc(z.name)}" data-toggle="1" aria-pressed="${z.name === this.sel.zone}">${esc(T("zone_edit"))}</button>
        <button class="danger" data-a="zone-del" data-n="${esc(z.name)}">${esc(T("delete"))}</button></div></article>`;
    }).join("")}</div>` : `<div class="card empty">${esc(T("zones_empty"))}</div>`;
    const zsel = this.sel.zone && zones.find((z) => z.name === this.sel.zone);
    const editor = zsel ? this.rZoneEditor(zsel) : "";
    const tsel = `<div class="row"><label>${esc(T("tpl"))} <select data-sel="tpl"><option></option>${tpls.map((t) => `<option ${t === this.sel.tpl ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></label>
      <input id="tpl-new" aria-label="${esc(T("tpl_new_ph"))}" placeholder="${esc(T("tpl_new_ph"))}"><button data-a="tpl-add">＋ ${esc(T("tpl_add"))}</button></div>`;
    const tform = this.sel.tpl && (za.templates || {})[this.sel.tpl] ? `<h3>${esc(T("tpl"))} ${esc(this.sel.tpl)} <button class="danger" data-a="tpl-del" data-n="${esc(this.sel.tpl)}">${esc(T("delete"))}</button></h3>
      <table class="stack form">${this.schemaFields("zone", za.templates[this.sel.tpl]).filter((f) => !["name", "camera", "template"].includes(f.key)).map((f) => this.fieldRow(`template:${this.sel.tpl}`, f)).join("")}</table>` : "";
    const dform = `<details><summary>${esc(T("zdefaults"))} <code class="key">zone_alerts.defaults</code></summary><table class="stack form">${this.schemaFields("zone", za.defaults || {}).filter((f) => !["name", "camera", "template", "pan", "tilt", "alert"].includes(f.key)).map((f) => this.fieldRow("zdefaults", f)).join("")}</table></details>`;
    const advAll = `<details class="adv" data-adv="zones_all" ${this.advOpen.zones_all ? "open" : ""}><summary>${esc(T("adv_zones"))}</summary>
      <h3>${esc(T("tpls_title"))} <code class="key">zone_alerts.templates</code></h3>${tsel}${tform}${dform}
      <details data-adv="cal" ${this.advOpen.cal ? "open" : ""}><summary>${esc(T("calibration"))} <code class="key">zone_alerts.calibration</code></summary><table class="stack form">${this.fieldRow("zcal", { key: "calibration", value: za.calibration || {}, widget: "json", description: T("calz_help"), overridden: true })}</table></details></details>`;
    return `${top}${this.wz ? this.rWizard() : ""}${cards}${editor}${advAll}`;
  }

  // ------------------------------------------------------------------ guidance + alert editors (steps, speakers, notify, clip, names)
  sid(s) { return String(s).replace(/[^A-Za-z0-9_-]/g, "_"); }
  alertObj(n, create) {   // AU_DEF is the pseudo alert that edits `alert_defaults` (created only when something is written)
    if (n === AU_DEF) { const a = this.work.alerts || {}; if (!isObj(a.alert_defaults)) { if (!create) return AU_EMPTY; a.alert_defaults = {}; } return a.alert_defaults; }
    return ((this.work.alerts || {}).alerts || {})[n];
  }
  notifierNames() { return Object.keys((this.work.alerts && this.work.alerts.notifiers) || {}); }
  typeText(f) {
    const T = (k, v) => this.t(k, v); let s = T(`t_${f.t}`);
    if (f.unit) s += ` (${f.unit})`;
    if (f.min !== undefined) s += `, ${T("g_range", { min: f.min, max: f.max })}`;
    return s;
  }
  keysTable(kind, type) {
    const T = (k, v) => this.t(k, v);
    const rows = fieldsOf(kind, type).map((f) => `<tr><td><b>${esc(T(`kl_${f.id}`))}</b> <code class="key">${esc(f.k)}</code></td><td>${esc(this.typeText(f))}</td>
      <td>${f.def !== undefined ? esc(`${f.def}${f.unit ? ` ${f.unit}` : ""}`) : f.req ? esc(T("g_required")) : "—"}</td><td class="hint">${esc(T(`kd_${f.id}`))}</td></tr>`).join("");
    return `<table class="stack keys"><thead><tr><th>${esc(T("g_key"))}</th><th>${esc(T("g_type"))}</th><th>${esc(T("g_default"))}</th><th>${esc(T("g_desc"))}</th></tr></thead><tbody>${rows}</tbody></table>`;
  }
  guideExample(kind) {
    const cam = this.cameras()[0] || "cam1", nn = this.notifierNames();
    switch (kind) {
      case "steps": return stepsExample(this.lang);
      case "notify": return { to: [nn[0] || "notifier1"], min_gap_s: 120, title: this.t("ex_title"), unknown_label: this.t("ex_unknown"), retries: 5, retry_s: 2 };
      case "clip": return { pre_s: 10, post_s: 10, delay_s: 60, retries: 3, retry_s: 30 };
      case "names": return { person1: "Person 1" };
      case "speakers": return { [cam]: clone(SPEAKER_EXAMPLES.opus_48k) };
      case "calibration": return { [cam]: { pan_units_per_frame: 21.5, tilt_units_per_frame: 104, pan_sign: -1, tilt_sign: 1 } };
      default: return JSON_EXAMPLES[kind] !== undefined ? clone(JSON_EXAMPLES[kind]) : undefined;
    }
  }
  guideBox(kind, gid) {   // collapsed "Format and allowed values": keys, types, units, defaults and an example
    const T = (k, v) => this.t(k, v); const id = `g:${gid || kind}`;
    let body;
    if (kind === "steps") body = STEP_TYPES.map((s) => `<h4>${esc(T(`stype_${s}`))} <code class="key">${s}</code></h4><p class="hint">${esc(T(`stdesc_${s}`))}</p>${this.keysTable("steps", s)}`).join("");
    else if (kind === "names") body = `<p class="hint">${esc(T("nm_help"))}</p>`;
    else body = this.keysTable(kind === "speakers" ? "speaker" : kind);
    const ex = this.guideExample(kind);
    return `<details class="guide" data-adv="${esc(id)}" ${this.advOpen[id] ? "open" : ""}><summary>${esc(T("g_title"))}</summary>${body}
      ${ex !== undefined ? `<div><b>${esc(T("g_example"))}</b></div><pre>${esc(JSON.stringify(ex, null, 1))}</pre>` : ""}</details>`;
  }
  issueHtml(list) {
    return `<ul class="gv">${list.map((x) => `<li class="${x.v && x.v.w ? "warn" : "err"}">${x.path ? `<code class="key">${esc(x.path)}</code> ` : ""}${esc(this.t(x.key, x.v))}</li>`).join("")}</ul>`;
  }
  gvalHtml(chk) {
    if (chk.empty) return `<span class="hint">${esc(this.t("g_empty_ok"))}</span>`;
    return `${chk.issues.length ? this.issueHtml(chk.issues) : ""}${chk.ok ? `<div class="msg">✓ ${esc(this.t("g_valid"))}</div>` : ""}`;
  }
  // guidance under every JSON text area that stays a text area (calibration, camera structures, anything unknown)
  jsonGuideHtml(f, id) {
    const T = (k, v) => this.t(k, v); const key = f.key;
    const expect = JSON_EXPECT[key] || (key === "calibration" || key === "speakers" ? "object" : f.inherited !== undefined && f.inherited !== null ? jsonKind(f.inherited) : "any");
    const ex = this.guideExample(key);
    const dflt = f.inherited !== undefined && f.inherited !== null ? f.inherited : undefined;
    const known = key === "calibration" || key === "speakers";
    const chk = checkJsonText(key, toInput("json", f.value), expect, this.cameras());
    const keys = known ? this.keysTable(key === "speakers" ? "speaker" : key) : "";
    const kindName = T(`g_kind_${expect}`) !== `g_kind_${expect}` ? T(`g_kind_${expect}`) : expect;
    return `<details class="guide" data-adv="g:${esc(id)}" ${this.advOpen[`g:${id}`] ? "open" : ""}><summary>${esc(T("g_title"))}</summary>
      <p class="hint">${esc(f.description || T("g_generic_desc"))}</p>
      <p class="hint">${esc(T("g_schema_type", { t: kindName }))}${dflt !== undefined && JSON.stringify(dflt) !== "{}" && JSON.stringify(dflt) !== "[]" ? ` · ${esc(T("g_default"))}: <code>${esc(JSON.stringify(dflt))}</code>` : ""}</p>
      ${keys}${ex !== undefined ? `<div><b>${esc(T("g_example"))}</b></div><pre>${esc(JSON.stringify(ex, null, 1))}</pre>` : ""}
      <div class="row">${ex !== undefined ? `<button data-a="g-ins" data-id="${esc(id)}" data-ex="${esc(JSON.stringify(ex, null, 1))}">${esc(T("g_insert"))}</button>` : ""}
        <button data-a="g-def" data-id="${esc(id)}" data-df="${esc(dflt !== undefined ? JSON.stringify(dflt, null, 1) : "")}">${esc(T("g_restore"))}</button></div>
      <div class="hint">${esc(T("g_then_set", { b: T("set") }))}</div></details>
      <div class="gval" id="gv-${esc(id)}" role="status" aria-live="polite">${this.gvalHtml(chk)}</div>`;
  }
  liveGuide(key, id, text, expect) {
    const box = this.q(`#gv-${id}`); if (!box) return;
    box.innerHTML = this.gvalHtml(checkJsonText(key, text, expect, this.cameras()));
  }
  // ---- steps editor: sound catalogue, presets, guided fields per step, melody note picker, browser preview
  numInput(o) {   // <input type=number> with min/max and an optional unit; never a free text field
    const v = o.value === undefined || o.value === null ? "" : o.value;
    return `<div class="aunum"><input type="number" inputmode="${o.int ? "numeric" : "decimal"}" id="${o.id}" ${o.data} min="${o.min}" max="${o.max}" step="${o.step || (o.int ? 1 : "any")}" value="${esc(v)}" placeholder="${esc(o.ph || "")}" ${o.desc ? `aria-describedby="${esc(o.desc)}"` : ""}>${o.unit ? `<span class="auunit" aria-hidden="true">${esc(o.unit)}</span>` : ""}</div>`;
  }
  ttsCount(text) { const s = typeof text === "string" ? text : ""; return s.trim() ? this.t("au_tts_count", { c: s.length, d: ttsSeconds(s) }) : this.t("au_tts_count_empty"); }
  previewSupported() { return !!(globalThis.AudioContext || globalThis.webkitAudioContext); }
  auKey(d) { return [d.scope, d.n || "", d.i || "", d.j || "", d.t || d.p || ""].join(":"); }
  playBtn(d, aria) {   // one Play/Stop button; the state is read from this.prev so a re-render never lies
    const T = (k, v) => this.t(k, v); const on = !!(this.prev && this.prev.key === this.auKey(d)); const sup = this.previewSupported();
    const data = Object.entries(d).map(([k, v]) => `data-${k}="${esc(v)}"`).join(" ");
    return `<button data-a="au-play" ${data} aria-pressed="${on ? "true" : "false"}" aria-label="${esc(on ? T("au_prev_stop_aria") : aria)}" ${sup ? "" : `disabled title="${esc(T("au_prev_unsupported"))}"`}>${on ? "■" : "▶"} ${esc(T(on ? "au_prev_stop" : "au_prev_play"))}</button>`;
  }
  stepFieldHtml(n, i, st, f, errs) {
    const T = (k, v) => this.t(k, v);
    const id = `st-${this.sid(n)}-${i}-${f.k}`; const v = st[f.k];
    const data = `data-c="stf" data-n="${esc(n)}" data-i="${i}" data-k="${esc(f.k)}"`;
    const mine = errs.filter((x) => x.path === f.k); const fe = this.fieldErr[id];
    let input, extra = "";
    if (f.k === "text" || f.k === "text_anon") {
      input = `<textarea id="in-${id}" rows="2" ${data} aria-describedby="h-${id} c-${id}" placeholder="${esc(T(f.k === "text" ? "au_tts_ph" : "au_tts_ph_anon"))}">${esc(v === undefined ? "" : v)}</textarea>`;
      extra = `<div class="hint" id="c-${id}">${esc(this.ttsCount(v))}</div>`;
    } else if (f.k === "level") {
      const lv = v === undefined ? f.def : v;
      input = `<div class="aunum"><input type="range" id="in-${id}" ${data} min="0" max="1" step="0.05" value="${esc(lv)}" aria-describedby="h-${id}"><output class="auunit" id="lv-${id}" for="in-${id}">${esc(T("au_level_val", { v: lv }))}</output></div>`;
    } else input = this.numInput({ id: `in-${id}`, data, value: v, min: f.min, max: f.max, ph: f.def !== undefined ? String(f.def) : "", unit: f.unit, desc: `h-${id}`, int: f.t === "integer" });
    const help = f.k === "text" ? T("au_tts_help") : f.k === "text_anon" ? T("au_tts_anon_help") : T(`kd_${f.id}`);
    return `<div class="sf"><label for="in-${id}"><b>${esc(T(`kl_${f.id}`))}</b> <code class="key">${esc(f.k)}</code></label>${input}${extra}
      <div class="hint" id="h-${id}">${esc(help)}${f.min !== undefined ? ` (${esc(T("g_range", { min: f.min, max: f.max }))}${f.unit ? ` ${esc(f.unit)}` : ""})` : ""}</div>
      ${fe ? `<div class="err" role="alert">${esc(fe)}</div>` : ""}${mine.length ? this.issueHtml(mine) : ""}</div>`;
  }
  rMelody(n, i, st) {   // note picker: names C4..B6 <-> Hz, duration chips; raw JSON stays under "advanced"
    const T = (k, v) => this.t(k, v); const sid = this.sid(n); const notes = Array.isArray(st.notes) ? st.notes : [];
    const rows = notes.map((nt, j) => {
      const hz = Array.isArray(nt) ? Number(nt[0]) || 0 : 0; const dur = Array.isArray(nt) ? Number(nt[1]) : NaN; const nm = hzNote(hz); const id = `st-${sid}-${i}-n${j}`;
      const octs = [4, 5, 6].map((o) => `<optgroup label="${esc(T("au_mel_oct", { o }))}">${NOTES.filter((x) => x.name.endsWith(String(o))).map((x) => `<option value="${x.hz}" ${nm === x.name ? "selected" : ""}>${esc(x.name)} · ${x.hz} Hz</option>`).join("")}</optgroup>`).join("");
      const custom = hz > 0 && !nm ? `<option value="${esc(hz)}" selected>${esc(T("au_mel_custom", { hz: fmtN(hz) }))}</option>` : "";
      const durs = [...new Set([...NOTE_DURS, ...(Number.isFinite(dur) ? [dur] : [])])].sort((a, b) => a - b);
      const chips = durs.map((x) => `<label class="auchip"><input type="radio" name="md-${sid}-${i}-${j}" value="${x}" data-c="stndur" data-n="${esc(n)}" data-i="${i}" data-j="${j}" ${Math.abs(x - dur) < 1e-9 ? "checked" : ""}><span>${esc(fmtN(x))} s</span></label>`).join("");
      return `<div class="aunote" role="group" aria-label="${esc(T("au_mel_n", { n: j + 1 }))}"><b>${esc(T("au_mel_n", { n: j + 1 }))}</b>
        <div class="row"><label for="in-${id}">${esc(T("au_mel_pick"))}</label><select id="in-${id}" data-c="stnote" data-n="${esc(n)}" data-i="${i}" data-j="${j}"><option value="0" ${hz === 0 ? "selected" : ""}>${esc(T("au_mel_rest"))}</option>${octs}${custom}</select>
          ${hz > 0 && dur > 0 ? this.playBtn({ scope: "note", n, i, j }, T("au_prev_note_aria", { n: j + 1 })) : ""}
          <button class="danger icon" data-a="st-note-del" data-n="${esc(n)}" data-i="${i}" data-j="${j}" aria-label="${esc(T("au_mel_del_aria", { n: j + 1 }))}" title="${esc(T("au_mel_del_aria", { n: j + 1 }))}">✕</button></div>
        <div role="radiogroup" aria-label="${esc(T("au_mel_dur_aria", { n: j + 1 }))}"><span class="hint">${esc(T("au_mel_dur"))}</span><div class="auchips">${chips}</div></div></div>`;
    }).join("");
    const rawId = `melraw-${sid}-${i}`; const fe = this.fieldErr[`st-${sid}-${i}-raw`];
    return `<div class="aumel"><h4>${esc(T("au_mel_title"))} <code class="key">notes</code></h4><p class="hint">${esc(T("au_mel_help"))}</p>
      ${rows || `<div class="info">ℹ ${esc(T("au_mel_empty"))}</div>`}
      <div class="row"><button data-a="st-note-add" data-n="${esc(n)}" data-i="${i}">＋ ${esc(T("au_mel_add"))}</button></div>
      <details class="adv" data-adv="${esc(rawId)}" ${this.advOpen[rawId] ? "open" : ""}><summary>${esc(T("au_mel_raw"))}</summary><p class="hint" id="h-${rawId}">${esc(T("au_mel_raw_help"))}</p>
        <textarea id="in-${rawId}" rows="3" data-c="stnj" data-n="${esc(n)}" data-i="${i}" aria-describedby="h-${rawId}" aria-label="${esc(T("au_mel_raw"))}">${esc(JSON.stringify(notes))}</textarea>${fe ? `<div class="err" role="alert">${esc(fe)}</div>` : ""}</details></div>`;
  }
  rSoundCatalog(n, open) {   // "Add a sound": what each type is, how it sounds, add / hear
    const T = (k, v) => this.t(k, v); const sid = this.sid(n);
    const types = STEP_TYPES.map((s) => {
      const ex = stepExample(s, this.lang); const name = T(`stype_${s}`);
      const vars = { n: s === "beeps" ? beepCount(ex) : s === "melody" ? ex.notes.length : 0, f: fmtN(ex.freq), lo: fmtN(ex.low), hi: fmtN(ex.high), d: fmtN(stepEst(ex)) };
      return `<li class="aucard"><b>${esc(name)}</b> <code class="key">${s}</code><p class="hint">${esc(T(`au_cat_${s}_desc`))}</p><p class="aulike">${esc(T(`au_cat_${s}_like`, vars))}</p>
        <div class="row">${s === "tts" ? "" : this.playBtn({ scope: "cat", t: s }, T("au_cat_hear_aria", { t: name }))}<button class="primaryish" data-a="st-add" data-n="${esc(n)}" data-t="${s}" aria-label="${esc(T("au_cat_add_aria", { t: name }))}">＋ ${esc(T("au_cat_add"))}</button></div></li>`;
    }).join("");
    const pres = SOUND_PRESETS.map((p) => {
      const name = T(`au_pre_${p.id}_name`); const steps = p.steps(this.lang); const d = fmtN(steps.reduce((s, x) => s + stepEst(x), 0));
      return `<li class="aucard"><b>${esc(name)}</b> <span class="hint">${esc(T("au_step_dur", { d }))}</span><p class="hint">${esc(T(`au_pre_${p.id}_desc`))}</p>
        <div class="row">${this.playBtn({ scope: "preset", p: p.id }, T("au_cat_hear_aria", { t: name }))}<button class="primaryish" data-a="st-preset" data-n="${esc(n)}" data-p="${p.id}" aria-label="${esc(T("au_pre_add_aria", { t: name }))}">＋ ${esc(T("au_pre_add"))}</button></div></li>`;
    }).join("");
    return `<details class="aucatbox" data-adv="aucat:${sid}" ${open ? "open" : ""}><summary>${esc(T("au_cat_title"))}</summary><p class="hint">${esc(T("au_cat_help"))}</p><ul class="aucat" role="list">${types}</ul>
      <h4>${esc(T("au_pre_title"))}</h4><p class="hint">${esc(T("au_pre_help"))}</p><ul class="aucat" role="list">${pres}</ul></details>`;
  }
  rSteps(n) {
    const T = (k, v) => this.t(k, v); const al = this.alertObj(n) || {}; const steps = Array.isArray(al.steps) ? al.steps : [];
    const sid = this.sid(n); const d = (this.work.alerts || {}).alert_defaults || {};
    const bud = stepsBudget(al, d); const plan = planSteps(steps, bud.cap);
    const cards = steps.map((st, i) => {
      const ok = isObj(st) && STEP_CAT[st.type]; const errs = stepIssues(st, "");
      const up = i === 0 ? `disabled title="${esc(T("st_first"))}"` : `title="${esc(T("st_up"))}"`;
      const dn = i === steps.length - 1 ? `disabled title="${esc(T("st_last"))}"` : `title="${esc(T("st_down"))}"`;
      const est = ok ? stepEst(st) : 0; const fields = ok ? STEP_CAT[st.type].filter((f) => f.t !== "notes") : [];
      const voiceTxt = ok && st.type === "tts" ? String(st.text || "") : "";
      const sound = !ok ? "" : st.type === "tts"
        ? this.ttsTryHtml(n, i, st) + (voiceTxt.trim() ? `<div class="info">ℹ ${esc(T("au_prev_voice_step", { t: voiceTxt.length > 80 ? `${voiceTxt.slice(0, 77)}…` : voiceTxt, d: fmtN(est) }))}</div>` : `<div class="info">ℹ ${esc(T("au_step_voice_empty"))}</div>`)
        : `<div class="row">${this.playBtn({ scope: "step", n, i }, T("au_prev_step_aria", { i: i + 1 }))}</div>${hiHz(st) > 3800 ? `<div class="info">ℹ ${esc(T("au_step_hi"))}</div>` : ""}`;
      return `<article class="card step"><header><b>${i + 1}. ${esc(ok ? T(`stype_${st.type}`) : "?")}</b> ${ok ? `<code class="key">${esc(st.type)}</code>` : ""}<span class="audur" aria-label="${esc(T("au_step_dur_aria", { d: fmtN(est) }))}">${esc(T("au_step_dur", { d: fmtN(est) }))}</span><span class="grow"></span>
        <button class="icon" data-a="st-up" data-n="${esc(n)}" data-i="${i}" aria-label="${esc(T("st_up"))}" ${up}>↑</button>
        <button class="icon" data-a="st-down" data-n="${esc(n)}" data-i="${i}" aria-label="${esc(T("st_down"))}" ${dn}>↓</button>
        <button class="danger icon" data-a="st-del" data-n="${esc(n)}" data-i="${i}" aria-label="${esc(T("st_del"))}" title="${esc(T("st_del"))}">✕</button></header>
        <div class="hint">${esc(stepSummary(this.lang, st))}</div>${sound}
        ${ok ? `${st.type === "melody" ? this.rMelody(n, i, st) : ""}<div class="sfgrid">${fields.map((f) => this.stepFieldHtml(n, i, st, f, errs)).join("")}</div>${errs.filter((x) => !STEP_CAT[st.type].some((f) => f.k === x.path)).length ? this.issueHtml(errs.filter((x) => !STEP_CAT[st.type].some((f) => f.k === x.path))) : ""}` : this.issueHtml(errs)}</article>`;
    }).join("");
    const pct = bud.cap > 0 ? Math.max(0, Math.min(100, Math.round((100 * bud.est) / bud.cap))) : 100;
    const mtext = T("au_meter_text", { used: fmtN(bud.est), cap: fmtN(bud.cap), max: fmtN(bud.max), lead: fmtN(bud.lead), tail: fmtN(bud.tail) });
    const allBtn = !steps.length ? `<button disabled title="${esc(T("au_prev_none"))}">▶ ${esc(T("au_prev_all"))}</button>`
      : !plan.ev.length ? `<button disabled title="${esc(T("au_prev_only_voice"))}">▶ ${esc(T("au_prev_all"))}</button>`
      : this.playBtn({ scope: "alert", n }, T("au_prev_all_aria", { n: n === AU_DEF ? "" : n }));
    return `<section class="ed aust" aria-label="${esc(T("ed_steps_title"))}"><h3>${esc(T("ed_steps_title"))} <code class="key">steps</code></h3>
      <p class="hint">${esc(T("ed_steps_help"))}</p>
      <div class="info">ℹ ${esc(T("au_prev_note"))}</div>
      <label class="aucheck"><input type="checkbox" data-c="aprevsim" ${this.prevSim ? "checked" : ""} aria-describedby="h-prevsim-${sid}"> <span>${esc(T("au_prev_sim"))}</span></label><div class="hint" id="h-prevsim-${sid}">${esc(T("au_prev_sim_help"))}</div>
      <div class="card summary"><b>${esc(T("sum_label"))}:</b> ${esc(stepsSummary(this.lang, steps))}
        ${steps.length ? `<div class="aumeter ${bud.overEst ? "over" : ""}" role="meter" aria-label="${esc(T("au_meter_label"))}" aria-valuemin="0" aria-valuemax="${bud.cap > 0 ? bud.cap : 1}" aria-valuenow="${Math.min(bud.est, bud.cap > 0 ? bud.cap : 1)}" aria-valuetext="${esc(mtext)}"><span style="width:${pct}%"></span></div><div class="hint">${esc(mtext)}</div>` : ""}
        ${bud.hasVoice ? `<div class="hint">${esc(T("au_meter_voice"))} ${esc(T("au_prev_voice_silent"))}</div>` : ""}
        ${bud.overEst ? `<div class="info">ℹ ${esc(T("au_meter_over", { used: fmtN(bud.est), cap: fmtN(bud.cap) }))}</div>` : ""}</div>
      <div class="row">${allBtn}</div><div class="info" role="status" aria-live="polite">${this.prev ? `ℹ ${esc(T("au_prev_status"))}` : ""}${this.prevMsg ? `ℹ ${esc(this.prevMsg)}` : ""}</div>
      ${cards}
      ${this.rSoundCatalog(n, this.advOpen[`aucat:${sid}`] === undefined ? !steps.length : this.advOpen[`aucat:${sid}`])}
      <div class="row"><button data-a="st-example" data-n="${esc(n)}" title="${esc(T("st_example_tip"))}">${esc(T("st_example"))}</button>
        <button data-a="st-clear" data-n="${esc(n)}" ${steps.length ? `title="${esc(T("st_clear_tip"))}"` : `disabled title="${esc(T("st_clear_off"))}"`}>${esc(T("st_clear"))}</button></div>
      ${this.guideBox("steps", `steps:${n}`)}</section>`;
  }
  // ---- "Try this voice": the voice server renders a short WAV (ws ptz_tracker/tts_preview, admin only, capped, rate limited);
  // it plays only after a click. The AudioContext is created synchronously inside the click (browsers refuse it after an await).
  ttsReset() { for (const k of Object.keys(this.ttsState)) { const v = this.ttsState[k]; if (v && (v.s === "loading" || v.s === "playing")) delete this.ttsState[k]; } }
  ttsErr(r) {
    const T = (k, v) => this.t(k, v); const c = r && r.error;
    const m = { tts_unreachable: "tp_e_unreachable", tts_timeout: "tp_e_timeout", text_too_long: "tp_e_text_too_long", rate_limited: "tp_e_rate_limited", busy: "tp_e_busy",
      bad_audio: "tp_e_bad_audio", tts_http_error: "tp_e_http", bad_tts_config: "tp_e_config", empty_text: "tp_e_empty" }[c];
    if (r && r.unavailable) return T("tp_e_unavailable");
    if (m) return T(m, { n: TP_MAX_TEXT, s: (r && r.retry_after) || 2 });
    return T("tp_e_other", { v: (r && r.errors && r.errors[0]) || c || "?" });
  }
  ttsTryHtml(n, i, st) {
    const T = (k, v) => this.t(k, v); const sup = this.previewSupported();
    const one = (k, labelKey) => {
      const raw = String(st[k] || ""); const key = `${n}:${i}:${k}`; const stt = this.ttsState[key] || null; const on = !!(stt && (stt.s === "loading" || stt.s === "playing"));
      const why = !sup ? T("au_prev_unsupported") : !raw.trim() ? T("tp_off_empty") : raw.length > TP_MAX_TEXT ? T("tp_off_long", { n: TP_MAX_TEXT }) : "";
      const btn = `<button data-a="au-tts-try" data-n="${esc(n)}" data-i="${i}" data-k="${k}" aria-pressed="${on ? "true" : "false"}" ${why && !on ? `disabled title="${esc(why)}"` : ""}>${on ? "■" : "🔊"} ${esc(T(on ? "tp_stop" : labelKey))}</button>`;
      const msg = !stt ? "" : stt.s === "loading" ? T("tp_loading") : stt.s === "playing" ? T("tp_playing", { d: fmtN(stt.d) }) + (stt.cut ? ` ${T("tp_trunc", { s: stt.max })}` : "") : stt.msg;
      return `${btn}<span class="info" role="status" aria-live="polite">${msg ? `ℹ ${esc(msg)}` : ""}</span>`;
    };
    const anon = String(st.text_anon || "").trim() ? one("text_anon", "tp_btn_anon") : "";
    return `<div class="row">${one("text", "tp_btn")}${anon}</div><div class="hint">${esc(T("tp_note"))} ${esc(T(this.prevSim ? "tp_sim_on" : "tp_sim_off"))} ${/\{name\}/.test(String(st.text || "")) ? esc(T("tp_sample", { s: TP_SAMPLE })) : ""}</div>`;
  }
  ttsTryClick(d) {
    const al = this.alertObj(d.n); const st = al && Array.isArray(al.steps) && al.steps[Number(d.i)]; const k = d.k === "text_anon" ? "text_anon" : "text";
    if (!isObj(st) || st.type !== "tts") return;
    const key = `${d.n}:${d.i}:${k}`; const cur = this.ttsState[key];
    if (cur && (cur.s === "loading" || cur.s === "playing")) { this.previewStop(); this.render(); return; }   // same button again = Stop
    this.previewStop();
    const raw = String(st[k] || ""); const fail = (msg) => { this.ttsState[key] = { s: "info", msg }; this.render(); };
    if (!raw.trim() || raw.length > TP_MAX_TEXT) { fail(this.t(raw.trim() ? "tp_e_text_too_long" : "tp_e_empty", { n: TP_MAX_TEXT })); return; }
    const ctx = makeAudioCtx(); if (!ctx) { fail(this.t("au_prev_unsupported")); return; }
    if (typeof ctx.resume === "function") ctx.resume();
    this.ttsState[key] = { s: "loading", ctx }; this.prev = { key: `tts:${key}`, ctx, timer: 0 }; this.render();
    const alive = () => this.ttsState[key] && this.ttsState[key].ctx === ctx;
    const ck = JSON.stringify([raw, (this.work.alerts || {}).tts || null]);   // a changed `tts` block never reuses an old clip
    const get = this.ttsCache.has(ck) ? Promise.resolve(this.ttsCache.get(ck)) : this.ws("tts_preview", { text: raw }, 35000);
    get.then((r) => {
      if (!alive()) return undefined;
      if (!r || !r.ok || !r.wav_b64) { this.previewStop(); fail(this.ttsErr(r)); return undefined; }
      if (!this.ttsCache.has(ck)) { if (this.ttsCache.size >= 6) this.ttsCache.delete(this.ttsCache.keys().next().value); this.ttsCache.set(ck, r); }
      const bin = atob(r.wav_b64); const buf = new Uint8Array(bin.length); for (let q = 0; q < bin.length; q++) buf[q] = bin.charCodeAt(q);
      return new Promise((res, rej) => { const pr = ctx.decodeAudioData(buf.buffer, res, rej); if (pr && typeof pr.then === "function") pr.then(res, rej); }).catch(() => { throw { error: "decode" }; }).then((ab) => {
        if (!alive()) return;
        const master = ctx.createGain(); master.gain.value = 0.8;
        if (this.prevSim) { const lp = ctx.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 3400; master.connect(lp); lp.connect(ctx.destination); } else master.connect(ctx.destination);
        const src = ctx.createBufferSource(); src.buffer = ab; src.connect(master);
        const done = () => { if (alive()) { this.previewStop(); this.render(); } };
        src.onended = done; src.start();
        const secs = Number(r.seconds) || ab.duration || 0;
        this.prev.timer = setTimeout(done, (secs + 0.7) * 1000);
        this.ttsState[key] = { s: "playing", ctx, d: secs, cut: !!r.truncated, max: r.max_seconds || secs }; this.render();
      });
    }).catch((e) => { if (!alive()) return; this.previewStop(); fail(e && e.error === "decode" ? this.t("tp_e_decode") : this.t("tp_e_ws", { v: (e && (e.message || e.code)) || String(e) })); });
  }
  // ---- browser preview (WebAudio). Only from a click: nothing plays on its own, and the context is created inside the gesture.
  previewStop() { this.ttsReset(); const p = this.prev; if (!p) return; this.prev = null; clearTimeout(p.timer); try { p.ctx.close(); } catch (e) { /* already closed */ } }
  previewPlay(key, steps, cap) {
    const T = (k, v) => this.t(k, v); const same = !!(this.prev && this.prev.key === key); this.previewStop(); this.prevMsg = "";
    if (same) { this.render(); return; }
    if (!(globalThis.AudioContext || globalThis.webkitAudioContext)) { this.prevMsg = T("au_prev_unsupported"); this.render(); return; }
    const plan = planSteps(steps, cap);
    if (!plan.ev.length) { this.prevMsg = T("au_prev_nothing"); this.render(); return; }
    const ctx = makeAudioCtx(); if (!ctx) { this.prevMsg = T("au_prev_unsupported"); this.render(); return; }
    if (typeof ctx.resume === "function") ctx.resume();
    const master = ctx.createGain(); master.gain.value = 0.4;   // modest level: this is a sketch, not the speaker
    if (this.prevSim) { const lp = ctx.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 3400; master.connect(lp); lp.connect(ctx.destination); } else master.connect(ctx.destination);
    const t0 = ctx.currentTime + 0.05;
    if (plan.cut) { master.gain.setValueAtTime(0.4, t0 + Math.max(0, plan.total - 0.2)); master.gain.linearRampToValueAtTime(0, t0 + plan.total); }   // same fade-out as alert_player
    const osc = (f) => { const o = ctx.createOscillator(); o.type = "sine"; o.frequency.value = f; return o; };
    for (const e of plan.ev) {
      const t = t0 + e.t, end = t + e.d; const gn = ctx.createGain(); gn.connect(master);
      if (e.k === "tone") {
        const a = Math.min(e.a, e.d / 2), r = Math.min(e.r, e.d / 2); const o = osc(e.f); o.connect(gn);
        gn.gain.setValueAtTime(0, t); gn.gain.linearRampToValueAtTime(e.g, t + a); gn.gain.setValueAtTime(e.g, end - r); gn.gain.linearRampToValueAtTime(0, end);
        o.start(t); o.stop(end + 0.02);
      } else if (e.k === "sweep") {
        const m = Math.max(2, Math.ceil(e.d * 50) + 1); const fc = new Float32Array(m), gc = new Float32Array(m); const o = osc(e.lo); o.connect(gn);
        for (let q = 0; q < m; q++) { const ts = (e.d * q) / (m - 1); fc[q] = e.lo + (e.hi - e.lo) * (0.5 - 0.5 * Math.cos((2 * Math.PI * ts) / e.per)); gc[q] = e.g * Math.max(0, Math.min(1, ts / 0.05, (e.d - ts) / 0.3)); }
        o.frequency.setValueCurveAtTime(fc, t, e.d); gn.gain.setValueCurveAtTime(gc, t, e.d); o.start(t); o.stop(end + 0.02);
      } else if (e.k === "note") {
        const m = Math.max(2, Math.ceil(e.d * 200) + 1); const env = new Float32Array(m); const o1 = osc(e.f), o2 = osc(2 * e.f), h = ctx.createGain(); h.gain.value = 0.3;
        for (let q = 0; q < m; q++) { const ts = (e.d * q) / (m - 1); env[q] = (e.g / 1.3) * Math.min(1, ts / 0.005) * Math.exp(-e.dec * ts); }
        env[m - 1] = 0; o1.connect(gn); o2.connect(h); h.connect(gn); gn.gain.setValueCurveAtTime(env, t, e.d);
        o1.start(t); o2.start(t); o1.stop(end + 0.02); o2.stop(end + 0.02);
      }
    }
    const timer = setTimeout(() => { if (this.prev && this.prev.key === key) { this.previewStop(); this.render(); } }, (plan.total + 0.5) * 1000);
    this.prev = { key, ctx, timer }; this.render();
  }
  auPlay(d) {   // data-a="au-play": what to play comes from the working copy, never from the DOM
    const al = d.n ? this.alertObj(d.n) : null; let steps = [], cap = 0;
    if (d.scope === "alert" && al) { steps = Array.isArray(al.steps) ? al.steps : []; cap = stepsBudget(al, (this.work.alerts || {}).alert_defaults || {}).cap; }
    else if (d.scope === "step" && al && Array.isArray(al.steps)) steps = [al.steps[Number(d.i)]].filter(isObj);
    else if (d.scope === "note" && al && Array.isArray(al.steps) && isObj(al.steps[Number(d.i)])) { const st = al.steps[Number(d.i)]; steps = [{ ...st, notes: [(st.notes || [])[Number(d.j)]].filter(Array.isArray) }]; }
    else if (d.scope === "cat" && STEP_TYPES.includes(d.t)) steps = [stepExample(d.t, this.lang)];
    else if (d.scope === "preset") { const p = SOUND_PRESETS.find((x) => x.id === d.p); steps = p ? p.steps(this.lang) : []; }
    this.previewPlay(this.auKey(d), steps, cap);
  }
  stepsClearErr(n) { const p = `st-${this.sid(n)}-`; for (const k of Object.keys(this.fieldErr)) if (k.startsWith(p)) delete this.fieldErr[k]; }
  stepChange(d, el) {
    const al = this.alertObj(d.n); const st = al && Array.isArray(al.steps) && al.steps[Number(d.i)]; if (!isObj(st)) return;
    if (d.c === "stnote" || d.c === "stndur") {
      const nt = Array.isArray(st.notes) && st.notes[Number(d.j)]; if (!Array.isArray(nt)) return;
      const v = Number(String(el.value).replace(",", ".")); if (!Number.isFinite(v)) return;
      nt[d.c === "stnote" ? 0 : 1] = v; this.changed(); return;
    }
    if (d.c === "stnj") {
      const id = `st-${this.sid(d.n)}-${d.i}-raw`; delete this.fieldErr[id];
      try { const v = JSON.parse(String(el.value || "").trim() || "[]"); if (!Array.isArray(v)) throw new Error("[ ]"); st.notes = v; }
      catch (ex) { this.fieldErr[id] = this.t("au_mel_raw_err", { v: ex.message }); this.advOpen[`melraw-${this.sid(d.n)}-${d.i}`] = true; this.render(); return; }
      this.changed(); return;
    }
    const f = (STEP_CAT[st.type] || []).find((x) => x.k === d.k); if (!f) return;
    const id = `st-${this.sid(d.n)}-${d.i}-${d.k}`; delete this.fieldErr[id];
    try {
      let v;
      if (f.t === "notes") v = notesParse(el.value);
      else if (f.t === "number") { v = parseInput("number", el.value); if (v !== null && (v < f.min || v > f.max)) throw err("au_e_range", ""); }
      else v = el.value.trim() === "" ? null : el.value.trim();
      if (v === null) delete st[d.k]; else st[d.k] = v;
    } catch (ex) { this.fieldErr[id] = ex.key === "au_e_range" ? this.t("au_e_range", { min: f.min, max: f.max, u: f.unit || "" }) : this.t(ex.key || "err_num", { v: ex.v }); this.render(); return; }
    this.changed();
  }
  stepClick(a, d) {
    const al = this.alertObj(d.n); if (!al) return false;
    if (a !== "st-clear" && !Array.isArray(al.steps)) al.steps = [];
    const i = Number(d.i);
    if (a === "st-add") al.steps.push(stepExample(STEP_TYPES.includes(d.t) ? d.t : "beeps", this.lang));
    else if (a === "st-preset") { const p = SOUND_PRESETS.find((x) => x.id === d.p); if (!p) return true; al.steps.push(...p.steps(this.lang)); }
    else if (a === "st-example") al.steps.push(...stepsExample(this.lang));
    else if (a === "st-del") al.steps.splice(i, 1);
    else if (a === "st-up" && i > 0) [al.steps[i - 1], al.steps[i]] = [al.steps[i], al.steps[i - 1]];
    else if (a === "st-down" && i < al.steps.length - 1) [al.steps[i + 1], al.steps[i]] = [al.steps[i], al.steps[i + 1]];
    else if (a === "st-note-add" || a === "st-note-del") {
      const st = al.steps[i]; if (!isObj(st) || st.type !== "melody") return true; if (!Array.isArray(st.notes)) st.notes = [];
      if (a === "st-note-add") { const last = st.notes[st.notes.length - 1]; st.notes.push(Array.isArray(last) ? [...last] : [noteHz("C5"), 0.2]); } else st.notes.splice(Number(d.j), 1);
    }
    else if (a === "st-clear") { if (!confirm(this.t("st_clear_confirm", { n: d.n }))) return true; al.steps = []; }
    this.stepsClearErr(d.n); this.changed(); return true;
  }
  // ---- notify / clip (object forms). ctx = "alert:NAME" or "adefaults"
  objField(kind, ctx, f, o, dfl, issues, sid) {   // one guided control per key: checkboxes, number with unit, or a short text with example
    const T = (k, v) => this.t(k, v); const id = `ob-${sid}-${f.k}`; const fe = this.fieldErr[id];
    const iv = isObj(dfl) && dfl[f.k] !== undefined ? dfl[f.k] : f.def;
    const mine = issues.filter((x) => x.path === `${kind}.${f.k}`);
    const data = `data-c="obf" data-ctx="${esc(ctx)}" data-key="${kind}" data-k="${esc(f.k)}"`;
    const name = `<b>${esc(T(`kl_${f.id}`))}</b> <code class="key">${esc(f.k)}</code>`;
    let input, help = T(`kd_${f.id}`), label = `<label for="in-${id}">${name}</label>`;
    if (f.k === "to") {
      const nn = this.notifierNames(); const cur = Array.isArray(o.to) ? o.to : []; const all = [...nn, ...cur.filter((x) => !nn.includes(x))];
      label = `<div>${name}</div>`; help = all.length ? T("au_to_help") : T("ob_no_notifiers");
      input = all.length ? `<div class="auchecks" role="group" aria-label="${esc(T(`kl_${f.id}`))}">${all.map((x) => { const cid = `ob-${sid}-to-${this.sid(x)}`;
        return `<label class="aucheck" for="${cid}"><input type="checkbox" id="${cid}" data-c="obto" data-ctx="${esc(ctx)}" data-key="${kind}" data-s="${esc(x)}" ${cur.includes(x) ? "checked" : ""}><span class="auname">${esc(x)}</span>${nn.includes(x) ? "" : `<span class="info">ℹ ${esc(T("au_to_missing", { n: x }))}</span>`}</label>`; }).join("")}</div>` : "";
    } else if (f.k === "title" || f.k === "unknown_label") {
      help = T(f.k === "title" ? "au_title_help" : "au_unknown_help");
      input = `<input type="text" id="in-${id}" ${data} data-free="notify-${esc(f.k)}" autocomplete="off" value="${esc(o[f.k] === undefined ? "" : o[f.k])}" placeholder="${esc(T(f.k === "title" ? "au_title_ph" : "au_unknown_ph"))}" aria-describedby="h-${id}">`;
    } else input = this.numInput({ id: `in-${id}`, data, value: o[f.k], min: f.min, max: f.max, ph: iv === undefined ? "" : String(iv), unit: f.unit, desc: `h-${id}`, int: f.t === "integer" });
    const range = f.min !== undefined ? ` ${T("g_range", { min: f.min, max: f.max })}${f.unit ? ` ${f.unit}` : ""}.` : "";
    const inh = f.k === "to" || f.k === "title" || f.k === "unknown_label" ? "" : ` ${iv === undefined ? T("au_obj_inherit_none") : T("au_obj_inherit", { v: `${iv}${f.unit ? ` ${f.unit}` : ""}` })}`;
    return `<div class="aufield ${o[f.k] !== undefined ? "own" : ""}">${label}${input}<div class="hint" id="h-${id}">${esc(help)}${esc(range)}${esc(inh)}</div>${fe ? `<div class="err" role="alert">${esc(fe)}</div>` : ""}${mine.length ? this.issueHtml(mine) : ""}</div>`;
  }
  rObjForm(kind, ctx) {
    const T = (k, v) => this.t(k, v); const isAlert = ctx.startsWith("alert:"); const holder = (isAlert ? this.alertObj(ctx.slice(6)) : (this.work.alerts || {}).alert_defaults) || {};
    const cur = holder[kind]; const dfl = ((this.work.alerts || {}).alert_defaults || {})[kind];
    const mode = cur === undefined ? "inherit" : cur === null ? "off" : "custom";
    const fs = fieldsOf(kind); const sid = this.sid(`${ctx}-${kind}`);
    const modeOpts = isAlert ? [["inherit", "ob_inherit"], ["off", "ob_off"], ["custom", "ob_custom"]] : [["inherit", "ob_none"], ["custom", "ob_custom"]];
    const title = T(kind === "notify" ? "ob_notify_title" : "ob_clip_title");
    let body = "";
    if (mode === "custom") {
      const o = isObj(cur) ? cur : {};
      const issues = objIssues(kind, o, kind);
      const rows = fs.map((f) => this.objField(kind, ctx, f, o, dfl, issues, sid)).join("");
      const extra = Object.keys(o).filter((k) => !fs.some((f) => f.k === k));
      const effTo = kind === "notify" ? (o.to !== undefined ? o.to : isObj(dfl) ? dfl.to : undefined) : true;
      const nn = this.notifierNames();
      body = `<div class="aufields">${rows}</div>
        ${kind === "notify" ? `<div class="hint">${esc(nn.length ? T("ob_notifiers", { l: nn.join(", ") }) : T("ob_no_notifiers"))}</div>` : ""}
        ${kind === "notify" && !(Array.isArray(effTo) && effTo.length) ? `<div class="info">ℹ ${esc(T("ob_no_to"))}</div>` : ""}
        ${extra.length ? `<div class="hint">${esc(T("ob_extra", { l: extra.join(", ") }))}</div>` : ""}`;
    }
    return `<section class="ed" aria-label="${esc(title)}"><h3>${esc(title)} <code class="key">${kind}</code></h3><p class="hint">${esc(T(kind === "notify" ? "ob_notify_help" : "ob_clip_help"))}</p>
      <div class="row"><select data-c="obmode" data-ctx="${esc(ctx)}" data-key="${kind}" aria-label="${esc(T("ob_mode_aria", { n: title }))}">${modeOpts.map(([v, k]) => `<option value="${v}" ${v === mode ? "selected" : ""}>${esc(T(k))}</option>`).join("")}</select>
        <button data-a="g-obex" data-ctx="${esc(ctx)}" data-key="${kind}">${esc(T("g_insert"))}</button>
        <button data-a="g-obdef" data-ctx="${esc(ctx)}" data-key="${kind}" ${cur === undefined ? `disabled title="${esc(T("o_unset"))}: ${esc(T("g_inherit_btn"))}"` : ""}>${esc(T("g_inherit_btn"))}</button></div>
      ${body}${this.guideBox(kind, `${kind}:${ctx}`)}</section>`;
  }
  objChange(d, el) {
    const holder = this.target(d.ctx); if (!holder) return;
    if (d.c === "obmode") {
      if (el.value === "inherit") delete holder[d.key]; else if (el.value === "off") holder[d.key] = null; else if (!isObj(holder[d.key])) holder[d.key] = {};
      this.changed(); return;
    }
    if (d.c === "obto") {
      const o = holder[d.key]; if (!isObj(o)) return; const nn = this.notifierNames(); const cur = Array.isArray(o.to) ? o.to : [];
      const next = [...new Set([...nn, ...cur, d.s])].filter((x) => (x === d.s ? el.checked : cur.includes(x)));
      if (next.length) o.to = next; else delete o.to;
      this.changed(); return;
    }
    const f = fieldsOf(d.key).find((x) => x.k === d.k); const o = holder[d.key]; if (!f || !isObj(o)) return;
    const id = `ob-${this.sid(`${d.ctx}-${d.key}`)}-${d.k}`; delete this.fieldErr[id];
    try {
      let v;
      if (f.t === "number" || f.t === "integer") { v = parseInput(f.t, el.value); if (v !== null && (v < f.min || v > f.max)) throw err("au_e_range", ""); }
      else if (f.t === "list") v = parseInput("string_list", el.value);
      else v = el.value.trim() === "" ? null : el.value.trim();
      if (v === null || (Array.isArray(v) && !v.length)) delete o[d.k]; else o[d.k] = v;
    } catch (ex) { this.fieldErr[id] = ex.key === "au_e_range" ? this.t("au_e_range", { min: f.min, max: f.max, u: f.unit || "" }) : this.t(ex.key || "err_num", { v: ex.v }); this.render(); return; }
    this.changed();
  }
  // ---- names (identity -> spoken name)
  rNames(n) {
    const T = (k, v) => this.t(k, v); const al = this.alertObj(n) || {}; const nm = isObj(al.names) ? al.names : {}; const sid = this.sid(n);
    const rows = Object.entries(nm).map(([k, v]) => `<tr><td><input type="text" data-free="name-key" autocomplete="off" data-c="nmk" data-n="${esc(n)}" data-k="${esc(k)}" aria-label="${esc(T("nm_key"))}" placeholder="${esc(T("au_nm_key_ph"))}" value="${esc(k)}"></td>
      <td><input type="text" data-free="name-value" autocomplete="off" data-c="nmv" data-n="${esc(n)}" data-k="${esc(k)}" aria-label="${esc(T("nm_val"))}" placeholder="${esc(T("au_nm_val_ph"))}" value="${esc(v)}"></td>
      <td><button class="danger icon" data-a="nm-del" data-n="${esc(n)}" data-k="${esc(k)}" aria-label="${esc(T("nm_del"))}" title="${esc(T("nm_del"))}">✕</button></td></tr>`).join("");
    return `<section class="ed" aria-label="${esc(T("nm_title"))}"><h3>${esc(T("nm_title"))} <code class="key">names</code></h3><p class="hint">${esc(T("nm_help"))}</p>
      ${rows ? `<table class="stack form"><thead><tr><th>${esc(T("nm_key"))}</th><th>${esc(T("nm_val"))}</th><th></th></tr></thead><tbody>${rows}</tbody></table>` : `<div class="card empty">${esc(T("nm_empty"))}</div>`}
      <div class="row"><input type="text" data-free="name-key" autocomplete="off" id="nm-k-${sid}" aria-label="${esc(T("nm_key"))}" aria-describedby="h-nm-${sid}" placeholder="${esc(T("au_nm_key_ph"))}"><input type="text" data-free="name-value" autocomplete="off" id="nm-v-${sid}" aria-label="${esc(T("nm_val"))}" aria-describedby="h-nm-${sid}" placeholder="${esc(T("au_nm_val_ph"))}">
        <button data-a="nm-add" data-n="${esc(n)}">＋ ${esc(T("nm_add"))}</button>
        <button data-a="nm-example" data-n="${esc(n)}">${esc(T("nm_example"))}</button>
        <button data-a="nm-clear" data-n="${esc(n)}" ${Object.keys(nm).length ? "" : `disabled title="${esc(T("nm_empty"))}"`}>${esc(T("g_inherit_btn"))}</button></div>
      <div class="hint" id="h-nm-${sid}">${esc(T("au_nm_key_help"))} ${esc(T("au_nm_val_help"))}</div></section>`;
  }
  namesClick(a, d) {
    const al = this.alertObj(d.n); if (!al) return false; const T = (k, v) => this.t(k, v);
    if (a === "nm-add") {
      const k = ((this.q(`#nm-k-${this.sid(d.n)}`) || {}).value || "").trim(), v = ((this.q(`#nm-v-${this.sid(d.n)}`) || {}).value || "").trim();
      if (!k || !v) { this.err = T("nm_need"); this.render(); return true; }
      if (isObj(al.names) && k in al.names) { this.err = T("nm_dup", { k }); this.render(); return true; }
      al.names = { ...(isObj(al.names) ? al.names : {}), [k]: v };
    } else if (a === "nm-example") al.names = { ...(isObj(al.names) ? al.names : {}), ...this.guideExample("names") };
    else if (a === "nm-del") { if (isObj(al.names)) { delete al.names[d.k]; if (!Object.keys(al.names).length) delete al.names; } }
    else if (a === "nm-clear") delete al.names;
    this.changed(); return true;
  }
  namesChange(d, el) {
    const al = this.alertObj(d.n); if (!al || !isObj(al.names)) return; const T = (k, v) => this.t(k, v);
    if (d.c === "nmv") { if (!el.value.trim()) { this.err = T("nm_need"); this.render(); return; } al.names[d.k] = el.value.trim(); this.changed(); return; }
    const nk = el.value.trim(); if (!nk) { this.err = T("nm_need"); this.render(); return; }
    if (nk !== d.k && nk in al.names) { this.err = T("nm_dup", { k: nk }); this.render(); return; }
    al.names = Object.fromEntries(Object.entries(al.names).map(([k, v]) => [k === d.k ? nk : k, v])); this.changed();
  }
  // ---- speakers (alerts.json top level `speakers`: camera -> audio format)
  speakerUsers() {
    const out = {}; for (const [n, a] of Object.entries((this.work.alerts || {}).alerts || {})) for (const c of Array.isArray(a.speakers) ? a.speakers : []) (out[c] = out[c] || []).push(n);
    return out;
  }
  spkField(cam, sp, f, issues) {   // codec = radio, rates = select, go2rtc template = select (+ a short name only for "another")
    const T = (k, v) => this.t(k, v); const id = `spk-${this.sid(cam)}-${f.k}`; const v = isObj(sp) ? sp[f.k] : undefined;
    const mine = issues.filter((x) => x.path === `${cam}.${f.k}`); const fe = this.fieldErr[id]; const cs = this.sid(cam);
    const data = `data-c="spf" data-cam="${esc(cam)}" data-k="${esc(f.k)}"`; const name = `<b>${esc(T(`kl_${f.id}`))}</b> <code class="key">${esc(f.k)}</code>`;
    let label = `<label for="in-${id}">${name}</label>`, input, help, extra = "";
    if (f.k === "codec") {
      const known = ["opus", "pcma"]; const cur = v === undefined ? "" : String(v); const opts = [...known, ...(cur && !known.includes(cur) ? [cur] : [])];
      label = `<div>${name}</div>`; help = T("au_sp_codec_help");
      input = `<div class="auchecks" role="radiogroup" aria-label="${esc(T(`kl_${f.id}`))}">${opts.map((o) => `<label class="aucheck"><input type="radio" name="spc-${cs}" value="${esc(o)}" ${data} ${(cur || "opus") === o ? "checked" : ""}> <span>${esc(known.includes(o) ? T(`au_sp_codec_${o}`) : T("au_sp_codec_other", { v: o }))}</span></label>`).join("")}</div>`;
    } else if (f.k === "rate" || f.k === "header_rate") {
      const common = f.k === "rate" ? [8000, 16000, 22050, 24000, 44100, 48000] : [8000, 16000]; const cur = v === undefined ? "" : Number(v);
      const opts = [...new Set([...common, ...(cur !== "" && Number.isFinite(cur) ? [cur] : [])])].sort((a, b) => a - b); help = T(f.k === "rate" ? "au_sp_rate_help" : "au_sp_hr_help");
      input = `<select id="in-${id}" ${data} aria-describedby="h-${id}"><option value="" ${cur === "" ? "selected" : ""}>${esc(T(f.k === "rate" ? "au_sp_rate_auto" : "au_sp_hr_none"))}</option>${opts.map((r) => `<option value="${r}" ${r === cur ? "selected" : ""}>${r} Hz</option>`).join("")}</select>`;
    } else {
      const cur = v === undefined ? "" : String(v); const known = ["file", "speaker2x"]; const other = !!this.spkOther[cam] || (cur !== "" && !known.includes(cur)); help = T("au_sp_in_help");
      const sel = other ? "__other" : cur || "file";
      input = `<select id="in-${id}" ${data} aria-describedby="h-${id}"><option value="file" ${sel === "file" ? "selected" : ""}>${esc(T("au_sp_in_file"))}</option><option value="speaker2x" ${sel === "speaker2x" ? "selected" : ""}>${esc(T("au_sp_in_2x"))}</option><option value="__other" ${sel === "__other" ? "selected" : ""}>${esc(T("au_sp_in_other"))}</option></select>`;
      if (other) extra = `<label for="in-${id}-name">${esc(T("au_sp_in_name"))}</label><input type="text" id="in-${id}-name" ${data} data-free="speaker-input" autocomplete="off" autocapitalize="none" spellcheck="false" value="${esc(known.includes(cur) ? "" : cur)}" placeholder="${esc(T("au_sp_in_ph"))}" aria-describedby="h-${id}-name"><div class="hint" id="h-${id}-name">${esc(T("au_sp_in_name_help"))}</div>`;
    }
    const range = f.min !== undefined ? ` ${T("g_range", { min: f.min, max: f.max })} ${f.unit}.` : "";
    return `<div class="sf">${label}${input}${extra}<div class="hint" id="h-${id}">${esc(help)}${esc(range)}</div>${fe ? `<div class="err" role="alert">${esc(fe)}</div>` : ""}${mine.length ? this.issueHtml(mine) : ""}</div>`;
  }
  rSpeakers() {
    const T = (k, v) => this.t(k, v); const a = this.work.alerts; const spk = isObj(a.speakers) ? a.speakers : {}; const users = this.speakerUsers();
    const free = this.cameras().filter((c) => !(c in spk));
    const cards = Object.entries(spk).map(([cam, sp]) => {
      const used = users[cam] || []; const issues = speakerIssues(sp, cam);
      const del = used.length ? `disabled title="${esc(T("sp_in_use", { l: used.join(", ") }))}"` : `title="${esc(T("sp_del"))}"`;
      const rest = issues.filter((x) => x.path === cam || !SPEAKER_F.some((f) => `${cam}.${f.k}` === x.path));
      return `<article class="card spk"><header><b>🔊 ${esc(cam)}</b> <span class="hint">${esc(used.length ? T("sp_used_by", { l: used.join(", ") }) : T("sp_unused"))}</span><span class="grow"></span>
        <button class="danger" data-a="spk-del" data-cam="${esc(cam)}" ${del}>${esc(T("sp_del"))}</button></header>
        <div class="sfgrid">${SPEAKER_F.map((f) => this.spkField(cam, sp, f, issues)).join("")}</div>
        ${rest.length ? this.issueHtml(rest) : ""}</article>`;
    }).join("");
    const why = !this.cameras().length ? T("au_sp_new_nocam") : T("au_sp_new_none");
    return `<details class="spks" data-adv="spk" ${this.advOpen.spk !== false ? "open" : ""}><summary>${esc(T("al_speakers_title"))} <code class="key">speakers</code></summary>
      <p class="hint">${esc(T("sp_tip_ed"))} ${esc(T("al_speakers_help"))}</p>
      ${cards || `<div class="card empty">${esc(T("sp_none"))}</div>`}
      <div class="row"><select id="spk-new" aria-label="${esc(T("sp_new_aria"))}" aria-describedby="h-spk-new" ${free.length ? "" : `disabled title="${esc(why)}"`}><option value="">${esc(T("au_sp_new_pick"))}</option>${free.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("")}</select>
        <select id="spk-preset" aria-label="${esc(T("sp_preset_aria"))}">${Object.keys(SPEAKER_EXAMPLES).map((k) => `<option value="${k}">${esc(T(`sp_preset_${k}`))}</option>`).join("")}</select>
        <button class="primaryish" data-a="spk-add" ${free.length ? "" : `disabled title="${esc(why)}"`}>＋ ${esc(T("sp_add"))}</button>
        <button data-a="spk-example" ${free.length ? `title="${esc(T("g_example"))}: ${esc(free[0])}"` : `disabled title="${esc(T("sp_no_free"))}"`}>${esc(T("g_insert"))}</button></div>
      <div class="hint" id="h-spk-new">${esc(T("au_sp_new_help"))}</div>
      ${this.guideBox("speakers")}</details>`;
  }
  speakerClick(a, d) {
    const al = this.work.alerts; const T = (k, v) => this.t(k, v);
    if (a === "spk-add") {
      const cam = ((this.q("#spk-new") || {}).value || "").trim(); const pre = (this.q("#spk-preset") || {}).value || "opus_48k";
      if (!cam) { this.err = T("sp_need_name"); this.render(); return true; }
      if (isObj(al.speakers) && cam in al.speakers) { this.err = T("sp_dup", { c: cam }); this.render(); return true; }
      al.speakers = { ...(isObj(al.speakers) ? al.speakers : {}), [cam]: clone(SPEAKER_EXAMPLES[pre] || SPEAKER_EXAMPLES.opus_48k) };
      this.msg = T("sp_added", { c: cam }) + (this.cameras().includes(cam) ? "" : ` ${T("sp_unknown_cam", { c: cam })}`);
    } else if (a === "spk-example") {
      const spk = isObj(al.speakers) ? al.speakers : {}; const cam = this.cameras().find((c) => !(c in spk)); if (!cam) return true;
      al.speakers = { ...spk, [cam]: clone(SPEAKER_EXAMPLES.opus_48k) };
    } else if (a === "spk-del") {
      if ((this.speakerUsers()[d.cam] || []).length) return true;   // the button is disabled with the reason; never trust the DOM
      delete al.speakers[d.cam]; delete this.spkOther[d.cam];
    }
    this.changed(); return true;
  }
  speakerChange(d, el) {
    const sp = ((this.work.alerts || {}).speakers || {})[d.cam]; if (!isObj(sp)) return;
    const f = SPEAKER_F.find((x) => x.k === d.k); const id = `spk-${this.sid(d.cam)}-${d.k}`; delete this.fieldErr[id];
    if (d.k === "input" && !d.free) {   // the select: a known template, or "another name" (shows the short text field)
      if (el.value === "__other") { this.spkOther[d.cam] = true; this.render(); return; }
      this.spkOther[d.cam] = false; if (el.value === "file" || !el.value) delete sp.input; else sp.input = el.value;
      this.changed(); return;
    }
    try {
      let v;
      if (f.t === "integer") { v = parseInput("integer", el.value); if (v !== null && (v < f.min || v > f.max)) throw err("au_e_range", ""); }
      else if (d.k === "input") { v = el.value.trim() === "" ? null : el.value.trim(); if (v !== null && !/^[A-Za-z0-9_-]+$/.test(v)) throw err("au_sp_in_bad", ""); }
      else v = el.value.trim() === "" ? null : el.value.trim();
      if (v === null) delete sp[d.k]; else sp[d.k] = v;
    } catch (ex) { this.fieldErr[id] = ex.key === "au_e_range" ? this.t("au_e_range", { min: f.min, max: f.max, u: f.unit || "" }) : this.t(ex.key || "err_int", { v: ex.v }); this.render(); return; }
    this.changed();
  }
  // ---- JSON advanced tab: live validation with the exact key
  rawCheck(file, text) {
    let v; const s = (text || "").trim();
    try { v = JSON.parse(s); } catch (e) { return [issue("", "err_json", { v: `${e.message}${parseErrLine(s, e.message)}` })]; }
    if (!isObj(v)) return [issue("", "g_e_obj")];
    if (file === "alerts") return allAlertIssues(v).map((x) => ({ ...x, path: x.where === "alerts" ? x.path : `${x.where.replace(":", " ")} → ${x.path}` }));
    const out = [];
    for (const k of Object.keys(v)) if (!TRACKER_TOP_KEYS.includes(k) && !k.startsWith("_") && k !== "comment") out.push(issue(k, "g_e_unknown", { k, list: TRACKER_TOP_KEYS.join(", ") }));
    if (v.cameras !== undefined && !Array.isArray(v.cameras)) out.push(issue("cameras", "g_e_list"));
    if (isObj(v.zone_alerts) && v.zone_alerts.calibration !== undefined) out.push(...calibrationIssues(v.zone_alerts.calibration).map((x) => ({ ...x, path: `zone_alerts.calibration.${x.path}` })));
    return out;
  }
  rawHtml(file, text) {
    const list = this.rawCheck(file, text);
    return `${list.length ? this.issueHtml(list) : ""}${list.some((x) => !x.v.w) ? "" : `<div class="msg">✓ ${esc(this.t("raw_ok"))}</div>`}`;
  }
  rawKeys(file) {
    const keys = file === "alerts" ? ALERTS_TOP_KEYS : TRACKER_TOP_KEYS;
    return `<details class="guide" data-adv="g:raw-${file}" ${this.advOpen[`g:raw-${file}`] ? "open" : ""}><summary>${esc(`${file}.json — ${this.t("rk_help")}`)}</summary>
      <table class="stack keys"><tbody>${keys.map((k) => `<tr><td><code class="key">${esc(k)}</code></td><td class="hint">${esc(this.t(`rk_${file}_${k}`))}</td></tr>`).join("")}</tbody></table></details>`;
  }
  pathText(x) {   // "steps[2].seconds" -> "step 2 → seconds: "
    if (!x.path) return "";
    const p = x.step ? x.path.replace(/^steps\[\d+\]\.?/, "") : x.path;
    return `${x.step ? this.t("st_n", { i: x.step }) : ""}${x.step && p ? " → " : ""}${p}: `;
  }
  whereText(w) {
    const [k, ...r] = String(w).split(":"); const n = r.join(":");
    return k === "alert" ? `${this.t("alert")} ${n}` : k === "speaker" ? `${this.t("al_speakers_title")} ${n}` : k === "alert_defaults" ? this.t("al_defaults") : k === "zcal" ? this.t("calibration") : "alerts.json";
  }
  guideErrors() {   // new problems only (those already in the saved file never block an unrelated edit)
    const sig = (x) => JSON.stringify([x.where, x.path, x.key, x.v]);
    const old = new Set(allAlertIssues(this.cur && this.cur.alerts).map(sig)); const out = [];
    for (const x of allAlertIssues(this.work.alerts)) if (!(x.v && x.v.w) && !old.has(sig(x))) out.push({ where: this.whereText(x.where), text: `${this.pathText(x)}${this.t(x.key, x.v)}` });
    const zc = (o) => (((o || {}).zone_alerts || {}).calibration);
    const oc = new Set(calibrationIssues(zc(this.cur && this.cur.tracker) || {}).map((x) => JSON.stringify(x)));
    if (zc(this.work.tracker) !== undefined) for (const x of calibrationIssues(zc(this.work.tracker))) if (!oc.has(JSON.stringify(x))) out.push({ where: this.whereText("zcal"), text: `${x.path}: ${this.t(x.key, x.v)}` });
    return out;
  }

  // ------------------------------------------------------------------ Alerts tab UX (au_*): list, sentence, where/when editors
  alertEff(n, k) { const al = this.alertObj(n) || {}; const d = (this.work.alerts || {}).alert_defaults || {}; return k in al ? al[k] : d[k]; }
  alertSentence(n) {
    const T = (k, v) => this.t(k, v); const al = this.alertObj(n) || {}; const d = (this.work.alerts || {}).alert_defaults || {};
    const spk = Array.isArray(this.alertEff(n, "speakers")) ? this.alertEff(n, "speakers") : [];
    const sch = this.alertEff(n, "schedule"); const rows = schedRows(sch);
    const when = rows.length ? T("au_s_only", { w: rows.map((r) => (r.raw !== undefined ? r.raw : T("au_range", { a: r.from, b: r.to }))).join(", ") }) : T("au_s_always");
    const notify = al.notify === null ? false : !!(al.notify || d.notify); const clip = al.clip === null ? false : !!(al.clip || d.clip);
    const cool = this.alertEff(n, "cooldown_s");
    const parts = [spk.length ? T("au_s_sound", { s: spk.join(", ") }) : T("au_s_nosound"), when, notify ? T("au_s_msg") : T("au_s_nomsg"), clip ? T("au_s_clip") : T("au_s_noclip")];
    if (typeof cool === "number") parts.push(T("au_s_cool", { s: cool }));
    const last = parts.pop();
    return `${parts.join(", ")}${T("au_and")}${last}.`.replace(/^./, (c) => c.toUpperCase());
  }
  alertZones(n) { return (this.za().zones || []).filter((z) => (z.alert || z.name) === n).map((z) => z.name); }
  rAlertList() {
    const T = (k, v) => this.t(k, v); const names = Object.keys((this.work.alerts || {}).alerts || {});
    if (!names.length) return `<div class="card empty">${esc(T("au_empty"))}</div>`;
    return `<ul class="aulist" id="au-list" role="list" aria-label="${esc(T("au_list_aria"))}">${names.map((n) => { const on = n === this.sel.alert;
      return `<li><button class="card pick ${on ? "on" : ""}" ${on ? 'aria-current="true"' : ""} data-a="alert-pick" data-n="${esc(n)}"><b class="auname">${esc(n)}</b><span class="ausum">${esc(this.alertSentence(n))}</span></button></li>`; }).join("")}</ul>
      ${this.sel.alert ? "" : `<p class="hint">${esc(T("au_pick_hint"))}</p>`}`;
  }
  auNum(n, k, id) {   // a number field with unit, range and the inherited value; applies on change, back to inherited with one button
    const T = (k2, v) => this.t(k2, v); const isDef = n === AU_DEF; const al = this.alertObj(n) || {}; const own = k in al && al[k] !== null; const m = AU_NUM[k];
    const dd = ((this.work.alerts || {}).alert_defaults || {})[k]; const fromDef = !isDef && dd !== undefined && dd !== null; const eff = fromDef ? dd : AU_BUILTIN[k];
    const fid = `au-${this.sid(n)}-${k}`; const fe = this.fieldErr[fid];
    const btn = T(isDef ? "au_def_clear" : "au_inherit_btn");
    return `<div class="aufield"><label for="in-${fid}"><b>${esc(T(`au_${id}_label`))}</b> <small class="hint">(${esc(T("au_sec_unit"))})</small> <code class="key">${esc(k)}</code></label>
      <div class="row">${this.numInput({ id: `in-${fid}`, data: `data-c="anum" data-n="${esc(n)}" data-k="${esc(k)}"`, value: own ? al[k] : "", min: m.min, max: m.max, step: m.step, ph: T("au_num_inherit", { v: eff }), unit: m.unit, desc: `h-${fid}` })}
        <button data-a="au-inherit" data-n="${esc(n)}" data-k="${esc(k)}" ${own ? `title="${esc(btn)}"` : `disabled title="${esc(T(isDef ? "au_def_not_set" : "au_not_own"))}"`}>${esc(btn)}</button></div>
      <div class="hint" id="h-${fid}">${esc(T(`au_${id}_help`))} ${esc(T("au_num_range", { min: m.min, max: m.max, u: m.unit }))} ${esc(T(fromDef ? "au_num_inh_def" : "au_num_inh_builtin", { v: eff, u: m.unit }))}</div>${fe ? `<div class="err" role="alert">${esc(fe)}</div>` : ""}</div>`;
  }
  rAlertWhere(n) {
    const T = (k, v) => this.t(k, v); const isDef = n === AU_DEF; const al = this.alertObj(n) || {}; const a = this.work.alerts; const cfg = isObj(a.speakers) ? a.speakers : {};
    const own = "speakers" in al; const cur = Array.isArray(this.alertEff(n, "speakers")) ? this.alertEff(n, "speakers") : [];
    const known = Object.keys(cfg); const missing = cur.filter((c) => !known.includes(c)); const btn = T(isDef ? "au_def_clear" : "au_inherit_btn");
    const row = (c, ok) => { const id = `au-spk-${this.sid(n)}-${this.sid(c)}`; const sp = cfg[c];
      return `<label class="aucheck" for="${id}"><input type="checkbox" id="${id}" data-c="aspk" data-n="${esc(n)}" data-s="${esc(c)}" ${cur.includes(c) ? "checked" : ""}>
        <span class="auname">🔊 ${esc(c)}</span>${ok && isObj(sp) && sp.codec ? ` <small class="hint">${esc(sp.rate ? T("au_spk_fmt", { c: sp.codec, r: sp.rate }) : String(sp.codec))}</small>` : ""}
        ${ok ? "" : `<span class="info">ℹ ${esc(T("au_spk_missing"))}</span>`}</label>`; };
    const body = known.length || missing.length ? `<div class="auchecks" role="group" aria-label="${esc(T("au_sec_where"))}">${[...known, ...missing].map((c) => row(c, known.includes(c))).join("")}</div>`
      : `<div class="info">ℹ ${esc(T("au_spk_none"))}</div><button data-a="au-goto-spk">${esc(T("au_spk_goto"))}</button>`;
    const bad = alertIssues(al, cfg, n).filter((x) => x.path === "speakers" && x.key !== "al_e_speaker");
    return `<fieldset class="ausec"><legend>${esc(T("au_sec_where"))}</legend><p class="hint">${esc(T(isDef ? "au_def_where_help" : "au_where_help"))}</p>${own || isDef ? "" : (cur.length ? `<div class="info">ℹ ${esc(T("au_spk_inherited"))}</div>` : "")}${body}
      <div class="row"><button data-a="au-inherit" data-n="${esc(n)}" data-k="speakers" ${own ? `title="${esc(btn)}"` : `disabled title="${esc(T(isDef ? "au_def_not_set" : "au_not_own"))}"`}>${esc(btn)}</button></div>${bad.length ? this.issueHtml(bad) : ""}</fieldset>`;
  }
  rAlertWhen(n) {
    const T = (k, v) => this.t(k, v); const isDef = n === AU_DEF; const al = this.alertObj(n) || {}; let mode = schedMode(al); const sid = this.sid(n);
    if (isDef && mode === "inherit") mode = "always";
    const inhRows = schedRows(((this.work.alerts || {}).alert_defaults || {}).schedule);
    const inhTxt = inhRows.length ? inhRows.map((r) => (r.raw !== undefined ? r.raw : T("au_range", { a: r.from, b: r.to }))).join(", ") : T("au_when_none");
    const opt = (v, label) => `<label class="aucheck"><input type="radio" name="au-when-${sid}" value="${v}" data-c="asm" data-n="${esc(n)}" ${mode === v ? "checked" : ""}> <span>${esc(label)}</span></label>`;
    const rows = mode === "windows" ? schedRows(al.schedule) : [];
    const wins = rows.map((r, i) => {
      const fe = this.fieldErr[`au-win-${sid}-${i}`]; const label = r.raw !== undefined ? r.raw : T("au_range", { a: r.from, b: r.to });
      const del = `<button class="danger" data-a="au-win-del" data-n="${esc(n)}" data-i="${i}" aria-label="${esc(T("au_win_del_aria", { n: i + 1, w: label }))}">${esc(T("au_win_del"))}</button>`;
      if (r.raw !== undefined) return `<div class="auwin"><b>${esc(T("au_win_n", { n: i + 1 }))}: <span class="auname">${esc(r.raw)}</span></b><div class="info">ℹ ${esc(T("au_win_raw"))}</div>${del}</div>`;
      return `<div class="auwin" role="group" aria-label="${esc(T("au_win_n", { n: i + 1 }))}"><b>${esc(T("au_win_n", { n: i + 1 }))}</b>
        <div class="row"><label for="in-au-w-${sid}-${i}-f">${esc(T("au_win_from"))}</label><input type="time" id="in-au-w-${sid}-${i}-f" value="${esc(r.from)}" data-c="awf" data-n="${esc(n)}" data-i="${i}" data-f="from">
        <label for="in-au-w-${sid}-${i}-t">${esc(T("au_win_to"))}</label><input type="time" id="in-au-w-${sid}-${i}-t" value="${esc(r.to)}" data-c="awf" data-n="${esc(n)}" data-i="${i}" data-f="to">${del}</div>
        ${schedWraps(r) ? `<div class="info">ℹ ${esc(T("au_win_next"))}</div>` : ""}${r.from === r.to ? `<div class="info">ℹ ${esc(T("au_w_same"))}</div>` : ""}${fe ? `<div class="err" role="alert">${esc(fe)}</div>` : ""}</div>`; }).join("");
    return `<fieldset class="ausec"><legend>${esc(T("au_sec_when"))}</legend><p class="hint">${esc(T(isDef ? "au_def_when_help" : "au_when_help"))}</p>
      <div role="radiogroup" aria-label="${esc(T("au_when_aria"))}">${isDef ? opt("always", T("au_def_when_always")) : `${opt("inherit", T("au_when_inherit", { v: inhTxt }))}${opt("always", T("au_when_always"))}`}${opt("windows", T("au_when_windows"))}</div>
      ${mode === "windows" ? `${wins}<button data-a="au-win-add" data-n="${esc(n)}">＋ ${esc(T("au_win_add"))}</button>` : ""}
      ${this.auNum(n, "cooldown_s", "cool")}</fieldset>`;
  }
  rAlertEditor(n) {
    const T = (k, v) => this.t(k, v); const al = this.alertObj(n) || {}; const sid = this.sid(n);
    const zones = this.alertZones(n); const noteKey = "comment" in al && !("note" in al) ? "comment" : "note"; const noteVal = al[noteKey] === undefined ? "" : String(al[noteKey]);
    return `<section class="aued" id="au-editor" aria-labelledby="au-h-${sid}">
      <div class="row"><button class="linkish" data-a="au-list">${esc(T("au_list_back"))}</button></div>
      <h2 id="au-h-${sid}" class="auname">${esc(T("au_editing"))}: ${esc(n)}</h2>
      <div class="card ausumcard"><b>${esc(T("au_sum_title"))}</b><p class="ausum">${esc(this.alertSentence(n))}</p>
        <div class="hint">${esc(zones.length ? T("au_used_by", { l: zones.join(", ") }) : T("au_unused"))}</div></div>
      <fieldset class="ausec"><legend>${esc(T("au_sec_what"))}</legend><p class="hint">${esc(T("au_sound_help"))}</p>${this.rSteps(n)}</fieldset>
      ${this.rAlertWhere(n)}${this.rAlertWhen(n)}
      <fieldset class="ausec"><legend>${esc(T("au_sec_msg"))}</legend>${this.rObjForm("notify", `alert:${n}`)}</fieldset>
      <fieldset class="ausec"><legend>${esc(T("au_sec_clip"))}</legend>${this.rObjForm("clip", `alert:${n}`)}</fieldset>
      <details class="adv ausec" data-adv="auadv" ${this.advOpen.auadv ? "open" : ""}><summary>${esc(T("au_sec_adv"))}</summary><p class="hint">${esc(T("au_adv_help"))}</p>
        ${this.auNum(n, "max_seconds", "max")}${this.auNum(n, "lead_s", "lead")}${this.auNum(n, "tail_s", "tail")}
        <div class="aufield"><label for="in-au-note-${sid}"><b>${esc(T("au_note_label"))}</b> <code class="key">${noteKey}</code></label>
          <textarea id="in-au-note-${sid}" rows="2" data-c="anote" data-n="${esc(n)}" data-k="${noteKey}" aria-describedby="h-au-note-${sid} c-au-note-${sid}" placeholder="${esc(T("au_note_ph"))}">${esc(noteVal)}</textarea>
          <div class="hint" id="h-au-note-${sid}">${esc(T("au_note_help"))}</div><div class="hint" id="c-au-note-${sid}">${esc(T("au_note_count", { c: noteVal.length }))}</div></div>
        ${this.rNames(n)}</details>
      <details class="ausec" data-adv="autest" ${this.advOpen.autest ? "open" : ""}><summary>${esc(T("au_test_title"))}</summary><p class="hint">${esc(T("au_test_body"))}</p>
        <button data-a="tab" data-v="journal">${esc(T("au_test_btn"))}</button></details>
      <div class="row"><button class="danger" data-a="alert-del" data-n="${esc(n)}" aria-label="${esc(T("au_del_aria", { n }))}">${esc(T("au_del"))}</button></div></section>`;
  }
  alertUxClick(a, d) {
    const al = this.alertObj(d.n, true); const T = (k, v) => this.t(k, v);
    if (a === "au-list") { const l = this.q("#au-list"); if (l && typeof l.scrollIntoView === "function") l.scrollIntoView({ block: "start" }); return true; }
    if (a === "au-goto-spk") { this.advOpen.spk = true; this.render(); return true; }
    if (a === "au-play") { this.auPlay(d); return true; }
    if (a === "au-tts-try") { this.ttsTryClick(d); return true; }
    if (!al) return a.startsWith("au-");
    if (a === "au-inherit") { if (["speakers", "cooldown_s", "max_seconds", "lead_s", "tail_s"].includes(d.k)) { delete al[d.k]; delete this.fieldErr[`au-${this.sid(d.n)}-${d.k}`]; this.changed(); } return true; }
    if (a === "au-win-add") { al.schedule = [...(Array.isArray(al.schedule) ? al.schedule : []), "08:00-22:00"]; this.changed(); return true; }
    if (a === "au-win-del") { const l = (Array.isArray(al.schedule) ? al.schedule : []).filter((_, i) => i !== Number(d.i)); al.schedule = l; this.changed(); return true; }
    return a.startsWith("au-");
  }
  alertUxChange(d, el) {
    if (!["aspk", "asm", "awf", "anum", "anote", "aprevsim"].includes(d.c)) return false;
    if (d.c === "aprevsim") { this.prevSim = !!el.checked; this.render(); return true; }
    const al = this.alertObj(d.n, true); if (!al) return true; const T = (k, v) => this.t(k, v); const a = this.work.alerts;
    if (d.c === "aspk") {
      const cfg = isObj(a.speakers) ? Object.keys(a.speakers) : []; const cur = Array.isArray(this.alertEff(d.n, "speakers")) ? this.alertEff(d.n, "speakers") : [];
      const all = [...new Set([...cfg, ...cur])]; al.speakers = all.filter((c) => (c === d.s ? el.checked : cur.includes(c)));
    } else if (d.c === "asm") {
      if (el.value === "inherit" || (d.n === AU_DEF && el.value === "always")) delete al.schedule; else if (el.value === "always") al.schedule = [];
      else { const inh = ((a.alert_defaults || {}).schedule); al.schedule = Array.isArray(al.schedule) && al.schedule.length ? al.schedule : d.n !== AU_DEF && Array.isArray(inh) && inh.length ? clone(inh) : ["08:00-22:00"]; }
    } else if (d.c === "awf") {
      const rows = schedRows(al.schedule); const r = rows[Number(d.i)]; const id = `au-win-${this.sid(d.n)}-${d.i}`; delete this.fieldErr[id];
      if (!r || r.raw !== undefined) return true;
      if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(el.value || "")) { this.fieldErr[id] = T("au_e_time"); this.render(); return true; }
      r[d.f] = el.value; al.schedule = schedSerialize(rows);
    } else if (d.c === "anum") {
      const id = `au-${this.sid(d.n)}-${d.k}`; delete this.fieldErr[id]; const m = AU_NUM[d.k];
      try { const v = parseInput("number", el.value); if (v === null) delete al[d.k]; else if (v < 0) throw err("g_e_nonneg", d.k); else if (m && (v < m.min || v > m.max)) throw err("au_e_range", d.k); else al[d.k] = v; }
      catch (ex) { this.fieldErr[id] = ex.key === "au_e_range" ? T("au_e_range", { min: m.min, max: m.max, u: m.unit }) : this.t(ex.key || "err_num", { v: ex.v, f: d.k }); this.render(); return true; }
    } else if (d.c === "anote") { const v = (el.value || "").trim(); if (v) al[d.k] = v; else delete al[d.k]; }
    this.changed(); return true;
  }
  rDefaultsEd() {   // "Values for all alerts": the same guided editors as an alert, writing alert_defaults
    const T = (k, v) => this.t(k, v); const n = AU_DEF;
    return `<p class="hint">${esc(T("alert_layers"))} ${esc(T("au_def_intro"))}</p>${this.rAlertWhere(n)}${this.rAlertWhen(n)}
      <fieldset class="ausec"><legend>${esc(T("au_def_audio"))}</legend>${this.auNum(n, "max_seconds", "max")}${this.auNum(n, "lead_s", "lead")}${this.auNum(n, "tail_s", "tail")}</fieldset>
      ${this.rObjForm("notify", "adefaults")}${this.rObjForm("clip", "adefaults")}`;
  }

  r_alerts() {
    const T = (k, v) => this.t(k, v);
    const a = this.work.alerts;
    const add = `<div class="row"><label for="alert-new">${esc(T("au_new_label"))}</label><input type="text" data-free="alert-name" id="alert-new" autocomplete="off" autocapitalize="none" spellcheck="false" aria-describedby="h-alert-new" placeholder="${esc(T("au_new_ph"))}"><button data-a="alert-add">＋ ${esc(T("alert_add"))}</button></div><div class="hint" id="h-alert-new">${esc(T("au_new_help"))}</div>`;
    const aform = this.sel.alert && (a.alerts || {})[this.sel.alert] ? this.rAlertEditor(this.sel.alert) : "";
    const dform = `<details data-adv="adef" ${this.advOpen.adef ? "open" : ""}><summary>${esc(T("al_defaults"))} <code class="key">alert_defaults</code></summary>${this.rDefaultsEd()}</details>`;
    return `<section class="au" aria-label="${esc(T("tab_alerts"))}"><p class="hint">${esc(T("au_intro"))}</p>${this.rAlertList()}${add}${aform}
      <label class="block aucheck"><input type="checkbox" ${a.silent_notify !== false ? "checked" : ""} data-c="snotify"> <span>${esc(T("al_silent_notify"))}</span></label>${dform}${this.rSpeakers()}</section>`;
  }

  r_raw() {
    const tj = JSON.stringify(this.work.tracker, null, 2), aj = JSON.stringify(this.work.alerts, null, 2);
    return `<p class="hint">${esc(this.t("raw_help"))}</p><p class="hint">${esc(this.t("raw_guide_help"))}</p>
      <h3>${esc(this.t("raw_guide_title"))}</h3>${this.rawKeys("tracker")}${this.rawKeys("alerts")}
      <div class="raw"><div><h3>tracker.json</h3><textarea id="raw-tracker" data-raw="tracker" aria-label="tracker.json" rows="30">${esc(tj)}</textarea>
        <div class="gval" id="rv-tracker" role="status" aria-live="polite">${this.rawHtml("tracker", tj)}</div></div>
      <div><h3>alerts.json</h3><textarea id="raw-alerts" data-raw="alerts" aria-label="alerts.json" rows="30">${esc(aj)}</textarea>
        <div class="gval" id="rv-alerts" role="status" aria-live="polite">${this.rawHtml("alerts", aj)}</div></div></div>
      <button data-a="raw-apply">${esc(this.t("raw_apply"))}</button>`;
  }

  r_backups() {
    const T = (k, v) => this.t(k, v);
    const b = this.cur.backups || [];
    const rows = b.map((x) => {
      const o = typeof x === "string" ? { name: x } : x; const bi = backupInfo(o.name);
      const when = bi.date ? fmtDate(this.lang, bi.date) : (o.ts || o.time || "");
      const file = bi.file === "tracker" ? T("bk_tracker") : bi.file === "alerts" ? T("bk_alerts") : (o.files ? show(o.files) : "");
      const origin = bi.origin === "panel" ? T("bk_panel") : (bi.origin || o.reason || "").replace(/-/g, " ");
      return `<tr><td data-h="${esc(T("bk_when"))}"><b>${esc(when)}</b></td><td data-h="${esc(T("bk_file"))}">${esc(file)}</td><td data-h="${esc(T("bk_origin"))}">${esc(origin)}<div><code class="key">${esc(o.name)}</code></div></td>
        <td><button data-a="restore" data-n="${esc(o.name)}" ${this.cur.allow_write === false ? "disabled" : ""}>${esc(T("restore"))}</button></td></tr>`;
    }).join("");
    return `<p class="hint">${esc(T("bk_help"))}</p>${rows ? `<table class="stack"><thead><tr><th>${esc(T("bk_when"))}</th><th>${esc(T("bk_file"))}</th><th>${esc(T("bk_origin"))}</th><th></th></tr></thead><tbody>${rows}</tbody></table>` : `<div class="card empty">${esc(T("bk_empty"))}</div>`}`;
  }

  // ================================================================================================ History tab
  hInit() {
    if (this.h) return this.h;
    let f = null;
    try { f = JSON.parse((globalThis.sessionStorage && globalThis.sessionStorage.getItem("ptz_tracker_hist_f")) || "null"); } catch (e) { f = null; }
    let blur = false;
    try { blur = (globalThis.localStorage && globalThis.localStorage.getItem("ptz_tracker_blur")) === "1"; } catch (e) { blur = false; }
    this.h = { rows: new Map(), list: [], status: "idle", error: "", errKind: "", more: false, pages: 0, cursor: null,
      newest: null, polledAt: 0, pollErr: false, busy: false, pending: new Set(), shown: new Set(), hl: new Set(), announce: "",
      sel: null, pushed: false, media: {}, exportStates: {}, playing: null, eventClip: null, photoErr: {}, slow: false,
      f: { range: "7d", camera: "", alert: "", person: "", unknownOnly: false, showSkipped: false, dateFrom: "", dateTo: "", ...(isObj(f) ? f : {}) },
      blur, fOpen: null };
    return this.h;
  }
  hSaveF() { try { globalThis.sessionStorage && globalThis.sessionStorage.setItem("ptz_tracker_hist_f", JSON.stringify(this.h.f)); } catch (e) { /* best effort */ } }
  hNow() { return Date.now(); }
  hCtx() { return { now: this.hNow() / 1000, alerts: this.cur && this.cur.alerts, exportStates: this.h.exportStates }; }
  hRebuild() { this.h.list = buildIncidents([...this.h.rows.values()], this.hCtx()); }
  hAddRows(items) {
    let added = 0;
    for (const r of items || []) { if (!r || !H_EVENTS.has(r.event)) continue; const id = hRowId(r); if (!this.h.rows.has(id)) { this.h.rows.set(id, r); added++; }
      const t = num(r.ts); if (t !== null && (this.h.newest === null || t > this.h.newest)) this.h.newest = t; }
    return added;
  }
  hVisible() {
    const h = this.h; const rg = hRange(h.f, this.hNow());
    return filterIncidents(h.list, { ...h.f, from: rg.from, to: rg.to }).filter((i) => !h.pending.has(i.key));
  }
  async hJournal(args) {
    const r = await this.ws("journal", { kind: "alerts", ...args }, 20000);
    if (!r || r.ok === false || !Array.isArray(r.items)) {
      const e = new Error(((r && r.errors) || []).join("; ") || "no answer"); e.unavailable = !!(r && r.unavailable); throw e;
    }
    return r.items;
  }
  hErrKind(e) {
    const code = e && (e.code || (e.error && e.error.code));
    if (code === "unauthorized" || /unauthori[sz]ed|admin/i.test(String(e && e.message))) return "admin";
    if (e && e.unavailable) return "unavailable";
    return "error";
  }
  // first page (or a reload after a server-side filter change): since = range start, until = range end
  async hLoad() {
    const h = this.hInit(); if (h.busy) return;
    h.busy = true; h.status = "loading"; h.error = ""; h.rows = new Map(); h.list = []; h.pending = new Set(); h.newest = null;
    h.cursor = null; h.more = false; h.pages = 0; h.slow = false; h.seq = (h.seq || 0) + 1; const seq = h.seq;
    setTimeout(() => { if (h.seq === seq && h.status === "loading") { h.slow = true; this.hView(); } }, 5000);
    this.hView();
    try {
      await this.hPage();
      h.status = "ready"; h.polledAt = this.hNow(); h.pollErr = false;
      for (const i of h.list) h.shown.add(i.key);
      await this.hAutoPages();
    } catch (e) { h.status = "error"; h.error = e.message || String(e); h.errKind = this.hErrKind(e); }
    finally { h.busy = false; }
    this.hView(); this.hStates();
  }
  async hPage() {
    const h = this.h; const rg = hRange(h.f, this.hNow());
    const args = { limit: H_PAGE_ROWS, since: Math.floor(rg.from) };
    const until = h.cursor !== null ? h.cursor : rg.to;
    if (until !== null && until !== undefined) args.until = until;
    if (h.f.camera) args.camera = h.f.camera;
    const items = await this.hJournal(args);
    this.hAddRows(items); h.pages++;
    const dated = items.map((r) => num(r.ts)).filter((x) => x !== null);
    h.more = items.length >= H_PAGE_ROWS && dated.length > 0;
    if (dated.length) h.cursor = Math.min(...dated) - 0.001;
    this.hRebuild();
  }
  // client-side filters on a page can leave few results although older rows match: fetch up to 5 more pages
  async hAutoPages() {
    const h = this.h; let n = 0;
    while (h.more && n < H_AUTO_PAGES && this.hVisible().length < H_MIN_RESULTS) {
      h.searching = true; this.hView(); await this.hPage(); n++;
    }
    h.searching = false;
  }
  async hMoreClick() {
    const h = this.h; if (h.busy || !h.more) return;
    h.busy = true; h.searching = true; this.hView();
    try { const before = this.hVisible().length; await this.hPage(); for (const i of h.list) h.shown.add(i.key);
      if (this.hVisible().length - before < H_MIN_RESULTS) await this.hAutoPages(); }
    catch (e) { h.pollErr = true; } finally { h.busy = false; h.searching = false; }
    this.hView(); this.hStates();
  }
  hAtTop() {
    const l = this.q("#hlist");
    if (this.h.sel) return false;
    if (!l || typeof l.getBoundingClientRect !== "function") return this.h.atTopStub !== undefined ? this.h.atTopStub : true;
    return l.getBoundingClientRect().top >= -80;
  }
  // every 10 s while the tab is shown and the page visible: newer rows only (since = newest seen)
  async hPoll() {
    const h = this.h; if (!h || h.busy || h.status !== "ready" || this.tab !== "history") return;
    if (typeof document !== "undefined" && document.visibilityState && document.visibilityState !== "visible") return;
    h.busy = true;
    try {
      const args = { limit: H_POLL_ROWS };
      const recentPending = h.list.filter((i) => ["pending", "checking", "processing"].includes(i.clip.state) || i.notify === "pending").map((i) => i.ts);
      const base = h.newest !== null ? h.newest - 1 : this.hNow() / 1000 - 600;
      args.since = Math.floor(Math.min(base, ...recentPending.map((t) => t - 5)));
      if (h.f.camera) args.camera = h.f.camera;
      const items = await this.hJournal(args);
      const known = new Set(h.list.map((i) => i.key));
      this.hAddRows(items); this.hRebuild(); h.polledAt = this.hNow(); h.pollErr = false;
      const fresh = h.list.filter((i) => !known.has(i.key) && !h.shown.has(i.key));
      const rg = hRange(h.f, this.hNow());
      const vis = filterIncidents(fresh, { ...h.f, from: rg.from, to: rg.to });
      if (vis.length) {
        if (this.hAtTop() && !h.pending.size) {
          for (const i of vis) { h.shown.add(i.key); h.hl.add(i.key); }
          const i = vis[0]; h.announce = this.t("h_new_aria", { who: this.hWho(i), place: this.hPlace(i) });
          setTimeout(() => { for (const x of vis) h.hl.delete(x.key); this.hView(); }, 3000);
        } else for (const i of vis) h.pending.add(i.key);
      }
      for (const i of fresh) if (!vis.includes(i)) h.shown.add(i.key);
    } catch (e) { h.pollErr = true; }
    finally { h.busy = false; }
    this.hView(); this.hStates();
  }
  hShowNew() {
    const h = this.h; for (const k of h.pending) { h.shown.add(k); h.hl.add(k); } h.pending = new Set();
    this.hClose(true); this.hView();
    const l = this.q("#hlist"); if (l && typeof l.scrollIntoView === "function") l.scrollIntoView({ block: "start" });
  }
  // real export states (Frigate) for incidents whose clip was requested and is not known to be final
  async hStates() {
    const h = this.h; if (!h || h.statesBusy) return;
    const items = this.hVisible().slice(0, 60).filter((i) => i.clip.export_id && !["ready", "expired"].includes(h.exportStates[i.clip.export_id]))
      .map((i) => ({ key: i.key, export_id: i.clip.export_id }));
    if (!items.length) return;
    h.statesBusy = true;
    try {
      const r = await this.ws("media", { items, want: ["state"] }, 20000);
      h.frigate = r && r.frigate;
      for (const it of items) { const st = r && r.items && r.items[it.key] && r.items[it.key].export_state; if (st) h.exportStates[it.export_id] = st; }
      this.hRebuild(); this.hView();
    } catch (e) { /* the next poll retries */ } finally { h.statesBusy = false; }
  }
  // signed links (5 min). `want` = what to sign; the list only asks for thumbnails of the cards on screen
  hLink(key, kind) {
    const m = this.h.media[key]; if (!m || !m[kind]) return null;
    return this.hNow() < m.exp - H_SIGN_MARGIN_MS ? m[kind] : null;
  }
  async hSign(incs, want) {
    const h = this.h;
    const items = incs.filter((i) => i && !i.test).map((i) => ({ key: i.key, event_id: i.obj_id || undefined, export_id: i.clip.export_id || undefined,
      camera: i.camera, ts: i.ts }));
    if (!items.length) return;
    const r = await this.ws("media", { items, want }, 20000);
    h.frigate = r && r.frigate;
    const exp = this.hNow() + ((r && r.ttl) || 300) * 1000;
    for (const it of items) {
      const links = (r && r.items && r.items[it.key]) || {};
      const prev = h.media[it.key] && h.media[it.key].exp > this.hNow() + H_SIGN_MARGIN_MS ? h.media[it.key] : { exp };
      h.media[it.key] = { ...prev, ...links, exp: Math.min(prev.exp, exp) };
      if (links.export_state && it.export_id) h.exportStates[it.export_id] = links.export_state;
    }
  }
  async hThumbs(keys) {
    const h = this.h; const incs = keys.map((k) => h.list.find((i) => i.key === k)).filter((i) => i && !this.hLink(i.key, "thumb"));
    if (!incs.length) return;
    try { await this.hSign(incs, ["thumb"]); } catch (e) { return; }
    for (const i of incs) this.hSetImg(i.key);
  }
  hSetImg(key) {
    const link = this.hLink(key, "thumb"); if (!link || !this.shadowRoot.querySelectorAll) return;
    for (const img of this.shadowRoot.querySelectorAll("img[data-hthumb]")) if (img.dataset.hthumb === key && img.getAttribute("src") !== link) img.setAttribute("src", link);
  }
  // lazy thumbnails: sign + load only cards near the viewport (300 px margin)
  hObserve() {
    if (typeof IntersectionObserver === "undefined" || !this.shadowRoot.querySelectorAll) return;
    if (!this._hio) {
      this._hio = new IntersectionObserver((entries) => {
        for (const en of entries) if (en.isIntersecting) { this._hq = this._hq || new Set(); this._hq.add(en.target.dataset.hthumb); this._hio.unobserve(en.target); }
        clearTimeout(this._hqT);
        this._hqT = setTimeout(() => { const ks = [...(this._hq || [])]; this._hq = new Set(); if (ks.length) this.hThumbs(ks); }, 60);
      }, { rootMargin: "300px" });
    }
    for (const img of this.shadowRoot.querySelectorAll("img[data-hthumb]")) if (!img.getAttribute("src")) this._hio.observe(img);
  }
  // Frigate exports keep the camera codec (often H.265/HEVC): a browser without an HEVC decoder plays only the audio
  // (videoWidth 0) or fails. Say so and offer the download instead of showing a black box.
  onVideoMeta(e) {
    const v = e.target; if (!v || v.tagName !== "VIDEO" || !this.h) return;
    if (e.type === "loadedmetadata" && v.videoWidth > 0) return;
    const slot = v.parentElement; if (!slot || slot.querySelector(".hcodec")) return;
    const p = document.createElement("p"); p.className = "warn hcodec"; p.textContent = this.t("h_codec");
    slot.appendChild(p);
  }
  onMediaError(e) {
    const el = e.target; if (el && el.tagName === "VIDEO") { this.onVideoMeta(e); return; }
    if (!el || !el.dataset || !this.h) return;
    const key = el.dataset.hthumb || el.dataset.hphoto; if (!key) return;
    const kind = el.dataset.hthumb ? "thumb" : "snapshot";
    const m = this.h.media[key];
    if (m && !m[`retried_${kind}`] && this.hNow() > m.exp - 2 * H_SIGN_MARGIN_MS) {   // probably an expired signature: re-sign once
      m[`retried_${kind}`] = true; m.exp = 0;
      const inc = this.h.list.find((i) => i.key === key);
      if (inc) this.hSign([inc], [kind]).then(() => { const l = this.hLink(key, kind); if (l) el.setAttribute("src", l); }).catch(() => {});
      return;
    }
    this.h.photoErr[`${kind}:${key}`] = true;
    const ph = document.createElement("span"); ph.className = "ph"; ph.textContent = this.t("h_no_photo");
    if (kind === "snapshot") ph.textContent += ` · ${this.t("h_photo_gone")}`;
    el.replaceWith(ph);
  }
  async hOpen(key, push = true) {
    const h = this.h; const inc = h.list.find((i) => i.key === key); if (!inc) return;
    this.hStopVideo(); h.sel = key; h.playing = null; h.eventClip = null;
    if (push && !h.pushed && typeof history !== "undefined" && history.pushState) {
      try { history.pushState({ ...(history.state || {}), ptzHist: key }, ""); h.pushed = true; } catch (e) { h.pushed = false; }
    }
    this.hView(); this.hFocusDetail();
    try {
      const want = ["snapshot", "snapshot_dl", "state"]; if (inc.clip.export_id) want.push("export_dl");
      await this.hSign([inc], want); this.hRebuild();
    } catch (e) { /* placeholder stays */ }
    if (h.sel === key) this.hView();
  }
  hFocusDetail() {   // phones: the detail replaces the list; bring its top (back button) into view
    const det = this.q("#hdet");
    if (det && typeof det.scrollIntoView === "function" && typeof window !== "undefined" && window.innerWidth <= 700) det.scrollIntoView({ block: "start" });
  }
  hClose(fromPop = false) {
    const h = this.h; if (!h || !h.sel) return;
    const key = h.sel; this.hStopVideo(); h.sel = null; h.playing = null; h.eventClip = null;
    if (h.pushed) { h.pushed = false; if (!fromPop && typeof history !== "undefined" && history.back) { this._hIgnorePop = true; history.back(); } }
    this.hView();
    if (this.shadowRoot.querySelectorAll) {   // focus goes back to the card that opened the detail
      for (const c of this.shadowRoot.querySelectorAll('[data-a="h-open"]')) if (c.dataset.k === key && typeof c.focus === "function") { c.focus(); break; }
    }
  }
  hStep(delta) {
    const vis = this.hVisible(); const i = vis.findIndex((x) => x.key === this.h.sel);
    const n = vis[i + delta]; if (n) this.hOpen(n.key, false);
  }
  async hPlay(kind) {
    const h = this.h; const inc = h.list.find((i) => i.key === h.sel); if (!inc) return;
    try { await this.hSign([inc], [kind === "event" ? "event_clip" : "export", "state"]); } catch (e) { return; }
    if (kind === "event") h.eventClip = inc.key; else h.playing = inc.key;
    this.hRebuild(); this.hView();
    const pl = this.q("#hplayer"); if (pl && typeof pl.scrollIntoView === "function") pl.scrollIntoView({ block: "nearest" });
  }
  hStopVideo() {
    const v = this.shadowRoot.querySelector && this.shadowRoot.querySelector("#hplayer video");
    if (v && typeof v.pause === "function") { try { v.pause(); v.removeAttribute("src"); v.load(); } catch (e) { /* ignore */ } }
  }
  // partial update of the History tab (never the global render: an open video and loaded photos survive polls)
  hView() {
    if (this.tab !== "history") return;
    const root = this.q("#hist");
    if (!root || typeof root.getBoundingClientRect !== "function") { this.render(); return; }
    const vis = this.hVisible();
    const set = (sel, html) => { const el = this.q(sel); if (el && el._h !== html) { el.innerHTML = html; el._h = html; } };
    root.className = `hist${this.h.sel ? " open" : ""}`;
    set("#hhead", this.hHead()); set("#hfilt", this.hFilters()); set("#hbanner", this.hBanner());
    set("#hlist", this.hList(vis));
    const det = this.q("#hdet");
    const info = this.hDetailInfo(vis); const pl = this.hPlayer();
    const slot = this.q("#hplayer");
    if (det && (!slot || det._info !== info.key)) {
      this.hStopVideo(); det.innerHTML = info.html.replace("<!--player-->", `<div id="hplayer" data-k="${esc(pl.k)}">${pl.html}</div>`); det._info = info.key;
    } else if (det) {
      set("#hdetbody", info.body); set("#hdetbody2", info.body2);
      if (slot.dataset.k !== pl.k) { this.hStopVideo(); slot.innerHTML = pl.html; slot.dataset.k = pl.k; }
    }
    const live = this.q("#hlive"); if (live && this.h.announce) { live.textContent = this.h.announce; this.h.announce = ""; }
    this.hObserve();
    for (const i of vis) if (this.hLink(i.key, "thumb")) this.hSetImg(i.key);
  }

  // ---------------------------------------------------------------- History rendering (strings)
  hWho(i) {
    const T = (k, v) => this.t(k, v); const id = i.identity;
    if (id.kind === "known") return capName(id.name);
    if (id.kind === "candidate" || id.kind === "later") return T("h_cand", { name: capName(id.name) });
    if (id.kind === "unknown") return T("h_unknown");
    return this.L(i.label);
  }
  hPlace(i) { return humanName(i.zone || i.camera); }
  hWhat(i) { return `${capName(this.L(i.label || "?"))} · ${this.hPlace(i)}`; }
  hChip(i) {
    const T = (k, v) => this.t(k, v); const id = i.identity;
    if (id.kind === "na") return "";
    if (id.kind === "known") { const c = confWord(id.score);
      return `<span class="hchip k-known"><span aria-hidden="true">✓</span> ${esc(c ? T("h_known", { name: capName(id.name), c: T(`c_${c}`) }) : T("h_known_nc", { name: capName(id.name) }))}</span>`; }
    if (id.kind === "candidate") return `<span class="hchip k-cand"><span aria-hidden="true">?</span> ${esc(T("h_cand", { name: capName(id.name) }))}</span>`;
    if (id.kind === "later") return `<span class="hchip k-cand"><span aria-hidden="true">?</span> ${esc(T("h_later", { name: capName(id.name) }))}</span>`;
    return `<span class="hchip k-unknown"><span aria-hidden="true">⚠</span> ${esc(T("h_unknown"))}</span>`;
  }
  hIdLong(i) {
    const T = (k, v) => this.t(k, v); const id = i.identity;
    if (id.kind === "known") { const c = confWord(id.score);
      return c ? T("h_known_long", { name: capName(id.name), c: T(`c_${c}`), p: pct(id.score) }) : T("h_known_long_nc", { name: capName(id.name) }); }
    if (id.kind === "candidate") return id.score !== null ? T("h_cand_long", { name: capName(id.name), p: pct(id.score) }) : T("h_cand_long_np", { name: capName(id.name) });
    if (id.kind === "later") return T("h_later_long", { name: capName(id.name) });
    if (id.kind === "unknown") return T("h_unknown_long");
    return "";
  }
  hSound(i) {
    const T = (k, v) => this.t(k, v); const s = i.sound;
    if (s.played) return { icon: "🔔", text: s.played > 1 ? T("h_played_n", { n: s.played }) : T("h_played") };
    if (s.silenced) return { icon: "🔕", text: T("h_silenced") };
    return { icon: "⏸", text: T("h_skipped") };
  }
  hNotifyText(i) {
    return i.notify === "sent" ? `✓ ${this.t("h_notified")}` : i.notify === "failed" ? `⚠ ${this.t("h_notify_fail")}` : i.notify === "pending" ? `⏳ ${this.t("h_notify_pending")}` : "";
  }
  hClipText(i) {
    const T = (k, v) => this.t(k, v); const c = i.clip;
    const d = c.dur ? `0:${String(c.dur).padStart(2, "0")}` : "";
    switch (c.state) {
      case "ready": return { icon: "▶", text: d ? T("h_clip_ready", { d }) : T("h_clip_ready_nd"), cls: "ok" };
      case "pending": return { icon: "⏳", text: T("h_clip_pending"), cls: "wait" };
      case "processing": return { icon: "⏳", text: T("h_clip_processing"), cls: "wait" };
      case "checking": return { icon: "⏳", text: T("h_clip_checking"), cls: "wait" };
      case "failed": return { icon: "⚠", text: T("h_clip_failed"), cls: "bad" };
      case "lost": return { icon: "⚠", text: T("h_clip_lost"), cls: "bad" };
      case "expired": return { icon: "⌛", text: T("h_clip_expired"), cls: "off" };
      default: return { icon: "—", text: T("h_clip_none"), cls: "off" };
    }
  }
  hHead() {
    const T = (k, v) => this.t(k, v); const h = this.h;
    const ago = h.polledAt ? Math.max(0, Math.round((this.hNow() - h.polledAt) / 1000)) : null;
    const offline = typeof navigator !== "undefined" && navigator.onLine === false;
    return `<h2>${esc(T("h_title"))}</h2><span class="hint hsub">${esc(T("h_sub"))}</span><span class="grow"></span>
      ${h.pollErr ? `<span class="warn">${esc(T("h_poll_err"))} · <button class="linkish" data-a="h-refresh">${esc(T("retry"))}</button></span>` : ""}
      ${offline ? `<span class="warn">${esc(T("h_offline"))}</span>` : ""}
      ${ago !== null ? `<span class="hint">${esc(T("h_updated", { s: ago }))}</span>` : ""}
      <button class="icon" data-a="h-refresh" aria-label="${esc(T("h_refresh"))}" title="${esc(T("h_refresh"))}">⟳</button>`;
  }
  hFilters() {
    const T = (k, v) => this.t(k, v); const h = this.h; const f = h.f;
    const opt = (v, label, cur) => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(label)}</option>`;
    const cams = [...new Set([...this.cameras(), ...h.list.map((i) => i.camera).filter(Boolean)])].sort();
    const alerts = [...new Set([...Object.keys((this.cur && this.cur.alerts && this.cur.alerts.alerts) || {}), ...h.list.map((i) => i.alert).filter(Boolean)])].sort();
    const people = [...new Set(h.list.filter((i) => i.identity.kind === "known").map((i) => i.identity.name))].sort();
    const alertLabel = (a) => (alertInfo(this.cur && this.cur.alerts, a).title || humanName(a));
    const nf = hClientFilterCount(f);
    const vis = this.hVisible().length;
    const count = vis === 1 && !h.more ? T("h_count1") : T(h.more ? "h_count_more" : "h_count", { n: vis });
    const chips = [];
    if (f.camera) chips.push(["camera", `${T("h_camera")}: ${humanName(f.camera)}`]);
    if (f.alert) chips.push(["alert", `${T("h_alert")}: ${alertLabel(f.alert)}`]);
    if (f.person) chips.push(["person", `${T("h_person")}: ${f.person === "__unknown" ? T("h_unknowns") : capName(f.person)}`]);
    if (f.unknownOnly) chips.push(["unknownOnly", T("h_unknown_only")]);
    if (f.showSkipped) chips.push(["showSkipped", T("h_show_skipped")]);
    const open = h.fOpen !== null ? h.fOpen : !(typeof window !== "undefined" && window.innerWidth && window.innerWidth <= 700);
    return `<div class="row hrange"><label>${esc(T("h_range"))} <select data-hf="range">
        ${opt("today", T("h_r_today"), f.range)}${opt("yesterday", T("h_r_yesterday"), f.range)}${opt("7d", T("h_r_7d"), f.range)}${opt("30d", T("h_r_30d"), f.range)}${opt("custom", T("h_r_custom"), f.range)}</select></label>
      ${f.range === "custom" ? `<label>${esc(T("h_from"))} <input type="date" data-hf="dateFrom" value="${esc(f.dateFrom)}"></label><label>${esc(T("h_to"))} <input type="date" data-hf="dateTo" value="${esc(f.dateTo)}"></label>` : ""}
      <span class="grow"></span><span class="hcount" role="status">${esc(count)}</span></div>
      <details class="hfbox" data-hfopen="1" ${open ? "open" : ""}><summary>${esc(nf ? T("h_filters_n", { n: nf }) : T("h_filters"))}</summary><div class="filters">
      <label>${esc(T("h_camera"))} <select data-hf="camera">${opt("", T("h_all_cams"), f.camera)}${cams.map((c) => opt(c, humanName(c), f.camera)).join("")}</select></label>
      <label>${esc(T("h_alert"))} <select data-hf="alert">${opt("", T("h_all_alerts"), f.alert)}${alerts.map((a) => opt(a, alertLabel(a), f.alert)).join("")}</select></label>
      <label>${esc(T("h_person"))} <select data-hf="person">${opt("", T("h_all_people"), f.person)}${opt("__unknown", T("h_unknowns"), f.person)}${people.map((n) => opt(n, capName(n), f.person)).join("")}</select></label>
      <label class="chk"><input type="checkbox" data-hf="unknownOnly" ${f.unknownOnly ? "checked" : ""}> ${esc(T("h_unknown_only"))}</label>
      <label class="chk"><input type="checkbox" data-hf="showSkipped" ${f.showSkipped ? "checked" : ""}> ${esc(T("h_show_skipped"))}</label>
      <label class="chk" title="${esc(T("h_blur_help"))}"><input type="checkbox" data-hf="blur" ${h.blur ? "checked" : ""}> ${esc(T("h_blur"))}</label>
      ${nf ? `<button data-a="h-clear">${esc(T("h_clear"))}</button>` : ""}</div><p class="hint">${esc(T("h_blur_help"))}</p></details>
      ${chips.length ? `<div class="chips">${chips.map(([k, l]) => `<button class="chip" data-a="h-unf" data-f="${k}" aria-label="${esc(T("h_remove_filters"))}: ${esc(l)}">${esc(l)} ✕</button>`).join("")}</div>` : ""}`;
  }
  hBanner() {
    const n = this.h.pending.size; if (!n) return "";
    return `<button class="hnew" data-a="h-new">${esc(n === 1 ? this.t("h_new1") : this.t("h_new", { n }))}</button>`;
  }
  hThumb(i) {
    const T = (k, v) => this.t(k, v);
    if (i.test) return `<span class="ph">${esc(T("h_no_photo_test"))}</span>`;
    if (this.h.photoErr[`thumb:${i.key}`]) return `<span class="ph">${esc(T("h_no_photo"))}</span>`;
    const src = this.hLink(i.key, "thumb");
    const alt = this.h.blur ? T("h_tap_photo") : T("h_photo_alt", { what: this.hWhat(i), when: hTime(this.lang, i.ts) });
    return `<img data-hthumb="${esc(i.key)}" ${src ? `src="${esc(src)}"` : ""} alt="${esc(alt)}" decoding="async" width="320" height="180">`;
  }
  hCard(i) {
    const T = (k, v) => this.t(k, v); const h = this.h;
    const s = this.hSound(i); const c = this.hClipText(i); const nt = this.hNotifyText(i);
    const when = hWhen(this.lang, i.ts, this.hNow());
    const age = this.hNow() / 1000 - i.ts;
    const short = `${hTime(this.lang, i.ts)}${age < 60 ? ` · ${T("h_just_now")}` : age < 3600 ? ` · ${T("h_min_ago", { n: Math.floor(age / 60) })}` : ""}`;
    const aria = T("h_card_aria", { what: `${this.hWho(i)} · ${this.hPlace(i)}`, when, sound: s.text, clip: c.text });
    return `<button class="hcard${h.sel === i.key ? " on" : ""}${i.sounded ? "" : " dim"}${h.hl.has(i.key) ? " hl" : ""}" data-a="h-open" data-k="${esc(i.key)}" aria-label="${esc(aria)}" aria-current="${h.sel === i.key}">
      <span class="hthumb${h.blur ? " blur" : ""}">${this.hThumb(i)}${i.clip.state === "ready" && i.clip.dur ? `<span class="hdur">▶ 0:${String(i.clip.dur).padStart(2, "0")}</span>` : ""}${i.test ? `<span class="hdur">${esc(T("h_test"))}</span>` : ""}</span>
      <span class="hbody">${this.hChip(i)}<span class="hwhat">${esc(this.hWhat(i))}</span>
        <time datetime="${new Date(i.ts * 1000).toISOString()}" title="${esc(hAbs(this.lang, i.ts))}">${esc(short)}</time>
        <span class="hstat"><span aria-hidden="true">${s.icon}</span> ${esc(s.text)}${nt ? ` · ${esc(nt)}` : ""}</span>
        <span class="hclipst c-${c.cls}"><span aria-hidden="true">${c.icon}</span> ${esc(c.text)}</span></span></button>`;
  }
  hList(vis) {
    const T = (k, v) => this.t(k, v); const h = this.h;
    if (h.status === "loading" || h.status === "idle") {
      return `<div aria-busy="true"><p>${esc(T("h_loading"))}${h.slow ? ` ${esc(T("h_slow"))}` : ""}</p>${[1, 2, 3].map(() => `<div class="hcard skel" aria-hidden="true"><span class="hthumb"></span><span class="hbody"><span class="sk"></span><span class="sk"></span></span></div>`).join("")}</div>`;
    }
    if (h.status === "error") {
      if (h.errKind === "admin") return `<div class="card warnbox"><b>${esc(T("h_admin_t"))}</b><p>${esc(T("h_admin_b"))}</p></div>`;
      if (h.errKind === "unavailable") return `<div class="card warnbox"><b>${esc(T("h_unavail_t"))}</b><p>${esc(T("h_unavail_b"))}</p><button data-a="h-refresh">${esc(T("retry"))}</button></div>`;
      return `<div class="card badbox" role="alert"><b>${esc(T("h_err_t"))}</b><p>${esc(T("h_err_b"))}</p><button class="primary" data-a="h-refresh">${esc(T("retry"))}</button>
        <details><summary>${esc(T("h_err_detail"))}</summary><code>${esc(humanErr(this.lang, h.error))}</code></details></div>`;
    }
    const nf = hClientFilterCount(h.f) - (h.f.showSkipped ? 1 : 0);
    let body;
    if (!vis.length) {
      body = h.searching ? `<p aria-busy="true">${esc(T("h_searching"))}</p>` : nf
        ? `<div class="card empty"><b>${esc(T("h_empty_f_t"))}</b><p>${esc(T("h_empty_f_b"))}</p><button data-a="h-clear">${esc(T("h_remove_filters"))}</button> <button data-a="h-30">${esc(T("h_see_30"))}</button></div>`
        : `<div class="card empty"><b>${esc(T("h_empty_t"))}</b><p>${esc(T("h_empty_b"))}</p>${h.f.range !== "30d" ? `<button data-a="h-30">${esc(T("h_see_30"))}</button>` : ""}</div>`;
    } else {
      let day = ""; const parts = [];
      for (const i of vis) {
        const d = hDayLabel(this.lang, i.ts, this.hNow());
        if (d !== day) { day = d; parts.push(`<h3 class="hday">${esc(d)}</h3>`); }
        parts.push(this.hCard(i));
      }
      body = parts.join("");
    }
    const more = h.more ? `<button class="hmore" data-a="h-more" ${h.busy ? "disabled" : ""}>${esc(h.searching ? T("h_searching") : T("h_more"))}</button>`
      : vis.length ? `<p class="hint hend">${esc(T("h_no_more"))}</p>` : "";
    const fr = h.frigate === false ? `<p class="warn">${esc(T("h_no_frigate"))}</p>` : "";
    return `${fr}<div role="list" aria-label="${esc(T("h_list_aria"))}">${body}</div>${more}`;
  }
  hTimeline(i) {
    const T = (k, v) => this.t(k, v); const ev = [];
    if (i.detected) ev.push([i.detected, T("h_tl_detected")]);
    for (const r of i.rows) {
      const t = hRowTs(r); if (t === null) continue;
      switch (r.event) {
        case "alert_played": { const cs = (r.results || []).map((x) => humanName(x.camera)).filter(Boolean); ev.push([t, cs.length ? T("h_tl_played", { c: cs.join(", ") }) : T("h_tl_played_nc")]); break; }
        case "alert_silenced": ev.push([t, T("h_tl_silenced")]); break;
        case "alert_skipped": ev.push([t, T("h_tl_skipped")]); break;
        case "alert_notified": ev.push([t, r.http === 200 || r.http === 201 ? T("h_tl_notified") : T("h_tl_notify_fail")]); break;
        case "alert_clip_scheduled": ev.push([t, T("h_tl_sched")]); break;
        // rows written before the clip rows were dated carry no time of their own: shown without a time
        case "alert_clip": ev.push([num(r.ts), (r.http === 200 || r.http === 202) && r.export_id ? T("h_tl_clip_ok") : T("h_tl_clip_fail")]); break;
        default: break;
      }
    }
    if (i.clip.state === "ready") ev.push([null, T("h_clip_ready_nd")]);
    ev.sort((a, b) => (a[0] === null ? 1 : b[0] === null ? -1 : a[0] - b[0]));
    const fmt = (t) => new Date(t * 1000).toLocaleTimeString(this.lang === "es" ? "es-MX" : "en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
    return `<ol class="htl">${ev.map(([t, s]) => `<li>${t !== null ? `<time datetime="${new Date(t * 1000).toISOString()}">${esc(fmt(t))}</time> ` : ""}${esc(s)}</li>`).join("")}</ol>`;
  }
  hPlayer() {
    const T = (k, v) => this.t(k, v); const h = this.h; const i = h.list.find((x) => x.key === h.sel);
    if (!i) return { k: "", html: "" };
    const c = i.clip; const poster = this.hLink(i.key, "snapshot");
    const evBtn = i.obj_id && !i.test ? `<button data-a="h-event">${esc(T("h_event_clip"))}</button>` : "";
    if (h.eventClip === i.key && this.hLink(i.key, "event_clip")) {
      return { k: `${i.key}|event`, html: `<video controls playsinline preload="metadata" ${poster ? `poster="${esc(poster)}"` : ""} src="${esc(this.hLink(i.key, "event_clip"))}"></video><p class="hint">${esc(T("h_event_clip_hint"))}</p>` };
    }
    if (c.state === "ready" && h.playing === i.key && this.hLink(i.key, "export")) {
      return { k: `${i.key}|play`, html: `<video controls playsinline preload="metadata" ${poster ? `poster="${esc(poster)}"` : ""} src="${esc(this.hLink(i.key, "export"))}"></video>` };
    }
    let html;
    switch (c.state) {
      case "ready": html = `<button class="primary big" data-a="h-play">▶ ${esc(T("h_play"))}</button> <span class="hint">${esc(c.dur ? T("h_play_hint", { n: c.dur }) : T("h_play_hint_nd"))}</span>`; break;
      case "pending": html = `<p><span class="spin" aria-hidden="true"></span> ${esc(T("h_d_pending"))}</p>`; break;
      case "processing": html = `<p><span class="spin" aria-hidden="true"></span> ${esc(T("h_d_processing"))}</p>`; break;
      case "checking": html = `<p><span class="spin" aria-hidden="true"></span> ${esc(T("h_d_checking"))}</p>`; break;
      case "failed": html = `<p>${esc(T(c.reason === "norec" ? "h_d_norec" : "h_d_failed"))}</p>${evBtn}`; break;
      case "lost": html = `<p>${esc(T("h_d_lost"))}</p>${evBtn}`; break;
      case "expired": html = `<p>${esc(T("h_d_expired"))}</p>${evBtn}`; break;
      default: html = `<p>${esc(T(c.why === "skipped" ? "h_d_none_skipped" : "h_d_none"))}</p>${evBtn}`;
    }
    if (evBtn && ["failed", "lost", "expired", "none"].includes(c.state)) html += `<p class="hint">${esc(T("h_event_clip_hint"))}</p>`;
    return { k: `${i.key}|${c.state}`, html };
  }
  hDetailInfo(vis) {
    const T = (k, v) => this.t(k, v); const h = this.h; const i = h.list.find((x) => x.key === h.sel);
    if (!i) return { key: "", html: `<div class="card empty hchoose">${esc(T("h_choose"))}<!--player--></div>`, body: "", body2: "" };
    const idx = vis.findIndex((x) => x.key === i.key);
    const snap = this.hLink(i.key, "snapshot");
    const photo = i.test ? `<span class="ph big">${esc(T("h_no_photo_test"))}</span>`
      : h.photoErr[`snapshot:${i.key}`] ? `<span class="ph big">${esc(T("h_no_photo"))} · ${esc(T("h_photo_gone"))}</span>`
        : snap ? `<a href="${esc(snap)}" target="_blank" rel="noopener noreferrer"><img data-hphoto="${esc(i.key)}" src="${esc(snap)}" alt="${esc(T("h_photo_alt", { what: this.hWhat(i), when: hTime(this.lang, i.ts) }))}" width="640" height="360"></a>`
          : `<span class="ph big" aria-busy="true">${esc(T("h_loading"))}</span>`;
    const title = i.info.title || humanName(i.alert);
    const dlPhoto = this.hLink(i.key, "snapshot_dl"); const dlClip = this.hLink(i.key, "export_dl");
    const also = (i.also || []).map((k) => h.list.find((x) => x.key === k)).filter(Boolean)
      .map((o) => `<button class="linkish" data-a="h-open" data-k="${esc(o.key)}">${esc(T("h_also", { a: o.info.title || humanName(o.alert), t: hTime(this.lang, o.ts) }))}</button>`).join(" ");
    const tech = JSON.stringify(i.rows, null, 1);
    const body = `${this.hChip(i)}<p class="hidlong">${esc(this.hIdLong(i))}</p>
      <p><b>${esc(this.hWhat(i))}</b><br><time datetime="${new Date(i.ts * 1000).toISOString()}">${esc(hAbs(this.lang, i.ts))}</time> · ${esc(humanName(i.camera))} · ${esc(T("h_alert_q", { a: title }))}</p>
      <p class="hstat">${esc(this.hSound(i).text)}${this.hNotifyText(i) ? ` · ${esc(this.hNotifyText(i))}` : ""}</p>`;
    const body2 = `<div class="row hdl">${dlPhoto ? `<a class="btn" href="${esc(dlPhoto)}" download>⬇ ${esc(T("h_dl_photo"))}</a>` : ""}
        ${i.clip.state === "ready" && dlClip ? `<a class="btn" href="${esc(dlClip)}" download>⬇ ${esc(T("h_dl_clip"))}</a>`
          : ["pending", "processing", "checking"].includes(i.clip.state) ? `<button disabled title="${esc(T("h_dl_clip_off"))}">⬇ ${esc(T("h_dl_clip"))}</button><span class="hint">${esc(T("h_dl_clip_off"))}</span>` : ""}</div>
      ${dlPhoto ? `<p class="hint">${esc(T("h_dl_help"))}</p>` : ""}
      <h3>${esc(T("h_what_happened"))}</h3>${this.hTimeline(i)}${also ? `<p>${also}</p>` : ""}
      <details><summary>${esc(T("h_more_details"))}</summary><dl class="hdl2"><dt>${esc(T("h_f_camera"))}</dt><dd>${esc(humanName(i.camera))}</dd>
        ${i.zone ? `<dt>${esc(T("h_f_zone"))}</dt><dd>${esc(humanName(i.zone))}</dd>` : ""}<dt>${esc(T("h_f_alert"))}</dt><dd>${esc(title)}</dd>
        <dt>${esc(T("h_f_object"))}</dt><dd>${esc(capName(this.L(i.label || "?")))}</dd>${i.score !== null ? `<dd class="full">${esc(T("h_f_det", { p: pct(i.score) }))}</dd>` : ""}</dl></details>
      <details><summary>${esc(T("h_tech"))}</summary><pre>${esc(tech)}</pre></details>`;
    const nav = `<div class="hdnav"><button data-a="h-back">${esc(T("h_back"))}</button><span class="grow"></span>
      <button data-a="h-prev" ${idx <= 0 ? "disabled" : ""}>${esc(T("h_prev"))}</button><button data-a="h-next" ${idx < 0 || idx >= vis.length - 1 ? "disabled" : ""}>${esc(T("h_next"))}</button></div>`;
    return { key: `${i.key}|${snap ? 1 : 0}|${h.photoErr[`snapshot:${i.key}`] ? 1 : 0}|${this.lang}|${idx}|${vis.length}`, body, body2,
      html: `<div class="hdetail" role="region" aria-label="${esc(T("h_detail_aria"))}">${nav}<figure class="hphoto">${photo}</figure><div id="hdetbody">${body}</div><h3>${esc(T("h_clip"))}</h3><!--player--><div id="hdetbody2">${body2}</div></div>` };
  }
  r_history() {
    const h = this.hInit();
    if (h.status === "idle" && !h.busy) setTimeout(() => this.hLoad(), 0);
    const vis = this.hVisible(); const info = this.hDetailInfo(vis); const pl = this.hPlayer();
    return `<section id="hist" class="hist${h.sel ? " open" : ""}"><div id="hhead" class="hhead">${this.hHead()}</div><div id="hfilt">${this.hFilters()}</div>
      <div id="hbanner" aria-live="polite">${this.hBanner()}</div>
      <div class="hsplit${h.blur ? " blurred" : ""}"><div id="hlist" class="hlist" aria-busy="${h.status === "loading"}">${this.hList(vis)}</div>
      <div id="hdet" class="hdet">${info.html.replace("<!--player-->", `<div id="hplayer" data-k="${esc(pl.k)}">${pl.html}</div>`)}</div></div>
      <div id="hlive" class="sr" aria-live="polite">${esc(h.announce || "")}</div></section>`;
  }
  async onHistClick(a, d) {
    const h = this.hInit();
    if (a === "h-open") return this.hOpen(d.k, true);
    if (a === "h-back") return this.hClose(false);
    if (a === "h-prev") return this.hStep(-1);
    if (a === "h-next") return this.hStep(1);
    if (a === "h-play") return this.hPlay("export");
    if (a === "h-event") return this.hPlay("event");
    if (a === "h-new") return this.hShowNew();
    if (a === "h-more") return this.hMoreClick();
    if (a === "h-refresh") { if (h.status === "ready" && !h.busy) { h.shown = new Set(h.list.map((i) => i.key)); } return this.hLoad(); }
    if (a === "h-30") { h.f.range = "30d"; this.hSaveF(); return this.hLoad(); }
    if (a === "h-clear") { Object.assign(h.f, { camera: "", alert: "", person: "", unknownOnly: false, showSkipped: false }); this.hSaveF(); return this.hLoad(); }
    if (a === "h-unf") { const server = d.f === "camera"; h.f[d.f] = typeof h.f[d.f] === "boolean" ? false : ""; this.hSaveF(); return server ? this.hLoad() : this.hFilterChanged(); }
    return null;
  }
  async hFilterChanged() { this.hView(); if (this.h.more && this.hVisible().length < H_MIN_RESULTS && !this.h.busy) { this.h.busy = true; try { await this.hAutoPages(); } catch (e) { this.h.pollErr = true; } finally { this.h.busy = false; } this.hView(); } this.hStates(); }
  onHistChange(el) {
    const h = this.hInit(); const k = el.dataset.hf;
    if (k === "blur") { h.blur = !!el.checked; try { globalThis.localStorage && globalThis.localStorage.setItem("ptz_tracker_blur", h.blur ? "1" : "0"); } catch (e) { /* ignore */ } this.hView(); return; }
    h.f[k] = el.type === "checkbox" ? !!el.checked : el.value; this.hSaveF();
    if (["range", "camera", "dateFrom", "dateTo"].includes(k)) { if (k === "range" && el.value === "custom" && !h.f.dateFrom) { this.hView(); return; } this.hLoad(); return; }
    this.hFilterChanged();
  }

  r_journal() {
    const T = (k, v) => this.t(k, v);
    const j = this.journal; const f = this.jf || { kind: "alerts", cam: "", ev: "", since: "", limit: 100 };
    const items = j && j.items ? j.items : [];
    const table = !j ? `<p class="hint">${esc(T("j_hint"))}</p>` : j.pending ? esc(T("loading")) : !j.items ? `<div class="err">${esc((j.errors || [T("j_noanswer")]).join("; "))}</div>` :
      !items.length ? `<div class="card empty">${esc(T("j_empty"))}</div>` :
      `<table class="stack"><thead><tr><th>${esc(T("j_time"))}</th><th>${esc(T("j_cam"))}</th><th>${esc(T("j_what"))}</th><th></th></tr></thead><tbody>${items.map((it) => {
        const cam = it.camera || (it.hit || {}).camera || "";
        const when = it.ts ? fmtDate(this.lang, new Date(it.ts * 1000)) : "";
        return `<tr><td data-h="${esc(T("j_time"))}">${esc(when)}</td><td data-h="${esc(T("j_cam"))}">${esc(cam)}</td><td data-h="${esc(T("j_what"))}">${esc(journalText(this.lang, it))} <code class="key">${esc(it.event || "")}</code></td>
        <td><details><summary>${esc(T("j_details"))}</summary><pre>${esc(JSON.stringify(it, null, 1))}</pre></details></td></tr>`; }).join("")}</tbody></table>`;
    const evs = [...new Set([...J_EVENTS.alerts, ...J_EVENTS.decisions])];
    return `<div class="filters">
      <label>${esc(T("j_kind"))} <select id="j-kind"><option value="alerts" ${f.kind === "alerts" ? "selected" : ""}>${esc(T("j_alerts"))}</option><option value="decisions" ${f.kind === "decisions" ? "selected" : ""}>${esc(T("j_decisions"))}</option></select></label>
      <label>${esc(T("j_cam"))} <select id="j-cam"><option value="">${esc(T("j_all"))}</option>${this.cameras().map((c) => `<option ${c === f.cam ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></label>
      <label>${esc(T("j_event"))} <input id="j-event" list="j-events" size="14" value="${esc(f.ev)}" placeholder="${esc(T("j_any"))}"><datalist id="j-events">${evs.map((e) => `<option value="${e}">`).join("")}</datalist></label>
      <label>${esc(T("j_since"))} <input id="j-since" type="datetime-local" value="${esc(f.since)}"></label>
      <label>${esc(T("j_limit"))} <input id="j-limit" type="number" min="1" max="500" size="4" value="${esc(f.limit)}"></label>
      <button class="primaryish" data-a="journal">${esc(T("j_load"))}</button></div>${table}`;
  }
}

// fields shown first; everything else goes under "Advanced options" (collapsed)
const CAMERA_ESSENTIAL = ["mode", "allow_live", "privacy_pose", "home_after", "min_score", "person_policy", "patrol_dwell",
  "max_moves_per_min", "manual_step", "manual_hold_s", "allow_manual_in_privacy"];
const ALERT_ESSENTIAL = ["speakers", "schedule", "cooldown_s", "max_seconds", "notify"];
const ZONE_ESSENTIAL = ["name", "camera", "enabled", "labels", "min_score", "dwell_s", "alert", "schedule", "exclude_sub_labels",
  "welcome_alert", "exempt_scope", "pan", "tilt", "frigate_zones"];
const ARTICLE = {
  es: { person: "una persona", dog: "un perro", cat: "un gato", car: "un auto", bird: "un pájaro", bicycle: "una bicicleta",
    motorcycle: "una moto", truck: "un camión", package: "un paquete", horse: "un caballo" },
  en: { person: "a person", dog: "a dog", cat: "a cat", car: "a car", bird: "a bird", bicycle: "a bicycle", motorcycle: "a motorcycle",
    truck: "a truck", package: "a package", horse: "a horse" },
};
const KNOWN_ENUMS = { mode: MODES, person_policy: ["privacy", "ignore", "follow"], tiebreak: ["size_score", "recent"],
  ptz_backend: ["xiaomi_miss", "onvif", "sim"], outside_track: ["off", "recover", "pause"], anchor: ["bottom", "center"],
  exempt_scope: ["zone", "hybrid", "person"] };
const JSON_KEYS = new Set(["geofence", "exit_hints", "waypoints", "schedule", "view_aliases", "targets", "ptz", "target_overrides",
  "mode_windows", "steps", "notify", "clip", "names", "calibration"]);

function guessWidget(k, spec, v, sec) {   // mirror of protocol.field_for
  if (sec === "zone" && k === "schedule") return "time_list";
  if (sec === "zone" && (k === "pan" || k === "tilt")) return "range";
  if (sec === "zone" && k === "frigate_zones") return "string_list";
  if (sec === "zone" && ["labels", "exclude_sub_labels", "overlap_labels"].includes(k)) return "string_list";
  if (JSON_KEYS.has(k)) return "json";
  if (spec.enum || KNOWN_ENUMS[k]) return "select";
  const p = v !== undefined && v !== null ? v : spec.default;
  if (typeof p === "boolean") return "boolean";
  if (typeof p === "number") return Number.isInteger(p) && !/\./.test(String(spec.default)) ? "integer" : "number";
  if (typeof p === "string") return "text";
  if (Array.isArray(p) && p.length === 2 && p.every((x) => typeof x === "number")) return "pose";
  if (Array.isArray(p) && p.every((x) => typeof x === "string")) return "string_list";
  return "json";
}

// Colours come from the HA theme (works in dark and light); fallbacks only for old themes.
const CSS = `
.ed{border-top:1px solid var(--divider-color);margin-top:14px;padding-top:4px}
.card.step,.card.spk{margin:8px 0} .card.step header,.card.spk header{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.sfgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:8px 14px;margin-top:6px} .sf label{display:block;margin:0 0 2px} .sf input,.sf textarea{width:100%;box-sizing:border-box}
details.guide{margin:6px 0} details.guide summary{cursor:pointer;color:var(--primary-color)} table.keys td,table.keys th{font-size:12px}
.gval{margin:4px 0;font-size:12px} ul.gv{margin:2px 0;padding-left:18px} ul.gv li.err{color:var(--bad)} ul.gv li.warn{color:var(--wrn)}

:host{display:block;padding:12px 16px 96px;color:var(--primary-text-color);background:var(--primary-background-color);font-family:var(--paper-font-body1_-_font-family,Roboto,sans-serif);font-size:14px;
  --ok:var(--success-color,#2e7d32);--bad:var(--error-color,#c62828);--wrn:var(--warning-color,#b45309);--inf:var(--info-color,#0277bd)}
h1{font-size:20px;margin:0 8px 0 0;display:inline} h1 small{color:var(--secondary-text-color);font-size:13px}
h2{font-size:16px;margin:16px 0 6px} h3{font-size:15px;margin:12px 0 6px}
.top{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px} .grow{flex:1}
.tabs{display:flex;gap:4px;margin-bottom:8px;overflow-x:auto;white-space:nowrap;padding-bottom:4px;-webkit-overflow-scrolling:touch}
button{background:var(--card-background-color);color:var(--primary-text-color);border:1px solid var(--divider-color);border-radius:6px;padding:6px 10px;cursor:pointer;font:inherit;min-height:34px}
button[disabled]{opacity:.45;cursor:not-allowed} button.primary,.tab.on,button.primaryish{background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:var(--primary-color)}
button.danger{border-color:var(--bad);color:var(--bad)} button.icon{min-width:34px;padding:4px}
button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,summary:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
table{border-collapse:collapse;width:100%;margin:6px 0} td,th{border-bottom:1px solid var(--divider-color);padding:6px 4px;vertical-align:top;text-align:left}
th{font-weight:600;color:var(--secondary-text-color)}
tr.own{background:rgba(var(--rgb-primary-color,3,169,244),.08)}
input,select,textarea{background:var(--card-background-color);color:var(--primary-text-color);border:1px solid var(--divider-color);border-radius:6px;padding:5px;font:inherit;max-width:100%}
input::placeholder{color:var(--secondary-text-color);opacity:.8;font-style:italic}
input[disabled]{opacity:.7} input[type=checkbox]{width:20px;height:20px;vertical-align:middle;accent-color:var(--primary-color)}
textarea{width:100%;font-family:monospace;font-size:12px;box-sizing:border-box} .raw{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.hint{color:var(--secondary-text-color);font-size:12px} .hint.clamp{max-height:3.2em;overflow:hidden}
code.key{font-size:11px;color:var(--secondary-text-color);background:transparent;padding:0}
.card{border:1px solid var(--divider-color);border-radius:10px;padding:10px 12px;margin:8px 0;background:var(--card-background-color);color:var(--primary-text-color);text-align:left}
.card.empty{font-style:italic;color:var(--secondary-text-color)}
.card.summary{border-left:4px solid var(--primary-color)} .card.summary .big{font-size:16px;font-weight:600}
.warnbox{border-left:4px solid var(--wrn)} .okbox{border-left:4px solid var(--ok);padding-left:8px} .badbox{border-left:4px solid var(--bad);padding-left:8px}
.pill.lock{background:var(--warning-color,#ffa600);color:#000}
.pill{display:inline-block;border-radius:10px;padding:1px 8px;font-size:12px;background:var(--divider-color);color:var(--primary-text-color);margin-left:4px}
.pill{background:transparent;border:1.5px solid var(--divider-color)}
.pill.ok,.pill.mode-live{border-color:var(--ok)} .pill.bad{border-color:var(--bad)} .pill.warn{border-color:var(--wrn)}
.pill.ok::before,.pill.mode-live::before,.pill.bad::before,.pill.warn::before,.pill.mode-silent::before,.pill.mode-privacy::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px;vertical-align:middle;background:var(--ok)}
.pill.bad::before{background:var(--bad)} .pill.warn::before{background:var(--wrn)}
.pill.mode-silent{border-color:var(--inf)} .pill.mode-silent::before{background:var(--inf)} .pill.mode-privacy{border-color:#8e24aa} .pill.mode-privacy::before{background:#8e24aa}
.err{color:var(--bad);margin:4px 0} .warn{color:var(--wrn);margin:4px 0} .info{color:var(--inf);margin:4px 0;font-size:12px} .msg{color:var(--ok);margin:4px 0}
pre{white-space:pre-wrap;font-size:12px;max-height:320px;overflow:auto}
label{margin-right:8px} label.block{display:block;margin:10px 0} .prof{margin:6px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px}
.cam header{display:flex;align-items:center;gap:4px} .cam h2{margin:0;flex:1}
.cam dl{display:grid;grid-template-columns:auto 1fr;gap:4px 10px;margin:8px 0} .cam dt{color:var(--secondary-text-color)} .cam dd{margin:0}
.ctl{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.snap{width:100%;max-width:420px;border-radius:8px;display:block;margin:6px 0}
.ptz .pad td{border:none;padding:2px} .ptz .pad button{min-width:48px;min-height:44px;font-size:18px}
.ptzrow{display:flex;flex-wrap:wrap;gap:16px}
.chips{display:flex;flex-wrap:wrap;gap:4px;align-items:center;margin:6px 0} .chip{border-radius:16px;padding:4px 10px;min-height:32px;font-size:13px}
.chip.on{background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:var(--primary-color)} span.chip{border:1px solid var(--divider-color);display:inline-block}
.sep{width:8px}
.seg{display:inline-flex;border:1px solid var(--divider-color);border-radius:8px;overflow:hidden} .seg button{border:none;border-radius:0;min-width:44px}
.seg button.on{background:var(--ok);color:#fff} .seg button.on.offbtn{background:var(--bad);color:#fff}
.win .wintext{font-weight:600;margin-bottom:6px} .winrow{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.row{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:6px 0} .filters{display:flex;flex-wrap:wrap;gap:8px;align-items:end;margin-bottom:8px}
.filter{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:6px 0} .filter input[type=search]{min-width:220px}
ul.help{margin:4px 0 8px 18px;padding:0;color:var(--secondary-text-color);font-size:13px}
.card.pick{cursor:pointer;width:100%} .card.pick.on{border-color:var(--primary-color);box-shadow:0 0 0 1px var(--primary-color)}
.savebar{position:sticky;bottom:0;z-index:2;margin-top:12px;padding:10px 12px;border:1px solid var(--divider-color);border-top:3px solid var(--primary-color);border-radius:10px 10px 0 0;background:var(--card-background-color);box-shadow:0 -2px 8px rgba(0,0,0,.15);max-height:55vh;overflow:auto}
.sbrow{display:flex;flex-wrap:wrap;gap:8px;align-items:center} .sbrow input#reason{flex:1;min-width:180px}
.changes ul,.okbox ul,.badbox ul{margin:4px 0 4px 18px;padding:0}
td.acts,table.tgt td:last-child{white-space:nowrap}
.savebar.clean{border-top-color:var(--divider-color);padding:6px 12px;box-shadow:0 -1px 4px rgba(0,0,0,.08)} .savebar .grow{flex:1}
.savebar .why{color:var(--wrn);font-size:13px;margin:4px 0} .errlist{margin:4px 0 4px 18px;padding:0;color:var(--bad)}
.toast{border:1px solid var(--ok);border-left:6px solid var(--ok);border-radius:8px;padding:8px 10px;margin:6px 0;color:var(--primary-text-color);background:rgba(46,125,50,.08)}
.stalebox{border-left:6px solid var(--wrn)} .infobox summary{color:var(--inf)} .infobox li{color:var(--secondary-text-color)}
.spin{display:inline-block;width:12px;height:12px;border:2px solid var(--divider-color);border-top-color:var(--primary-color);border-radius:50%;animation:sp 0.8s linear infinite;vertical-align:middle}
@keyframes sp{to{transform:rotate(360deg)}}
.progress{font-weight:600;margin:6px 0} button.linkish{border:none;background:none;color:var(--primary-color);text-decoration:underline;padding:2px 4px;min-height:auto}
button.primary.big{font-size:15px;padding:8px 16px} .zonehead{display:flex;flex-wrap:wrap;align-items:center;gap:12px;justify-content:space-between}
.zcard.on{border-color:var(--primary-color);box-shadow:0 0 0 1px var(--primary-color)} .zcard.haserr{border-color:var(--bad)} .zcard header{display:flex;gap:6px;align-items:center}
.zedit{border-top:3px solid var(--primary-color)} fieldset{border:1px solid var(--divider-color);border-radius:8px;margin:8px 0;padding:8px}
.drawwrap{position:relative;display:inline-block;max-width:100%;touch-action:none;user-select:none} .drawwrap .snap{max-width:640px;margin:0}
#area-draw{position:absolute;inset:0;cursor:crosshair} .zrect{position:absolute;border:2px solid #1e88e5;background:rgba(30,136,229,.25);pointer-events:none}
.drawrect{position:absolute;display:none;border:2px dashed #ffb300;background:rgba(255,179,0,.2);pointer-events:none}
.minimap{margin:8px 0} .minimap svg{max-width:100%;height:auto;border-radius:6px} .mm-lim{fill:rgba(127,127,127,.08);stroke:var(--divider-color)}
.mm-track{fill:rgba(46,125,50,.22);stroke:rgba(46,125,50,.6)} .mm-forb{fill:rgba(198,40,40,.25);stroke:rgba(198,40,40,.7)}
.mm-zone{fill:rgba(30,136,229,.35);stroke:#1e88e5;stroke-width:2} .mm-view{fill:none;stroke:var(--primary-text-color);stroke-dasharray:4 3}
.mm-pose{fill:#ff6f00} .mm-lab{font-size:10px;fill:var(--secondary-text-color)} label.note input{min-width:240px}
.hhead{display:flex;flex-wrap:wrap;align-items:center;gap:8px} .hhead h2{margin:8px 0} .hsub{margin-left:4px}
.hrange{align-items:center} .hcount{font-weight:600} .hfbox summary{cursor:pointer;min-height:32px;padding:4px 0} label.chk{display:inline-flex;align-items:center;gap:4px}
.hnew{display:block;width:100%;margin:6px 0;background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:var(--primary-color);font-weight:600;position:sticky;top:0;z-index:3}
.hsplit{display:grid;grid-template-columns:minmax(300px,40%) 1fr;gap:12px;align-items:start}
.hdet{position:sticky;top:8px;max-height:calc(100vh - 16px);overflow:auto}
.hday{position:sticky;top:0;background:var(--primary-background-color);margin:10px 0 4px;padding:4px 0;font-size:13px;color:var(--secondary-text-color);text-transform:uppercase;z-index:1}
.hcard{display:flex;gap:10px;width:100%;text-align:left;padding:8px;margin:6px 0;border-radius:10px;align-items:flex-start;line-height:1.35}
.hcard.on{border-color:var(--primary-color);box-shadow:0 0 0 1px var(--primary-color)} .hcard.dim{opacity:.6} .hcard.hl{border-color:var(--ok);box-shadow:0 0 0 2px var(--ok)}
.hthumb{position:relative;flex:0 0 120px;width:120px;aspect-ratio:16/9;border-radius:6px;overflow:hidden;background:var(--secondary-background-color,rgba(127,127,127,.15));display:block}
.hthumb img{width:100%;height:100%;object-fit:cover;display:block} .hthumb.blur img{filter:blur(18px)}
.hdur{position:absolute;left:4px;bottom:4px;background:rgba(0,0,0,.65);color:#fff;border-radius:4px;padding:0 4px;font-size:12px}
.hbody{display:flex;flex-direction:column;gap:2px;min-width:0} .hbody>*{display:block} .hwhat{font-weight:600}
.hbody time,.hstat{color:var(--secondary-text-color);font-size:13px}
.hchip{display:inline-flex !important;align-items:center;gap:4px;align-self:flex-start;border:1.5px solid var(--divider-color);border-radius:14px;padding:1px 8px;font-size:13px;font-weight:600;min-height:24px}
.hchip.k-known{border-color:var(--ok)} .hchip.k-cand{border-color:var(--wrn)} .hchip.k-unknown{border-color:var(--bad)}
.hclipst{font-size:13px} .hclipst.c-bad{color:var(--bad)} .hclipst.c-off{color:var(--secondary-text-color)}
.ph{display:flex;align-items:center;justify-content:center;text-align:center;width:100%;height:100%;font-size:11px;color:var(--secondary-text-color);padding:4px;box-sizing:border-box}
.ph.big{aspect-ratio:16/9;font-size:14px;background:var(--secondary-background-color,rgba(127,127,127,.15));border-radius:8px}
.hphoto{margin:6px 0} .hphoto img{width:100%;height:auto;aspect-ratio:16/9;object-fit:contain;border-radius:8px;background:#000;display:block}
#hplayer video{width:100%;max-height:60vh;border-radius:8px;background:#000}
.hdnav{display:flex;gap:6px;align-items:center;position:sticky;top:0;background:var(--primary-background-color);z-index:2;padding:4px 0}
.hdnav [data-a="h-back"]{display:none} .htl{margin:4px 0 4px 18px;padding:0} .htl time{font-variant-numeric:tabular-nums;color:var(--secondary-text-color)}
a.btn{display:inline-flex;align-items:center;min-height:34px;padding:6px 10px;border:1px solid var(--divider-color);border-radius:6px;color:var(--primary-text-color);text-decoration:none;background:var(--card-background-color)}
.hdl2{display:grid;grid-template-columns:auto 1fr;gap:4px 10px} .hdl2 dt{color:var(--secondary-text-color)} .hdl2 dd{margin:0} .hdl2 dd.full{grid-column:1/3}
.hdetail summary{padding:8px 0;min-height:28px;cursor:pointer} .hchoose{margin-top:8px}
.hmore{display:block;margin:12px auto} .hend{text-align:center}
.skel .hthumb{animation:pl 1.2s ease-in-out infinite} .sk{display:block;height:12px;margin:6px 0;width:70%;border-radius:4px;background:var(--divider-color)}
@keyframes pl{50%{opacity:.5}}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
@media (prefers-reduced-motion:reduce){.skel .hthumb,.spin{animation:none} .hcard.hl{box-shadow:none;border-width:2px}}
@media (max-width:700px){
  :host{padding:8px 8px 120px}
  .hsplit{grid-template-columns:1fr} .hdet{display:none;position:static;max-height:none;overflow:visible} .hist.open .hdet{display:block}
  .hist.open .hlist,.hist.open #hfilt,.hist.open #hbanner,.hist.open .hhead{display:none} .hdnav [data-a="h-back"]{display:inline-block}
  .hcard{flex-direction:column} .hthumb{flex:none;width:100%} .hchoose{display:none}

  .raw{grid-template-columns:1fr} .grid{grid-template-columns:1fr}
  table.stack thead{display:none} table.stack tr{display:block;border:1px solid var(--divider-color);border-radius:8px;margin:8px 0;padding:6px}
  table.stack td{display:block;border:none;padding:3px 2px} table.stack td[data-h]:not([data-h=""])::before{content:attr(data-h);display:block;font-size:11px;color:var(--secondary-text-color)}
  table.stack input:not([type=checkbox]),table.stack select,table.stack textarea{width:100%;box-sizing:border-box}
  button{min-height:44px} .tabs{flex-wrap:wrap;overflow-x:visible} .row input,.row select{flex:1 1 100%}
  .savebar{max-height:40vh} .savebar .sbrow button{flex:1 1 30%} .sbstate{flex:1 1 100%} .drawwrap .snap{max-width:100%}
  .savebar .sbsteps{display:none}
}
.au .aulist{list-style:none;margin:6px 0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:8px}
.au .aulist li{margin:0;min-width:0} .au .card.pick{text-align:left;display:flex;flex-direction:column;gap:4px;min-height:44px;height:100%}
.au .auname,.au .ausum,.au .ausumcard p{overflow-wrap:anywhere;word-break:break-word;min-width:0} .au .ausum{color:var(--secondary-text-color);font-weight:400;margin:0}
.au .aued{margin-top:14px;border-top:3px solid var(--primary-color);padding-top:6px} .au .aued h2{margin:6px 0;overflow-wrap:anywhere}
.au fieldset.ausec{border:1px solid var(--divider-color);border-radius:10px;margin:12px 0;padding:8px 12px;min-width:0} .au fieldset.ausec>legend{font-weight:600;padding:0 6px}
.au details.ausec{border:1px solid var(--divider-color);border-radius:10px;margin:12px 0;padding:4px 12px} .au details.ausec>summary{min-height:44px;display:flex;align-items:center;cursor:pointer}
.au .aucheck{display:flex;align-items:center;gap:10px;min-height:44px;margin:0;padding:4px 0;flex-wrap:wrap} .au .aucheck input{flex:none;width:24px;height:24px}
.au .auchecks{display:flex;flex-direction:column} .au .auwin{border-left:3px solid var(--divider-color);padding:4px 10px;margin:8px 0}
.au .aufield{margin:10px 0} .au .aufield input:not([type=checkbox]),.au .auwin input[type=time]{min-height:40px;box-sizing:border-box} .au .aufield label{display:block;margin:0 0 4px}
.au .hint,.au .info,.au code.key,.au legend{overflow-wrap:anywhere;min-width:0} .au header{flex-wrap:wrap} .au article,.au .card{min-width:0;max-width:100%;box-sizing:border-box}
.au .info{color:var(--inf)} .au .aufield input[inputmode]{max-width:100%;flex:1 1 160px}
.au .aucat{list-style:none;margin:6px 0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:8px} .au .aucard{border:1px solid var(--divider-color,#ccc);border-radius:10px;padding:8px 10px;display:flex;flex-direction:column;gap:4px;min-width:0;margin:0}
.au .aucard p{margin:2px 0} .au .aulike{color:var(--primary-text-color);font-size:13px} .au .aucard .row{margin-top:auto} .au .audur{margin-left:8px;color:var(--secondary-text-color,#727272);font-size:12px}
.au details.aucatbox{border:1px dashed var(--divider-color,#ccc);border-radius:10px;padding:4px 10px;margin:10px 0} .au details.aucatbox>summary{min-height:44px;display:flex;align-items:center;cursor:pointer;font-weight:600}
.au .aumeter{height:12px;border-radius:6px;background:var(--divider-color,#ccc);overflow:hidden;margin:6px 0} .au .aumeter>span{display:block;height:100%;background:var(--ok,#2e7d32)} .au .aumeter.over>span{background:var(--inf,#0277bd)}
.au .aunum{display:flex;align-items:center;gap:6px;min-width:0} .au .aunum input{flex:1 1 120px;min-width:0;box-sizing:border-box} .au .aunum input[type=number]{min-height:44px} .au .auunit{color:var(--secondary-text-color,#727272);white-space:nowrap}
.au .aunote{border-left:3px solid var(--divider-color,#ccc);padding:6px 10px;margin:8px 0} .au .auchips{display:flex;flex-wrap:wrap;gap:6px;margin-top:4px}
.au .auchip{position:relative;display:inline-flex;margin:0} .au .auchip input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer}
.au .auchip span{display:inline-flex;align-items:center;justify-content:center;min-width:44px;min-height:44px;padding:0 12px;border:1px solid var(--divider-color,#ccc);border-radius:22px;box-sizing:border-box}
.au .auchip input:checked+span{background:var(--primary-color,#03a9f4);color:var(--text-primary-color,#fff);border-color:var(--primary-color,#03a9f4)} .au .auchip input:focus-visible+span{outline:2px solid var(--primary-color,#03a9f4);outline-offset:2px}
.au textarea{width:100%;box-sizing:border-box;min-height:64px} .au input[type=range]{flex:1 1 140px;min-height:44px} .au input[type=text]{max-width:100%;box-sizing:border-box} .au .aufields{display:grid;gap:4px}
.au select{max-width:100%;min-height:44px;box-sizing:border-box} .au .aumeter>span{transition:none}
@media (max-width:700px){
  .au .aulist{grid-template-columns:1fr} .au fieldset.ausec{padding:6px 8px} .au .auwin .row input[type=time]{flex:1 1 40%;min-height:44px}
  .au button.icon{min-width:44px;min-height:44px}   .au .aufield .row button{flex:1 1 100%} .au button{white-space:normal;overflow-wrap:anywhere;max-width:100%} .au summary{min-height:44px;display:flex;align-items:center}
  .au input:not([type=checkbox]):not([type=radio]),.au select,.au button.linkish{min-height:44px;box-sizing:border-box}
  .au .aucheck{min-height:48px} .au .row>label{flex:1 1 100%} .au .row button{flex:1 1 40%}
}
.slot header{display:flex;flex-wrap:wrap;gap:4px;align-items:center} .slot h3{margin:0;flex:1 1 auto;overflow-wrap:anywhere} .slot.on{border-color:var(--primary-color)} .pill.lit{border-color:var(--primary-color)}
.slot dl{display:grid;grid-template-columns:auto 1fr;gap:4px 10px;margin:8px 0} .slot dt{color:var(--secondary-text-color)} .slot dd{margin:0;overflow-wrap:anywhere}
.poses .row button{flex:1 1 40%;min-height:44px;white-space:normal} .ask .big{font-size:18px;font-weight:600;margin:6px 0} .ask li{overflow-wrap:anywhere}
.card.ovr{margin:4px 0} progress.walk{width:100%;max-width:420px;height:10px;accent-color:var(--primary-color)}
@media (prefers-reduced-motion:reduce){.au *{transition:none !important;animation:none !important}}
`;

// an open tab that reconnects after a Home Assistant restart loads the new module next to the old one: keep the old
// definition (a full page reload picks up the new code) instead of throwing "name already used"
if (!(customElements.get && customElements.get("ptz-tracker-panel"))) customElements.define("ptz-tracker-panel", PtzTrackerPanel);
