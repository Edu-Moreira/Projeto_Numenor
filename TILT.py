"""
TILT: sinais e otimização dos desvios em relação ao benchmark.

Três sinais, todos calculados só com preços já conhecidos na data:
    1. Países: momentum (12 meses, sem o último) e valor (reversão de 5 anos)
    2. Renda fixa: momentum e carry ajustados ao risco, em relação ao AGG
    3. Ações x renda fixa: tendência de 12 meses do ACWI sobre o AGG

O peso de cada sinal depende do quanto ele acertou até a data (IC). Sinal que
não funciona perde peso sozinho, sem decisão manual.

Os sinais viram retorno esperado (alfa = IC x volatilidade ativa x nota) e o
otimizador escolhe os desvios dentro do orçamento de tracking error.
"""
from dataclasses import dataclass

import cvxpy as cp
import numpy as np
import pandas as pd
import yfinance as yf

from config import BENCHMARK_PESOS, TICKERS

NUCLEO = list(BENCHMARK_PESOS)          # ACWI e AGG
ACOES = [t for t, d in TICKERS.items() if d["tipo"] == "Equity"]
RENDA_FIXA = [t for t, d in TICKERS.items() if d["tipo"] == "Fixed Income"]
MES = 21                                # dias úteis em um mês


@dataclass(frozen=True)
class Regras:
    """Regras do fundo, versão 4, fixadas em 25/12/2026.

    Versão 1: IC fixo e renda fixa só com momentum. Perdeu 0,52% ao ano.
    Versão 2: IC adaptativo e carry. Perdeu 0,28%, porque o otimizador vendia
    ações para compensar o risco de crédito.
    Versão 3: blocos separados. A fatia de ações só muda pela tendência.
    Perdeu 0,18%. O teste "sem sinal, replica o benchmark" falhou: o otimizador
    abria posições sem sinal algum.
    Versão 4: corrige a falha. Só entra na carteira ETF com sinal positivo.
    """
    te_alvo: float = 0.015              # tracking error máximo previsto, ao ano
    momentum_meses: int = 12
    peso_valor: float = 0.5             # valor x momentum nos países
    usar_paises: bool = True
    usar_renda_fixa: bool = True
    usar_tendencia: bool = True
    ic: float = 0.05                    # premissa inicial: correlação sinal x retorno
    ic_adaptativo: bool = True
    meses_premissa: int = 36            # a premissa vale como 36 meses de dados
    peso_carry: float = 0.5             # carry x momentum na renda fixa
    teto_por_etf: float = 0.10
    desvio_classe: float = 0.05         # ações entre 55% e 65%
    blocos_separados: bool = True
    exigir_sinal: bool = True           # ETF sem sinal positivo fica de fora
    custo: float = 0.0010               # 0,10% por unidade negociada
    janela_cov: int = 504
    historico_minimo: int = 273         # 12 meses + 1


def baixar_dados(tickers=None, periodo="max"):
    """Preços ajustados por dividendos e rendimento distribuído em 12 meses."""
    tickers = list(NUCLEO + list(TICKERS) if tickers is None else tickers)
    dados = yf.download(tickers, period=periodo, auto_adjust=False,
                        actions=True, progress=False)
    precos = dados["Adj Close"]
    sem_dados = [t for t in tickers
                 if t not in precos.columns or precos[t].isna().all()]
    if sem_dados:
        raise ValueError(f"Sem preços para: {', '.join(sem_dados)}")
    rendimento = dados["Dividends"].fillna(0).rolling(252).sum() / dados["Close"]
    return precos[tickers], rendimento[tickers]


def nota(serie, limite=2.0):
    """Padroniza entre os ETFs (média 0, desvio 1) e limita extremos."""
    serie = serie.dropna()
    if len(serie) < 3 or serie.std() == 0:
        return serie * 0.0
    return ((serie - serie.mean()) / serie.std()).clip(-limite, limite)


def elegiveis(precos, regras):
    """ETFs com histórico suficiente e preço na data."""
    contagem = precos.notna().sum()
    ok = (contagem >= regras.historico_minimo) & precos.iloc[-1].notna()
    return [t for t in precos.columns if ok[t]]


