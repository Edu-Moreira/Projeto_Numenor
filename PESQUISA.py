"""
PESQUISA: testa as hipóteses descritas em PESQUISA_REGISTRO.md.

Uso:
    python PESQUISA.py               desenvolvimento, só dados até 2018
    python PESQUISA.py --conferir    abre 2019 em diante (uma única vez)
"""
import sys

import numpy as np
import pandas as pd

from config import BENCHMARK_PESOS
from FUNDO import PASTA, carregar_dados, datas_de_sinal
from RISCO import covariancia
from TILT import ACOES, baixar_dados

INICIO, FIM_DEV = "2004-12-31", "2018-12-31"
ANO, JANELA = 252, 504
TE_LIVRO, TE_FUNDO, CUSTO = 0.010, 0.0125, 0.0010
TETOS = {**{t: 0.10 for t in ACOES + ["HYG"]}, **{t: 0.25 for t in ["SHY", "IEF", "TLT"]}}
DESVIO_ACOES = 0.10
BENCH = pd.Series(BENCHMARK_PESOS)


def precos_longos():
    """Preços do projeto, com o ACWI prolongado para trás por IVV e EFA."""
    precos, _ = carregar_dados()
    arq = PASTA / "dados" / "efa.csv"
    if not arq.exists():
        baixar_dados(["EFA"])[0].to_csv(arq)
    efa = pd.read_csv(arq, index_col=0, parse_dates=True)["EFA"].reindex(precos.index)
    ret = precos["ACWI"].pct_change(fill_method=None)
    proxy = (precos["IVV"].pct_change(fill_method=None) + efa.pct_change(fill_method=None)) / 2
    ret = ret.where(ret.notna(), proxy)
    ini = proxy.first_valid_index()
    precos = precos.copy()
    precos["ACWI"] = (1 + ret[ini:]).cumprod().reindex(precos.index)
    return precos


def ret12(p, t):
    return p[t].iloc[-1] / p[t].iloc[-1 - ANO] - 1


def tem(p, t, n):
    return t in p and p[t].tail(n + 1).notna().all()


def neutro_em_beta(cesta, ret):
    """Compra a cesta e vende ACWI e AGG na proporção do beta."""
    r = ret[cesta.index].tail(JANELA) @ cesta
    m = ret["ACWI"].tail(JANELA)
    beta = float(np.clip(r.cov(m) / m.var(), 0, 1))
    return pd.concat([cesta, pd.Series({"ACWI": -beta, "AGG": beta - 1})])


def momentum_cruzado(p, ret):
    s = (np.sign(ret12(p, "ACWI") - ret12(p, "SHY")) + np.sign(ret12(p, "AGG") - ret12(p, "SHY"))) / 2
    return pd.Series({"ACWI": 1.0, "AGG": -1.0}), s


def vol_administrada(p, ret):
    r = ret["ACWI"].dropna()
    return pd.Series({"ACWI": 1.0, "AGG": -1.0}), np.clip(r.std() / r.tail(21).std() - 1, -1, 1)


def momentum_de_juros(p, ret):
    alvo = "TLT" if ret12(p, "IEF") > ret12(p, "SHY") else "SHY"
    return pd.Series({alvo: 1.0, "AGG": -1.0}), 1.0


def beta_baixo(p, ret):
    paises = [t for t in ACOES if tem(p, t, JANELA)]
    r = ret[paises + ["ACWI"]].tail(JANELA)
    betas = r[paises].apply(lambda s: s.cov(r["ACWI"])).sort_values()
    escolha = betas.index[:round(len(paises) / 3)]
    return neutro_em_beta(pd.Series(1 / len(escolha), index=escolha), ret), 1.0


def credito_filtrado(p, ret):
    # O beta pede 504 pregões; sem histórico, o livro fica vazio
    if not tem(p, "HYG", JANELA) or ret12(p, "HYG") <= ret12(p, "SHY"):
        return pd.Series({"ACWI": 0.0, "AGG": 0.0}), 0.0
    return neutro_em_beta(pd.Series({"HYG": 1.0}), ret), 1.0


LIVROS = {"Momentum cruzado": momentum_cruzado, "Volatilidade administrada": vol_administrada,
          "Momentum de juros": momentum_de_juros, "Países de beta baixo": beta_baixo,
          "Crédito com filtro": credito_filtrado}


def te_previsto(d, ret):
    d = d[d != 0]
    if d.empty:
        return 0.0
    # O AGG nasce em 09/2003: no começo a janela é a que existir, com mínimo de 252
    janela = ret[d.index].tail(JANELA).dropna()
    if len(janela) < ANO:
        raise ValueError(f"Histórico curto: {len(janela)} pregões")
    c = covariancia(janela, JANELA)
    return float(np.sqrt(d @ c @ d))


