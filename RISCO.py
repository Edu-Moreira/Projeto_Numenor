"""
RISCO: covariância dos ETFs, estimada só com o passado.
"""
import pandas as pd
from sklearn.covariance import LedoitWolf

DIAS_UTEIS = 252


def covariancia(retornos, janela=504):
    """Covariância anualizada com encolhimento de Ledoit-Wolf."""
    amostra = retornos.tail(janela).dropna()
    # Sem subtrair a média: em dados diários ela é só ruído
    matriz = LedoitWolf(assume_centered=True).fit(amostra.to_numpy())
    return pd.DataFrame(DIAS_UTEIS * matriz.covariance_,
                        index=retornos.columns, columns=retornos.columns)
