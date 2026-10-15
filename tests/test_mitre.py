"""Tests de consola/mitre.py: táctica y nombre de técnicas, con caída a la técnica padre."""

import pytest

from consola import mitre


def test_tactica_de_subtecnica_conocida():
    assert mitre.tactica("T1566.001") == "Initial Access"


def test_tactica_de_tecnica_sin_subtecnica():
    assert mitre.tactica("T1486") == "Impact"


def test_subtecnica_desconocida_cae_a_la_tecnica_padre():
    # T1078.002 no está en el catálogo, pero su padre T1078 sí.
    assert mitre.tactica("T1078.002") == "Initial Access"
    assert mitre.nombre("T1078.002") == "Valid Accounts"


def test_tecnica_desconocida_devuelve_none():
    assert mitre.tactica("T9999") is None
    assert mitre.tactica("T9999.001") is None


def test_subtecnica_desconocida_sin_padre_en_catalogo_devuelve_none():
    # T1566.003 no existe en el catálogo y su padre T1566 tampoco.
    assert mitre.tactica("T1566.003") is None


@pytest.mark.parametrize(
    ("tecnica", "esperado"),
    [
        ("T1566.001", "Spearphishing Attachment"),
        ("T1059.001", "PowerShell"),
        ("T1486", "Data Encrypted for Impact"),
    ],
)
def test_nombre_de_tecnica_conocida(tecnica, esperado):
    assert mitre.nombre(tecnica) == esperado


def test_nombre_de_tecnica_desconocida_devuelve_el_propio_identificador():
    assert mitre.nombre("T9999") == "T9999"
    assert mitre.nombre("T9999.001") == "T9999.001"


def test_todas_las_tacticas_del_catalogo_estan_en_la_lista_oficial():
    for _, tactica in mitre.TECNICAS.values():
        assert tactica in mitre.TACTICAS
