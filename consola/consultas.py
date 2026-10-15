"""Consultas sobre las vistas del contrato (esquema `consola`).

Todo el SQL de este módulo son constantes; los filtros se añaden como fragmentos constantes con
su marcador %s y el valor va a la lista de parámetros. Nada de lo que escribe el usuario entra
en el texto de la consulta.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from consola.seguro import patron_like

FUENTES = ("firewall", "vpn", "proxy", "dns", "email", "edr", "winsec", "dbaudit",
           "sandbox", "badges")
UNIDADES = {"minuto": "minute", "hora": "hour", "día": "day"}

COLUMNAS_EVENTO = ("event_id, ts, source, event_type, host, user_name, src_ip, dst_ip, "
                   "domain_name, action, detalle")


@dataclass(frozen=True)
class FiltroEventos:
    desde: datetime
    hasta: datetime
    usuario: str | None = None
    equipo: str | None = None
    ip: str | None = None
    texto: str | None = None
    fuentes: tuple[str, ...] = field(default_factory=tuple)


def where_eventos(f: FiltroEventos) -> tuple[str, list]:
    if f.hasta <= f.desde:
        raise ValueError("El final del rango debe ser posterior al inicio")
    condiciones = ["ts >= %s", "ts < %s"]
    params: list = [f.desde, f.hasta]
    usuario, equipo, ip, texto = (v.strip() if v else "" for v in
                                  (f.usuario, f.equipo, f.ip, f.texto))
    if usuario:
        condiciones.append("user_name = %s")
        params.append(usuario)
    if equipo:
        condiciones.append("host = %s")
        params.append(equipo)
    if ip:
        condiciones.append("(src_ip = %s OR dst_ip = %s)")
        params += [ip, ip]
    if texto:
        condiciones.append("(detalle ILIKE %s OR domain_name ILIKE %s)")
        patron = patron_like(texto)
        params += [patron, patron]
    if f.fuentes:
        desconocidas = set(f.fuentes) - set(FUENTES)
        if desconocidas:
            raise ValueError(f"Fuente no válida: {sorted(desconocidas)}")
        condiciones.append("source = ANY(%s)")
        params.append(list(f.fuentes))
    return " AND ".join(condiciones), params


def sql_linea_temporal(f: FiltroEventos, limite: int) -> tuple[str, list]:
    where, params = where_eventos(f)
    consulta = (f"SELECT {COLUMNAS_EVENTO} FROM consola.v_eventos WHERE {where} "
                "ORDER BY ts DESC LIMIT %s")
    return consulta, [*params, limite]


def sql_volumen(f: FiltroEventos, unidad: str) -> tuple[str, list]:
    if unidad not in UNIDADES:
        raise ValueError("Unidad no válida")
    where, params = where_eventos(f)
    consulta = ("SELECT date_trunc(%s, ts) AS t, source, count(*) AS n "
                f"FROM consola.v_eventos WHERE {where} GROUP BY 1, 2 ORDER BY 1")
    return consulta, [UNIDADES[unidad], *params]


SQL_RANGO = "SELECT min(ts) AS desde, max(ts) AS hasta FROM consola.v_eventos"
SQL_RAW = "SELECT raw FROM consola.v_eventos WHERE event_id = %s"
SQL_EVENTOS_POR_ID = (f"SELECT {COLUMNAS_EVENTO} FROM consola.v_eventos "
                      "WHERE event_id = ANY(%s) ORDER BY ts LIMIT 500")
SQL_USUARIOS = "SELECT user_name FROM consola.v_usuarios ORDER BY 1"
SQL_EQUIPOS = "SELECT host FROM consola.v_equipos ORDER BY 1"

SQL_ARISTAS_LATERAL = """
SELECT src_host, dst_host, user_name, metodo, count(*) AS n, min(ts) AS primero, max(ts) AS ultimo
FROM consola.v_movimiento_lateral
WHERE ts >= %s AND ts < %s
  AND (%s::text IS NULL OR user_name = %s)
GROUP BY 1, 2, 3, 4
ORDER BY n DESC
LIMIT %s
"""

# Rutas host→host en orden temporal desde un equipo de origen (CTE recursiva).
# Cada salto debe ocurrir después del anterior y no se repiten equipos en la ruta.
SQL_RUTAS_DESDE = """
WITH RECURSIVE aristas AS (
    SELECT src_host, dst_host, user_name, min(ts) AS ts
    FROM consola.v_movimiento_lateral
    WHERE ts >= %s AND ts < %s AND src_host <> dst_host
    GROUP BY 1, 2, 3
), ruta AS (
    SELECT a.dst_host AS host, a.ts, ARRAY[a.src_host, a.dst_host] AS camino,
           ARRAY[a.user_name] AS cuentas, 1 AS saltos
    FROM aristas a
    WHERE a.src_host = %s
  UNION ALL
    SELECT a.dst_host, a.ts, r.camino || a.dst_host, r.cuentas || a.user_name, r.saltos + 1
    FROM ruta r
    JOIN aristas a ON a.src_host = r.host AND a.ts >= r.ts
    WHERE r.saltos < %s AND NOT a.dst_host = ANY(r.camino)
)
SELECT array_to_string(camino, ' → ') AS ruta, array_to_string(cuentas, ', ') AS cuentas,
       saltos, min(ts) AS llegada
FROM ruta
GROUP BY camino, cuentas, saltos
ORDER BY saltos DESC, llegada
LIMIT 200
"""
