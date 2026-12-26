"""
Arquivo que contem variaveis globais do projeto
"""
BENCHMARK_PESOS = {'ACWI': 0.6, 'AGG': 0.4}



TICKERS = {
    # Equity - Países Principais
    "IVV":  {"nome": "iShares Core S&P 500 ETF", "tipo": "Equity"},
    "EWJ":  {"nome": "iShares MSCI Japan ETF", "tipo": "Equity"},
    "EWU":  {"nome": "iShares MSCI United Kingdom ETF", "tipo": "Equity"},
    "EWG":  {"nome": "iShares MSCI Germany ETF", "tipo": "Equity"},
    "EWQ":  {"nome": "iShares MSCI France ETF", "tipo": "Equity"},
    "EWC":  {"nome": "iShares MSCI Canada ETF", "tipo": "Equity"},
    "EWA":  {"nome": "iShares MSCI Australia ETF", "tipo": "Equity"},
    "EWL":  {"nome": "iShares MSCI Switzerland ETF", "tipo": "Equity"},
    "EWN":  {"nome": "iShares MSCI Netherlands ETF", "tipo": "Equity"},
    "EWT":  {"nome": "iShares MSCI Taiwan ETF", "tipo": "Equity"},
    "EWY":  {"nome": "iShares MSCI South Korea ETF", "tipo": "Equity"},
    "FXI":  {"nome": "iShares China Large-Cap ETF", "tipo": "Equity"},
    "INDY": {"nome": "iShares India 50 ETF", "tipo": "Equity"},

    # Equity - Demais países do ACWI
    "EWP":  {"nome": "iShares MSCI Spain ETF", "tipo": "Equity"},
    "EWI":  {"nome": "iShares MSCI Italy ETF", "tipo": "Equity"},
    "EWD":  {"nome": "iShares MSCI Sweden ETF", "tipo": "Equity"},
    "EWZ":  {"nome": "iShares MSCI Brazil ETF", "tipo": "Equity"},
    "EWS":  {"nome": "iShares MSCI Singapore ETF", "tipo": "Equity"},
    "EWH":  {"nome": "iShares MSCI Hong Kong ETF", "tipo": "Equity"},
    "EDEN": {"nome": "iShares MSCI Denmark ETF", "tipo": "Equity"},
    "EZA":  {"nome": "iShares MSCI South Africa ETF", "tipo": "Equity"},
    "EFNL": {"nome": "iShares MSCI Finland ETF", "tipo": "Equity"},
    "EWK":  {"nome": "iShares MSCI Belgium ETF", "tipo": "Equity"},

    # Fixed Income - Fatores
    "SHY":  {"nome": "iShares 1-3 Year Treasury Bond ETF", "tipo": "Fixed Income"},
    "IEF":  {"nome": "iShares 7-10 Year Treasury Bond ETF", "tipo": "Fixed Income"},
    "TLT":  {"nome": "iShares 20+ Year Treasury Bond ETF", "tipo": "Fixed Income"},
    "IGSB": {"nome": "iShares 1-5 Year Investment Grade Corporate Bond ETF", "tipo": "Fixed Income"},
    "LQD":  {"nome": "iShares iBoxx Investment Grade Corporate Bond ETF", "tipo": "Fixed Income"},
    "IGLB": {"nome": "iShares 10+ Year Investment Grade Corporate Bond ETF", "tipo": "Fixed Income"},
    "EMB":  {"nome": "iShares J.P. Morgan USD Emerging Markets Bond ETF", "tipo": "Fixed Income"},
    "CEMB": {"nome": "iShares J.P. Morgan EM Corporate Bond ETF", "tipo": "Fixed Income"},
    "HYG":  {"nome": "iShares iBoxx High Yield Corporate Bond ETF", "tipo": "Fixed Income"},
    "TIP":  {"nome": "iShares TIPS Bond ETF", "tipo": "Fixed Income"},
    "SHV":  {"nome": "iShares Short Treasury Bond ETF", "tipo": "Fixed Income"},

    # Fixed Income - Proxies do AGG
    "IEI":  {"nome": "iShares 3-7 Year Treasury Bond ETF", "tipo": "Fixed Income"},
    "MBB":  {"nome": "iShares MBS ETF", "tipo": "Fixed Income"},
    "CMBS": {"nome": "iShares CMBS ETF", "tipo": "Fixed Income"},
}

