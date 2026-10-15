"""Alertas, triaje y notas de caso. Los permisos se comprueban aquí, en el servidor, con la
fila bloqueada (FOR UPDATE), no solo ocultando botones en la interfaz."""

from __future__ import annotations

import hashlib
import json
import re

from psycopg_pool import ConnectionPool

from consola import permisos

TECNICA = re.compile(r"^T\d{4}(\.\d{3})?$")
SEVERIDADES = ("low", "medium", "high", "critical")


class Denegado(Exception):
    """La acción no está permitida para este usuario sobre este objeto."""


SQL_LISTA = """
SELECT id, creada, estado, severidad, regla, tecnica, titulo, host, user_name, asignada_a,
       ts_evento
FROM consola_app.alertas
WHERE (%s::text IS NULL OR estado = %s)
  AND (%s::text IS NULL OR severidad = %s)
  AND (%s::text IS NULL OR asignada_a = %s)
ORDER BY creada DESC
LIMIT 1000
"""

def listar(pool: ConnectionPool, estado: str | None, severidad: str | None,
           asignada: str | None) -> list[dict]:
    with pool.connection() as conn:
        return list(conn.execute(SQL_LISTA, (estado, estado, severidad, severidad,
                                             asignada, asignada)).fetchall())


def obtener(pool: ConnectionPool, alerta_id: int) -> dict | None:
    with pool.connection() as conn:
        return conn.execute("SELECT * FROM consola_app.alertas WHERE id = %s",
                            (alerta_id,)).fetchone()


def notas(pool: ConnectionPool, alerta_id: int) -> list[dict]:
    with pool.connection() as conn:
        return list(conn.execute(
            "SELECT ts, autor, texto FROM consola_app.notas WHERE alerta_id = %s ORDER BY ts",
            (alerta_id,)).fetchall())


def huella(*partes: object) -> str:
    return hashlib.sha256(json.dumps(partes, default=str).encode("utf-8")).hexdigest()


def crear(pool: ConnectionPool, *, autor: str, rol: str, regla: str, titulo: str,
          severidad: str, tecnica: str | None, ts_evento=None, host=None, user_name=None,
          src_ip=None, detalle=None, event_ids=(), clave: str | None = None) -> int | None:
    """Crea una alerta; devuelve su id o None si ya existía (misma regla y huella)."""
    if not permisos.puede_crear_alerta(rol):
        raise Denegado("No puedes crear alertas")
    if severidad not in SEVERIDADES:
        raise ValueError("Severidad no válida")
    if tecnica is not None and not TECNICA.match(tecnica):
        raise ValueError("Técnica ATT&CK no válida (T1234 o T1234.001)")
    titulo = titulo.strip()[:300]
    if not titulo:
        raise ValueError("El título es obligatorio")
    ids = [int(i) for i in event_ids][:1000]
    marca = clave or huella(ts_evento, host, user_name, src_ip, detalle, ids)
    with pool.connection() as conn, conn.transaction():
        fila = conn.execute(
            "INSERT INTO consola_app.alertas (regla, titulo, severidad, tecnica, ts_evento, host, "
            "user_name, src_ip, detalle, event_ids, huella) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (regla, huella) DO NOTHING RETURNING id",
            (regla, titulo, severidad, tecnica, ts_evento, host, user_name, src_ip,
             None if detalle is None else str(detalle)[:4000], ids, marca)).fetchone()
        if fila is None:
            return None
        _auditar(conn, autor, "crear_alerta", fila["id"], regla)
        return fila["id"]


