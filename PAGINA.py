"""
PAGINA: gera fundo_numenor.html com os resultados salvos em dados/.

A cota cresce todo dia. A pesquisa e a tabela de variantes são um retrato da
data em que as regras foram fixadas.

Uso, depois de ATUALIZAR.py:
    python PAGINA.py
"""
import json

import numpy as np
import pandas as pd

from config import BENCHMARK_PESOS
from FUNDO import DIAS_UTEIS, LIVROS_V5, PASTA, metricas, queda_maxima

FINAL = "Versão 5 (final)"
AO_VIVO = "2026-12-26"                  # regras fixadas; daqui em diante é teste real
BASE = pd.Timestamp("2009-12-31")       # cota 100
SERIES = ["fundo", "bench", "controle"]


def ler(nome):
    return pd.read_csv(PASTA / "dados" / nome, index_col=0, parse_dates=True)


def acumulado(d):
    """Retorno de cada série no trecho, em %."""
    return [100 * float((1 + d[c]).prod() - 1) for c in SERIES]


def desde(diario, meses):
    """Pregões dos últimos `meses`, contados da data da cota."""
    return diario[diario.index > diario.index[-1] - pd.DateOffset(months=meses)]


def rentabilidade(diario):
    """Linhas da tabela de rentabilidade. Acima de um ano, também ao ano."""
    fim = diario.index[-1]
    trechos = [("No dia", diario.tail(1)),
               ("No mês", diario.loc[f"{fim:%Y-%m}"]), ("No ano", diario.loc[f"{fim:%Y}"])]
    trechos += [(f"{m} meses", desde(diario, m)) for m in (12, 24, 36, 60, 120)]
    linhas = [[nome, *acumulado(d), None] for nome, d in trechos]
    linhas.append(["Desde o início", *acumulado(diario), None])
    for linha, d in zip(linhas[4:], [desde(diario, m) for m in (24, 36, 60, 120)] + [diario]):
        anos = len(d) / DIAS_UTEIS
        linha[-1] = [100 * float((1 + d[c]).prod() ** (1 / anos) - 1) for c in SERIES]
    return linhas


def por_mes(diario, coluna):
    return (1 + diario[coluna]).groupby(diario.index.to_period("M")).prod() - 1


def risco(d, mensal, coluna):
    """Métricas de uma série. O caixa é o ETF de Tesouro curto SHV."""
    r, extra = d[coluna], d[coluna] - d["caixa"]
    baixa = np.sqrt((extra.clip(upper=0) ** 2).mean())
    raiz = np.sqrt(DIAS_UTEIS)
    return {"vol": 100 * float(r.std() * raiz), "sharpe": float(extra.mean() / r.std() * raiz),
            "sortino": float(extra.mean() / baixa * raiz), "queda": 100 * queda_maxima(r),
            "var": 100 * float(r.quantile(0.05)), "melhor": 100 * float(mensal.max()),
            "pior": 100 * float(mensal.min()), "positivos": 100 * float((mensal > 0).mean())}


def relativo(d, ativo_mensal):
    m = metricas(d)
    return {"te": 100 * m["te"], "ir": m["ir"], "beta": m["beta"],
            "corr": float(d["fundo"].corr(d["bench"])), "acima": 100 * float((ativo_mensal > 0).mean())}


def tabela_mensal(diario):
    """Retorno do fundo em cada mês, com o ano do fundo e do benchmark."""
    mes = (1 + diario["fundo"]).groupby([diario.index.year, diario.index.month]).prod() - 1
    ano = (1 + diario[["fundo", "bench"]]).groupby(diario.index.year).prod() - 1
    return [[int(a), [round(100 * mes[a, m], 2) if (a, m) in mes.index else None
                      for m in range(1, 13)],
             round(100 * f, 2), round(100 * b, 2)] for a, f, b in ano.itertuples()][::-1]


def serie(diario):
    """Cotas para os gráficos: diárias no último ano, semanais antes."""
    cotas = 100 * (1 + diario[SERIES]).cumprod()
    corte = diario.index[-1] - pd.DateOffset(months=13)
    antes = cotas[cotas.index <= corte]
    antes = antes.groupby(antes.index.to_period("W-FRI")).tail(1)
    junto = pd.concat([pd.DataFrame(100.0, index=[BASE], columns=SERIES), antes, cotas[cotas.index > corte]])
    # Pior queda entre um ponto e o seguinte, para o gráfico não esconder o fundo do poço
    quedas = cotas[["fundo", "bench"]] / cotas[["fundo", "bench"]].cummax().clip(lower=100) - 1
    ponto = junto.index[junto.index.searchsorted(quedas.index)]
    quedas = (100 * quedas.groupby(ponto).min()).reindex(junto.index).fillna(0.0)
    return ([[f"{d:%Y-%m-%d}", *(round(v, 2) for v in linha)] for d, *linha in junto.itertuples()],
            [[round(v, 2) + 0.0 for v in quedas[c]] for c in ["fundo", "bench"]])


