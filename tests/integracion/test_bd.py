"""Pruebas de integracion contra una Postgres con el contrato cargado (sql/01 + dev/02).

Se saltan si no existen CONSOLA_TEST_DSN_LECTURA y CONSOLA_TEST_DSN_APP. Ejecutar con:
    python -m pytest -q -m integracion
"""

import os
import uuid
from datetime import UTC, datetime

import pytest
from psycopg import errors as pg_errors

pytestmark = pytest.mark.integracion

if not (os.environ.get("CONSOLA_TEST_DSN_LECTURA") and os.environ.get("CONSOLA_TEST_DSN_APP")):
    pytest.skip("Faltan CONSOLA_TEST_DSN_LECTURA / CONSOLA_TEST_DSN_APP",
                allow_module_level=True)

from consola import alertas, auth, consultas, db, detector  # noqa: E402

TIMEOUT_MS = 15000
PASS = "clave-prueba-12345"  # >= 12 caracteres, solo ASCII
DESDE_DEV = datetime(2026, 9, 14, tzinfo=UTC)
HASTA_DEV = datetime(2026, 9, 15, tzinfo=UTC)


@pytest.fixture(scope="module")
def pool_lectura():
    pool = db.crear_pool(os.environ["CONSOLA_TEST_DSN_LECTURA"], TIMEOUT_MS, solo_lectura=True)
    yield pool
    pool.close()


@pytest.fixture(scope="module")
def pool_app():
    pool = db.crear_pool(os.environ["CONSOLA_TEST_DSN_APP"], TIMEOUT_MS, solo_lectura=False)
    yield pool
    pool.close()


def _crear_usuario(pool, rol: str) -> str:
    nombre = f"t{uuid.uuid4().hex[:10]}"
    db.ejecutar(pool, "INSERT INTO consola_app.usuarios (usuario, rol, hash) "
                      "VALUES (%s, %s, %s)", (nombre, rol, auth.hashear(PASS)))
    return nombre


def _borrar_usuarios(pool, nombres: list[str]) -> None:
    # Un usuario con alertas asignadas o notas no se puede borrar (FK): se deja.
    db.ejecutar(pool, "DELETE FROM consola_app.usuarios u WHERE u.usuario = ANY(%s) "
                      "AND NOT EXISTS (SELECT 1 FROM consola_app.alertas a "
                      "WHERE a.asignada_a = u.usuario) "
                      "AND NOT EXISTS (SELECT 1 FROM consola_app.notas n "
                      "WHERE n.autor = u.usuario)", (nombres,))


def _linea(pool, filtro: consultas.FiltroEventos, limite: int = 5000) -> list[dict]:
    consulta, params = consultas.sql_linea_temporal(filtro, limite)
    return db.filas(pool, consulta, params)


# --- Linea temporal: los filtros son datos, nunca SQL --------------------------------------

def test_payload_sqli_en_usuario_se_trata_como_dato(pool_lectura):
    filtro = consultas.FiltroEventos(
        desde=DESDE_DEV, hasta=HASTA_DEV, usuario="x'; DROP TABLE consola.v_eventos;--")
    filas = _linea(pool_lectura, filtro)
    assert [f["event_id"] for f in filas] == [900002]
    # La tabla sigue existiendo y tiene datos.
    assert db.filas(pool_lectura, "SELECT count(*) AS n FROM consola.v_eventos")[0]["n"] > 0


def test_payload_or_1_1_no_devuelve_filas(pool_lectura):
    filtro = consultas.FiltroEventos(desde=DESDE_DEV, hasta=HASTA_DEV, usuario="' OR 1=1 --")
    assert _linea(pool_lectura, filtro) == []


def test_texto_porcentaje_se_escapa_como_literal(pool_lectura):
    # Sin escapar, '%' coincidiria con todo. Con escapado solo sale lo que contiene '%'.
    filtro = consultas.FiltroEventos(
        desde=datetime(2026, 9, 1, tzinfo=UTC), hasta=datetime(2026, 10, 1, tzinfo=UTC),
        texto="%")
    filas = _linea(pool_lectura, filtro)
    assert all("%" in (f["detalle"] or "") for f in filas)
    assert filas == []  # el seed de desarrollo no tiene '%' en ningun detalle


# --- Roles de base de datos ----------------------------------------------------------------

def test_pool_de_lectura_no_puede_escribir(pool_lectura):
    with pytest.raises((pg_errors.ReadOnlySqlTransaction, pg_errors.InsufficientPrivilege)):
        db.ejecutar(pool_lectura, "INSERT INTO consola.v_usuarios (user_name) VALUES ('x')")
    with pytest.raises((pg_errors.ReadOnlySqlTransaction, pg_errors.InsufficientPrivilege)):
        db.ejecutar(pool_lectura, "CREATE TABLE consola.prueba_no_permitida (a int)")


