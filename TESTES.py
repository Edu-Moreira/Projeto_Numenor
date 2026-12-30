"""
TESTES: garante que a cota não usa o futuro e que as contas fecham.

Uso:
    python TESTES.py
"""
import os

# Uma thread por processo: sem isso os processos disputam o processador
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from config import BENCHMARK_PESOS
from FUNDO import PASTA, carregar_dados, simular, simular_v5
from TILT import ACOES, NUCLEO, Regras

INICIO = "2018-12-31"
CORTE = "2020-03-31"                    # no meio da crise da Covid


def testar_v5():
    import PESQUISA as pq

    precos = pq.precos_longos()[:"2020-12-31"]
    diario, carteiras, decisoes = simular_v5(inicio=INICIO, precos=precos)
    rng = np.random.default_rng(0)
    falso = precos.copy()
    futuro = falso.index > CORTE
    falso.loc[futuro] *= rng.lognormal(0, 0.1, falso.loc[futuro].shape)
    outro = simular_v5(inicio=INICIO, precos=falso)[0]
    assert np.allclose(diario.loc[:CORTE, "fundo"], outro.loc[:CORTE, "fundo"], atol=1e-10)
    assert not np.allclose(diario["fundo"], outro["fundo"])
    print("ok  v5: a cota não usa o futuro")

    assert np.allclose(carteiras.sum(axis=1), 1) and (carteiras >= 0).all().all()
    assert ((carteiras["ACWI"] - 0.6).abs() <= pq.DESVIO_ACOES + 1e-9).all()
    assert (decisoes["te"] <= pq.TE_FUNDO + 1e-6).all()
    print("ok  v5: pesos e tracking error respeitados")

    # Refaz o retorno ativo por fora do motor: desvio x (ACWI - AGG), menos o custo
    ret = precos.ffill().pct_change(fill_method=None)
    desvio = (carteiras["ACWI"] - 0.6).reindex(diario.index).ffill().shift(1).fillna(0)
    simples = (desvio * (ret["ACWI"] - ret["AGG"]).reindex(diario.index) - diario["custo"]).mean()
    assert abs(simples - (diario["fundo"] - diario["bench"]).mean()) * 252 < 3e-4
    print("ok  v5: cálculo independente confirma o excesso")


def testar_v4():
    precos, rend = carregar_dados()
    precos, rend = precos[:"2020-12-31"], rend[:"2020-12-31"]
    diario, carteiras, decisoes = simular(precos, rend, inicio=INICIO)

    # 1. Trocar todo o futuro por ruído não pode mudar a cota até o corte
    rng = np.random.default_rng(0)
    falso, rend_falso = precos.copy(), rend.copy()
    futuro = falso.index > CORTE
    falso.loc[futuro] *= rng.lognormal(0, 0.1, falso.loc[futuro].shape)
    rend_falso.loc[futuro] *= rng.lognormal(0, 0.5, rend_falso.loc[futuro].shape)
    outro, _, _ = simular(falso, rend_falso, inicio=INICIO)
    assert np.allclose(diario.loc[:CORTE, "fundo"], outro.loc[:CORTE, "fundo"], atol=1e-10)
    assert not np.allclose(diario["fundo"], outro["fundo"])
    print("ok  a cota não usa o futuro")

    # 2. A soma das contribuições explica todo o retorno ativo
    soma = diario[["paises", "renda_fixa", "alocacao"]].sum(axis=1)
    assert np.allclose(diario["fundo_bruto"] - diario["bench"], soma, atol=1e-12)
    print("ok  a atribuição fecha")

    # 3. Limites da carteira
    regras = Regras()
    assert np.allclose(carteiras.sum(axis=1), 1) and (carteiras >= 0).all().all()
    assert (carteiras.drop(columns=NUCLEO) <= regras.teto_por_etf + 1e-3).all().all()
    acoes = carteiras[ACOES + ["ACWI"]].sum(axis=1) - BENCHMARK_PESOS["ACWI"]
    assert (acoes.abs() <= regras.desvio_classe + 1e-3).all()
    assert (decisoes["te"] <= regras.te_alvo + 2e-4).all()
    print("ok  pesos, tetos e tracking error respeitados")

    # 4. Sem sinais, o fundo é o próprio benchmark
    neutro, _, _ = simular(precos, rend, Regras(
        usar_paises=False, usar_renda_fixa=False, usar_tendencia=False), INICIO)
    assert np.allclose(neutro["fundo"], neutro["bench"], atol=2e-4)
    print("ok  sem sinal, o fundo replica o benchmark")


def testar_divulgacao():
    """Finge que o fundo estreou em 02/01/2018 e confere a cota pública e os eventos."""
    import DIVULGACAO as dv

    ler = lambda n: pd.read_csv(PASTA / "dados" / n, index_col=0, parse_dates=True)
    diario, carteiras, decisoes = ler("cota.csv")[:"2020-12-31"], ler("carteiras.csv"), ler("decisoes.csv")
    real, dv.ESTREIA = dv.ESTREIA, pd.Timestamp("2018-01-02")
    try:
        antes, vivo = dv.separar(diario)
        c = dv.cotas(vivo)
        assert antes.index[-1].year == 2017 and tuple(c.iloc[0]) == (100, 100)
        esperado = 100 * (1 - dv.CUSTO) * (1 + diario.loc[diario.index > dv.ESTREIA, "fundo"]).prod()
        assert abs(c["fundo"].iloc[-1] - esperado) < 1e-8
        print("ok  cota pública: começa em 100 e paga a montagem")

        lista = dv.eventos(vivo, carteiras[:"2020-12-31"], decisoes)
        corte = vivo[:CORTE]
        curta = dv.eventos(corte, carteiras[:CORTE], decisoes)
        limpa = lambda l: [{k: v for k, v in e.items() if k != "pode_mudar"} for e in l if e["data"] < "2020-03-31"]
        assert limpa(lista) == limpa(curta) and len({e["id"] for e in lista}) == len(lista)
        print("ok  diário: um evento passado não muda com o futuro")
    finally:
        dv.ESTREIA = real


def main():
    # Os testes não dependem uns dos outros
    with ProcessPoolExecutor(max_workers=3) as pool:
        for tarefa in [pool.submit(t) for t in (testar_v5, testar_v4, testar_divulgacao)]:
            tarefa.result()


if __name__ == "__main__":
    main()
