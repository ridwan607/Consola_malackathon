"""Piezas compartidas de la interfaz: pools, sesión y componentes que solo pintan texto.

Regla: ningún dato de logs, BD o usuarios pasa a st.markdown/st.write/st.html/st.caption. Los
datos se muestran con st.dataframe, st.text, st.code(language=None), st.json o st.metric.
"""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime, time, timedelta

import pandas as pd
import streamlit as st
from psycopg_pool import ConnectionPool

from consola import alertas, config, consultas, db, seguro

log = logging.getLogger(__name__)
CLAVE_SESION = "_sesion_consola"


@st.cache_resource
def cfg() -> config.Config:
    return config.cargar()


@st.cache_resource
def lectura() -> ConnectionPool:
    c = cfg()
    return db.crear_pool(c.dsn_lectura, c.timeout_ms, solo_lectura=True)


@st.cache_resource
def app() -> ConnectionPool:
    c = cfg()
    return db.crear_pool(c.dsn_app, c.timeout_ms, solo_lectura=False)


# ---- sesión ---------------------------------------------------------------------------------

def abrir_sesion(usuario: str, rol: str) -> None:
    st.session_state.clear()
    expira = datetime.now(UTC) + timedelta(minutes=cfg().sesion_minutos)
    st.session_state[CLAVE_SESION] = {"usuario": usuario, "rol": rol, "expira": expira}


def cerrar_sesion() -> None:
    st.session_state.clear()


def sesion() -> tuple[str, str] | None:
    """(usuario, rol) si hay sesión vigente; renueva la caducidad por inactividad."""
    datos = st.session_state.get(CLAVE_SESION)
    if not datos:
        return None
    ahora = datetime.now(UTC)
    if datos["expira"] <= ahora:
        cerrar_sesion()
        return None
    st.session_state[CLAVE_SESION] = {**datos, "expira": ahora + timedelta(
        minutes=cfg().sesion_minutos)}
    return datos["usuario"], datos["rol"]


def usuario_actual() -> tuple[str, str]:
    """Para cada página: corta la ejecución si no hay sesión vigente."""
    actual = sesion()
    if actual is None:
        st.warning("Sesión no iniciada o caducada. Vuelve a entrar.")
        st.stop()
    return actual


# ---- errores --------------------------------------------------------------------------------

def error_controlado(exc: BaseException) -> None:
    """Muestra un error sin traza ni SQL. Solo los mensajes de validación/permiso se muestran,
    como texto plano (st.code): st.error interpreta markdown y el mensaje puede llevar datos."""
    if isinstance(exc, (alertas.Denegado, ValueError)):
        st.error("No se pudo completar la acción:")
        st.code(seguro.sin_control(str(exc)), language=None, wrap_lines=True)
        return
    log.error("Error de la consola (%s)", type(exc).__name__, exc_info=exc)
    st.error("No se pudo completar la operación. Inténtalo de nuevo; si persiste, avisa "
             "al responsable.")


# ---- componentes ----------------------------------------------------------------------------

def _limpia_texto(valor: object) -> object:
    return seguro.sin_control(valor) if isinstance(valor, str) else valor


def tabla_segura(df: pd.DataFrame) -> None:
    if df is None or df.empty:
        st.info("Sin resultados")
        return
    limpio = df.copy()
    for columna in limpio.columns:
        serie = limpio[columna]
        if pd.api.types.is_object_dtype(serie) or pd.api.types.is_string_dtype(serie):
            limpio[columna] = serie.map(_limpia_texto)
    st.dataframe(limpio, width="stretch", hide_index=True)


def descarga_csv(df: pd.DataFrame, nombre: str) -> None:
    if df is None or df.empty:
        return
    st.download_button("Descargar CSV", data=seguro.csv_seguro(df), file_name=nombre,
                       mime="text/csv", key=f"csv-{nombre}")


def rango_eventos() -> tuple[datetime, datetime] | None:
    """Primer y último evento de la vista (UTC), o None si no hay datos."""
    fila = db.filas(lectura(), consultas.SQL_RANGO)[0]
    if fila["desde"] is None or fila["hasta"] is None:
        return None
    return fila["desde"].astimezone(UTC), fila["hasta"].astimezone(UTC)


def a_utc(fecha: date, hora: time | None = None) -> datetime:
    return datetime.combine(fecha, hora or time(0, 0), tzinfo=UTC)


def selector_rango(prefijo: str, desde_ref: datetime, hasta_ref: datetime,
                   solo_fechas: bool = False) -> tuple[datetime, datetime]:
    """Fechas (y horas) en UTC. Devuelve [desde, hasta) como datetimes aware.

    Con solo_fechas, el final incluye el día entero elegido.
    """
    if solo_fechas:
        c1, c2 = st.columns(2)
        d_ini = c1.date_input("Desde (UTC)", value=desde_ref.date(), key=f"{prefijo}-d-ini")
        d_fin = c2.date_input("Hasta (UTC, incluido)", value=hasta_ref.date(),
                              key=f"{prefijo}-d-fin")
        return a_utc(d_ini), a_utc(d_fin) + timedelta(days=1)
    c1, c2, c3, c4 = st.columns(4)
    d_ini = c1.date_input("Desde (UTC)", value=desde_ref.date(), key=f"{prefijo}-d-ini")
    h_ini = c2.time_input("Hora desde (UTC)", value=desde_ref.time().replace(second=0,
                          microsecond=0), step=60, key=f"{prefijo}-h-ini")
    d_fin = c3.date_input("Hasta (UTC)", value=hasta_ref.date(), key=f"{prefijo}-d-fin")
    h_fin = c4.time_input("Hora hasta (UTC)", value=hasta_ref.time().replace(second=0,
                          microsecond=0), step=60, key=f"{prefijo}-h-fin")
    return a_utc(d_ini, h_ini), a_utc(d_fin, h_fin) + timedelta(minutes=1)
