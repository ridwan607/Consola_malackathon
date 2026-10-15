"""Autenticación: usuarios en consola_app.usuarios con hash bcrypt y bloqueo por intentos."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
from psycopg_pool import ConnectionPool

MAX_INTENTOS = 5
BLOQUEO = timedelta(minutes=15)
LONGITUD_MINIMA = 12
# Hash de relleno: se compara aunque el usuario no exista para no filtrar cuáles existen.
_HASH_RELLENO = bcrypt.hashpw(b"relleno-no-usar", bcrypt.gensalt(rounds=12))


def hashear(password: str) -> str:
    validar_password(password)
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


def validar_password(password: str) -> None:
    if len(password) < LONGITUD_MINIMA:
        raise ValueError(f"La contraseña debe tener al menos {LONGITUD_MINIMA} caracteres")
    if len(password.encode("utf-8")) > 72:
        raise ValueError("La contraseña no puede superar 72 bytes (límite de bcrypt)")


def comprobar(password: str, hash_guardado: str | None) -> bool:
    candidato = password.encode("utf-8")[:72]
    if hash_guardado is None:
        bcrypt.checkpw(candidato, _HASH_RELLENO)
        return False
    return bcrypt.checkpw(candidato, hash_guardado.encode("ascii"))


def tras_fallo(intentos: int, ahora: datetime) -> tuple[int, datetime | None]:
    """Nuevo (intentos, bloqueado_hasta) tras un fallo de contraseña."""
    intentos += 1
    if intentos >= MAX_INTENTOS:
        return 0, ahora + BLOQUEO
    return intentos, None


def bloqueado(bloqueado_hasta: datetime | None, ahora: datetime) -> bool:
    return bloqueado_hasta is not None and bloqueado_hasta > ahora


def iniciar_sesion(pool: ConnectionPool, usuario: str, password: str) -> str | None:
    """Devuelve el rol si las credenciales son válidas; None en cualquier otro caso."""
    usuario = usuario.strip().lower()
    ahora = datetime.now(timezone.utc)
    with pool.connection() as conn, conn.transaction():
        fila = conn.execute(
            "SELECT rol, hash, intentos, bloqueado_hasta, activo FROM consola_app.usuarios "
            "WHERE usuario = %s FOR UPDATE", (usuario,)).fetchone()
        if fila is None or not fila["activo"]:
            comprobar(password, None)
            _auditar(conn, usuario, "login_fallido", "usuario desconocido o inactivo")
            return None
        if bloqueado(fila["bloqueado_hasta"], ahora):
            comprobar(password, None)
            _auditar(conn, usuario, "login_bloqueado", None)
            return None
        if comprobar(password, fila["hash"]):
            conn.execute("UPDATE consola_app.usuarios SET intentos = 0, bloqueado_hasta = NULL "
                         "WHERE usuario = %s", (usuario,))
            _auditar(conn, usuario, "login", None)
            return fila["rol"]
        intentos, hasta = tras_fallo(fila["intentos"], ahora)
        conn.execute("UPDATE consola_app.usuarios SET intentos = %s, bloqueado_hasta = %s "
                     "WHERE usuario = %s", (intentos, hasta, usuario))
        _auditar(conn, usuario, "login_fallido", "contraseña incorrecta")
        return None


def _auditar(conn, usuario: str, accion: str, detalle: str | None) -> None:
    conn.execute("INSERT INTO consola_app.auditoria (usuario, accion, objeto, detalle) "
                 "VALUES (%s, %s, 'sesion', %s)", (usuario[:64], accion, detalle))
