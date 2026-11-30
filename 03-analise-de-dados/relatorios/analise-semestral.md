# DiferenteOps — Análise semestral da Distribuidora Diferente

**Período de 01/10/2025 a 31/03/2026 · Análise de Dados**

O semestre simulado registrou **97,39% de atendimento em unidades**, **0,51% de perdas a custo** e **0,00% de exposição ao vencimento em 30 dias no fechamento**. O ponto operacional mais relevante no recorte foi a disponibilidade de estoque entre recebimentos. Dezembro teve 82 das 274 unidades faltantes, e o estoque de café esgotou antes de uma compra que chegou na data programada. Os seis lotes com validade dentro do semestre foram totalmente vendidos em outubro.

## 1. Objetivo e dados

A análise investiga como a reposição e a cobertura se relacionam com a disponibilidade dos produtos e as perdas de estoque em uma distribuidora B2B simulada. O atendimento mede a disponibilidade para a demanda. A taxa de perdas mede o impacto financeiro no estoque. A exposição registra o valor em risco em cada fechamento. Esses três recortes dão suporte aos objetivos do projeto sobre estoque, reposição e atendimento.

Os cálculos usam a [base tratada do ETL](../etl/semestre-referencia/tratados/), com 215 pedidos, 1.272 itens solicitados, 1.478 alocações de venda, 331 lotes e 182 fechamentos diários. A visão analítica tem uma linha por item solicitado. Os movimentos de estoque, as compras e os saldos diários permanecem em granularidade própria. Os arquivos tratados foram conferidos pelos hashes do manifesto do ETL, e os KPIs conciliam com os controles de unidades, receita, custo e estoque. O cálculo monetário usa centavos inteiros e apresenta os valores em reais.

## 2. KPIs oficiais

| Mês | Perdas a custo / estoque inicial do mês mais recebimentos | Estoque exposto / estoque válido no fechamento | Unidades atendidas / demanda elegível |
|---|---|---|---|
| Outubro | R$ 243,60 / R$ 33.050,80 = **0,74%** | R$ 0,00 / R$ 5.824,90 = **0,00%** | 1.801 / 1.816 = **99,17%** |
| Novembro | R$ 93,80 / R$ 30.615,50 = **0,31%** | R$ 0,00 / R$ 5.085,10 = **0,00%** | 1.702 / 1.761 = **96,65%** |
| Dezembro | R$ 205,60 / R$ 32.794,90 = **0,63%** | R$ 0,00 / R$ 6.556,10 = **0,00%** | 1.756 / 1.838 = **95,54%** |
| Janeiro | R$ 118,10 / R$ 31.708,30 = **0,37%** | R$ 0,00 / R$ 5.934,80 = **0,00%** | 1.752 / 1.796 = **97,55%** |
| Fevereiro | R$ 60,30 / R$ 27.849,60 = **0,22%** | R$ 0,00 / R$ 5.751,20 = **0,00%** | 1.549 / 1.593 = **97,24%** |
| Março | R$ 79,00 / R$ 28.958,20 = **0,27%** | R$ 0,00 / R$ 4.939,60 = **0,00%** | 1.663 / 1.693 = **98,23%** |
| **Semestre** | R$ 800,40 / R$ 155.825,20 = **0,51%** | R$ 0,00 / R$ 4.939,60 em 31/03 = **0,00%** | 10.223 / 10.497 = **97,39%** |

Na perda semestral, o denominador é R$ 18.600,80 em estoque inicial mais R$ 137.224,40 em recebimentos. Para cada mês a partir de novembro, a abertura é o saldo válido do fechamento anterior. A exposição é uma medida de posição e, no semestre, usa o fechamento de 31/03. A janela oficial inclui lotes válidos com saldo e 1 a 30 dias de validade restante. No atendimento, as desistências retiram 117 unidades da demanda bruta de 10.614. Pedidos parcialmente atendidos e cancelamentos por falta de estoque integram a demanda elegível. [Tabela de KPIs e componentes](../resultados/analise-semestral/tabelas/kpis-oficiais.csv)

![Atendimento mensal e unidades faltantes](../resultados/analise-semestral/graficos/01-atendimento-mensal.png)

## 3. Indicadores de apoio

