"""Volumen de eventos por fuente y detección de anomalías (z-score robusto)."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from consola import anomalias, consultas, db, seguro, ui


def _naive_utc(serie: pd.Series) -> pd.Series:
    return pd.to_datetime(serie, utc=True).dt.tz_localize(None)


def pagina() -> None:
    ui.usuario_actual()
    st.title("Volumen y anomalías")
    st.markdown(
        "Eventos por intervalo y fuente. Cada serie se compara con su propia mediana y su "
        "MAD (desviación absoluta mediana): el **z-score robusto** es "
        "`0.6745 · (valor − mediana) / MAD`. Un intervalo es **anómalo** si |z| ≥ 3.5. "
        "Los intervalos sin eventos cuentan como 0."
    )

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

    desde, hasta = ui.selector_rango("vol", desde_ref, hasta_ref)
    c1, c2 = st.columns([3, 1])
    fuentes = c1.multiselect("Fuentes (vacío = todas)", options=list(consultas.FUENTES),
                             key="vol-fuentes")
    unidad = c2.selectbox("Intervalo", options=list(consultas.UNIDADES), index=1,
                          key="vol-unidad")

    try:
        filtro = consultas.FiltroEventos(desde=desde, hasta=hasta, fuentes=tuple(fuentes))
        consulta, params = consultas.sql_volumen(filtro, unidad)
        volumen = db.tabla(ui.lectura(), consulta, params)
    except Exception as exc:
        ui.error_controlado(exc)
        return
    if volumen.empty:
        st.info("Sin eventos en el rango elegido")
        return

    volumen["t"] = _naive_utc(volumen["t"])
    volumen["fuente"] = volumen["source"].map(seguro.etiqueta)
    fig = px.bar(volumen, x="t", y="n", color="fuente", barmode="stack",
                 labels={"t": "Intervalo (UTC)", "n": "Eventos", "fuente": "Fuente"})
    fig.update_layout(margin={"t": 30}, height=380)
    st.plotly_chart(fig, width="stretch")

    marcado = anomalias.marcar(volumen)
    marcado["fuente"] = marcado["source"].map(seguro.etiqueta)
    linea = px.line(marcado, x="t", y="n", color="fuente", markers=True,
                    labels={"t": "Intervalo (UTC)", "n": "Eventos", "fuente": "Fuente"})
    anomalas = marcado[marcado["anomalia"]]
    fig2 = go.Figure(linea.data)
    fig2.add_trace(go.Scatter(
        x=anomalas["t"], y=anomalas["n"], mode="markers", name="Anomalía",
        marker={"color": "red", "size": 12, "symbol": "x"},
        hovertext=[f"{f} · z={z:.1f}" for f, z in zip(anomalas["fuente"], anomalas["z"],
                                                    strict=True)],
        hoverinfo="x+y+text"))
    fig2.update_layout(margin={"t": 30}, height=380, xaxis_title="Intervalo (UTC)",
                       yaxis_title="Eventos")
    st.plotly_chart(fig2, width="stretch")

    st.metric("Intervalos anómalos", len(anomalas))
    tabla = anomalas.assign(abs_z=anomalas["z"].abs()).sort_values("abs_z", ascending=False)
    ui.tabla_segura(tabla[["t", "source", "n", "z"]].round({"z": 2}))
