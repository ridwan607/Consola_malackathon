"""Utilidades de despliegue.

    python -m consola.cli crear-usuario ana analista     # pide la contraseña sin eco
    python -m consola.cli ejecutar-reglas                 # lanza app/reglas/*.sql
"""

from __future__ import annotations

import argparse
import getpass
import sys

from consola import auth, config, db, detector, permisos


def crear_usuario(usuario: str, rol: str) -> int:
    if rol not in permisos.ROLES:
        print(f"Rol no válido: {rol}", file=sys.stderr)
        return 1
    password = getpass.getpass(f"Contraseña para {usuario}: ")
    if password != getpass.getpass("Repite la contraseña: "):
        print("No coinciden", file=sys.stderr)
        return 1
    hash_ = auth.hashear(password)
    cfg = config.cargar()
    pool = db.crear_pool(cfg.dsn_app, cfg.timeout_ms, solo_lectura=False)
    db.ejecutar(pool,
                "INSERT INTO consola_app.usuarios (usuario, rol, hash) VALUES (%s, %s, %s) "
                "ON CONFLICT (usuario) DO UPDATE SET rol = EXCLUDED.rol, hash = EXCLUDED.hash, "
                "intentos = 0, bloqueado_hasta = NULL, activo = true",
                (usuario.strip().lower(), rol, hash_))
    print(f"Usuario {usuario} ({rol}) listo")
    return 0


def ejecutar_reglas() -> int:
    cfg = config.cargar()
    lectura = db.crear_pool(cfg.dsn_lectura, cfg.timeout_ms, solo_lectura=True)
    app = db.crear_pool(cfg.dsn_app, cfg.timeout_ms, solo_lectura=False)
    for regla, n in detector.ejecutar(lectura, app, usuario="detector",
                                      rol="responsable").items():
        print(f"{regla}: {n}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="consola.cli")
    sub = p.add_subparsers(dest="orden", required=True)
    cu = sub.add_parser("crear-usuario")
    cu.add_argument("usuario")
    cu.add_argument("rol", choices=permisos.ROLES)
    sub.add_parser("ejecutar-reglas")
    args = p.parse_args(argv)
    if args.orden == "crear-usuario":
        return crear_usuario(args.usuario, args.rol)
    return ejecutar_reglas()


if __name__ == "__main__":
    sys.exit(main())
