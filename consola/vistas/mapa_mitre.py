"""Mapa de calor ATT&CK: técnicas con alertas por táctica."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from consola import alertas, mitre, seguro, ui

OTRA = "Otra"


def pagina() -> None:
    ui.usuario_actual()
    st.title("Mapa MITRE ATT&CK")
    st.markdown("Número de alertas por técnica y táctica. Las técnicas sin táctica conocida "
                "aparecen en la columna «Otra».")
    incluir_cerradas = st.checkbox("Incluir alertas cerradas", value=True, key="mitre-cerradas")

    try:
        filas = alertas.conteo_tecnicas(ui.app(), incluir_cerradas)
    except Exception as exc:
        ui.error_controlado(exc)
        return
    if not filas:
        st.info("Sin alertas con técnica ATT&CK")
        return

    df = pd.DataFrame(filas)
    df["nombre"] = df["tecnica"].map(mitre.nombre)
    df["tactica"] = df["tecnica"].map(lambda t: mitre.tactica(t) or OTRA)
    df["etiqueta"] = [seguro.etiqueta(f"{t} {n}", 60)
                      for t, n in zip(df["tecnica"], df["nombre"], strict=True)]

    columnas = [*mitre.TACTICAS, OTRA]
    matriz = (df.pivot_table(index="etiqueta", columns="tactica", values="n",
                             aggfunc="sum", fill_value=0)
              .reindex(columns=columnas, fill_value=0))
    matriz = matriz.loc[matriz.sum(axis=1).sort_values(ascending=False).index]

    fig = go.Figure(go.Heatmap(
        z=matriz.values,
        x=[seguro.etiqueta(c) for c in matriz.columns],
        y=list(matriz.index),
        colorscale="Reds",
        texttemplate="%{z}",
        hovertemplate="%{y}<br>%{x}: %{z} alertas<extra></extra>",
        colorbar={"title": "Alertas"},
    ))
    fig.update_layout(height=max(400, 28 * len(matriz.index) + 160),
                      xaxis={"side": "top", "tickangle": -35},
                      yaxis={"autorange": "reversed"}, margin={"t": 80, "l": 10})
    st.plotly_chart(fig, width="stretch")

    tabla = df[["tecnica", "nombre", "tactica", "n"]].sort_values("n", ascending=False)
    ui.tabla_segura(tabla)
