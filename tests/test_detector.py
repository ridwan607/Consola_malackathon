"""Tests de consola/detector.py: parseo de reglas SQL (cabeceras y validaciones)."""

import pytest

from consola import detector

CABECERA = (
    "-- rule_id: R-001\n-- title: Fuerza bruta VPN\n-- technique: T1110.003\n-- severity: high\n"
)


def test_parsear_regla_valida_extrae_metadatos():
    regla = detector.parsear(CABECERA + "SELECT 1 AS x\n", fichero="r001.sql")
    assert regla.rule_id == "R-001"
    assert regla.title == "Fuerza bruta VPN"
    assert regla.technique == "T1110.003"
    assert regla.severity == "high"
    assert regla.fichero == "r001.sql"
    assert regla.sql.endswith("SELECT 1 AS x")


def test_parsear_sin_technique_deja_tecnica_a_none():
    texto = "-- rule_id: R-002\n-- title: Sin técnica\n-- severity: low\nSELECT 1\n"
    assert detector.parsear(texto).technique is None


@pytest.mark.parametrize("cabecera_omitida", ["rule_id", "title", "severity"])
def test_faltan_cabeceras_obligatorias_lanza_valueerror(cabecera_omitida):
    lineas = [
        linea for linea in CABECERA.splitlines(keepends=True) if f"{cabecera_omitida}:" not in linea
    ]
    with pytest.raises(ValueError, match="faltan cabeceras"):
        detector.parsear("".join(lineas) + "SELECT 1\n")


def test_severity_no_valida_lanza_valueerror():
    texto = CABECERA.replace("severity: high", "severity: extreme") + "SELECT 1\n"
    with pytest.raises(ValueError, match="severity no válida"):
        detector.parsear(texto)


@pytest.mark.parametrize("tecnica", ["T1566.1", "T14", "1566", "T1566.001.002", "t1566"])
def test_technique_no_valida_lanza_valueerror(tecnica):
    texto = CABECERA.replace("T1110.003", tecnica) + "SELECT 1\n"
    with pytest.raises(ValueError, match="technique no válida"):
        detector.parsear(texto)


def test_punto_y_coma_intermedio_lanza_valueerror():
    with pytest.raises(ValueError, match="una única consulta"):
        detector.parsear(CABECERA + "SELECT 1; DROP TABLE x\n")


def test_punto_y_coma_final_se_permite_y_se_elimina():
    regla = detector.parsear(CABECERA + "SELECT 1 AS x;\n")
    assert regla.sql.endswith("SELECT 1 AS x")
    assert ";" not in regla.sql


def test_cabeceras_se_reconocen_con_espacios_extra():
    texto = "--   rule_id:   R-009   \n-- title: T\n-- severity: critical\nSELECT 1\n"
    regla = detector.parsear(texto)
    assert regla.rule_id == "R-009"
    assert regla.severity == "critical"
