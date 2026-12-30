"""
ATUALIZAR: acrescenta os pregões novos à cota. É o que o GitHub Actions roda.

O passado não é reescrito. Só os últimos pregões podem mudar, porque o Yahoo às
vezes corrige um preço ou lança um dividendo com atraso. Se a cota recalculada
divergir do histórico travado, o programa para com erro e não grava nada.

Uso:
    python ATUALIZAR.py
"""
import json
import time

import numpy as np
import pandas as pd

import PESQUISA as pq
import VEICULO
from config import BENCHMARK_PESOS
from FUNDO import PASTA, simular_controle, simular_v5
from TILT import baixar_dados

ATIVOS = ["ACWI", "AGG", "SHY", "SHV", "IVV", "IXUS"]   # tudo o que a versão 6 usa
REVISAVEIS = 5                          # pregões recentes que ainda podem mudar
TOLERANCIA = 5e-4                       # diferença máxima no retorno diário travado
SALTO_MAXIMO = {"ACWI": 0.15, "IVV": 0.15, "IXUS": 0.15, "AGG": 0.06}


def baixar(tentativas=4):
    for i in range(tentativas):
        try:
            return baixar_dados(ATIVOS)[0]
        except Exception as erro:       # o Yahoo recusa pedidos de vez em quando
            if i == tentativas - 1:
                raise
            print(f"Tentativa {i + 1} falhou ({erro}). Nova tentativa em {30 * (i + 1)} s.")
            time.sleep(30 * (i + 1))


def so_pregoes_fechados(precos, agora=None):
    """Tira o pregão em andamento e o final em que falte preço de algum ETF."""
    agora = agora or pd.Timestamp.now(tz="America/New_York")
    if agora.hour < 17:
        precos = precos[precos.index < agora.tz_localize(None).normalize()]
    precos = precos[precos["IVV"].notna()]
    return precos[:precos.dropna().index[-1]]


def conferir_precos(precos):
    recentes = precos.tail(30)
    if recentes.isna().any().any():
        raise ValueError("Falta preço em um pregão recente.")
    saltos = recentes.pct_change(fill_method=None).abs().max()
    for ativo, limite in SALTO_MAXIMO.items():
        if saltos[ativo] > limite:
            raise ValueError(f"{ativo} variou {saltos[ativo]:.1%} em um dia. Confira o preço.")


def juntar(antigo, novo, trava):
    """Linhas travadas vêm do arquivo; as demais, do cálculo novo."""
    # Um ETF que entra na carteira ganha coluna, com zero no passado
    colunas = antigo.columns.union(novo.columns[(novo != 0).any()], sort=False)
    antigo, novo = (t.reindex(columns=colunas, fill_value=0.0) for t in (antigo, novo))
    return pd.concat([antigo[:trava], novo[novo.index > trava]])


def detalhar_decisao(longos, execucao, pesos):
    """Contas do último rebalanceamento, passo a passo, para a página mostrar."""
    p = longos[longos.index < execucao].ffill()
    ret = p.pct_change(fill_method=None)
    direcao = pd.Series({"ACWI": 1.0, "AGG": -1.0})
    r12 = {t: float(pq.ret12(p, t)) for t in ["ACWI", "AGG", "SHY"]}
    acwi = ret["ACWI"].dropna()
    s1, s2 = (float(pq.LIVROS[n](p, ret)[1]) for n in ["Momentum cruzado", "Volatilidade administrada"])
    tau = pq.te_previsto(direcao, ret)
    teto = pq.DESVIO_ACOES
    parcelas = [float(np.clip(s * pq.TE_LIVRO / tau, -teto, teto)) for s in (s1, s2)]
    desvio = sum(parcelas)
    desvio = float(np.clip(desvio, -pq.TE_FUNDO / tau, pq.TE_FUNDO / tau).clip(-teto, teto))
    # A conta mostrada na página tem de dar o peso que o motor escolheu
    acoes = float(pesos.reindex(["ACWI", *VEICULO.CESTA]).sum())
    if abs(BENCHMARK_PESOS["ACWI"] + desvio - acoes) > 1e-6:
        raise ValueError("A conta detalhada não reproduz o peso do fundo.")
    return {"sinal": f"{p.index[-1]:%Y-%m-%d}", "execucao": f"{execucao:%Y-%m-%d}", "r12": r12,
            "s1": s1, "s2": s2, "vol_longa": float(acwi.std() * 252 ** 0.5),
            "vol_curta": float(acwi.tail(21).std() * 252 ** 0.5), "tau": tau,
            "parcelas": parcelas, "desvio": desvio,
            "peso_ivv": float(pesos["IVV"] / acoes) if pesos["ACWI"] == 0 else None}


def atualizar(precos, cota, carteiras, decisoes):
    """Devolve as três tabelas atualizadas e as contas da última decisão."""
    if precos.index[-1] < cota.index[-1]:
        raise ValueError("Os preços baixados terminam antes da cota gravada.")
    conferir_precos(precos)
    pq.carregar_dados = lambda: (precos, None)
    longos = pq.precos_longos()
    diario, cart, dec = simular_v5(precos=longos)
    diario, cart = VEICULO.aplicar(longos, diario, cart)
    diario["controle"] = simular_controle(precos=longos)["fundo"]

    trava = cota.index[-1 - REVISAVEIS]
    colunas = ["fundo", "bench", "controle"]
    if not diario.index[diario.index <= trava].equals(cota[:trava].index):
        raise ValueError("Os pregões do histórico travado mudaram.")
    dif = (diario.loc[:trava, colunas] - cota.loc[:trava, colunas]).abs().max(axis=1)
    if dif.max() > TOLERANCIA:
        raise ValueError(f"O histórico travado mudou {dif.max():.3%} em {dif.idxmax():%d/%m/%Y}.")

    nova = juntar(cota, diario, trava)
    nova["cota_fundo"] = 100 * (1 + nova["fundo"]).cumprod()
    nova["cota_bench"] = 100 * (1 + nova["bench"]).cumprod()
    detalhe = detalhar_decisao(longos, cart.index[-1], cart.iloc[-1])
    return nova, juntar(carteiras, cart, trava), juntar(decisoes, dec, trava), detalhe


def retornos_dos_etfs(precos, desde="2026-12-31"):
    """Variação diária de cada ETF, para explicar a cota pública."""
    r = precos[["ACWI", "AGG", "IVV", "IXUS"]].pct_change(fill_method=None)
    return r[r.index >= desde].rename_axis("data")


def main():
    nomes = ["cota.csv", "carteiras.csv", "decisoes.csv"]
    ler = lambda n: pd.read_csv(PASTA / "dados" / n, index_col=0, parse_dates=True,
                                float_precision="round_trip")
    tabelas = [ler(n) for n in nomes]
    precos = so_pregoes_fechados(baixar())
    *novas, detalhe = atualizar(precos, *tabelas)
    retornos_dos_etfs(precos).to_csv(PASTA / "dados" / "etfs.csv", lineterminator="\n")
    (PASTA / "dados" / "decisao_atual.json").write_text(
        json.dumps(detalhe, indent=1), encoding="utf-8", newline="\n")
    for nome, tabela in zip(nomes, novas):
        tabela.to_csv(PASTA / "dados" / nome, lineterminator="\n")
    antes, cota = tabelas[0], novas[0]
    print(f"{len(cota) - len(antes)} pregão(ões) novo(s). Último: {cota.index[-1]:%d/%m/%Y}. "
          f"Fundo {cota['cota_fundo'].iloc[-1]:.2f}, benchmark {cota['cota_bench'].iloc[-1]:.2f}.")


if __name__ == "__main__":
    main()
