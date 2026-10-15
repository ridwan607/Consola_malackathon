"""Tests de consola/consultas.py: construcción de SQL parametrizado y filtros."""

from datetime import datetime

import pytest

from consola import consultas
from consola.consultas import FiltroEventos

DESDE = datetime(2026, 10, 1, 8, 0)
HASTA = datetime(2026, 10, 1, 9, 0)

# Payloads hostiles: ninguno debe acabar dentro del texto SQL.
PAYLOAD_USUARIO = "x'; DROP TABLE consola.v_eventos;--"
PAYLOAD_EQUIPO = "<script>alert(1)</script>"
PAYLOAD_IP = "' OR 1=1 --"
PAYLOAD_TEXTO = "%_\\"


def test_where_sin_filtros_solo_acota_el_rango_temporal():
    where, params = consultas.where_eventos(FiltroEventos(DESDE, HASTA))
    assert where == "ts >= %s AND ts < %s"
    assert params == [DESDE, HASTA]


def test_where_con_todos_los_filtros_añade_una_condicion_por_filtro():
    filtro = FiltroEventos(
        DESDE,
        HASTA,
        usuario="ana",
        equipo="PC-01",
        ip="10.0.0.5",
        texto="powershell",
        fuentes=("edr", "winsec"),
    )
    where, params = consultas.where_eventos(filtro)
    assert "user_name = %s" in where
    assert "host = %s" in where
    assert "(src_ip = %s OR dst_ip = %s)" in where
    assert "(detalle ILIKE %s OR domain_name ILIKE %s)" in where
    assert "source = ANY(%s)" in where
    # Orden de parámetros: rango, usuario, equipo, ip (x2), texto (x2), fuentes
    assert params == [
        DESDE,
        HASTA,
        "ana",
        "PC-01",
        "10.0.0.5",
        "10.0.0.5",
        "%powershell%",
        "%powershell%",
        ["edr", "winsec"],
    ]


def test_where_recorta_espacios_de_los_filtros():
    _, params = consultas.where_eventos(
        FiltroEventos(DESDE, HASTA, usuario="  ana  ", equipo=" PC-01 ")
    )
    assert "ana" in params
    assert "PC-01" in params


def test_filtros_vacios_no_generan_condiciones():
    filtro = FiltroEventos(DESDE, HASTA, usuario="", equipo=None, ip="", texto=None)
    where, params = consultas.where_eventos(filtro)
    assert where == "ts >= %s AND ts < %s"
    assert len(params) == 2


def test_hasta_igual_o_anterior_a_desde_lanza_valueerror():
    with pytest.raises(ValueError):
        consultas.where_eventos(FiltroEventos(DESDE, DESDE))
    with pytest.raises(ValueError):
        consultas.where_eventos(FiltroEventos(HASTA, DESDE))


def test_fuente_no_valida_lanza_valueerror():
    with pytest.raises(ValueError, match="Fuente no válida"):
        consultas.where_eventos(FiltroEventos(DESDE, HASTA, fuentes=("firewall", "inventada")))


def test_linea_temporal_sin_filtros_ordena_y_limita():
    sql, params = consultas.sql_linea_temporal(FiltroEventos(DESDE, HASTA), limite=200)
    assert sql.startswith("SELECT event_id, ts, source")
    assert "FROM consola.v_eventos WHERE ts >= %s AND ts < %s" in sql
    assert sql.endswith("ORDER BY ts DESC LIMIT %s")
    assert params == [DESDE, HASTA, 200]


def test_linea_temporal_con_todos_los_filtros_pasa_el_limite_al_final():
    filtro = FiltroEventos(DESDE, HASTA, usuario="ana", fuentes=("vpn",))
    sql, params = consultas.sql_linea_temporal(filtro, limite=50)
    assert sql.count("%s") == len(params) == 5
    assert params[-1] == 50