def momentum(precos, meses):
    """Retorno dos últimos `meses`, sem o mês mais recente."""
    return precos.iloc[-1 - MES] / precos.iloc[-1 - meses * MES] - 1


def valor(precos):
    """Reversão de longo prazo: perdeu mais entre 5 e 1 ano atrás, nota maior."""
    if len(precos) <= 60 * MES:
        return pd.Series(np.nan, index=precos.columns)
    return -(precos.iloc[-1 - 12 * MES] / precos.iloc[-1 - 60 * MES] - 1)


def vol_ativa_mensal(precos, nucleo, janela):
    """Volatilidade mensal do retorno de cada ETF menos o do núcleo."""
    ret = precos.pct_change(fill_method=None).tail(janela)
    return ret.sub(ret[nucleo], axis=0).std() * np.sqrt(MES)


def notas_dos_sinais(precos, rendimentos, regras):
    """Nota de cada ETF em cada bloco. Usa só a última data de `precos`."""
    notas = {}
    paises = [t for t in ACOES if t in precos]
    m = nota(momentum(precos[paises], regras.momentum_meses))
    v = nota(valor(precos[paises])).reindex(paises).fillna(0.0)
    notas["paises"] = nota((1 - regras.peso_valor) * m + regras.peso_valor * v)

    if "AGG" in precos:
        titulos = [t for t in RENDA_FIXA if t in precos]
        risco = vol_ativa_mensal(precos[titulos + ["AGG"]], "AGG", regras.janela_cov)[titulos]
        excesso = momentum(precos[titulos], 12) - momentum(precos[["AGG"]], 12)["AGG"]
        carry = rendimentos[titulos] - rendimentos["AGG"]
        notas["renda_fixa"] = nota((1 - regras.peso_carry) * nota(excesso / risco)
                                   + regras.peso_carry * nota(carry / risco))
    if "ACWI" in precos and "AGG" in precos:
        ret12 = precos[NUCLEO].iloc[-1] / precos[NUCLEO].iloc[-1 - 12 * MES] - 1
        risco = vol_ativa_mensal(precos[NUCLEO], "AGG", regras.janela_cov)["ACWI"]
        z = np.clip((ret12["ACWI"] - ret12["AGG"]) / (risco * np.sqrt(12)), -2, 2)
        notas["tendencia"] = pd.Series({"ACWI": z})
    return notas


def acerto_dos_sinais(precos, rendimentos, datas, regras):
    """Quanto cada sinal acertou no mês seguinte (coeficiente de informação).

    A linha de uma data só é conhecida no fim do mês seguinte, e o índice da
    tabela é essa data de conhecimento, para nunca usar o futuro.
    """
    linhas = {}
    for hoje, seguinte in zip(datas[:-1], datas[1:]):
        historico = precos.loc[:hoje]
        historico = historico[elegiveis(historico, regras)].ffill()
        futuro = precos.loc[seguinte] / precos.loc[hoje] - 1
        linha = {}
        for bloco, n in notas_dos_sinais(historico, rendimentos.loc[hoje], regras).items():
            if bloco == "tendencia":
                risco = vol_ativa_mensal(historico[NUCLEO], "AGG", regras.janela_cov)["ACWI"]
                linha[bloco] = n["ACWI"] * (futuro["ACWI"] - futuro["AGG"]) / risco
            elif len(n) >= 5:
                linha[bloco] = n.corr(futuro[n.index], method="spearman")
        linhas[seguinte] = linha
    return pd.DataFrame(linhas).T


def confianca(acertos, regras):
    """IC de cada bloco: mistura a premissa inicial com o acerto observado."""
    blocos = {"paises": regras.usar_paises, "renda_fixa": regras.usar_renda_fixa,
              "tendencia": regras.usar_tendencia}
    saida = {}
    for bloco, ligado in blocos.items():
        if not ligado:
            saida[bloco] = 0.0
        elif not regras.ic_adaptativo:
            saida[bloco] = regras.ic
        else:
            obs = acertos[bloco].dropna()
            n0 = regras.meses_premissa
            saida[bloco] = max(0.0, (n0 * regras.ic + obs.sum()) / (n0 + len(obs)))
    return saida