def main():
    diario, carteiras, decisoes = ler("cota.csv"), ler("carteiras.csv"), ler("decisoes.csv")
    sens = pd.read_csv(PASTA / "dados" / "sensibilidade.csv")
    dev = pd.read_csv(PASTA / "dados" / "pesquisa_desenvolvimento.csv")
    # Na data da tabela de variantes, as duas saídas precisam dar o mesmo resultado
    final = sens.set_index("variante").loc[FINAL]
    ate = diario[:final["fim"]]
    if abs(final["excesso"] - metricas(ate)["excesso"]) > 5e-5:
        raise ValueError("Rode FUNDO.py e SENSIBILIDADE.py antes: resultados diferentes.")

    # Ações em ACWI até 2026; de 2027 em diante, em IVV e IXUS
    desvios = 1 - carteiras["AGG"] - BENCHMARK_PESOS["ACWI"]
    contra = metricas(ate.assign(bench=ate["controle"]))
    fatias = {"2010 a 2018, usado para escolher": ate[:"2018-12-31"],
              "2019 a 2026, conferência": ate["2019-01-01":], "2010 a 2026": ate}
    ano, ao_vivo = desde(diario, 12), diario[AO_VIVO:]
    mf, mb = por_mes(diario, "fundo"), por_mes(diario, "bench")
    pontos, quedas = serie(diario)
    dados = {
        "fim": f"{diario.index[-1]:%Y-%m-%d}", "sens_fim": final["fim"],
        "serie": pontos, "quedas": quedas, "rent": rentabilidade(diario), "mensal": tabela_mensal(diario),
        "risco": {"ano": [risco(ano, mf[-12:], "fundo"), risco(ano, mb[-12:], "bench")],
                  "todo": [risco(diario, mf, "fundo"), risco(diario, mb, "bench")]},
        "rel": {"ano": relativo(ano, (mf - mb)[-12:]), "todo": relativo(diario, mf - mb)},
        "giro": 100 * metricas(diario)["giro_anual"],
        "vivo": {"n": len(ao_vivo), "r": acumulado(ao_vivo)},
        "decisao": json.loads((PASTA / "dados" / "decisao_atual.json").read_text(encoding="utf-8")),
        # Aba do backtest: números congelados na data da pesquisa
        "m": metricas(ate),
        "ctl": {**{k: metricas(ate.assign(fundo=ate["controle"]))[f"{k}_fundo"]
                   for k in ("queda", "vol", "sharpe")},
                "contra": contra["excesso"], "t": contra["t_stat"]},
        "fatias": [[nome, 100 * metricas(d)["excesso"], metricas(d)["t_stat"],
                    100 * metricas(d.assign(fundo=d["controle"]))["excesso"]]
                   for nome, d in fatias.items()],
        "dev": [[r.livro, r.excesso, r.ir, r._8, r._9, bool(r.aprovado)] for r in dev.itertuples()],
        "desvio": 100 * float(desvios[:final["fim"]].mean()),
        "meses": [[f"{d:%Y-%m-%d}", round(100 * v, 1),
                   *(round(decisoes.at[d, c], 2) for c in LIVROS_V5),
                   round(100 * decisoes.at[d, "te"], 2)] for d, v in desvios.items()],
        "carteira": {k: round(100 * v, 1) for k, v in
                     carteiras.iloc[-1].sort_values(ascending=False).items() if v >= 0.0005},
        "sens": [[r.variante, round(100 * r.excesso, 2), round(100 * r.te, 2), round(r.t, 2)]
                 for r in sens.itertuples()],
    }
    modelo = (PASTA / "pagina" / "modelo.html").read_text(encoding="utf-8")
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"),
                       allow_nan=False).replace("<", "\\u003c")
    destino = PASTA / "fundo_numenor.html"
    destino.write_text(modelo.replace("/*DADOS*/null", texto), encoding="utf-8", newline="\n")
    print(f"{destino.name}: {destino.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