| Medida | Resultado no semestre | Leitura |
|---|---|---|
| **Pedidos completos** | 173 / 215 = **80,47%** | O pedido conta como completo quando todos os seus itens foram atendidos no estoque. |
| **Pedidos parciais** | 39 / 215 = **18,14%** | Carregam as faltas que afetam o resultado em unidades neste cenário. |
| **Cancelamentos por falta de estoque** | 0 / 215 = **0,00%** | A insuficiência ocorreu em itens de pedidos que tiveram algum atendimento. |
| **Desistências** | 3 / 215 = **1,40%** | Registradas separadamente para preservar o denominador do atendimento. |
| **Composição das perdas** | 52 unidades e R$ 800,40 em avarias. R$ 0,00 em vencimentos. | Avarias somaram R$ 800,40 / R$ 800,40 = **100,00%** das perdas monetárias. |
| **Três maiores perdas por SKU** | Café R$ 259,70, feijão carioca R$ 170,10 e mel R$ 58,50. R$ 488,30 / R$ 800,40 = **61,01%**. | Prioriza a revisão da inspeção e do manuseio por impacto financeiro. |
| **Margem bruta** | R$ 212.031,68 em receita − R$ 150.085,20 em custo vendido = R$ 61.946,48. R$ 61.946,48 / R$ 212.031,68 = **29,22%**. | Mede a margem sobre as vendas. As perdas permanecem registradas separadamente. |
| **Perdas sobre receita** | R$ 800,40 / R$ 212.031,68 = **0,38%**. | Contextualiza o impacto da perda em relação ao valor vendido. |
| **Cobertura no fechamento** | Mediana de **7,96 dias** em 2.730 observações SKU-dia. | Usa o saldo válido dividido pela demanda diária elegível de referência do SKU. |

As faltas atingiram 14 dos 15 SKUs. Cúrcuma e arroz integral lideraram com 33 unidades faltantes cada, seguidos por leite de coco (32), farinha (30) e café e açúcar (26 cada). A mesma falta de 33 unidades representou **33/460 (7,17%)** na cúrcuma e **33/1.075 (3,07%)** no arroz. O volume ajuda a priorizar impacto total, e a taxa mostra a intensidade da falta para cada produto. [Tabela por SKU](../resultados/analise-semestral/tabelas/sku-atendimento-cobertura.csv)

![Pareto das faltas por SKU](../resultados/analise-semestral/graficos/02-pareto-faltas-sku.png)

## 4. Distribuição, associação e outliers

A quantidade solicitada por item elegível teve mediana de 8 unidades, metade central de 6 a 11 e extremos de 2 a 16 (1.256 itens). A cobertura diária de fechamento teve metade central de 5,05 a 11,09 dias. Nas 375 observações SKU-semana de semanas completas do semestre, a mediana de unidades faltantes foi zero, com máximo de 26. Essa distribuição concentra um resultado frequente de zero e episódios de falta de intensidades bem diferentes. [Estatística descritiva](../resultados/analise-semestral/tabelas/estatistica-descritiva.csv)

A correlação de Spearman entre **cobertura na segunda-feira antes dos pedidos** e **percentual de unidades faltantes da semana** foi **ρ = −0,353**, com 362 observações e 37 com ruptura. A amostra cobre 25 semanas completas. Das 375 combinações, 13 ficaram fora da correlação por terem demanda zero e, portanto, taxa indefinida. As semanas nas extremidades do semestre foram descartadas na comparação por serem incompletas. Cobertura menor esteve associada a mais faltas, com repetição dos mesmos SKUs ao longo das semanas, muitos empates em zero e efeito possível da intensidade da demanda e da reposição. A associação é exploratória para este cenário. [Base SKU-semana](../resultados/analise-semestral/tabelas/sku-semana.csv)

![Distribuição da cobertura e correlação com ruptura](../resultados/analise-semestral/graficos/05-cobertura-e-rupturas.png)

### Gravidade das faltas nas semanas completas

Das **375 combinações produto-semana completa**, **338** tiveram zero faltas e **37** tiveram pelo menos uma. Para avaliar a gravidade quando já houve falta, os quartis foram calculados sobre as 37 combinações positivas. Os zeros permanecem na descrição geral e nos indicadores. Com **Q1 = 3** e **Q3 = 9** unidades, o intervalo interquartil é **6** e o limite superior da regra é **9 + 1,5 × 6 = 18 unidades**. Foram sinalizados os episódios estritamente acima desse limite. [Tabela gerada pelo notebook](../resultados/analise-semestral/tabelas/outliers-faltas-sku-semana.csv)

| Produto | Início da semana | Solicitadas | Faltantes | Percentual faltante |
|---|---|---:|---:|---:|
| Café orgânico | 29/12/2025 | 54 | **26** | 48,15% |
| Farinha de mandioca | 17/11/2025 | 64 | **19** | 29,69% |

Os dois episódios somaram **45 de 262 unidades faltantes (17,2%)** nas semanas completas. As 274 faltas do semestre incluem também as semanas parciais.

## 5. Dezembro e o caso do café

