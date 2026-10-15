"""Línea temporal de eventos: filtros, tabla, detalle raw y creación manual de alertas."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd
import streamlit as st

from consola import alertas, consultas, db, permisos, ui


def _nulo(valor: object) -> object:
    return None if valor is None or (not isinstance(valor, str) and pd.isna(valor)) else valor


def _formulario_alerta(evento: pd.Series, usuario: str, rol: str) -> None:
    with st.expander("Crear alerta desde este evento"):
        with st.form("crear-alerta", clear_on_submit=True):
            titulo = st.text_input("Título", max_chars=300,
                                   value=f"Evento {int(evento['event_id'])}")
            severidad = st.selectbox("Severidad", options=list(alertas.SEVERIDADES),
                                     index=1)
            tecnica = st.text_input("Técnica ATT&CK (opcional, p. ej. T1078)", max_chars=12)
            enviar = st.form_submit_button("Crear alerta")
        if not enviar:
            return
        if not permisos.puede_crear_alerta(rol):
            st.error("No puedes crear alertas")
            return
        ts = evento["ts"]
        try:
            nueva = alertas.crear(
                ui.app(), autor=usuario, rol=rol, regla="manual", titulo=titulo,
                severidad=severidad, tecnica=tecnica.strip() or None,
                ts_evento=ts.to_pydatetime() if hasattr(ts, "to_pydatetime") else ts,
                host=_nulo(evento["host"]), user_name=_nulo(evento["user_name"]),
                src_ip=_nulo(evento["src_ip"]), detalle=_nulo(evento["detalle"]),
                event_ids=[int(evento["event_id"])])
        except Exception as exc:
            ui.error_controlado(exc)
            return
        if nueva is None:
            st.info("Ya existía una alerta igual para este evento")
        else:
            st.success(f"Alerta creada con id {nueva}")


def pagina() -> None:
    usuario, rol = ui.usuario_actual()
    st.title("Línea temporal")

    try:
        rango = ui.rango_eventos()
    except Exception as exc:
        ui.error_controlado(exc)
        return
    if rango is None:
        st.info("No hay eventos en la vista de datos")
        return
    primero, ultimo = rango
    hasta_ref = ultimo + timedelta(seconds=1)
    desde_ref = max(primero, hasta_ref - timedelta(hours=24))

    desde, hasta = ui.selector_rango("lt", desde_ref, hasta_ref)
    c1, c2, c3, c4 = st.columns(4)
    usuario_f = c1.text_input("Usuario (cuenta)", max_chars=128)
    equipo = c2.text_input("Equipo (host)", max_chars=128)
    ip = c3.text_input("IP (origen o destino)", max_chars=64)
    texto = c4.text_input("Texto libre (detalle o dominio)", max_chars=200)
    fuentes = st.multiselect("Fuentes (vacío = todas)", options=list(consultas.FUENTES))

    try:
        filtro = consultas.FiltroEventos(
            desde=desde, hasta=hasta, usuario=usuario_f or None, equipo=equipo or None,
            ip=ip or None, texto=texto or None, fuentes=tuple(fuentes))
        consulta, params = consultas.sql_linea_temporal(filtro, ui.cfg().max_filas)
    except ValueError as exc:
        ui.error_controlado(exc)
        return

    try:
        df = db.tabla(ui.lectura(), consulta, params)
    except Exception as exc:
        ui.error_controlado(exc)
        return

    st.metric("Eventos mostrados", len(df))
    if len(df) >= ui.cfg().max_filas:
        st.warning(f"Se muestran solo los {ui.cfg().max_filas} eventos más recientes; "
                   "acota el rango para verlos todos.")
    ui.tabla_segura(df)
    ui.descarga_csv(df, "linea_temporal.csv")
    if df.empty:
        return

    st.subheader("Detalle del evento")
    evento_id = st.selectbox("Evento (event_id)", options=df["event_id"].tolist())
    try:
        filas_raw = db.filas(ui.lectura(), consultas.SQL_RAW, (int(evento_id),))
    except Exception as exc:
        ui.error_controlado(exc)
        return
    if filas_raw:
        st.json(filas_raw[0]["raw"], expanded=2)

    evento = df[df["event_id"] == evento_id].iloc[0]
    _formulario_alerta(evento, usuario, rol)
