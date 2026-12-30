"""
DIVULGACAO: cota pública do fundo, diário de eventos e resumo para postagens.

A cota pública nasce em 100 no fechamento de 04/01/2027. O que veio antes é backtest e fica
separado. Nada aqui muda a simulação: tudo sai de dados/cota.csv, carteiras.csv e decisoes.csv.
"""
import numpy as np
import pandas as pd

from config import BENCHMARK_PESOS

ESTREIA = pd.Timestamp("2027-01-04")    # primeiro pregão de 2027: compra da carteira, cota 100
CUSTO = 0.001                           # custo por negociação, o mesmo do motor
REVISAVEIS = 5                          # pregões recentes que ainda podem ser corrigidos
MIN_RISCO = 21                          # pregões antes de mostrar métricas de risco
SITE = "https://edu-moreira.github.io/Projeto_Numenor/"
AVISO = ("Fundo-modelo com carteira simulada, sem captação e sem dinheiro de clientes. Não é oferta "
         "nem recomendação de investimento. Rentabilidade simulada não garante resultado futuro.")
MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
LIMITES = {"dia": 0.015, "quedas": [0.05, 0.10, 0.15, 0.20, 0.30], "folga_maxima": 21,
           "vantagens": [0.5, 1.0, 2.0, 3.0, 5.0], "degrau": 5}


def num(v, casas=2, sinal=False):
    v = 0.0 if abs(v) < 0.5 * 10 ** -casas else v
    return f"{v:{'+' if sinal else ''},.{casas}f}".replace(",", " ").replace(".", ",").replace("-", "−")


def dia_br(d):
    return f"{d.day}{'º' if d.day == 1 else ''} de {MESES[d.month - 1]} de {d.year}"


def separar(diario):
    """Backtest até 2026 e cota pública de 05/01/2027 em diante (None antes da estreia)."""
    antes = diario[diario.index.year < ESTREIA.year]
    if diario.index[-1] < ESTREIA:
        return antes, None
    if ESTREIA not in diario.index:
        raise ValueError("Não há pregão em 04/01/2027: confira a data de estreia.")
    vivo = diario[diario.index > ESTREIA].copy()
    if len(vivo):
        # O fundo nasce em caixa e paga para montar a carteira. O custo entra na primeira variação.
        primeiro = vivo.index[0]
        for c in ["fundo", "controle"]:
            vivo.loc[primeiro, c] = (1 + vivo.at[primeiro, c]) * (1 - CUSTO) - 1
        vivo.loc[primeiro, "custo"] += CUSTO
    return antes, vivo


def cotas(vivo, colunas=("fundo", "bench")):
    inicio = pd.DataFrame(100.0, index=[ESTREIA], columns=list(colunas))
    return pd.concat([inicio, 100 * (1 + vivo[list(colunas)]).cumprod()])


def origem(d):
    """De onde veio a diferença para o benchmark, em pontos. É a soma dos dias."""
    return {"sinais": 100 * float(d["alocacao"].sum()), "troca_de_etfs": 100 * float(d["paises"].sum()),
            "custos": -100 * float(d["custo"].sum())}


def acoes(pesos):
    return 100 * (1 - float(pesos["AGG"]))


def motivo(notas):
    m, v = float(notas["Momentum cruzado"]), float(notas["Volatilidade administrada"])
    a = ("Em 12 meses, ações e títulos renderam mais que o Tesouro curto, o que pede mais ações" if m > 0 else
         "Em 12 meses, ações e títulos renderam menos que o Tesouro curto, o que pede menos ações" if m < 0 else
         "O sinal de momentum ficou neutro, porque ações e títulos discordam")
    b = ("a volatilidade recente está abaixo da média histórica, o que pede mais ações" if v > 0.005 else
         "a volatilidade recente está acima da média histórica, o que pede menos ações" if v < -0.005 else
         "a volatilidade está perto da média histórica")
    return f"{a}; {b}."


def lista_pesos(pesos):
    return {k: round(100 * float(v), 1) for k, v in pesos.sort_values(ascending=False).items() if v >= 0.0005}


