"""Punto de entrada de la consola: `streamlit run main.py`."""

from __future__ import annotations

import streamlit as st

from consola import auth, permisos, ui
from consola.vistas import (
    auditoria,
    grafo_lateral,
    linea_temporal,
    mapa_mitre,
    triaje,
    volumen,
)


def login() -> None:
    st.title("Consola GSEC")
    with st.form("login"):
        usuario = st.text_input("Usuario", max_chars=64, autocomplete="username")
        password = st.text_input("Contraseña", type="password", max_chars=256,
                                 autocomplete="current-password")
        enviar = st.form_submit_button("Entrar")
    if not enviar:
        return
    try:
        rol = None
        if usuario.strip() and password:
            rol = auth.iniciar_sesion(ui.app(), usuario, password)
    except Exception as exc:
        ui.error_controlado(exc)
        return
    if rol is None:
        st.error("Usuario o contraseña incorrectos")
        return
    ui.abrir_sesion(usuario.strip().lower(), rol)
    st.rerun()


def main() -> None:
    st.set_page_config(page_title="Consola GSEC", layout="wide")
    actual = ui.sesion()
    if actual is None:
        login()
        st.stop()
    usuario, rol = actual

    st.sidebar.text(f"Usuario: {usuario}")
    st.sidebar.text(f"Rol: {rol}")
    if st.sidebar.button("Cerrar sesión"):
        ui.cerrar_sesion()
        st.rerun()

    paginas = [
        st.Page(linea_temporal.pagina, title="Línea temporal", url_path="linea-temporal",
                icon=":material/timeline:", default=True),
        st.Page(volumen.pagina, title="Volumen y anomalías", url_path="volumen",
                icon=":material/monitoring:"),
        st.Page(triaje.pagina, title="Alertas", url_path="alertas",
                icon=":material/notifications:"),
        st.Page(mapa_mitre.pagina, title="Mapa MITRE", url_path="mitre",
                icon=":material/grid_on:"),
        st.Page(grafo_lateral.pagina, title="Movimiento lateral", url_path="lateral",
                icon=":material/hub:"),
    ]
    if permisos.puede_ver_auditoria(rol):
        paginas.append(st.Page(auditoria.pagina, title="Auditoría", url_path="auditoria",
                               icon=":material/history:"))
    st.navigation(paginas).run()


main()
