"""Auditoría de acciones (solo responsable; la comprobación real está en alertas.auditoria)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from consola import alertas, ui


def pagina() -> None:
    _, rol = ui.usuario_actual()
    st.title("Auditoría")
    try:
        filas = alertas.auditoria(ui.app(), rol)
    except Exception as exc:
        ui.error_controlado(exc)
        return
    ui.tabla_segura(pd.DataFrame(filas))
