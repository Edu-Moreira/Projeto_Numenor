"""
PAGINA: monta a pasta site/ com a página, os dados abertos e os cartões das postagens.

A cota pública começa em 100 no dia 04/01/2027 e cresce todo dia. O backtest vai até 2026 e
não muda mais.

Uso, depois de ATUALIZAR.py:
    python PAGINA.py
    python IMAGENS.py     cartões em PNG, precisa do Chrome
"""
import json

import numpy as np
import pandas as pd

import DIVULGACAO as dv
from config import BENCHMARK_PESOS
from FUNDO import DIAS_UTEIS, LIVROS_V5, PASTA, metricas, queda_maxima

FINAL = "Versão 5 (final)"
BASE = pd.Timestamp("2009-12-31")       # cota 100 do backtest
SERIES = ["fundo", "bench", "controle"]


def ler(pasta, nome):
    return pd.read_csv(pasta / nome, index_col=0, parse_dates=True)


def acumulado(d):
    """Retorno de cada série no trecho, em %."""
    return [100 * float((1 + d[c]).prod() - 1) for c in SERIES]


def rentabilidade(vivo):
    """Linhas da tabela da cota pública. Acima de um ano, também ao ano."""
    linhas = []
    for nome, d in dv.periodos(vivo):
        anos = len(d) / DIAS_UTEIS
        ao_ano = [100 * float((1 + d[c]).prod() ** (1 / anos) - 1) for c in SERIES] if anos > 1.05 else None
        linhas.append([nome, *acumulado(d), ao_ano])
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


def serie(diario, base):
    """Cotas para os gráficos: diárias nos últimos 13 meses, semanais antes."""
    cotas = 100 * (1 + diario[SERIES]).cumprod()
    corte = diario.index[-1] - pd.DateOffset(months=13)
    antes = cotas[cotas.index <= corte]
    antes = antes.groupby(antes.index.to_period("W-FRI")).tail(1)
    junto = pd.concat([pd.DataFrame(100.0, index=[base], columns=SERIES), antes, cotas[cotas.index > corte]])
    # Pior queda entre um ponto e o seguinte, para o gráfico não esconder o fundo do poço
    quedas = cotas[["fundo", "bench"]] / cotas[["fundo", "bench"]].cummax().clip(lower=100) - 1
    ponto = junto.index[junto.index.searchsorted(quedas.index)]
    quedas = (100 * quedas.groupby(ponto).min()).reindex(junto.index).fillna(0.0)
    return ([[f"{d:%Y-%m-%d}", *(round(v, 2) for v in linha)] for d, *linha in junto.itertuples()],
            [[round(v, 2) + 0.0 for v in quedas[c]] for c in ["fundo", "bench"]])


def bloco(diario, base):
    """Séries e métricas de um trecho: o backtest ou a cota pública."""
    pontos, quedas = serie(diario, base)
    mf, mb = por_mes(diario, "fundo"), por_mes(diario, "bench")
    completo = len(diario) >= dv.MIN_RISCO
    return {"serie": pontos, "quedas": quedas, "mensal": tabela_mensal(diario),
            "risco": [risco(diario, mf, "fundo"), risco(diario, mb, "bench")] if completo else None,
            "rel": relativo(diario, mf - mb) if completo else None,
            "giro": 100 * float(diario["giro"].sum()) * DIAS_UTEIS / len(diario)}


def gravar(caminho, dado):
    caminho.write_text(json.dumps(dado, ensure_ascii=False, indent=1, allow_nan=False) + "\n",
                       encoding="utf-8", newline="\n")


