"""Tests de consola/seguro.py: escapado, limpieza de control, CSV y patrones LIKE."""

import csv
import io

import pandas as pd

from consola import seguro


def test_etiqueta_escapa_etiquetas_html():
    salida = seguro.etiqueta("<script>alert(1)</script>")
    assert "<" not in salida and ">" not in salida
    assert salida == "&lt;script&gt;alert(1)&lt;/script&gt;"


def test_etiqueta_escapa_comillas_simples_y_dobles():
    salida = seguro.etiqueta("""a"b'c""")
    assert '"' not in salida
    assert "'" not in salida
    assert "&quot;" in salida and "&#x27;" in salida


def test_etiqueta_trunca_con_puntos_suspensivos_al_maximo():
    salida = seguro.etiqueta("a" * 100, maximo=10)
    assert salida == "aaaaaaaaa…"
    assert len(salida) == 10


def test_etiqueta_no_trunca_textos_cortos():
    assert seguro.etiqueta("corto", maximo=10) == "corto"


def test_etiqueta_limite_por_defecto_es_80():
    assert len(seguro.etiqueta("b" * 200)) == 80


def test_etiqueta_acepta_no_textos():
    assert seguro.etiqueta(None) == ""
    assert seguro.etiqueta(42) == "42"


def test_sin_control_elimina_nulos_y_escape_ansi():
    assert seguro.sin_control("a\x00b\x1bc") == "abc"


def test_sin_control_elimina_override_bidi_u202e():
    # U+202E (RLO) invierte visualmente el texto que le sigue: spoofing de nombres de fichero.
    assert seguro.sin_control("invoice‮gpj.exe") == "invoicegpj.exe"


def test_sin_control_elimina_aislados_bidi():
    assert seguro.sin_control("a⁦b⁩c") == "abc"


def test_sin_control_conserva_tabulador_y_saltos_de_linea():
    assert seguro.sin_control("linea1\nlinea2\tcol") == "linea1\nlinea2\tcol"


def test_sin_control_none_devuelve_cadena_vacia():
    assert seguro.sin_control(None) == ""


def _leer_csv(datos: bytes) -> list[list[str]]:
    return list(csv.reader(io.StringIO(datos.decode("utf-8"), newline="")))


def test_csv_seguro_neutraliza_formulas_con_apostrofo():
    df = pd.DataFrame(
        {"campo": ['=HYPERLINK("http://x")', "+1+1", "-2", "@SUM(A1)", "\tcmd", "\rcmd"]}
    )
    filas = _leer_csv(seguro.csv_seguro(df))
    valores = [fila[0] for fila in filas[1:]]
    assert valores == ['\'=HYPERLINK("http://x")', "'+1+1", "'-2", "'@SUM(A1)", "'\tcmd", "'\rcmd"]


def test_csv_seguro_deja_intactas_las_celdas_normales():
    df = pd.DataFrame({"a": ["normal", "a=b", "texto-con-guion", ""], "n": [5, -3, 0, 7]})
    filas = _leer_csv(seguro.csv_seguro(df))
    assert filas[0] == ["a", "n"]
    assert [f[0] for f in filas[1:]] == ["normal", "a=b", "texto-con-guion", ""]
    # Los números no son texto: no se les antepone nada.
    assert [f[1] for f in filas[1:]] == ["5", "-3", "0", "7"]


def test_csv_seguro_no_modifica_el_dataframe_original():
    df = pd.DataFrame({"a": ["=1+1"]})
    seguro.csv_seguro(df)
    assert df.loc[0, "a"] == "=1+1"


def test_csv_seguro_no_incluye_el_indice():
    df = pd.DataFrame({"a": ["x"]}, index=[99])
    assert _leer_csv(seguro.csv_seguro(df)) == [["a"], ["x"]]


def test_patron_like_envuelve_en_comodines():
    assert seguro.patron_like("ana") == "%ana%"


def test_patron_like_escapa_porcentaje_guion_bajo_y_barra_invertida():
    # Entrada: 50%_a\b  ->  %50\%\_a\\b%
    assert seguro.patron_like("50%_a\\b") == "%50\\%\\_a\\\\b%"


def test_patron_like_escapa_la_barra_antes_que_los_comodines():
    # Si la barra se escapara después, la barra añadida por el escape de % se duplicaría.
    assert seguro.patron_like("%") == "%\\%%"