def caber(d):
    """Encolhe o desvio inteiro até respeitar todos os limites."""
    escala = 1.0
    for t, v in d.items():
        if t in TETOS and v > 0:
            escala = min(escala, TETOS[t] / v)
        elif v < 0:
            escala = min(escala, BENCH.get(t, 0.0) / -v)
    acoes = abs(d[[t for t in d.index if t == "ACWI" or t in ACOES]].sum())
    return d * min(escala, DESVIO_ACOES / acoes if acoes > 0 else 1.0)


def desvio_do_livro(nome, p, ret):
    direcao, forca = LIVROS[nome](p, ret)
    te = te_previsto(direcao, ret)
    return caber(direcao * (forca * TE_LIVRO / te if te > 0 else 0.0))


def decidir(nomes, p):
    """Pesos do fundo só com preços até a data do sinal."""
    p = p.ffill()
    ret = p.pct_change(fill_method=None)
    livros = {n: desvio_do_livro(n, p, ret) for n in nomes}
    d = pd.concat(livros.values()).groupby(level=0).sum()
    te = te_previsto(d, ret)
    if te > TE_FUNDO and len(nomes) > 1:
        d *= TE_FUNDO / te
    return caber(d), livros


def simular(nomes, precos, inicio, fim=None):
    precos = precos[:fim]
    ret = precos.ffill().pct_change(fill_method=None).fillna(0.0)
    bench = BENCH.reindex(precos.columns).fillna(0.0)
    sinais = {precos.index.get_loc(d) + 1: d for d in datas_de_sinal(precos.index, inicio)}
    if fim:
        sinais = {i: d for i, d in sinais.items() if i < len(precos)}
    wf, wb, linhas, pesos = bench.copy(), bench.copy(), [], {}
    for i in range(min(sinais), len(precos)):
        r = ret.iloc[i]
        rf, rb = float(wf @ r), float(wb @ r)
        wf, wb, giro = wf * (1 + r) / (1 + rf), wb * (1 + r) / (1 + rb), 0.0
        if i in sinais:
            d, _ = decidir(nomes, precos.iloc[:i])
            novo = bench.add(d, fill_value=0.0)
            giro, wf, wb = float((novo - wf).abs().sum()), novo, bench.copy()
            pesos[precos.index[i]] = novo
        linhas.append((precos.index[i], (1 + rf) * (1 - giro * CUSTO) - 1, rb, giro))
    return (pd.DataFrame(linhas, columns=["data", "fundo", "bench", "giro"]).set_index("data"),
            pd.DataFrame(pesos).T)


def resumo(d):
    anos = len(d) / ANO
    anual = lambda r: (1 + r).prod() ** (1 / anos) - 1
    a = d["fundo"] - d["bench"]
    m = (1 + d[["fundo", "bench"]]).groupby(d.index.to_period("M")).prod() - 1
    m = m["fundo"] - m["bench"]
    te = a.std() * ANO ** 0.5
    return {"excesso": 100 * (anual(d["fundo"]) - anual(d["bench"])), "te": 100 * te,
            "ir": a.mean() * ANO / te, "t": m.mean() / m.std() * len(m) ** 0.5,
            "beta": d["fundo"].cov(d["bench"]) / d["bench"].var(), "giro": d["giro"].sum() / anos}


def desenvolver(precos):
    linhas = []
    for nome in LIVROS:
        d, _ = simular([nome], precos, INICIO, FIM_DEV)
        r = {"livro": nome, **resumo(d), "2005-2011": resumo(d[:"2011-12-31"])["excesso"],
             "2012-2018": resumo(d["2012-01-01":])["excesso"]}
        r["aprovado"] = r["ir"] > 0.20 and r["2005-2011"] > 0 and r["2012-2018"] > 0
        linhas.append(r)
    return pd.DataFrame(linhas)


def main(conferir=False):
    precos = precos_longos()
    arq = PASTA / "dados" / "pesquisa_desenvolvimento.csv"
    if not conferir:
        tabela = desenvolver(precos[:FIM_DEV])
        tabela.to_csv(arq, index=False)
        print(tabela.round(2).to_string(index=False))
        return
    destino = PASTA / "dados" / "pesquisa_conferencia.csv"
    if destino.exists():
        raise SystemExit("A conferência já foi feita. Resultado em " + destino.name)
    tabela = pd.read_csv(arq)
    aprovados = list(tabela.loc[tabela["aprovado"], "livro"])
    if not aprovados:
        raise SystemExit("Nenhum livro aprovado: 2019 em diante continua fechado.")
    d, _ = simular(aprovados, precos, "2018-12-31")
    d = d["2019-01-01":]
    r = resumo(d)
    r["passou"] = r["excesso"] > 0 and r["te"] <= 2.0
    pd.DataFrame([{"livros": " + ".join(aprovados), **r}]).to_csv(destino, index=False)
    print(aprovados, {k: round(float(v), 3) for k, v in r.items()})


if __name__ == "__main__":
    main("--conferir" in sys.argv)