def cambiar_estado(pool: ConnectionPool, *, usuario: str, rol: str, alerta_id: int,
                   nuevo: str) -> None:
    if nuevo not in permisos.ESTADOS:
        raise ValueError("Estado no válido")
    permitido = False
    with pool.connection() as conn, conn.transaction():
        fila = conn.execute("SELECT estado, asignada_a FROM consola_app.alertas "
                            "WHERE id = %s FOR UPDATE", (alerta_id,)).fetchone()
        if fila is None:
            raise Denegado("La alerta no existe")
        cambio = f"{fila['estado']}->{nuevo}"
        if permisos.puede_cambiar_estado(rol, usuario, fila["asignada_a"], fila["estado"], nuevo):
            permitido = True
            # Un analista que coge una alerta nueva se la queda asignada.
            asignada = fila["asignada_a"]
            if rol == "analista" and nuevo == "en_investigacion" and asignada is None:
                asignada = usuario
            conn.execute("UPDATE consola_app.alertas SET estado = %s, asignada_a = %s, "
                         "actualizada = now() WHERE id = %s", (nuevo, asignada, alerta_id))
            _auditar(conn, usuario, "estado", alerta_id, cambio)
        else:
            # Se audita dentro de la transacción y se deniega DESPUÉS del commit, para que el
            # registro del intento no se pierda con un rollback.
            _auditar(conn, usuario, "denegado_estado", alerta_id, cambio)
    if not permitido:
        raise Denegado("No puedes hacer ese cambio de estado en esta alerta")


def asignar(pool: ConnectionPool, *, usuario: str, rol: str, alerta_id: int,
            a_quien: str | None) -> None:
    if not permisos.puede_asignar(rol):
        raise Denegado("Solo el responsable asigna alertas")
    with pool.connection() as conn, conn.transaction():
        n = conn.execute("UPDATE consola_app.alertas SET asignada_a = %s, actualizada = now() "
                         "WHERE id = %s", (a_quien, alerta_id)).rowcount
        if n != 1:
            raise Denegado("La alerta no existe")
        _auditar(conn, usuario, "asignar", alerta_id, a_quien)


def anotar(pool: ConnectionPool, *, usuario: str, rol: str, alerta_id: int, texto: str) -> None:
    texto = texto.strip()
    if not 1 <= len(texto) <= 4000:
        raise ValueError("La nota debe tener entre 1 y 4000 caracteres")
    with pool.connection() as conn, conn.transaction():
        fila = conn.execute("SELECT estado, asignada_a FROM consola_app.alertas "
                            "WHERE id = %s FOR UPDATE", (alerta_id,)).fetchone()
        if fila is None:
            raise Denegado("La alerta no existe")
        permitido = permisos.puede_anotar(rol, usuario, fila["asignada_a"], fila["estado"])
        if permitido:
            conn.execute("INSERT INTO consola_app.notas (alerta_id, autor, texto) "
                         "VALUES (%s, %s, %s)", (alerta_id, usuario, texto))
            _auditar(conn, usuario, "nota", alerta_id, None)
        else:
            _auditar(conn, usuario, "denegado_nota", alerta_id, None)
    if not permitido:
        raise Denegado("No puedes añadir notas a esta alerta")


def usuarios(pool: ConnectionPool) -> list[str]:
    with pool.connection() as conn:
        return [f["usuario"] for f in conn.execute(
            "SELECT usuario FROM consola_app.usuarios WHERE activo ORDER BY 1").fetchall()]


def auditoria(pool: ConnectionPool, rol: str) -> list[dict]:
    if not permisos.puede_ver_auditoria(rol):
        raise Denegado("Solo el responsable ve la auditoría")
    with pool.connection() as conn:
        return list(conn.execute("SELECT ts, usuario, accion, objeto, detalle "
                                 "FROM consola_app.auditoria ORDER BY ts DESC LIMIT 2000"
                                 ).fetchall())


def conteo_tecnicas(pool: ConnectionPool, incluir_cerradas: bool) -> list[dict]:
    with pool.connection() as conn:
        return list(conn.execute(
            "SELECT tecnica, count(*) AS n FROM consola_app.alertas "
            "WHERE tecnica IS NOT NULL AND (%s OR estado <> 'cerrada') GROUP BY 1",
            (incluir_cerradas,)).fetchall())


def _auditar(conn, usuario: str, accion: str, alerta_id, detalle) -> None:
    conn.execute("INSERT INTO consola_app.auditoria (usuario, accion, objeto, detalle) "
                 "VALUES (%s, %s, %s, %s)",
                 (usuario, accion, f"alerta:{alerta_id}",
                  None if detalle is None else str(detalle)))
