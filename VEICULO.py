"""
VEICULO: versão 6. A fatia de ações passa do ETF ACWI para IVV + IXUS.

Os sinais e a fatia de ações continuam os da versão 5. Muda só o que se compra: dois ETFs
de taxa menor que, juntos, imitam o ACWI. O benchmark continua no ACWI. A troca vale do
primeiro rebalanceamento de 2027 em diante; antes dele, a cota é a da versão 5.

O tracking error de decisoes.csv continua sendo só o dos sinais. A cesta acrescenta um desvio
próprio, medido à parte: o encolhimento de Ledoit-Wolf trata ETFs quase iguais como mais
independentes do que são e daria 2,8% ao ano onde o realizado foi 0,7%.
"""
import numpy as np
import pandas as pd

import PESQUISA as pq

INICIO = "2027-01-01"                   # decidido em 26/12/2026, antes do sinal de dezembro
CESTA = ["IVV", "IXUS"]


def peso_ivv(ret):
    """Peso do IVV que melhor imita o ACWI em 504 pregões; o resto vai em IXUS."""
    r = ret[["ACWI", *CESTA]].tail(pq.JANELA)
    if len(r) < pq.JANELA or r.isna().any().any():
        raise ValueError("Falta histórico para imitar o ACWI com IVV e IXUS.")
    x, y = r["IVV"] - r["IXUS"], r["ACWI"] - r["IXUS"]
    return float(np.clip((x @ y) / (x @ x), 0, 1))


def aplicar(precos, diario, carteiras, inicio=INICIO):
    """Refaz a cota a partir do primeiro rebalanceamento desde `inicio`."""
    trocas = carteiras.index[carteiras.index >= inicio]
    if trocas.empty:
        return diario, carteiras
    diario = diario.copy()
    carteiras = carteiras.reindex(columns=carteiras.columns.union(CESTA, sort=False), fill_value=0.0)
    ret = precos.ffill().pct_change(fill_method=None)

    # Carteira da versão 5 que chega ao dia da troca, já com a variação do mercado
    anterior = carteiras.index[carteiras.index < trocas[0]][-1]
    w = carteiras.loc[anterior].copy()
    for dia in diario.index[diario.index > anterior]:
        r = ret.loc[dia, w.index].fillna(0.0)
        bruto, giro = float(w @ r), 0.0
        cesta = float((w[CESTA] * (r[CESTA] - r["ACWI"])).sum())
        w = w * (1 + r) / (1 + bruto)
        if dia in trocas:
            acoes, p = carteiras.at[dia, "ACWI"], peso_ivv(ret[ret.index < dia])
            novo = carteiras.loc[dia].copy()
            novo[["ACWI", *CESTA]] = 0.0, acoes * p, acoes * (1 - p)
            giro, w = float((novo - w).abs().sum()), novo
            carteiras.loc[dia] = novo
        if dia >= trocas[0]:
            custo = giro * pq.CUSTO
            diario.loc[dia, ["fundo", "giro", "custo", "paises", "alocacao"]] = [
                (1 + bruto) * (1 - custo) - 1, giro, custo, cesta,
                bruto - cesta - diario.at[dia, "bench"]]
    return diario, carteiras
