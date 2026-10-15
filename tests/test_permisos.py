"""Tests de consola/permisos.py: matriz de permisos por rol y objeto."""

import pytest

from consola import permisos

ANA = "ana"
OTRO = "luis"
RITA = "rita"

# (rol, usuario, asignada_a, actual, nuevo, esperado)
MATRIZ_CAMBIO_ESTADO = [
    # Analista sobre alerta nueva sin asignar: puede tomarla y cerrarla.
    ("analista", ANA, None, "nueva", "en_investigacion", True),
    ("analista", ANA, None, "nueva", "cerrada", True),
    # Analista sobre alerta nueva asignada a sí mismo.
    ("analista", ANA, ANA, "nueva", "en_investigacion", True),
    ("analista", ANA, ANA, "nueva", "cerrada", True),
    # Analista sobre alerta nueva asignada a otro: no.
    ("analista", ANA, OTRO, "nueva", "en_investigacion", False),
    ("analista", ANA, OTRO, "nueva", "cerrada", False),
    # Analista sobre alerta en investigación suya: cerrar o devolver a nueva.
    ("analista", ANA, ANA, "en_investigacion", "cerrada", True),
    ("analista", ANA, ANA, "en_investigacion", "nueva", True),
    # Analista sobre alerta en investigación de otro: no.
    ("analista", ANA, OTRO, "en_investigacion", "cerrada", False),
    ("analista", ANA, OTRO, "en_investigacion", "nueva", False),
    # Analista sobre alerta en investigación sin asignar: no (sin dueño no se puede cerrar).
    ("analista", ANA, None, "en_investigacion", "cerrada", False),
    # Analista no puede reabrir una cerrada, ni siquiera la que cerró él.
    ("analista", ANA, ANA, "cerrada", "en_investigacion", False),
    ("analista", ANA, None, "cerrada", "en_investigacion", False),
    ("analista", ANA, OTRO, "cerrada", "en_investigacion", False),
    # Responsable: todas las transiciones válidas, sea quien sea el dueño.
    ("responsable", RITA, None, "nueva", "en_investigacion", True),
    ("responsable", RITA, None, "nueva", "cerrada", True),
    ("responsable", RITA, OTRO, "en_investigacion", "nueva", True),
    ("responsable", RITA, OTRO, "en_investigacion", "cerrada", True),
    ("responsable", RITA, OTRO, "cerrada", "en_investigacion", True),
    # Transiciones no permitidas: ni siquiera el responsable puede saltárselas.
    ("responsable", RITA, None, "nueva", "nueva", False),
    ("responsable", RITA, None, "en_investigacion", "en_investigacion", False),
    ("responsable", RITA, None, "cerrada", "cerrada", False),
    ("responsable", RITA, None, "cerrada", "nueva", False),
    ("responsable", RITA, None, "nueva", "estado_inventado", False),
    ("responsable", RITA, None, "estado_inventado", "cerrada", False),
    # Analista con transición no permitida.
    ("analista", ANA, None, "nueva", "nueva", False),
    ("analista", ANA, ANA, "en_investigacion", "en_investigacion", False),
    # Rol desconocido: denegado aunque la transición sea válida.
    ("invitado", ANA, None, "nueva", "en_investigacion", False),
    ("invitado", ANA, ANA, "en_investigacion", "cerrada", False),
    ("", ANA, None, "nueva", "cerrada", False),
    ("Responsable", RITA, None, "nueva", "cerrada", False),  # sensible a mayúsculas
]


@pytest.mark.parametrize(
    ("rol", "usuario", "asignada", "actual", "nuevo", "esperado"), MATRIZ_CAMBIO_ESTADO
)
def test_puede_cambiar_estado_matriz(rol, usuario, asignada, actual, nuevo, esperado):
    assert permisos.puede_cambiar_estado(rol, usuario, asignada, actual, nuevo) is esperado


@pytest.mark.parametrize(
    ("rol", "usuario", "asignada", "estado", "esperado"),
    [
        ("responsable", RITA, OTRO, "cerrada", True),
        ("analista", ANA, None, "nueva", True),
        ("analista", ANA, ANA, "en_investigacion", True),
        ("analista", ANA, OTRO, "nueva", False),
        ("analista", ANA, ANA, "cerrada", False),
        ("analista", ANA, None, "cerrada", False),
        ("invitado", ANA, None, "nueva", False),
    ],
)
def test_puede_anotar(rol, usuario, asignada, estado, esperado):
    assert permisos.puede_anotar(rol, usuario, asignada, estado) is esperado


@pytest.mark.parametrize(
    ("rol", "esperado"),
    [
        ("responsable", True),
        ("analista", False),
        ("invitado", False),
        ("", False),
    ],
)
def test_puede_asignar_solo_responsable(rol, esperado):
    assert permisos.puede_asignar(rol) is esperado


@pytest.mark.parametrize(
    ("rol", "esperado"),
    [
        ("responsable", True),
        ("analista", True),
        ("invitado", False),
        ("", False),
    ],
)
def test_puede_crear_alerta_para_roles_conocidos(rol, esperado):
    assert permisos.puede_crear_alerta(rol) is esperado


@pytest.mark.parametrize(
    ("rol", "esperado"),
    [
        ("responsable", True),
        ("analista", False),
        ("invitado", False),
    ],
)
def test_puede_ejecutar_reglas_solo_responsable(rol, esperado):
    assert permisos.puede_ejecutar_reglas(rol) is esperado


@pytest.mark.parametrize(
    ("rol", "esperado"),
    [
        ("responsable", True),
        ("analista", False),
        ("invitado", False),
    ],
)
def test_puede_ver_auditoria_solo_responsable(rol, esperado):
    assert permisos.puede_ver_auditoria(rol) is esperado
