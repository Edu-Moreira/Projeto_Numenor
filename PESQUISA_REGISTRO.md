# Registro da pesquisa: versão 5

Escrito antes de rodar qualquer teste destas hipóteses. Não editar depois do teste.

## Ressalva
As versões 1 a 4 já foram vistas de 2010 a 2026. O período de 2019 em diante não é
inédito para quem escreveu as regras: sabe-se, por exemplo, que o crédito caiu em 2020
e que os títulos caíram em 2022. A prova abaixo reduz o ajuste ao passado, não o elimina.
Países por momentum e por reversão ficam de fora porque já falharam nas versões anteriores.

## Hipóteses (um livro para cada)
Todo livro é um desvio de soma zero sobre 60% ACWI / 40% AGG, decidido no último pregão
do mês e executado no fechamento seguinte. "12m" = 252 pregões, incluindo o último mês.

1. **Momentum cruzado** (Pitkäjärvi, Suominen e Vaittinen, 2020). Nota = média dos sinais
   de (ACWI 12m - SHY 12m) e (AGG 12m - SHY 12m). Compra ACWI e vende AGG na proporção da nota.
2. **Volatilidade administrada** (Moreira e Muir, 2017). Nota = vol. média histórica do ACWI
   (tudo até a data) / vol. dos últimos 21 pregões - 1, limitada a [-1, 1]. Mesma troca do livro 1.
3. **Momentum de juros** (Sihvonen, 2024). Se IEF 12m > SHY 12m, troca AGG por TLT;
   se não, troca AGG por SHY.
4. **Países de beta baixo** (Frazzini e Pedersen, 2014). Compra em partes iguais o terço de
   países com menor beta contra o ACWI (504 pregões).
5. **Crédito com filtro** (carry com tendência). Compra HYG só quando HYG 12m > SHY 12m.

Livros 4 e 5 são neutros em beta: compram x, vendem x*beta de ACWI e x*(1-beta) de AGG,
com beta limitado a [0, 1] e medido em 504 pregões contra o ACWI.

## Tamanho, limites e custo
- Cada livro mira tracking error previsto de 1,0% (nota cheia), covariância de 504 pregões.
- O fundo soma os livros aprovados e reduz tudo na mesma proporção se passar de 1,25%.
- Limites: 10% por país e HYG, 25% por título do Tesouro, 10 pontos de desvio em ações,
  sem venda a descoberto. Quem estoura encolhe o livro inteiro.
- Custo de 0,10% por unidade negociada.

## Dados
Preços ajustados. Antes de 28/03/2008 o ACWI não existia: usa-se 50% IVV + 50% EFA,
rebalanceado todo dia, só na fase de desenvolvimento.

## Desenvolvimento: 31/12/2004 a 31/12/2018
Aprova um livro se, líquido de custo, ele tiver:
- razão de informação maior que 0,20 no período inteiro; e
- excesso positivo nas duas metades (2005-2011 e 2012-2018).

Sem livro aprovado, a pesquisa termina e 2019 em diante não é aberto.

## Conferência: 01/01/2019 até o fim dos dados
Uma única rodada, com o fundo que somar os livros aprovados.
Passa se o excesso líquido for positivo e o tracking error realizado for de até 2,0%.
- **Passou:** vira a versão 5 do fundo. O teste t é divulgado; abaixo de 2, a página não
  pode dizer que a vantagem está provada.
- **Não passou:** o fundo continua na versão 4 e a tentativa é divulgada.
Nenhuma regra muda depois da conferência.