# --- Autenticacion y alertas con el pool de la aplicacion ----------------------------------

def test_login_ok_ko_y_bloqueo_tras_5_fallos(pool_app):
    u1 = _crear_usuario(pool_app, "analista")
    u2 = _crear_usuario(pool_app, "analista")
    try:
        assert auth.iniciar_sesion(pool_app, u1, PASS) == "analista"
        assert auth.iniciar_sesion(pool_app, u2, "clave-mala-123456") is None
        # Cuatro fallos y un acierto: el acierto reinicia el contador.
        for _ in range(3):
            assert auth.iniciar_sesion(pool_app, u2, "clave-mala-123456") is None
        assert auth.iniciar_sesion(pool_app, u2, PASS) == "analista"
        # Cinco fallos seguidos bloquean la cuenta, tambien con la contraseña correcta.
        for _ in range(5):
            assert auth.iniciar_sesion(pool_app, u2, "clave-mala-123456") is None
        assert auth.iniciar_sesion(pool_app, u2, PASS) is None
        # El bloqueo es por cuenta: la otra sigue entrando.
        assert auth.iniciar_sesion(pool_app, u1, PASS) == "analista"
    finally:
        _borrar_usuarios(pool_app, [u1, u2])


def test_flujo_de_alerta_y_permisos(pool_app):
    a = _crear_usuario(pool_app, "analista")
    b = _crear_usuario(pool_app, "analista")
    r = _crear_usuario(pool_app, "responsable")
    clave = uuid.uuid4().hex
    try:
        alerta_id = alertas.crear(
            pool_app, autor=a, rol="analista", regla="manual", titulo=f"Prueba {clave}",
            severidad="high", tecnica="T1021.002", clave=clave)
        assert alerta_id is not None

        # Coger una alerta nueva la asigna al analista que la coge.
        alertas.cambiar_estado(pool_app, usuario=a, rol="analista", alerta_id=alerta_id,
                               nuevo="en_investigacion")
        assert alertas.obtener(pool_app, alerta_id)["asignada_a"] == a

        # B no puede cerrarla ni anotarla: no es suya.
        with pytest.raises(alertas.Denegado):
            alertas.cambiar_estado(pool_app, usuario=b, rol="analista", alerta_id=alerta_id,
                                   nuevo="cerrada")
        with pytest.raises(alertas.Denegado):
            alertas.anotar(pool_app, usuario=b, rol="analista", alerta_id=alerta_id,
                           texto="intento ajeno")

        # A si puede anotar y cerrar.
        alertas.anotar(pool_app, usuario=a, rol="analista", alerta_id=alerta_id,
                       texto="Revisado por A")
        assert [n["texto"] for n in alertas.notas(pool_app, alerta_id)] == ["Revisado por A"]
        alertas.cambiar_estado(pool_app, usuario=a, rol="analista", alerta_id=alerta_id,
                               nuevo="cerrada")
        assert alertas.obtener(pool_app, alerta_id)["estado"] == "cerrada"

        # A no puede reabrir; el responsable si.
        with pytest.raises(alertas.Denegado):
            alertas.cambiar_estado(pool_app, usuario=a, rol="analista", alerta_id=alerta_id,
                                   nuevo="en_investigacion")
        alertas.cambiar_estado(pool_app, usuario=r, rol="responsable", alerta_id=alerta_id,
                               nuevo="en_investigacion")
        assert alertas.obtener(pool_app, alerta_id)["estado"] == "en_investigacion"
    finally:
        _borrar_usuarios(pool_app, [a, b, r])


# --- Grafo de movimiento lateral ------------------------------------------------------------

def test_rutas_desde_ws_dev_007_llegan_a_srv_dev_db(pool_lectura):
    filas = db.filas(pool_lectura, consultas.SQL_RUTAS_DESDE, (
        datetime(2026, 9, 18, tzinfo=UTC), datetime(2026, 9, 20, tzinfo=UTC),
        "ws-dev-007", 6))
    assert any("srv-dev-db" in f["ruta"] for f in filas)


# --- Motor de reglas ------------------------------------------------------------------------

def test_detector_sin_errores_e_idempotente(pool_lectura, pool_app):
    reglas = detector.cargar()
    assert len(reglas) == 2
    primera = detector.ejecutar(pool_lectura, pool_app, usuario="test", rol="responsable",
                                reglas=reglas)
    assert all(isinstance(v, int) for v in primera.values()), primera
    segunda = detector.ejecutar(pool_lectura, pool_app, usuario="test", rol="responsable",
                                reglas=reglas)
    assert segunda == {regla: 0 for regla in primera}
