"""Acceso a PostgreSQL. Toda consulta pasa por aquí y SIEMPRE con parámetros (%s).

Reglas: el texto SQL solo se compone con constantes del código; cualquier valor que venga del
usuario o de los logs viaja como parámetro. Hay dos pools: uno de solo lectura para los datos
del reto (rol consola_lectura) y otro para el estado de la consola (rol consola_app).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pandas as pd
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def crear_pool(dsn: str, timeout_ms: int, solo_lectura: bool) -> ConnectionPool:
    def configurar(conn) -> None:
        conn.execute("SELECT set_config('statement_timeout', %s, false)", (str(timeout_ms),))
        if solo_lectura:
            conn.execute("SET default_transaction_read_only = on")
        conn.commit()

    return ConnectionPool(
        dsn,
        min_size=1,
        max_size=5,
        kwargs={"row_factory": dict_row, "application_name": "consola-gsec"},
        configure=configurar,
        open=True,
    )


def filas(pool: ConnectionPool, consulta: str, params: Sequence[Any] = ()) -> list[dict]:
    with pool.connection() as conn:
        return list(conn.execute(consulta, params).fetchall())


def tabla(pool: ConnectionPool, consulta: str, params: Sequence[Any] = ()) -> pd.DataFrame:
    return pd.DataFrame(filas(pool, consulta, params))


def ejecutar(pool: ConnectionPool, consulta: str, params: Sequence[Any] = ()) -> int:
    with pool.connection() as conn:
        return conn.execute(consulta, params).rowcount