Dezembro concentrou **82/274 (29,93%)** das unidades faltantes do semestre. Café (26), cúrcuma (15) e açúcar (12) somaram **53/82 (64,63%)** das faltas do mês. Foi o mês com menor atendimento e também o de maior demanda elegível, com 1.838 unidades. O cruzamento dos pedidos pela sua ordem de processamento com o estoque disponível identificou 14 itens com falta. [Registros de ruptura e próxima chegada](../resultados/analise-semestral/tabelas/rupturas-dezembro.csv)

| Data | Evidência para o café orgânico de 500 g |
|---|---|
| 29/12 | A revisão encontrou 21 unidades válidas e zero compras anteriores pendentes elegíveis. O alvo de proteção era de 73,86 unidades. A diferença de 52,86 foi arredondada para **60**, em embalagens de dez. |
| 30/12 | A demanda elegível do dia foi de 26 unidades para 21 disponíveis antes dos pedidos. Faltaram **5**. |
| 31/12 | O estoque ficou zerado durante os pedidos. A demanda de **21** unidades ficou sem atendimento. |
| 01/01 | A compra de **60 unidades** entrou na data prevista pelo calendário do simulador. |

A compra cobria um horizonte de proteção calculado a partir de demanda média e revisão semanal. O momento previsto para a entrada deixou dois dias de demanda acima do saldo já disponível. O arredondamento acrescentou unidades à compra que ainda estava por chegar. Nas 316 compras recebidas no semestre, a data efetiva coincidiu com a programada por construção do simulador. Os recebimentos em 25/12 e 01/01 também seguem a hipótese de que o calendário simulado não trata feriados. A conclusão sobre o intervalo entre revisões vale dentro desse calendário e merece verificação antes de transposição operacional. [Série diária do café](../resultados/analise-semestral/tabelas/caso-cafe.csv)

![Estoque, demanda e recebimentos de café](../resultados/analise-semestral/graficos/03-cafe-dezembro.png)

## 6. Por que a exposição a vencimento foi zero

Seis lotes de aveia e granola tinham validade entre fevereiro e março. A última posição positiva de cada um ocorreu em outubro. As 276 unidades desses lotes foram vendidas e todos chegaram à véspera da validade com saldo zero. Em outro recorte, considerando todos os lotes com saldo positivo nos 182 fechamentos, o menor prazo restante foi de 116 dias. O estoque remanescente de 31/03 tinha primeira validade em 22/08/2026.

As janelas exploratórias de 60 e 90 dias também não encontraram saldo exposto. Na janela de 120 dias apareceram seis lotes em 15 fechamentos, com pico de **R$ 144,50**. Essa janela ajuda a verificar a distância dos saldos ao vencimento e tem função diagnóstica. A medida oficial continua em 30 dias. O teste controlado da etapa 1 verificou a entrada de um lote aos 30 dias e a exclusão de outro aos 31 até o dia seguinte. Os resultados descrevem lotes escoados com folga sob as hipóteses de idade e giro desta simulação. A adequação da validade restante no recebimento e no estoque inicial depende de registros de uma operação comparável. [Trajetória dos lotes](../resultados/analise-semestral/tabelas/lotes-com-validade-no-semestre.csv) · [Janelas exploratórias](../resultados/analise-semestral/tabelas/exposicao-janelas.csv)

![Último fechamento com saldo e validade dos seis lotes](../resultados/analise-semestral/graficos/04-validade-aveia-granola.png)

## 7. Conclusão e recomendações

**O principal gargalo do semestre simulado foi a disponibilidade de estoque entre recebimentos.** O atendimento foi de **97,39%** (10.223 de 10.497 unidades elegíveis), com 274 faltas. Menor cobertura no início da semana esteve associada a mais faltas (Spearman **ρ = −0,353**). Os dois episódios mais graves segundo a regra interquartil, café e farinha de mandioca, concentraram **45 das 262 faltas em semanas completas (17,2%)**. No café, o saldo acabou antes da chegada programada. Essas evidências sustentam a recomendação de reposição do **OBJ-01**: acompanhar o saldo e a demanda acumulada até a próxima entrada confirmada e avaliar revisões adicionais em semanas de pico. A comparação do piloto mostrou que elevar a proteção de três para quatro dias para farinha e azeite manteve as 74 faltas e aumentou o estoque final em R$ 136,00. [Comparação do piloto](../historico/comparacao-reposicao-sintese.csv)

No controle de perdas, priorizar café, feijão e mel pelo custo das avarias, cruzando inspeções com fornecedor e lote. Para vencimento, acompanhar validade restante por lote e validar o estoque de abertura e a idade dos recebimentos com registros reais antes de propor mudanças. A análise de atendimento, cobertura e perdas atende ao objetivo do projeto dentro da distribuidora simulada. Os prazos determinísticos, a ausência de feriados no calendário e a idade de lotes adotada limitam a transferência direta das recomendações para uma operação real.