VARIAVEIS_FRED = {
    "T10Y2Y": {
        "bloco_analitico": "Curva de Juros",
        "nome_da_variavel": "10Y-2Y Treasury Spread",
        "frequencia": "Diária",
        "transformacao_matematica": "Nível X_t",
    },
    "T10Y3M": {
        "bloco_analitico": "Curva de Juros",
        "nome_da_variavel": "10Y-3M Treasury Spread",
        "frequencia": "Diária",
        "transformacao_matematica": "Nível X_t",
    },
    "DGS10": {
        "bloco_analitico": "Curva de Juros",
        "nome_da_variavel": "10-Year Treasury Yield",
        "frequencia": "Diária",
        "transformacao_matematica": "Δ_20d X_t",
    },
    "DGS2": {
        "bloco_analitico": "Curva de Juros",
        "nome_da_variavel": "2-Year Treasury Yield",
        "frequencia": "Diária",
        "transformacao_matematica": "X_t - FEDFUNDS_t",
    },
    "FEDFUNDS": {
        "bloco_analitico": "Política Monetária",
        "nome_da_variavel": "Effective Federal Funds Rate",
        "frequencia": "Diária",
        "transformacao_matematica": "Δ_12m X_t",
    },
    "DFEDTARU": {
        "bloco_analitico": "Política Monetária",
        "nome_da_variavel": "Target Upper Limit",
        "frequencia": "Diária",
        "transformacao_matematica": "Classificação discreta",
    },
    "CPIAUCSL": {
        "bloco_analitico": "Inflação",
        "nome_da_variavel": "Consumer Price Index",
        "frequencia": "Mensal",
        "transformacao_matematica": "(CPI_t / CPI_{t-12}) - 1",
    },
    "PCEPILFE": {
        "bloco_analitico": "Inflação",
        "nome_da_variavel": "Core PCE Index",
        "frequencia": "Mensal",
        "transformacao_matematica": "(PCE_t / PCE_{t-12}) - 1",
    },
    "T5YIE": {
        "bloco_analitico": "Inflação",
        "nome_da_variavel": "5-Year Breakeven Rate",
        "frequencia": "Diária",
        "transformacao_matematica": "Nível X_t",
    },
    "T5YIFR": {
        "bloco_analitico": "Inflação",
        "nome_da_variavel": "5Y5Y Forward Rate",
        "frequencia": "Diária",
        "transformacao_matematica": "Nível X_t",
    },
    "INDPRO": {
        "bloco_analitico": "Crescimento Real",
        "nome_da_variavel": "Industrial Production",
        "frequencia": "Mensal",
        "transformacao_matematica": "g_IP = ln(INDPRO_t) - ln(INDPRO_{t-1})",
    },
    "GDPC1": {
        "bloco_analitico": "Crescimento Real",
        "nome_da_variavel": "Real GDP",
        "frequencia": "Trimestral",
        "transformacao_matematica": "Variável de validação ex-post",
    },
    "UNRATE": {
        "bloco_analitico": "Crescimento Real",
        "nome_da_variavel": "Unemployment Rate",
        "frequencia": "Mensal",
        "transformacao_matematica": "Δ_12m X_t",
    },
    "ICSA": {
        "bloco_analitico": "Crescimento Real",
        "nome_da_variavel": "Initial Jobless Claims",
        "frequencia": "Semanal",
        "transformacao_matematica": "Moving Avg 4w -> Z(ICSA_{4w})",
    },
    "SAHMREALTIME": {
        "bloco_analitico": "Crescimento Real",
        "nome_da_variavel": "Sahm Recession Indicator",
        "frequencia": "Mensal",
        "transformacao_matematica": "Flag booleano (> 0.50)",
    },
    "BAMLH0A0HYM2": {
        "bloco_analitico": "Crédito",
        "nome_da_variavel": "ICE BofA US HY OAS",
        "frequencia": "Diária",
        "transformacao_matematica": "Δ_20d X_t e Nível",
    },
    "BAMLC0A4CBBB": {
        "bloco_analitico": "Crédito",
        "nome_da_variavel": "BBB Corporate OAS",
        "frequencia": "Diária",
        "transformacao_matematica": "Nível X_t",
    },
    "BAMLH0A3HYC": {
        "bloco_analitico": "Crédito",
        "nome_da_variavel": "CCC & Lower OAS",
        "frequencia": "Diária",
        "transformacao_matematica": "Stress Indicator",
    },
    "NFCI": {
        "bloco_analitico": "Condições Fin.",
        "nome_da_variavel": "Chicago Fed NFCI",
        "frequencia": "Semanal",
        "transformacao_matematica": "Nível X_t",
    },
    "STLFSI4": {
        "bloco_analitico": "Condições Fin.",
        "nome_da_variavel": "St. Louis Fed Stress",
        "frequencia": "Semanal",
        "transformacao_matematica": "Nível X_t",
    },
    "VIXCLS": {
        "bloco_analitico": "Volatilidade",
        "nome_da_variavel": "CBOE Volatility Index",
        "frequencia": "Diária",
        "transformacao_matematica": "State Variable (Faixas)",
    },
    "DTWEXBGS": {
        "bloco_analitico": "Câmbio",
        "nome_da_variavel": "Broad U.S. Dollar Index",
        "frequencia": "Diária",
        "transformacao_matematica": "Δ_20d X_t",
    },
    "M2SL": {
        "bloco_analitico": "Liquidez/Moeda",
        "nome_da_variavel": "M2 Money Supply",
        "frequencia": "Mensal",
        "transformacao_matematica": "Z(Δ_YoY M2_t)",
    },
    "DFII10": {
        "bloco_analitico": "Real Rates",
        "nome_da_variavel": "10-Year TIPS Yield",
        "frequencia": "Diária",
        "transformacao_matematica": "Nível X_t",
    },
    "SP500": {
        "bloco_analitico": "Mercado/Sentim.",
        "nome_da_variavel": "S&P 500",
        "frequencia": "Diária",
        "transformacao_matematica": "Price / MA_200",
    },
    "RU2000/SP500": {
        "bloco_analitico": "Mercado/Sentim.",
        "nome_da_variavel": "Russell 2000 / S&P 500",
        "frequencia": "Diária",
        "transformacao_matematica": "Ratio de apetite a risco",
    },
    "DCOILWTICO": {
        "bloco_analitico": "Commodities",
        "nome_da_variavel": "WTI",
        "frequencia": "Diária",
        "transformacao_matematica": "Relação com Real Yields",
    },
    "GOLDAMGBD228NLBM": {
        "bloco_analitico": "Commodities",
        "nome_da_variavel": "Gold",
        "frequencia": "Diária",
        "transformacao_matematica": "Relação com Real Yields",
    },
}