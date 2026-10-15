"""Triaje de alertas: lista, detalle, cambios de estado, asignación, notas y reglas."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime

import pandas as pd
import streamlit as st

from consola import alertas, consultas, db, detector, mitre, permisos, ui

CLAVE_RESULTADO = "triaje-resultado-reglas"


def _fecha(valor: datetime | None) -> str:
    if valor is None:
        return "-"
    return valor.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


def _detalle(fila: dict) -> None:
    tecnica = fila["tecnica"]
    campos = [
        ("Id", fila["id"]),
        ("Estado", permisos.ETIQUETA_ESTADO.get(fila["estado"], fila["estado"])),
        ("Severidad", fila["severidad"]),
        ("Regla", fila["regla"]),
        ("Técnica ATT&CK", f"{tecnica} · {mitre.nombre(tecnica)}" if tecnica else "-"),
        ("Creada", _fecha(fila["creada"])),
        ("Actualizada", _fecha(fila["actualizada"])),
        ("Fecha del evento", _fecha(fila["ts_evento"])),
        ("Equipo", fila["host"] or "-"),
        ("Cuenta", fila["user_name"] or "-"),
        ("IP origen", fila["src_ip"] or "-"),
        ("Asignada a", fila["asignada_a"] or "Sin asignar"),
        ("Eventos relacionados", len(fila["event_ids"] or [])),
    ]
    for nombre, valor in campos:
        st.text(f"{nombre}: {valor}")
    st.text("Título:")
    st.code(fila["titulo"], language=None, wrap_lines=True)
    if fila["detalle"]:
        st.text("Detalle:")
        st.code(fila["detalle"], language=None, wrap_lines=True)


def _eventos(fila: dict) -> None:
    ids = list(fila["event_ids"] or [])
    if not ids:
        return
    st.subheader("Eventos relacionados")
    try:
        df = db.tabla(ui.lectura(), consultas.SQL_EVENTOS_POR_ID, (ids,))
    except Exception as exc:
        ui.error_controlado(exc)
        return
    ui.tabla_segura(df)


def _transiciones(pool, usuario: str, rol: str, fila: dict) -> None:
    permitidos = [n for n in permisos.ESTADOS if n != fila["estado"]
                  and permisos.puede_cambiar_estado(rol, usuario, fila["asignada_a"],
                                                    fila["estado"], n)]
    if not permitidos:
        return
    st.text("Cambiar estado:")
    columnas = st.columns(len(permitidos))
    for columna, nuevo in zip(columnas, permitidos, strict=True):
        if columna.button(f"Pasar a {permisos.ETIQUETA_ESTADO[nuevo]}",
                          key=f"est-{fila['id']}-{nuevo}"):
            try:
                alertas.cambiar_estado(pool, usuario=usuario, rol=rol,
                                       alerta_id=fila["id"], nuevo=nuevo)
            except Exception as exc:
                ui.error_controlado(exc)
            else:
                st.rerun()


def _asignacion(pool, usuario: str, rol: str, fila: dict) -> None:
    if not permisos.puede_asignar(rol):
        return
    try:
        nombres = alertas.usuarios(pool)
    except Exception as exc:
        ui.error_controlado(exc)
        return
    actual = fila["asignada_a"]
    opciones = [None, *sorted(set(nombres) | ({actual} if actual else set()))]
    with st.form(f"asignar-{fila['id']}"):
        destino = st.selectbox("Asignar a", options=opciones, index=opciones.index(actual),
                               format_func=lambda u: "Sin asignar" if u is None else u)
        enviar = st.form_submit_button("Guardar asignación")
    if not enviar:
        return
    try:
        alertas.asignar(pool, usuario=usuario, rol=rol, alerta_id=fila["id"], a_quien=destino)
    except Exception as exc:
        ui.error_controlado(exc)
        return
    st.rerun()


def _notas(pool, usuario: str, rol: str, fila: dict) -> None:
    st.subheader("Notas de caso")
    try:
        lista = alertas.notas(pool, fila["id"])
    except Exception as exc:
        ui.error_controlado(exc)
        return
    if not lista:
        st.info("Sin notas")
    for nota in lista:
        st.text(f"{nota['autor']} · {_fecha(nota['ts'])}")
        st.text(nota["texto"])
    if not permisos.puede_anotar(rol, usuario, fila["asignada_a"], fila["estado"]):
        return
    with st.form(f"nota-{fila['id']}", clear_on_submit=True):
        texto = st.text_area("Nueva nota", max_chars=4000)
        enviar = st.form_submit_button("Añadir nota")
    if not enviar:
        return
    try:
        alertas.anotar(pool, usuario=usuario, rol=rol, alerta_id=fila["id"], texto=texto)
    except Exception as exc:
        ui.error_controlado(exc)
        return
    st.rerun()


def _reglas(usuario: str, rol: str) -> None:
    if not permisos.puede_ejecutar_reglas(rol):
        return
    st.subheader("Reglas de detección")
    if not st.button("Ejecutar reglas de detección"):
        return
    try:
        resultado = detector.ejecutar(ui.lectura(), ui.app(), usuario=usuario, rol=rol)
    except Exception as exc:
        ui.error_controlado(exc)
        return
    st.session_state[CLAVE_RESULTADO] = resultado
    st.rerun()


def pagina() -> None:
    usuario, rol = ui.usuario_actual()
    st.title("Alertas")
    pool = ui.app()

    resultado = st.session_state.pop(CLAVE_RESULTADO, None)
    if resultado is not None:
        st.subheader("Resultado de la última ejecución")
        ui.tabla_segura(pd.DataFrame(
            [{"regla": regla, "resultado": str(valor)} for regla, valor in resultado.items()]))

    try:
        todas = alertas.listar(pool, None, None, None)
    except Exception as exc:
        ui.error_controlado(exc)
        return
    conteo = Counter(a["estado"] for a in todas)
    for columna, estado in zip(st.columns(len(permisos.ESTADOS)), permisos.ESTADOS,
                               strict=True):
        columna.metric(permisos.ETIQUETA_ESTADO[estado], conteo.get(estado, 0))

    c1, c2, c3 = st.columns(3)
    estado = c1.selectbox("Estado", options=[None, *permisos.ESTADOS], key="tr-estado",
                          format_func=lambda e: "Todos" if e is None
                          else permisos.ETIQUETA_ESTADO[e])
    severidad = c2.selectbox("Severidad", options=[None, *alertas.SEVERIDADES],
                             key="tr-sev",
                             format_func=lambda s: "Todas" if s is None else s)
    solo_mias = c3.checkbox("Solo mías", key="tr-mias")

    try:
        filas = alertas.listar(pool, estado, severidad, usuario if solo_mias else None)
    except Exception as exc:
        ui.error_controlado(exc)
        return
    ui.tabla_segura(pd.DataFrame(filas))

    if filas:
        ids = [fila["id"] for fila in filas]
        alerta_id = st.selectbox("Alerta", options=ids, key="tr-alerta")
        try:
            fila = alertas.obtener(pool, int(alerta_id))
        except Exception as exc:
            ui.error_controlado(exc)
            return
        if fila is not None:
            st.subheader("Detalle")
            _detalle(fila)
            _transiciones(pool, usuario, rol, fila)
            _asignacion(pool, usuario, rol, fila)
            _eventos(fila)
            _notas(pool, usuario, rol, fila)

    _reglas(usuario, rol)
