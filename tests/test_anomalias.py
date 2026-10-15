"""Tests de consola/anomalias.py: z-score robusto sobre volumen por intervalo y fuente."""

from datetime import datetime, timedelta

import pandas as pd

from consola import anomalias


def _volumen(valores: list[int], fuente: str = "firewall") -> pd.DataFrame:
    inicio = datetime(2026, 10, 1, 0, 0)
    return pd.DataFrame(
        {
            "t": [inicio + timedelta(minutes=i) for i in range(len(valores))],
            "source": [fuente] * len(valores),
            "n": valores,
        }
    )


def test_pico_enorme_sobre_serie_plana_se_marca_y_el_resto_no():
    valores = [10] * 59 + [1000]
    resultado = anomalias.marcar(_volumen(valores))

    marcas = resultado.sort_values("t")["anomalia"].tolist()
    assert bool(marcas[-1]) is True
    assert not any(bool(m) for m in marcas[:-1])
    assert int(resultado["anomalia"].sum()) == 1


def test_el_pico_tiene_z_alto_y_el_resto_z_cero():
    resultado = anomalias.marcar(_volumen([10] * 59 + [1000]))
    pico = resultado[resultado["n"] == 1000].iloc[0]
    assert pico["z"] >= anomalias.UMBRAL
    resto = resultado[resultado["n"] == 10]
    assert (resto["z"].abs() < 1e-9).all()


def test_silencio_relleno_con_cero_tambien_puede_marcarse():
    # Serie con ruido y un intervalo de silencio total (0 eventos) entre medias.
    valores = [10, 12, 9, 11, 10, 0, 10, 11, 9, 10, 12, 10]
    resultado = anomalias.marcar(_volumen(valores))
    silencio = resultado[resultado["n"] == 0]
    assert bool(silencio["anomalia"].iloc[0]) is True


def test_cada_fuente_se_calcula_por_separado():
    # La fuente "dns" es plana; "firewall" tiene un pico. Solo el pico debe marcarse.
    firewall = _volumen([10] * 59 + [1000], fuente="firewall")
    dns = _volumen([5] * 60, fuente="dns")
    resultado = anomalias.marcar(pd.concat([firewall, dns], ignore_index=True))
    marcadas = resultado[resultado["anomalia"]]
    assert set(marcadas["source"]) == {"firewall"}
    assert len(marcadas) == 1


def test_resultado_contiene_columnas_z_y_anomalia():
    resultado = anomalias.marcar(_volumen([10, 11, 9, 10]))
    assert {"t", "source", "n", "z", "anomalia"} <= set(resultado.columns)


def test_dataframe_vacio_devuelve_vacio_con_columnas_z_y_anomalia():
    vacio = pd.DataFrame(
        {
            "t": pd.Series(dtype="datetime64[ns]"),
            "source": pd.Series(dtype=str),
            "n": pd.Series(dtype=int),
        }
    )
    resultado = anomalias.marcar(vacio)
    assert resultado.empty
    assert "z" in resultado.columns
    assert "anomalia" in resultado.columns


def test_serie_constante_no_produce_divisiones_por_cero():
    resultado = anomalias.marcar(_volumen([7] * 20))
    assert not resultado["z"].isna().any()
    assert not resultado["anomalia"].any()


def test_zscore_robusto_usa_mad_y_no_se_ve_afectado_por_el_pico_en_la_mediana():
    serie = pd.Series([10.0] * 59 + [1000.0])
    z = anomalias.zscore_robusto(serie)
    assert z.iloc[-1] > anomalias.UMBRAL
    assert (z.iloc[:-1].abs() < 1e-9).all()
