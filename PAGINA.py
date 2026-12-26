"""
PAGINA: gera fundo_numenor.html com os resultados salvos em dados/.

A cota cresce todo dia. A tabela de variantes é um retrato na data da pesquisa.

Uso, depois de ATUALIZAR.py (ou de FUNDO.py e SENSIBILIDADE.py):
    python PAGINA.py
"""
import json

import pandas as pd

from config import BENCHMARK_PESOS, TICKERS
from FUNDO import LIVROS_V5, PASTA, metricas

FINAL = "Versão 5 (final)"
AO_VIVO = "2026-12-26"                  # regras fixadas; daqui em diante é teste real


def main():
    ler = lambda n: pd.read_csv(PASTA / "dados" / n, index_col=0, parse_dates=True)
    diario, carteiras, decisoes = ler("cota.csv"), ler("carteiras.csv"), ler("decisoes.csv")
    sens = pd.read_csv(PASTA / "dados" / "sensibilidade.csv")
    m = metricas(diario)
    # Na data da tabela de variantes, as duas saídas precisam dar o mesmo resultado
    final = sens.set_index("variante").loc[FINAL]
    if abs(final["excesso"] - metricas(diario[:final["fim"]])["excesso"]) > 5e-5:
        raise ValueError("Rode FUNDO.py e SENSIBILIDADE.py antes: resultados diferentes.")
    ao_vivo = diario[AO_VIVO:]
    acumulado = lambda c: 100 * float((1 + ao_vivo[c]).prod() - 1)

    semanal = diario[["cota_fundo", "cota_bench"]].resample("W-FRI").last().dropna()
    semanal.index = [min(d, diario.index[-1]) for d in semanal.index]
    anual = (1 + diario[["fundo", "bench"]]).groupby(diario.index.year).prod() - 1
    desvios = carteiras - pd.Series(BENCHMARK_PESOS).reindex(carteiras.columns).fillna(0)
    controle = metricas(diario.assign(fundo=diario["controle"]))
    contra = metricas(diario.assign(bench=diario["controle"]))
    fatias = {"2010 a 2018, usado para escolher": diario[:"2018-12-31"],
              "2019 a 2026, conferência": diario["2019-01-01":final["fim"]],
              "2010 a 2026": diario[:final["fim"]]}
    dados = {
        "ctl": {"excesso": controle["excesso"], "queda": controle["queda_fundo"],
                "contra": contra["excesso"], "t": contra["t_stat"]},
        "fatias": [[nome, 100 * metricas(d)["excesso"], metricas(d)["t_stat"],
                    100 * metricas(d.assign(fundo=d["controle"]))["excesso"]]
                   for nome, d in fatias.items()],
        "vivo": {"n": len(ao_vivo), **{c: acumulado(c) for c in ["fundo", "bench", "controle"]}},
        "sens_fim": final["fim"],
        "desvio": 100 * float(desvios["ACWI"].mean()),
        "inicio": f"{diario.index[0]:%Y-%m-%d}", "fim": f"{diario.index[-1]:%Y-%m-%d}",
        "m": m,
        "serie": [[f"{d:%Y-%m-%d}", round(a, 2), round(b, 2)]
                  for d, a, b in semanal.itertuples()],
        "anual": [[int(a), round(100 * f, 2), round(100 * b, 2)] for a, f, b in anual.itertuples()],
        "meses": [{"d": f"{d:%Y-%m-%d}",
                   "t": {k: round(100 * v, 1) for k, v in linha.items() if abs(v) >= 0.0005},
                   "ic": [round(decisoes.at[d, c], 2) for c in LIVROS_V5],
                   "te": round(100 * decisoes.at[d, "te"], 2)}
                  for d, linha in desvios.iterrows()],
        "carteira": {k: round(100 * v, 1) for k, v in
                     carteiras.iloc[-1].sort_values(ascending=False).items() if v >= 0.0005},
        "sens": [[r.variante, round(100 * r.excesso, 2), round(100 * r.te, 2), round(r.t, 2)]
                 for r in sens.itertuples()],
        "nomes": {t: d["nome"].replace("iShares ", "").replace(" ETF", "") for t, d in TICKERS.items()},
        "acoes": [t for t, d in TICKERS.items() if d["tipo"] == "Equity"] + ["ACWI"],
    }
    modelo = (PASTA / "pagina" / "modelo.html").read_text(encoding="utf-8")
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    destino = PASTA / "fundo_numenor.html"
    destino.write_text(modelo.replace("/*DADOS*/null", texto), encoding="utf-8", newline="\n")
    print(f"{destino.name}: {destino.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
