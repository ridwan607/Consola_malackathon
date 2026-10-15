"""Tratamiento de datos NO confiables (todo lo que viene de los logs o de los usuarios).

Política de la consola:
- Los datos de los logs solo se muestran con componentes que pintan texto (st.dataframe,
  st.text, st.code, st.json). Nunca con st.markdown/st.html ni unsafe_allow_html.
- Lo que acaba en etiquetas de Plotly (que interpreta un subconjunto de HTML) pasa por
  `etiqueta()`.
- Lo que se exporta a CSV pasa por `csv_seguro()` (inyección de fórmulas).
"""

from __future__ import annotations

import html
import re

import pandas as pd

_CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]")
_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def sin_control(valor: object) -> str:
    """Quita caracteres de control y de override bidireccional (spoofing visual)."""
    return _CONTROL.sub("", "" if valor is None else str(valor))


def etiqueta(valor: object, maximo: int = 80) -> str:
    """Texto apto para etiquetas y hovers de Plotly: escapado y truncado."""
    texto = sin_control(valor)
    if len(texto) > maximo:
        texto = texto[: maximo - 1] + "…"
    return html.escape(texto, quote=True)


def celda_csv(valor: object) -> object:
    if isinstance(valor, str) and valor.startswith(_FORMULA):
        return "'" + valor
    return valor


def csv_seguro(df: pd.DataFrame) -> bytes:
    limpio = df.map(celda_csv)
    return limpio.to_csv(index=False).encode("utf-8")


def patron_like(texto: str) -> str:
    """Convierte texto libre en patrón ILIKE literal (escapa % _ y \\)."""
    escapado = texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escapado}%"