def test_volumen_sin_filtros_usa_la_unidad_traducida():
    sql, params = consultas.sql_volumen(FiltroEventos(DESDE, HASTA), unidad="hora")
    assert params == ["hour", DESDE, HASTA]
    assert "date_trunc(%s, ts)" in sql
    assert "GROUP BY 1, 2 ORDER BY 1" in sql


@pytest.mark.parametrize(
    ("entrada", "esperada"), [("minuto", "minute"), ("hora", "hour"), ("día", "day")]
)
def test_volumen_traduce_cada_unidad_valida(entrada, esperada):
    _, params = consultas.sql_volumen(FiltroEventos(DESDE, HASTA), unidad=entrada)
    assert params[0] == esperada


def test_volumen_con_todos_los_filtros_cuadra_marcadores_y_parametros():
    filtro = FiltroEventos(
        DESDE, HASTA, usuario="ana", equipo="PC-01", ip="10.0.0.5", texto="x", fuentes=("dns",)
    )
    sql, params = consultas.sql_volumen(filtro, unidad="día")
    assert sql.count("%s") == len(params)


def test_volumen_unidad_no_valida_lanza_valueerror():
    with pytest.raises(ValueError, match="Unidad no válida"):
        consultas.sql_volumen(FiltroEventos(DESDE, HASTA), unidad="semana")


# --- Seguridad: los datos del usuario nunca se interpolan en el SQL -----------------------


def _filtro_hostil() -> FiltroEventos:
    return FiltroEventos(
        DESDE,
        HASTA,
        usuario=PAYLOAD_USUARIO,
        equipo=PAYLOAD_EQUIPO,
        ip=PAYLOAD_IP,
        texto=PAYLOAD_TEXTO,
    )


@pytest.mark.parametrize(
    "generar",
    [
        lambda f: consultas.where_eventos(f)[0],
        lambda f: consultas.sql_linea_temporal(f, limite=10)[0],
        lambda f: consultas.sql_volumen(f, unidad="minuto")[0],
    ],
    ids=["where", "linea_temporal", "volumen"],
)
def test_payloads_hostiles_no_aparecen_en_el_sql(generar):
    texto_sql = generar(_filtro_hostil())
    for payload in (PAYLOAD_USUARIO, PAYLOAD_EQUIPO, PAYLOAD_IP, PAYLOAD_TEXTO):
        assert payload not in texto_sql
    assert "DROP" not in texto_sql
    assert "<script>" not in texto_sql


def test_payloads_hostiles_viajan_como_parametros():
    _, params = consultas.where_eventos(_filtro_hostil())
    assert PAYLOAD_USUARIO in params
    assert PAYLOAD_EQUIPO in params
    assert PAYLOAD_IP in params
    # El texto libre se convierte en patrón ILIKE literal: % _ y \ quedan escapados.
    assert "%\\%\\_\\\\%" in params  # %%_\ escapado -> %\%\_\\%


def test_payload_de_ip_va_a_params_en_ambas_columnas():
    _, params = consultas.where_eventos(FiltroEventos(DESDE, HASTA, ip=PAYLOAD_IP))
    assert params.count(PAYLOAD_IP) == 2  # src_ip y dst_ip


@pytest.mark.parametrize(
    "generar",
    [
        lambda f: consultas.sql_linea_temporal(f, limite=10),
        lambda f: consultas.sql_volumen(f, unidad="hora"),
    ],
    ids=["linea_temporal", "volumen"],
)
def test_numero_de_marcadores_coincide_con_len_params(generar):
    sql, params = generar(_filtro_hostil())
    assert sql.count("%s") == len(params)


def test_usuario_solo_espacios_no_filtra_por_cadena_vacia():
    # Un filtro de solo espacios se ignora en vez de buscar user_name = ''
    where, _ = consultas.where_eventos(FiltroEventos(DESDE, HASTA, usuario="   "))
    assert "user_name" not in where


def test_ip_solo_espacios_no_filtra_por_cadena_vacia():
    where, _ = consultas.where_eventos(FiltroEventos(DESDE, HASTA, ip="  "))
    assert "src_ip" not in where
