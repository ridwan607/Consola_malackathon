"""Motor de reglas: ejecuta app/reglas/*.sql (solo lectura) y convierte cada fila en alerta.

Las reglas son código del repositorio (revisado), no entrada de usuario. Aun así se ejecutan con
el rol de solo lectura y con statement_timeout.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from psycopg_pool import ConnectionPool

from consola import alertas

DIRECTORIO_REGLAS = Path(__file__).resolve().parent.parent / "reglas"
_CABECERA = re.compile(r"^--\s*(rule_id|title|technique|severity):\s*(.+?)\s*$")
MAX_ALERTAS_POR_REGLA = 500


@dataclass(frozen=True)
class Regla:
    rule_id: str
    title: str
    technique: str | None
    severity: str
    sql: str
    fichero: str


def parsear(texto: str, fichero: str = "<texto>") -> Regla:
    meta: dict[str, str] = {}
    for linea in texto.splitlines():
        m = _CABECERA.match(linea)
        if m:
            meta[m.group(1)] = m.group(2)
    faltan = {"rule_id", "title", "severity"} - meta.keys()
    if faltan:
        raise ValueError(f"{fichero}: faltan cabeceras {sorted(faltan)}")
    if meta["severity"] not in alertas.SEVERIDADES:
        raise ValueError(f"{fichero}: severity no válida")
    tecnica = meta.get("technique")
    if tecnica is not None and not alertas.TECNICA.match(tecnica):
        raise ValueError(f"{fichero}: technique no válida")
    sql = texto.strip().rstrip(";")
    if ";" in sql:
        raise ValueError(f"{fichero}: una regla es una única consulta (sin ';')")
    return Regla(meta["rule_id"], meta["title"], tecnica, meta["severity"], sql, fichero)


def cargar(directorio: Path = DIRECTORIO_REGLAS) -> list[Regla]:
    return [parsear(p.read_text(encoding="utf-8"), p.name)
            for p in sorted(directorio.glob("*.sql"))]


def ejecutar(lectura: ConnectionPool, app: ConnectionPool, *, usuario: str, rol: str,
             reglas: list[Regla] | None = None) -> dict[str, int | str]:
    """Devuelve, por regla, cuántas alertas nuevas creó (o el error)."""
    resultado: dict[str, int | str] = {}
    for regla in reglas if reglas is not None else cargar():
        try:
            with lectura.connection() as conn:
                filas = conn.execute(regla.sql).fetchmany(MAX_ALERTAS_POR_REGLA)
        except Exception as exc:  # una regla rota no debe tumbar las demás
            resultado[regla.rule_id] = f"error: {type(exc).__name__}"
            continue
        nuevas = fallidas = 0
        for f in filas:
            try:
                creada = alertas.crear(
                    app, autor=usuario, rol=rol, regla=regla.rule_id, titulo=regla.title,
                    severidad=regla.severity, tecnica=regla.technique, ts_evento=f.get("ts"),
                    host=f.get("host"), user_name=f.get("user_name"), src_ip=f.get("src_ip"),
                    detalle=f.get("detail"), event_ids=f.get("event_ids") or [])
            except Exception:  # una fila mala no debe perder las demás
                fallidas += 1
                continue
            nuevas += creada is not None
        resultado[regla.rule_id] = (nuevas if not fallidas
                                    else f"{nuevas} (filas con error: {fallidas})")
    return resultado
