# Númenor

Fundo quantitativo simulado que parte de um benchmark 60% ACWI / 40% AGG e desloca a carteira
todo mês com dois sinais: momentum cruzado entre ações e títulos, e volatilidade.

**É uma simulação.** Não é um fundo registrado, uma oferta nem recomendação de investimento.

## Resultado até 24/12/2026
De 2010 a 2026, o fundo rendeu 7,35% ao ano, contra 7,23% do benchmark, com tracking error de
0,93%. A diferença não se distingue do acaso (t = 0,74), e uma carteira fixa com 64,5% em ações
rendeu mais: 7,53%. Os sinais estão fixos desde 26/12/2026; o que vem depois é o teste real.

## Versão 6, a partir de janeiro de 2027
No primeiro rebalanceamento de 2027 a fatia de ações passa do ACWI para IVV + IXUS, que cobram
taxas menores. Os sinais, o benchmark e a cota passada não mudam. O teste está em
`MELHORIAS_REGISTRO.md` e `MELHORIAS.py`: 0,20 ponto ao ano sobre a versão 5, com t de 1,5. É
economia de taxa, não acerto de mercado.

## Atualização diária
O workflow [`atualizar-cota.yml`](.github/workflows/atualizar-cota.yml) roda após o fechamento de
Nova York e de novo na manhã seguinte. Ele baixa os preços, acrescenta os pregões novos, gera a
página e grava a cota. O histórico é travado, exceto os 5 últimos pregões: se o recálculo divergir
dele, a execução falha e nada é gravado.

## Arquivos
| Arquivo | Função |
|---|---|
| `PESQUISA_REGISTRO.md`, `PESQUISA_ADENDO.md` | Hipóteses e regra de aprovação, escritas antes dos testes |
| `PESQUISA.py` | Sinais e motor da versão 5 |
| `VEICULO.py` | Versão 6: IVV + IXUS no lugar do ACWI |
| `MELHORIAS_REGISTRO.md`, `MELHORIAS.py` | Teste das mudanças de custo |
| `ATUALIZAR.py` | Acrescenta os pregões novos |
| `FUNDO.py`, `TILT.py`, `RISCO.py` | Métricas, motor das versões 1 a 4 e covariância |
| `SENSIBILIDADE.py`, `TESTES.py` | Todas as variantes testadas e testes de integridade |
| `PAGINA.py`, `pagina/` | Página do fundo |

## Rodar
Python 3.10.

```
pip install -r requirements.txt
python ATUALIZAR.py
python PAGINA.py
```
