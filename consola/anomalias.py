"""Detección de anomalías de volumen con z-score robusto (mediana y MAD)."""

from __future__ import annotations

import pandas as pd

UMBRAL = 3.5


def zscore_robusto(serie: pd.Series) -> pd.Series:
    mediana = serie.median()
    mad = (serie - mediana).abs().median()
    if mad == 0:
        mad = max(serie.std(ddof=0) / 1.4826, 1e-9)
    return 0.6745 * (serie - mediana) / mad


def marcar(volumen: pd.DataFrame, umbral: float = UMBRAL) -> pd.DataFrame:
    """volumen(t, source, n) -> mismas filas + z y anomalia, calculados por fuente.

    Rellena con 0 los intervalos sin eventos para que un silencio también cuente.
    """
    if volumen.empty:
        return volumen.assign(z=pd.Series(dtype=float), anomalia=pd.Series(dtype=bool))
    rejilla = volumen.pivot_table(index="t", columns="source", values="n",
                                  aggfunc="sum", fill_value=0)
    z = rejilla.apply(zscore_robusto)
    largo = rejilla.stack().rename("n").to_frame()
    largo["z"] = z.stack()
    largo = largo.reset_index()
    largo["anomalia"] = largo["z"].abs() >= umbral
    return largo
