"""Configuración leída solo de variables de entorno (ningún secreto en el código)."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    dsn_lectura: str
    dsn_app: str
    sesion_minutos: int
    max_filas: int
    timeout_ms: int


def _obligatoria(nombre: str) -> str:
    valor = os.environ.get(nombre)
    if not valor:
        raise RuntimeError(f"Falta la variable de entorno {nombre} (ver .env.example)")
    return valor


def cargar() -> Config:
    return Config(
        dsn_lectura=_obligatoria("CONSOLA_DSN_LECTURA"),
        dsn_app=_obligatoria("CONSOLA_DSN_APP"),
        sesion_minutos=int(os.environ.get("CONSOLA_SESION_MIN", "30")),
        max_filas=int(os.environ.get("CONSOLA_MAX_FILAS", "5000")),
        timeout_ms=int(os.environ.get("CONSOLA_TIMEOUT_MS", "15000")),
    )
