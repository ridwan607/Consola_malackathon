"""Tests de consola/auth.py: funciones puras (hash, validación, bloqueo). Sin base de datos."""

from datetime import UTC, datetime, timedelta

import pytest

from consola import auth

AHORA = datetime(2026, 10, 15, 12, 0, tzinfo=UTC)
PASSWORD = "contraseña-segura-1"


def test_hashear_y_comprobar_con_la_contraseña_correcta():
    hash_ = auth.hashear(PASSWORD)
    assert hash_.startswith("$2b$")
    assert auth.comprobar(PASSWORD, hash_) is True


def test_comprobar_rechaza_una_contraseña_incorrecta():
    hash_ = auth.hashear(PASSWORD)
    assert auth.comprobar("otra-contraseña-x", hash_) is False


def test_hashear_no_guarda_la_contraseña_en_claro():
    assert PASSWORD not in auth.hashear(PASSWORD)


def test_comprobar_sin_hash_devuelve_false():
    assert auth.comprobar(PASSWORD, None) is False


def test_hashear_rechaza_contraseñas_demasiado_cortas():
    with pytest.raises(ValueError, match="al menos 12"):
        auth.hashear("corta-11ch")  # 11 caracteres


def test_validar_password_acepta_exactamente_12_caracteres():
    auth.validar_password("a" * 12)  # no debe lanzar


def test_validar_password_rechaza_mas_de_72_bytes():
    # 37 caracteres "é" (2 bytes cada uno en UTF-8) = 74 bytes: supera el límite de bcrypt.
    with pytest.raises(ValueError, match="72 bytes"):
        auth.validar_password("é" * 37)


def test_validar_password_acepta_exactamente_72_bytes():
    auth.validar_password("a" * 72)  # no debe lanzar


def test_tras_fallo_incrementa_intentos_sin_bloquear_antes_del_quinto():
    for intentos_previos in range(auth.MAX_INTENTOS - 1):
        intentos, hasta = auth.tras_fallo(intentos_previos, AHORA)
        assert intentos == intentos_previos + 1
        assert hasta is None


def test_quinto_fallo_bloquea_15_minutos_y_reinicia_el_contador():
    intentos, hasta = auth.tras_fallo(4, AHORA)
    assert intentos == 0
    assert hasta == AHORA + timedelta(minutes=15)


def test_constantes_de_bloqueo():
    assert auth.MAX_INTENTOS == 5
    assert auth.BLOQUEO == timedelta(minutes=15)


def test_bloqueado_sin_fecha_es_falso():
    assert auth.bloqueado(None, AHORA) is False


def test_bloqueado_con_fecha_futura_es_verdadero():
    assert auth.bloqueado(AHORA + timedelta(seconds=1), AHORA) is True


def test_bloqueado_con_fecha_pasada_o_exacta_es_falso():
    assert auth.bloqueado(AHORA - timedelta(seconds=1), AHORA) is False
    assert auth.bloqueado(AHORA, AHORA) is False
