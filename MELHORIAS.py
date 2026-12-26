"""
MELHORIAS: testa as mudanças de custo descritas em MELHORIAS_REGISTRO.md.

Uso:
    python MELHORIAS.py
"""
import numpy as np
import pandas as pd

from FUNDO import PASTA, carregar_dados, metricas
from TILT import baixar_dados

CUSTO, JANELA, FAIXA = 0.0010, 504, 0.02
BENCH = {"ACWI": 0.6, "AGG": 0.4}


def replica(ret):
    """Peso do IVV que melhor imita o ACWI; o resto vai em IXUS."""
    r = ret[["ACWI", "IVV", "IXUS"]].tail(JANELA)
    if len(r) < JANELA or r.isna().any().any():
        return None
    x, y = r["IVV"] - r["IXUS"], r["ACWI"] - r["IXUS"]
    return float(np.clip((x @ y) / (x @ x), 0, 1))


def veiculo(nome, ret):
    if nome == "VT" and ret["VT"].tail(JANELA).notna().all():
        return {"VT": 1.0}
    if nome == "replica" and (p := replica(ret)) is not None:
        return {"IVV": p, "IXUS": 1 - p}
    return {"ACWI": 1.0}


def simular(ret, alvo, nome="ACWI", faixa=0.0):
    """Mesmo motor do fundo: ordem no fechamento, pesos variam entre as trocas."""
    todos = list(ret.columns)
    vetor = lambda d: pd.Series(d).reindex(todos).fillna(0.0).to_numpy()
    matriz, acoes = ret.fillna(0.0).to_numpy(), np.array([t != "AGG" for t in todos])
    inicio = ret.index.get_loc(alvo.index[0])
    bench = vetor(BENCH)
    # Igual à cota oficial: o primeiro dia útil da simulação já começa no benchmark
    w, b, linhas = bench.copy(), bench.copy(), []
    for i in range(inicio, len(ret)):
        r, dia = matriz[i], ret.index[i]
        rf, rb = w @ r, b @ r
        w, b, giro = w * (1 + r) / (1 + rf), b * (1 + r) / (1 + rb), 0.0
        if dia in alvo.index:
            b = bench.copy()
            a = alvo[dia]
            if i == inicio or abs(w[acoes].sum() - a) > faixa:
                v = veiculo(nome, ret.iloc[:i])     # só até a véspera, dia do sinal
                novo = vetor({**{t: a * p for t, p in v.items()}, "AGG": 1 - a})
                giro, w = np.abs(novo - w).sum(), novo
        linhas.append((dia, (1 + rf) * (1 - giro * CUSTO) - 1, rb, giro))
    return pd.DataFrame(linhas, columns=["data", "fundo", "bench", "giro"]).set_index("data")


def main():
    precos, _ = carregar_dados()
    arq = PASTA / "dados" / "melhorias_precos.csv"
    if not arq.exists():
        baixar_dados(["VT", "IXUS"])[0].to_csv(arq)
    novos = pd.read_csv(arq, index_col=0, parse_dates=True).reindex(precos.index)
    p = precos[["ACWI", "AGG", "IVV"]].join(novos)
    ret = p.ffill().pct_change(fill_method=None).where(p.notna())
    cota = pd.read_csv(PASTA / "dados" / "cota.csv", index_col=0, parse_dates=True)
    ret = ret[:cota.index[-1]]
    alvo = pd.read_csv(PASTA / "dados" / "carteiras.csv", index_col=0, parse_dates=True)["ACWI"]

    variantes = {"Versão 5": ("ACWI", 0.0), "A. VT": ("VT", 0.0), "B. IVV + IXUS": ("replica", 0.0),
                 "C. Faixa de 2 pontos": ("ACWI", FAIXA), "D. B + C": ("replica", FAIXA)}
    s = {n: simular(ret, alvo, *v) for n, v in variantes.items()}
    base = s["Versão 5"]
    erro = (base["fundo"] - cota["fundo"].reindex(base.index)).abs().max()
    print(f"diferença máxima contra a cota oficial: {erro:.1e}")

    pronto = [d for d in alvo.index if replica(ret[ret.index < d]) is not None][0]
    dias = base.index[base.index > pronto]
    meio = dias[len(dias) // 2]
    print(f"período comum: {dias[0]:%d/%m/%Y} a {dias[-1]:%d/%m/%Y}, metade em {meio:%d/%m/%Y}")
    caixa = cota["caixa"]
    linhas = []
    for n, d in s.items():
        d = d.assign(caixa=caixa, custo=d["giro"] * CUSTO, paises=0.0, renda_fixa=0.0, alocacao=0.0)
        c, z = d.loc[dias], base.loc[dias, "fundo"]
        m, contra = metricas(c), metricas(c.assign(bench=z))
        partes = [metricas(c.assign(bench=z)[f])["excesso"] for f in (slice(None, meio), slice(meio, None))]
        linhas.append({"variante": n, "retorno": 100 * m["retorno_fundo"], "excesso": 100 * m["excesso"],
                       "t": m["t_stat"], "te": 100 * m["te"], "ganho_sobre_v5": 100 * contra["excesso"],
                       "t_ganho": contra["t_stat"] if n != "Versão 5" else 0.0, "te_v5": 100 * contra["te"],
                       "metade1": 100 * partes[0], "metade2": 100 * partes[1],
                       "queda": 100 * m["queda_fundo"], "giro": m["giro_anual"]})
    tabela = pd.DataFrame(linhas)
    tabela.to_csv(PASTA / "dados" / "melhorias.csv", index=False)
    print(tabela.round(2).to_string(index=False))
    a = lambda x: 100 * ((1 + x).prod() ** (252 / len(x)) - 1)
    r = ret.loc[dias]
    print({t: round(a(r[t]), 2) for t in ["ACWI", "VT", "IVV", "IXUS"]}, "peso IVV hoje", replica(ret))


if __name__ == "__main__":
    main()