def main(pasta=PASTA / "dados", site=PASTA / "site"):
    diario, carteiras, decisoes = (ler(pasta, n) for n in ("cota.csv", "carteiras.csv", "decisoes.csv"))
    decisao = json.loads((pasta / "decisao_atual.json").read_text(encoding="utf-8"))
    sens = pd.read_csv(PASTA / "dados" / "sensibilidade.csv")
    dev = pd.read_csv(PASTA / "dados" / "pesquisa_desenvolvimento.csv")
    # Na data da tabela de variantes, as duas saídas precisam dar o mesmo resultado
    final = sens.set_index("variante").loc[FINAL]
    ate = diario[:final["fim"]]
    if abs(final["excesso"] - metricas(ate)["excesso"]) > 5e-5:
        raise ValueError("Rode FUNDO.py e SENSIBILIDADE.py antes: resultados diferentes.")

    antes, vivo = dv.separar(diario)
    lista = dv.eventos(vivo, carteiras, decisoes)
    # Ações em ACWI até 2026; de 2027 em diante, em IVV e IXUS
    desvios = 1 - carteiras["AGG"] - BENCHMARK_PESOS["ACWI"]
    m = metricas(ate)
    contra = metricas(ate.assign(bench=ate["controle"]))
    fatias = {"2010 a 2018, usado para escolher": ate[:"2018-12-31"],
              "2019 a 2026, conferência": ate["2019-01-01":], "2010 a 2026": ate}
    publica = None
    if vivo is not None:
        publica = {"fim": f"{vivo.index[-1] if len(vivo) else dv.ESTREIA:%Y-%m-%d}", "n": len(vivo),
                   "cota": [round(float(v), 4) for v in dv.cotas(vivo).iloc[-1]]}
        if len(vivo):
            publica |= {**bloco(vivo, dv.ESTREIA), "rent": rentabilidade(vivo), "origem": dv.origem(vivo)}
    dados = {
        "estreia": f"{dv.ESTREIA:%Y-%m-%d}", "vivo": publica, "eventos": lista, "hist": bloco(antes, BASE),
        "hist_fim": f"{antes.index[-1]:%Y-%m-%d}", "sens_fim": final["fim"], "decisao": decisao,
        # Aba do backtest: números congelados na data da pesquisa
        "m": m,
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
        "carteira": dv.lista_pesos(carteiras.iloc[-1]),
        "sens": [[r.variante, round(100 * r.excesso, 2), round(100 * r.te, 2), round(r.t, 2)]
                 for r in sens.itertuples()],
    }
    (site / "dados").mkdir(parents=True, exist_ok=True)
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"),
                       allow_nan=False).replace("<", "\\u003c")
    for origem, destino in (("modelo.html", "index.html"), ("cartao.html", "cartao.html")):
        modelo = (PASTA / "pagina" / origem).read_text(encoding="utf-8")
        (site / destino).write_text(modelo.replace("/*DADOS*/null", texto), encoding="utf-8", newline="\n")

    # Dados abertos, para as postagens
    etfs = ler(pasta, "etfs.csv") if vivo is not None else None
    rv = None
    if publica and publica.get("risco"):
        limpo = lambda d: {k: round(v, 3) for k, v in d.items()}
        rv = {"fundo": limpo(publica["risco"][0]), "benchmark": limpo(publica["risco"][1]), "relativo": limpo(publica["rel"])}
    backtest = {"periodo": f"2010-01-04 a {final['fim']}", "retorno_ao_ano_fundo": round(100 * m["retorno_fundo"], 2),
                "retorno_ao_ano_benchmark": round(100 * m["retorno_bench"], 2), "tracking_error": round(100 * m["te"], 2),
                "maior_queda_fundo": round(100 * m["queda_fundo"], 1), "t_da_diferenca": round(m["t_stat"], 2),
                "ressalva": "Uma carteira fixa com 64,5% em ações rendeu mais, e a diferença para o benchmark não é estatisticamente significativa."}
    gravar(site / "dados" / "resumo.json", dv.resumo(vivo, carteiras, decisao, etfs, rv, lista, backtest))
    gravar(site / "dados" / "eventos.json", lista)
    if vivo is not None:
        c = dv.cotas(vivo).round(4)
        c.columns = ["cota_fundo", "cota_benchmark"]
        c.join((100 * vivo[["fundo", "bench"]]).round(4).rename(columns={"fundo": "fundo_pct", "bench": "benchmark_pct"})
               ).to_csv(site / "dados" / "cota.csv", index_label="data", lineterminator="\n")
        w = carteiras[carteiras.index >= dv.ESTREIA]
        (100 * w.loc[:, (w != 0).any()]).round(2).to_csv(site / "dados" / "carteiras.csv", index_label="data", lineterminator="\n")
    print(f"site/: {'antes da estreia' if vivo is None else f'{len(vivo)} pregões, {len(lista)} eventos'}, "
          f"página com {(site / 'index.html').stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
