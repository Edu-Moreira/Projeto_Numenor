"""
SENSIBILIDADE: todas as variantes de regra testadas, sem omitir nenhuma.

Uso:
    python SENSIBILIDADE.py
"""
import os

# Uma thread por processo: sem isso os processos disputam o processador
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import pandas as pd

from FUNDO import (LIVROS_V5, PASTA, carregar_dados, metricas, simular,
                   simular_controle, simular_v5)
from TILT import Regras

BASE = Regras()
VARIANTES = {
    "Versão 4: só ETF com sinal": BASE,
    "Versão 3: aceita ETF sem sinal": replace(BASE, exigir_sinal=False),
    "Versão 2: blocos misturados": replace(BASE, blocos_separados=False,
                                           exigir_sinal=False),
    "Versão 1: IC fixo, sem carry": replace(BASE, ic_adaptativo=False, peso_carry=0.0,
                                          blocos_separados=False, exigir_sinal=False),
    "v4: Só IC adaptativo, sem carry": replace(BASE, peso_carry=0.0),
    "v4: Só carry, com IC fixo": replace(BASE, ic_adaptativo=False),
    "v4: Premissa de 12 meses": replace(BASE, meses_premissa=12),
    "v4: Premissa de 120 meses": replace(BASE, meses_premissa=120),
    "v4: Só momentum nos países": replace(BASE, peso_valor=0.0),
    "v4: Só valor nos países": replace(BASE, peso_valor=1.0),
    "v4: Momentum de 6 meses": replace(BASE, momentum_meses=6),
    "v4: Momentum de 9 meses": replace(BASE, momentum_meses=9),
    "v4: Só o bloco de países": replace(BASE, usar_renda_fixa=False, usar_tendencia=False),
    "v4: Só o bloco de renda fixa": replace(BASE, usar_paises=False, usar_tendencia=False),
    "v4: Só o bloco de tendência": replace(BASE, usar_paises=False, usar_renda_fixa=False),
    "v4: Tracking error de 1,0%": replace(BASE, te_alvo=0.010),
    "v4: Tracking error de 2,0%": replace(BASE, te_alvo=0.020),
    "v4: Custo de 0,20%": replace(BASE, custo=0.0020),
    "v4: Covariância de 1 ano": replace(BASE, janela_cov=252),
}
# Versão 5 e os livros avulsos. None = controle com desvio fixo em ações
VARIANTES_V5 = {
    "Versão 5 (final)": LIVROS_V5,
    "Livro: momentum cruzado": ["Momentum cruzado"],
    "Livro: volatilidade administrada": ["Volatilidade administrada"],
    "Livro reprovado: momentum de juros": ["Momentum de juros"],
    "Livro reprovado: países de beta baixo": ["Países de beta baixo"],
    "Livro reprovado: crédito com filtro": ["Crédito com filtro"],
    "Controle: 64,5% em ações, sem sinal": None,
}
CORTE = "2019-01-01"


def controle():
    diario = simular_controle()
    diario["custo"] = diario["giro"] * 0.0010
    diario["paises"] = diario["renda_fixa"] = 0.0
    diario["alocacao"] = (1 + diario["fundo"]) / (1 - diario["custo"]) - 1 - diario["bench"]
    precos, _ = carregar_dados()
    diario["caixa"] = precos["SHV"].ffill().pct_change(fill_method=None).reindex(diario.index)
    return diario


def rodar(item):
    nome, regras = item
    if nome in VARIANTES_V5:
        diario = simular_v5(regras)[0] if regras else controle()
    else:
        diario, _, _ = simular(*carregar_dados(), regras)
    m = metricas(diario)
    antes, depois = metricas(diario[:"2018-12-31"]), metricas(diario[CORTE:])
    return {"variante": nome, "fim": f"{diario.index[-1]:%Y-%m-%d}", "excesso": m["excesso"], "te": m["te"], "ir": m["ir"],
            "t": m["t_stat"], "giro": m["giro_anual"],
            "excesso_ate_2018": antes["excesso"], "excesso_desde_2019": depois["excesso"],
            **m["contrib"]}


def main():
    with ProcessPoolExecutor(max_workers=6) as pool:
        tabela = pd.DataFrame(pool.map(rodar, {**VARIANTES_V5, **VARIANTES}.items()))
    tabela.to_csv(PASTA / "dados" / "sensibilidade.csv", index=False)
    pct = tabela.columns.difference(["variante", "fim", "ir", "t", "giro"])
    tabela[pct] *= 100
    print(tabela.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