def eventos(vivo, carteiras, decisoes):
    """Fatos relevantes da cota pública, do mais novo ao mais antigo."""
    if vivo is None:
        return []
    c = cotas(vivo)
    lista = []

    def por(data, tipo, relevancia, titulo, texto, **numeros):
        lista.append({"id": f"{data:%Y-%m-%d}-{tipo}", "data": f"{data:%Y-%m-%d}", "tipo": tipo,
                      "relevancia": relevancia, "titulo": titulo, "texto": texto, "numeros": numeros,
                      "pode_mudar": bool(len(c) <= REVISAVEIS or data >= c.index[-REVISAVEIS])})

    # Estreia e rebalanceamentos
    datas = [d for d in carteiras.index if d >= ESTREIA]
    for i, d in enumerate(datas):
        w, a = carteiras.loc[d], acoes(carteiras.loc[d])
        pesos = ", ".join(f"{num(v, 1)}% em {k}" for k, v in lista_pesos(w).items())
        n = {"pesos": lista_pesos(w), "acoes": round(a, 1), "benchmark_acoes": 100 * BENCHMARK_PESOS["ACWI"],
             "nota_momentum": round(float(decisoes.at[d, "Momentum cruzado"]), 2),
             "nota_volatilidade": round(float(decisoes.at[d, "Volatilidade administrada"]), 2)}
        if i == 0:
            por(d, "estreia", "alta", "O Númenor estreia com cota 100,00",
                f"Primeira carteira: {pesos}. {motivo(decisoes.loc[d])}", **n)
            continue
        antes = acoes(carteiras.loc[datas[i - 1]])
        muda = a - antes
        titulo = ("Rebalanceamento: fatia de ações quase igual" if abs(muda) < 0.5 else
                  f"Rebalanceamento: ações {'sobem' if muda > 0 else 'caem'} para {num(a, 1)}%")
        por(d, "rebalanceamento", "alta" if abs(muda) >= 3 else "media", titulo,
            (f"O alvo de ações segue perto de {num(a, 1)}%" if abs(muda) < 0.5 else
             f"O alvo de ações passa de {num(antes, 1)}% para {num(a, 1)}%") + ", com o benchmark em 60%. "
            f"{motivo(decisoes.loc[d])} Carteira: {pesos}.", acoes_antes=round(antes, 1), **n)

    # Fechamento de cada mês já encerrado
    for mes, d in vivo.groupby(vivo.index.to_period("M")):
        if mes == vivo.index[-1].to_period("M"):
            continue
        f, b = (100 * float((1 + d[k]).prod() - 1) for k in ("fundo", "bench"))
        o = origem(d)
        por(d.index[-1], "mes", "alta", f"{MESES[mes.month - 1].capitalize()} de {mes.year}: {num(f, sinal=True)}%",
            f"O fundo rendeu {num(f, sinal=True)}% e o benchmark {num(b, sinal=True)}%, diferença de "
            f"{num(f - b, sinal=True)} ponto{'s' if abs(f - b) >= 2 else ''}. A cota fechou em {num(c.at[d.index[-1], 'fundo'])}.",
            fundo=round(f, 2), benchmark=round(b, 2), diferenca=round(f - b, 2),
            origem_da_diferenca={k: round(v, 3) for k, v in o.items()})

    # Percorre a cota, só com o que se sabia em cada dia
    pico, data_pico, avisadas = 100.0, 0, set()
    degraus, vantagens = 100 + LIMITES["degrau"], set()
    for i, (d, linha) in enumerate(c.iloc[1:].iterrows(), 1):
        f, b, r = linha["fundo"], linha["bench"], float(vivo.at[d, "fundo"])
        if abs(r) >= LIMITES["dia"]:
            rb = float(vivo.at[d, "bench"])
            por(d, "dia", "alta" if abs(r) >= 2 * LIMITES["dia"] else "media",
                f"Dia de {'alta' if r > 0 else 'queda'} forte: {num(100 * r, sinal=True)}%",
                f"O fundo variou {num(100 * r, sinal=True)}% e o benchmark {num(100 * rb, sinal=True)}%. "
                f"A cota foi a {num(f)}.", fundo=round(100 * r, 2), benchmark=round(100 * rb, 2))
        if f > pico:
            if i - data_pico > LIMITES["folga_maxima"]:
                por(d, "maxima", "media", f"Nova máxima da cota: {num(f)}",
                    f"A cota passou do pico anterior depois de {i - data_pico} pregões.",
                    cota=round(f, 2), pregoes=i - data_pico)
            pico, data_pico, avisadas = f, i, set()
        novas = [q for q in LIMITES["quedas"] if 1 - f / pico >= q and q not in avisadas]
        if novas:
            avisadas |= set(novas)
            por(d, "queda", "alta" if novas[-1] >= 0.10 else "media", f"Queda desde o pico passa de {100 * novas[-1]:.0f}%",
                f"A cota está {num(100 * (1 - f / pico), 1)}% abaixo do pico de {num(pico)}. No mesmo intervalo, o "
                f"benchmark variou {num(100 * (b / c['bench'].iloc[data_pico] - 1), 1, True)}%.",
                queda=round(100 * (f / pico - 1), 2), pico=round(pico, 2))
        if f >= degraus:
            marca = int(f // LIMITES["degrau"] * LIMITES["degrau"])
            por(d, "marca", "media", f"Cota passa de {marca}", f"A cota fechou em {num(f)}, {num(f - 100, 2, True)}% desde a "
                f"estreia. O benchmark fez {num(b - 100, 2, True)}%.", cota=round(f, 2), benchmark=round(b, 2))
            degraus = marca + LIMITES["degrau"]
        dif = f - b
        novas = [s * v for v in LIMITES["vantagens"] for s in (1, -1) if s * dif >= v and s * v not in vantagens]
        if novas:
            vantagens |= set(novas)
            por(d, "vantagem", "media", f"{'Vantagem' if dif > 0 else 'Desvantagem'} sobre o benchmark chega a {num(abs(novas[-1]), 1)} ponto{'s' if abs(novas[-1]) >= 2 else ''}",
                f"Desde a estreia, o fundo rendeu {num(f - 100, 2, True)}% e o benchmark {num(b - 100, 2, True)}%.",
                diferenca=round(dif, 2))
    ordem = {"estreia": 0, "mes": 1, "rebalanceamento": 2}
    return sorted(lista, key=lambda e: (e["data"], -ordem.get(e["tipo"], 3)), reverse=True)


def periodos(vivo):
    """Trechos da cota pública que já existem por inteiro."""
    fim = vivo.index[-1]
    t = [("No dia", vivo.tail(1)), ("Na semana", vivo[vivo.index.to_period("W-FRI") == fim.to_period("W-FRI")]),
         ("No mês", vivo.loc[f"{fim:%Y-%m}"]), ("No ano", vivo.loc[f"{fim:%Y}"])]
    for m in (12, 24, 36, 60):
        corte = fim - pd.DateOffset(months=m)
        if corte >= ESTREIA:
            t.append((f"{m} meses", vivo[vivo.index > corte]))
    return t + [("Desde a estreia", vivo)]


def resumo(vivo, carteiras, decisao, etfs, risco, lista, backtest):
    """Tudo o que uma postagem precisa, em um arquivo só."""
    r = {
        "fundo": "Númenor", "moeda": "USD", "benchmark": "60% ACWI, 40% AGG", "estreia": f"{ESTREIA:%Y-%m-%d}",
        "situacao": "antes_da_estreia" if vivo is None else "ao_vivo",
        "aviso_obrigatorio": AVISO,
        "como_usar": [
            "Inclua o aviso_obrigatorio em toda postagem.",
            "Use só números destes arquivos. Percentuais já estão em %, e diferenças em pontos percentuais.",
            "Nunca misture a cota pública com o backtest. Ao citar o backtest, escreva a palavra backtest.",
            "Estes dados dizem o que mudou e quais ETFs pesaram, não por que o mercado se moveu. "
            "Para citar uma notícia como causa, confirme em fonte confiável e cite a fonte.",
            "Espere pode_mudar ser falso antes de publicar um número, ou avise que ele é preliminar.",
            "Conte também os períodos ruins. Com menos de 252 pregões, não conclua que os sinais funcionam.",
            "Guarde o id de cada evento já publicado para não repetir."],
        "links": {"site": SITE, "diario": SITE + "#diario", "estrategia": SITE + "#estrategia",
                  "eventos": SITE + "dados/eventos.json", "cota": SITE + "dados/cota.csv",
                  "carteiras": SITE + "dados/carteiras.csv", "codigo": "https://github.com/Edu-Moreira/Projeto_Numenor",
                  "imagem_cota": SITE + "imagens/cota.png", "imagem_carteira": SITE + "imagens/carteira.png"},
        "backtest": backtest,
    }
    if vivo is None:
        r["proximo_passo"] = "Sinais no fechamento de 31/12/2026, compra e cota 100 em 04/01/2027, primeira variação em 05/01/2027."
        return r
    c = cotas(vivo, ("fundo", "bench", "controle"))
    r["data"], r["pregoes"] = f"{c.index[-1]:%Y-%m-%d}", len(vivo)
    r["cota"] = {k: round(float(v), 4) for k, v in zip(("fundo", "benchmark", "carteira_fixa_64_5"), c.iloc[-1])}
    r["carteira"] = {"data": f"{carteiras.index[-1]:%Y-%m-%d}", "pesos": lista_pesos(carteiras.iloc[-1]),
                     "motivo": motivo({"Momentum cruzado": decisao["s1"], "Volatilidade administrada": decisao["s2"]}),
                     "contas": decisao}
    r["periodos"] = []
    if len(vivo):
        for nome, d in periodos(vivo):
            f, b, k = (100 * float((1 + d[x]).prod() - 1) for x in ("fundo", "bench", "controle"))
            r["periodos"].append({
                "nome": nome, "de": f"{d.index[0]:%Y-%m-%d}", "fundo": round(f, 3), "benchmark": round(b, 3),
                "diferenca": round(f - b, 3), "carteira_fixa_64_5": round(k, 3),
                "origem_da_diferenca": {x: round(v, 3) for x, v in origem(d).items()},
                "etfs": {x: round(100 * float((1 + etfs.loc[d.index, x]).prod() - 1), 3) for x in etfs}})
    r["risco"] = risco or f"Disponível a partir de {MIN_RISCO} pregões."
    r["ultimos_eventos"] = lista[:5]
    return r
