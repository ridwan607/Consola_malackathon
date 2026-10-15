"""Control de acceso por rol y por objeto (alerta). Funciones puras: fáciles de probar.

- analista: trabaja alertas nuevas o asignadas a sí mismo; no reabre ni reasigna.
- responsable: todo, incluido asignar, reabrir, ejecutar reglas y ver la auditoría.
"""

from __future__ import annotations

ROLES = ("analista", "responsable")
ESTADOS = ("nueva", "en_investigacion", "cerrada")
ETIQUETA_ESTADO = {"nueva": "Nueva", "en_investigacion": "En investigación", "cerrada": "Cerrada"}

TRANSICIONES = {
    ("nueva", "en_investigacion"),
    ("nueva", "cerrada"),
    ("en_investigacion", "cerrada"),
    ("en_investigacion", "nueva"),
    ("cerrada", "en_investigacion"),
}


def _es_suya(usuario: str, asignada_a: str | None) -> bool:
    return asignada_a is None or asignada_a == usuario


def puede_cambiar_estado(rol: str, usuario: str, asignada_a: str | None,
                         actual: str, nuevo: str) -> bool:
    if (actual, nuevo) not in TRANSICIONES:
        return False
    if rol == "responsable":
        return True
    if rol != "analista":
        return False
    if actual == "cerrada":
        return False  # reabrir es cosa del responsable
    if actual == "nueva":
        return _es_suya(usuario, asignada_a)
    return asignada_a == usuario


def puede_anotar(rol: str, usuario: str, asignada_a: str | None, estado: str) -> bool:
    if rol == "responsable":
        return True
    return rol == "analista" and estado != "cerrada" and _es_suya(usuario, asignada_a)


def puede_asignar(rol: str) -> bool:
    return rol == "responsable"


def puede_crear_alerta(rol: str) -> bool:
    return rol in ROLES


def puede_ejecutar_reglas(rol: str) -> bool:
    return rol == "responsable"


def puede_ver_auditoria(rol: str) -> bool:
    return rol == "responsable"