def calcular_alfas(precos, rendimentos, ic, regras):
    """Retorno mensal esperado de cada ETF acima do seu núcleo."""
    alfa = pd.Series(0.0, index=precos.columns)
    notas = notas_dos_sinais(precos, rendimentos, regras)
    for bloco, nucleo in [("paises", "ACWI"), ("renda_fixa", "AGG")]:
        n = notas[bloco]
        risco = vol_ativa_mensal(precos[[*n.index, nucleo]], nucleo, regras.janela_cov)
        alfa[n.index] += ic[bloco] * risco[n.index] * n
    if regras.blocos_separados:
        return alfa                     # a tendência entra em desvio_de_acoes
    risco = vol_ativa_mensal(precos[NUCLEO], "AGG", regras.janela_cov)["ACWI"]
    acoes = [t for t in precos if t == "ACWI" or t in ACOES]
    alfa[acoes] += ic["tendencia"] * risco * notas["tendencia"]["ACWI"]
    return alfa


def desvio_de_acoes(precos, cov, ic, regras):
    """Quanto a fatia de ações se afasta de 60%, só pelo sinal de tendência."""
    ret12 = precos[NUCLEO].iloc[-1] / precos[NUCLEO].iloc[-1 - 12 * MES] - 1
    risco = vol_ativa_mensal(precos[NUCLEO], "AGG", regras.janela_cov)["ACWI"]
    z = np.clip((ret12["ACWI"] - ret12["AGG"]) / (risco * np.sqrt(12)), -2, 2)
    desvio = regras.desvio_classe * z / 2 * min(1.0, ic["tendencia"] / regras.ic)
    # Em crises o mesmo desvio arrisca mais: usa no máximo metade do orçamento
    vol = np.sqrt(cov.at["ACWI", "ACWI"] + cov.at["AGG", "AGG"] - 2 * cov.at["ACWI", "AGG"])
    teto = 0.5 * regras.te_alvo / vol
    return float(np.clip(desvio, -teto, teto))


def otimizar(alfa, cov, pesos_atuais, regras, desvio_acoes=None):
    """Pesos do fundo: maior alfa líquido de custo, dentro dos limites."""
    ativos = list(cov.index)
    bench = pd.Series(BENCHMARK_PESOS).reindex(ativos).fillna(0.0).to_numpy()
    atual = pesos_atuais.reindex(ativos).fillna(0.0).to_numpy()
    raiz = np.linalg.cholesky(cov.to_numpy() + 1e-10 * np.eye(len(ativos)))
    eh_acao = np.array([t == "ACWI" or t in ACOES for t in ativos], float)
    satelite = np.array([t not in NUCLEO for t in ativos])

    teto = np.full(len(ativos), regras.teto_por_etf)
    if regras.exigir_sinal:
        teto[alfa.to_numpy() <= 1e-9] = 0.0

    w = cp.Variable(len(ativos))
    ativo = w - bench
    objetivo = alfa.to_numpy() @ w - regras.custo * cp.norm1(w - atual)
    problema = cp.Problem(cp.Maximize(1e4 * objetivo), [
        cp.sum(w) == 1,
        w >= 0,
        w[satelite] <= teto[satelite],
        (cp.abs(eh_acao @ ativo) <= regras.desvio_classe if desvio_acoes is None
         else eh_acao @ ativo == desvio_acoes),
        cp.norm(raiz.T @ ativo) <= regras.te_alvo,
    ])
    problema.solve(solver=cp.ECOS)
    if problema.status not in ("optimal", "optimal_inaccurate"):
        raise RuntimeError(f"Otimização falhou: {problema.status}")
    pesos = pd.Series(w.value, index=ativos)
    pesos[pesos.abs() < 1e-4] = 0.0
    return pesos.clip(lower=0) / pesos.clip(lower=0).sum()
