"""
ATUALIZAR: acrescenta os pregões novos à cota. É o que o GitHub Actions roda.

O passado não é reescrito. Só os últimos pregões podem mudar, porque o Yahoo às
vezes corrige um preço ou lança um dividendo com atraso. Se a cota recalculada
divergir do histórico travado, o programa para com erro e não grava nada.

Uso:
    python ATUALIZAR.py
"""
import time

import pandas as pd

import PESQUISA as pq
from FUNDO import PASTA, simular_controle, simular_v5
from TILT import baixar_dados

ATIVOS = ["ACWI", "AGG", "SHY", "SHV", "IVV"]   # tudo o que a versão 5 usa
REVISAVEIS = 5                          # pregões recentes que ainda podem mudar
TOLERANCIA = 5e-4                       # diferença máxima no retorno diário travado
SALTO_MAXIMO = {"ACWI": 0.15, "AGG": 0.06}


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
    novo = novo.reindex(columns=antigo.columns, fill_value=0.0)
    return pd.concat([antigo[:trava], novo[novo.index > trava]])


def atualizar(precos, cota, carteiras, decisoes):
    """Devolve as três tabelas atualizadas."""
    if precos.index[-1] < cota.index[-1]:
        raise ValueError("Os preços baixados terminam antes da cota gravada.")
    conferir_precos(precos)
    pq.carregar_dados = lambda: (precos, None)
    longos = pq.precos_longos()
    diario, cart, dec = simular_v5(precos=longos)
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
    return nova, juntar(carteiras, cart, trava), juntar(decisoes, dec, trava)


def main():
    nomes = ["cota.csv", "carteiras.csv", "decisoes.csv"]
    ler = lambda n: pd.read_csv(PASTA / "dados" / n, index_col=0, parse_dates=True,
                                float_precision="round_trip")
    tabelas = [ler(n) for n in nomes]
    novas = atualizar(so_pregoes_fechados(baixar()), *tabelas)
    for nome, tabela in zip(nomes, novas):
        tabela.to_csv(PASTA / "dados" / nome, lineterminator="\n")
    antes, cota = tabelas[0], novas[0]
    print(f"{len(cota) - len(antes)} pregão(ões) novo(s). Último: {cota.index[-1]:%d/%m/%Y}. "
          f"Fundo {cota['cota_fundo'].iloc[-1]:.2f}, benchmark {cota['cota_bench'].iloc[-1]:.2f}.")


if __name__ == "__main__":
    main()
