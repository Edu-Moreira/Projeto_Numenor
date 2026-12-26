"""
FUNDO: cota diária do fundo-modelo Númenor contra o benchmark 60/40.

No fechamento do último pregão do mês os sinais são calculados. A ordem é
executada no fechamento do pregão seguinte. Entre rebalanceamentos os pesos
variam com o mercado. O fundo paga custo por negociação; o benchmark, não.

A cota usa a versão 5: os livros aprovados em PESQUISA.py, com regras fixadas em
PESQUISA_REGISTRO.md. `simular` guarda o motor das versões 1 a 4, para comparação.

Uso:
    python FUNDO.py            usa dados/precos.csv
    python FUNDO.py --baixar   atualiza os preços antes
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from config import BENCHMARK_PESOS
from RISCO import covariancia
from TILT import (ACOES, RENDA_FIXA, Regras, acerto_dos_sinais, baixar_dados,
                  calcular_alfas, confianca, desvio_de_acoes, elegiveis, otimizar)

PASTA = Path(__file__).resolve().parent
ARQ_PRECOS = PASTA / "dados" / "precos.csv"
ARQ_RENDIMENTOS = PASTA / "dados" / "rendimentos.csv"
INICIO_SINAIS = "2001-12-31"            # histórico para medir o acerto dos sinais
INICIO = "2009-12-31"                   # primeiro sinal
DIAS_UTEIS = 252
LIVROS_V5 = ["Momentum cruzado", "Volatilidade administrada"]
DESVIO_CONTROLE = 0.045                 # desvio médio do fundo até 2018


def carregar_dados(baixar=False):
    if baixar or not (ARQ_PRECOS.exists() and ARQ_RENDIMENTOS.exists()):
        ARQ_PRECOS.parent.mkdir(exist_ok=True)
        precos, rendimentos = baixar_dados()
        precos.to_csv(ARQ_PRECOS)
        rendimentos.to_csv(ARQ_RENDIMENTOS)
    ler = lambda arq: pd.read_csv(arq, index_col=0, parse_dates=True)
    precos = ler(ARQ_PRECOS)
    precos = precos[precos["IVV"].notna()]
    return precos, ler(ARQ_RENDIMENTOS).reindex(precos.index)


def datas_de_sinal(indice, inicio=INICIO):
    """Último pregão de cada mês já encerrado."""
    fim_de_mes = pd.Series(indice, index=indice).groupby(indice.to_period("M")).max()
    fim_de_mes = fim_de_mes.iloc[:-1]   # o mês corrente pode estar aberto
    return list(fim_de_mes[fim_de_mes >= inicio])


def pesos_na_data(historico, rendimentos, acertos, pesos_atuais, regras):
    """Decisão do gestor: recebe apenas o que se sabia na data do sinal."""
    ativos = elegiveis(historico, regras)
    precos = historico[ativos].ffill()
    cov = covariancia(precos.pct_change(fill_method=None), regras.janela_cov)
    ic = confianca(acertos, regras)
    alfa = calcular_alfas(precos, rendimentos, ic, regras)
    desvio = desvio_de_acoes(precos, cov, ic, regras) if regras.blocos_separados else None
    pesos = otimizar(alfa, cov, pesos_atuais, regras, desvio)
    ativo = pesos - pd.Series(BENCHMARK_PESOS).reindex(pesos.index).fillna(0)
    return pesos, {"te": float(np.sqrt(ativo @ cov @ ativo)), **ic}


def simular(precos, rendimentos, regras=Regras(), inicio=INICIO):
    todos = list(precos.columns)
    retornos = precos.ffill().pct_change(fill_method=None).fillna(0.0)
    bench_alvo = pd.Series(BENCHMARK_PESOS).reindex(todos).fillna(0.0)
    sinais = datas_de_sinal(precos.index, inicio)
    acertos = acerto_dos_sinais(precos, rendimentos,
                                datas_de_sinal(precos.index, INICIO_SINAIS), regras)
    pos = {d: precos.index.get_loc(d) for d in sinais}
    execucao = {pos[d] + 1: d for d in sinais if pos[d] + 1 < len(precos)}

    wf = bench_alvo.copy()              # começa igual ao benchmark
    wb = bench_alvo.copy()
    dias, carteiras, decisoes = [], {}, {}
    primeiro = pos[sinais[0]]
    for i in range(primeiro + 1, len(precos)):
        r = retornos.iloc[i]
        rf, rb = float(wf @ r), float(wb @ r)
        d = wf - wb
        linha = {
            "fundo_bruto": rf, "bench": rb,
            "paises": float((d[ACOES] * (r[ACOES] - r["ACWI"])).sum()),
            "renda_fixa": float((d[RENDA_FIXA] * (r[RENDA_FIXA] - r["AGG"])).sum()),
            "alocacao": float((d[ACOES].sum() + d["ACWI"]) * (r["ACWI"] - r["AGG"])),
            "custo": 0.0, "giro": 0.0,
        }
        wf = wf * (1 + r) / (1 + rf)
        wb = wb * (1 + r) / (1 + rb)
        if i in execucao:
            sinal = execucao[i]
            novos, decisao = pesos_na_data(
                precos.iloc[:pos[sinal] + 1], rendimentos.loc[sinal],
                acertos.loc[:sinal], wf, regras)
            novos = novos.reindex(todos).fillna(0.0)
            giro = float((novos - wf).abs().sum())
            linha["giro"], linha["custo"] = giro, giro * regras.custo
            wf, wb = novos, bench_alvo.copy()
            carteiras[precos.index[i]] = novos
            decisoes[precos.index[i]] = decisao
        linha["fundo"] = (1 + rf) * (1 - linha["custo"]) - 1
        linha["data"] = precos.index[i]
        dias.append(linha)
    diario = pd.DataFrame(dias).set_index("data")
    diario["caixa"] = retornos["SHV"].reindex(diario.index)
    return diario, pd.DataFrame(carteiras).T, pd.DataFrame(decisoes).T


def queda_maxima(r):
    cota = (1 + r).cumprod()
    return float((cota / cota.cummax().clip(lower=1) - 1).min())


def metricas(diario):
    f, b = diario["fundo"], diario["bench"]
    anos = len(diario) / DIAS_UTEIS
    anual = lambda r: float((1 + r).prod() ** (1 / anos) - 1)
    # Retorno ativo mensal para o teste t: menos ruído de curto prazo
    mensal = (1 + diario[["fundo", "bench"]]).groupby(diario.index.to_period("M")).prod() - 1
    ativo_m = mensal["fundo"] - mensal["bench"]
    ativo = f - b
    te = float(ativo.std() * np.sqrt(DIAS_UTEIS))
    relativo = (1 + f).cumprod() / (1 + b).cumprod()
    return {
        "retorno_fundo": anual(f), "retorno_bench": anual(b),
        "excesso": anual(f) - anual(b),
        "vol_fundo": float(f.std() * np.sqrt(DIAS_UTEIS)),
        "vol_bench": float(b.std() * np.sqrt(DIAS_UTEIS)),
        "sharpe_fundo": float((f - diario["caixa"]).mean() / f.std() * np.sqrt(DIAS_UTEIS)),
        "sharpe_bench": float((b - diario["caixa"]).mean() / b.std() * np.sqrt(DIAS_UTEIS)),
        "te": te, "ir": float(ativo.mean() * DIAS_UTEIS / te),
        "t_stat": float(ativo_m.mean() / ativo_m.std() * np.sqrt(len(ativo_m))),
        "beta": float(f.cov(b) / b.var()),
        "queda_fundo": queda_maxima(f), "queda_bench": queda_maxima(b),
        "queda_relativa": float((relativo / relativo.cummax().clip(lower=1) - 1).min()),
        "meses_acima": float((ativo_m > 0).mean()),
        "giro_anual": float(diario["giro"].sum() / anos),
        "custo_anual": float(diario["custo"].sum() / anos),
        "contrib": {c: float(diario[c].sum() / anos)
                    for c in ["paises", "renda_fixa", "alocacao"]},
    }


def simular_v5(livros=None, inicio=INICIO, precos=None):
    """Fundo da versão 5. Também devolve o controle: ações sempre 4,5 pontos acima."""
    import PESQUISA as pq               # aqui dentro: PESQUISA importa este módulo

    precos = pq.precos_longos() if precos is None else precos
    livros = LIVROS_V5 if livros is None else livros
    diario, carteiras = pq.simular(livros, precos, inicio)
    diario["custo"] = diario["giro"] * pq.CUSTO
    diario["paises"] = diario["renda_fixa"] = 0.0
    diario["alocacao"] = (1 + diario["fundo"]) / (1 - diario["custo"]) - 1 - diario["bench"]
    diario["caixa"] = precos["SHV"].ffill().pct_change(fill_method=None).reindex(diario.index)

    decisoes = {}
    for data in carteiras.index:
        p = precos.iloc[:precos.index.get_loc(data)].ffill()
        ret = p.pct_change(fill_method=None)
        ativo = carteiras.loc[data] - pd.Series(BENCHMARK_PESOS).reindex(carteiras.columns).fillna(0)
        decisoes[data] = {"te": pq.te_previsto(ativo, ret),
                          **{n: float(pq.LIVROS[n](p, ret)[1]) for n in livros}}
    return diario, carteiras, pd.DataFrame(decisoes).T


def simular_controle(inicio=INICIO, precos=None):
    """Mesmo motor, datas e custo, com desvio fixo no lugar dos sinais."""
    import PESQUISA as pq

    precos = pq.precos_longos() if precos is None else precos
    original = pq.decidir
    fixo = pd.Series({"ACWI": DESVIO_CONTROLE, "AGG": -DESVIO_CONTROLE})
    pq.decidir = lambda livros, p: (fixo, {})
    try:
        return pq.simular([], precos, inicio)[0]
    finally:
        pq.decidir = original


def main(baixar=False):
    carregar_dados(baixar)
    diario, carteiras, decisoes = simular_v5()
    if diario.index[-1] >= pd.Timestamp("2027-01-01"):
        raise SystemExit("De 2027 em diante a cota é a da versão 6. Use ATUALIZAR.py.")
    diario["controle"] = simular_controle()["fundo"]
    diario["cota_fundo"] = 100 * (1 + diario["fundo"]).cumprod()
    diario["cota_bench"] = 100 * (1 + diario["bench"]).cumprod()
    diario.to_csv(PASTA / "dados" / "cota.csv")
    carteiras.to_csv(PASTA / "dados" / "carteiras.csv")
    decisoes.to_csv(PASTA / "dados" / "decisoes.csv")
    for nome, v in metricas(diario).items():
        print(f"{nome:16s} {v if isinstance(v, dict) else round(v, 4)}")
    return diario, carteiras, decisoes


if __name__ == "__main__":
    main("--baixar" in sys.argv)
