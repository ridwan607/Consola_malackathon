"""Movimiento lateral: grafo de equipos (networkx + Plotly) y rutas desde un equipo."""

from __future__ import annotations

from datetime import timedelta

import networkx as nx
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from consola import consultas, db, seguro, ui

LIMITE_ARISTAS = 500


def _grafo(aristas: list[dict]) -> nx.DiGraph:
    grafo = nx.DiGraph()
    for fila in aristas:
        origen, destino = fila["src_host"], fila["dst_host"]
        if origen is None or destino is None:
            continue
        cuenta = fila["user_name"] or "-"
        if grafo.has_edge(origen, destino):
            datos = grafo.edges[origen, destino]
            datos["n"] += fila["n"]
            datos["metodos"].add(fila["metodo"])
            datos["cuentas"].add(cuenta)
        else:
            grafo.add_edge(origen, destino, n=fila["n"], metodos={fila["metodo"]},
                           cuentas={cuenta})
    return grafo


def _figura(grafo: nx.DiGraph) -> go.Figure:
    pos = nx.spring_layout(grafo, seed=42)
    flechas = []
    medias_x, medias_y, hover_aristas = [], [], []
    for u, v, datos in grafo.edges(data=True):
        flechas.append({
            "x": pos[v][0], "y": pos[v][1], "ax": pos[u][0], "ay": pos[u][1],
            "xref": "x", "yref": "y", "axref": "x", "ayref": "y", "text": "",
            "showarrow": True, "arrowhead": 3, "arrowwidth": 1.5, "standoff": 12,
        })
        medias_x.append((pos[u][0] + pos[v][0]) / 2)
        medias_y.append((pos[u][1] + pos[v][1]) / 2)
        hover_aristas.append(seguro.etiqueta(
            f"{u} → {v} · {datos['n']} eventos · {', '.join(sorted(datos['metodos']))}"
            f" · cuentas: {', '.join(sorted(datos['cuentas']))}", 240))

    nodos = list(grafo.nodes)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=medias_x, y=medias_y, mode="markers",
                             marker={"size": 10, "opacity": 0.01},
                             hovertext=hover_aristas, hoverinfo="text", name="Aristas"))
    fig.add_trace(go.Scatter(
        x=[pos[n][0] for n in nodos], y=[pos[n][1] for n in nodos],
        mode="markers+text", text=[seguro.etiqueta(n, 30) for n in nodos],
        textposition="top center", marker={"size": 14},
        hovertext=[seguro.etiqueta(f"{n} · salientes {grafo.out_degree(n)} · "
                                   f"entrantes {grafo.in_degree(n)}", 120) for n in nodos],
        hoverinfo="text", name="Equipos"))
    fig.update_layout(annotations=flechas, showlegend=False, height=600,
                      margin={"t": 20, "b": 20, "l": 20, "r": 20},
                      xaxis={"visible": False}, yaxis={"visible": False})
    return fig


def pagina() -> None:
    ui.usuario_actual()
    st.title("Movimiento lateral")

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
    desde_ref = max(primero, hasta_ref - timedelta(days=7))

    desde, hasta = ui.selector_rango("lat", desde_ref, hasta_ref, solo_fechas=True)
    cuenta = st.text_input("Cuenta (opcional)", max_chars=128, key="lat-cuenta").strip()

    try:
        aristas = db.filas(ui.lectura(), consultas.SQL_ARISTAS_LATERAL,
                           (desde, hasta, cuenta or None, cuenta or None, LIMITE_ARISTAS))
    except Exception as exc:
        ui.error_controlado(exc)
        return
    if not aristas:
        st.info("Sin movimientos laterales en el rango elegido")
    else:
        grafo = _grafo(aristas)
        if grafo.number_of_edges() == 0:
            st.info("Sin movimientos laterales entre equipos")
        else:
            st.plotly_chart(_figura(grafo), width="stretch")
        df = pd.DataFrame(aristas)
        ui.tabla_segura(df)
        ui.descarga_csv(df, "movimiento_lateral.csv")

    st.subheader("Rutas desde un equipo")
    c1, c2 = st.columns([3, 1])
    origen = c1.text_input("Equipo de origen", max_chars=128, key="rut-origen").strip()
    saltos = c2.slider("Máximo de saltos", min_value=1, max_value=6, value=3, key="rut-saltos")
    if st.button("Calcular rutas"):
        if not origen:
            st.warning("Indica un equipo de origen")
            return
        try:
            rutas = db.tabla(ui.lectura(), consultas.SQL_RUTAS_DESDE,
                             (desde, hasta, origen, saltos))
        except Exception as exc:
            ui.error_controlado(exc)
            return
        ui.tabla_segura(rutas)
