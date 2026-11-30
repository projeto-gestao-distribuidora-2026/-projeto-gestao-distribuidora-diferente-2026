# Dicionário de dados — DiferenteOps

Versão documental: 0.4.0. Marco de configurações consolidado. Configurações validadas em 0.3.1; regras de negócio 0.2.0 preservadas. As decisões vigentes estão em `../00-documentacao/decisoes.md`. Os oito CSVs de configuracoes e o JSON validado são as entradas vigentes. O gerador produz a base semestral, e o ETL disponibiliza os dados tratados e a visão analítica.

## 1. Escopo e padrões

Distribuidora Diferente, empresa fictícia B2B de orgânicos embalados; consultoria LBC TECH SOLUTIONS LTDA. Demonstração analítica, sem ERP produtivo. Horizonte inclusivo: 01/10/2025–31/03/2026, 182 dias corridos. Carteira vigente: 18 clientes (9 pequenos, 6 médios, 3 grandes), 15 produtos, 6 fornecedores e um CD. Preservar os sete segmentos, quatro zonas e diversidade de fases.

CSV em UTF-8, vírgula, ponto decimal, uma linha de cabeçalho, sem índice exportado. Datas ISO `AAAA-MM-DD`, booleanos `True`/`False`, nulos como campo vazio. Chaves sem espaços, códigos em maiúsculas; dias da semana em minúsculas sem acentos. Fuso America/Sao_Paulo. IDs são texto; quantidades físicas são inteiros; demanda esperada é decimal. Valores monetários usam precisão decimal, não somas de floats binários. Custos e preços de referência são preservados neste marco, sem validação externa de mercado.

Dias de cobertura são corridos; prazo de fornecedor conta dias de recebimento de segunda a sexta, excluindo o dia da emissão. Feriados permanecem fora do modelo simplificado e essa limitação deve ser informada. Um prazo de 1 dia útil emitido na sexta recebe na segunda, nunca no sábado.

## 2. Cadastros e configurações

As tabelas seguintes preservam a definição dos campos históricos, com as substituições explícitas desta versão. Não copiar as regras de 36 clientes, 12 meses ou 2% de avaria dos arquivos antigos.

### produtos.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `sku_id` | Texto | Chave primária, formato `ORG-XXX-NNN`. |
| `descricao_produto` | Texto | Nome e apresentação do produto. |
| `categoria` | Texto | Uma de: `Grãos e básicos`, `Bebidas e infusões`, `Cereais e farináceos`, `Mercearia premium`, `Temperos funcionais`. |
| `unidade_estoque` | Texto | Sempre `UN`. |
| `embalagem_compra` | Texto | `Fardo` ou `Caixa`. |
| `unidades_por_embalagem` | Inteiro | Quantidade de unidades por embalagem de compra. |
| `custo_unitario_referencia` | Decimal | Custo de referência por unidade, em reais, com ponto decimal. |
| `preco_venda_referencia` | Decimal | Preço de venda de referência por unidade, em reais, com ponto decimal. |
| `prazo_validade_dias` | Inteiro | Prazo de validade em dias. |
| `fornecedor_principal_id` | Texto | Chave estrangeira de `fornecedores.csv`. |

PK: sku_id. Manter os 15 SKUs, cinco categorias, apresentações, embalagens e validades históricas. Quantidade por embalagem e validade positivas; preço maior que custo. Prazo do produto é derivado do fornecedor, sem outro campo editável.

### fornecedores.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `fornecedor_id` | Texto | Chave primária, formato `FORN-NNN`. |
| `nome_fantasia` | Texto | Nome fictício do fornecedor. |
| `municipio` | Texto | Cidade do fornecedor. |
| `uf` | Texto | Sigla da unidade federativa. |
| `prazo_entrega_dias_uteis` | Inteiro | Prazo de entrega em dias úteis. |

PK: fornecedor_id. Seis fornecedores, prazo positivo de 1 a 3 dias úteis na configuração histórica. Não substituir prazos para compensar falha de estoque.

### clientes.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `cliente_id` | Texto | Chave primária, formato `CLI-NNN`. |
| `nome_fantasia` | Texto | Nome fictício coerente com o segmento. |
| `segmento` | Texto | Uma das categorias listadas abaixo. |
| `cnpj` | Texto | CNPJ fictício, com máscara `00.000.000/0001-00` e dígitos verificadores válidos. |
| `perfil_compra` | Texto | `PEQUENO`, `MEDIO` ou `GRANDE`. |
| `municipio` | Texto | Cidade do cliente. |
| `uf` | Texto | Sempre `SP`. |
| `ativo` | Booleano | Sempre `True` nesta configuração. |
| `dia_semana_pedido` | Texto | Dia preferencial de pedido, igual ao valor de `dia_semana` em `calendario.csv`. |
| `intervalo_compra_semanas` | Inteiro | 4 para PEQUENO, 2 para MEDIO e 1 para GRANDE. |
| `fase_ciclo_semanas` | Inteiro | Semana do ciclo em que o cliente inicia as compras. |
| `zona_entrega_id` | Texto | `R1`, `R2`, `R3` ou `R4`. |

PK: cliente_id. Exatamente 18 clientes ativos, composição 9/6/3. Intervalos 4/2/1 semanas; fase inteira de 0 até intervalo−1. Dias de pedido devem permitir pedido no calendário. Preservar IDs dos selecionados e suas preferências. CNPJs são declarados sintéticos; seus dígitos foram conferidos na validação, sem consulta cadastral real.

### calendario.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `dia` | Inteiro | 0 = domingo, 1 = segunda-feira, ..., 6 = sábado. |
| `dia_semana` | Texto | Nome do dia, sem acento. |
| `dia_operacional` | Booleano | Indica se a empresa opera no dia. |
| `permite_pedido` | Booleano | Indica se o cliente pode fazer pedido. |
| `permite_recebimento` | Booleano | Indica se a empresa recebe mercadoria do fornecedor. |
| `revisao_compra` | Booleano | Indica se há revisão de compra. |
| `inspecao_avaria` | Booleano | Indica se há inspeção de avaria. |

PK: dia. Sete linhas, domingo=0 até sábado=6. Pedidos de segunda a sábado, recebimentos de segunda a sexta, revisão segunda, inspeção quinta. Vencimento e fechamento continuam sendo processados em dias não operacionais.

### perfis_demanda.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `perfil_compra` | Texto | `PEQUENO`, `MEDIO` ou `GRANDE`. |
| `intervalo_compra_semanas` | Inteiro | 4, 2 ou 1 semanas. |
| `skus_por_pedido_min` | Inteiro | Mínimo de SKUs por pedido. |
| `skus_por_pedido_max` | Inteiro | Máximo de SKUs por pedido. |
| `quantidade_min_un` | Inteiro | Mínimo de unidades por SKU do pedido. |
| `quantidade_max_un` | Inteiro | Máximo de unidades por SKU do pedido. |
| `peso_carteira` | Inteiro | Quantidade de clientes do perfil. |

PK: perfil_compra. Manter as faixas históricas de K e de quantidade por SKU. peso_carteira passa a 9/6/3 e representa a contagem de clientes, não um peso extra para sortear pedidos. Cadastros e perfis devem concordar.

### parametros_produtos.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `sku_id` | Texto | PK e FK de produtos. |
| `demanda_media_diaria_un` | Decimal | Demanda elegível esperada por dia corrido; calculada pelo método da seção 3, sem arredondar para inteiro. |
| `demanda_bruta_media_diaria_un` | Decimal | Demanda esperada antes das desistências e da restrição de estoque. |
| `peso_popularidade` | Inteiro | 1, 2 ou 3; preservar pesos históricos. |

PK: sku_id, exatamente um registro por produto. Retirar os campos editáveis estoque_inicial_dias, estoque_alvo_dias e prazo_reposicao_dias_uteis: a cobertura inicial é cenário global, o alvo é derivado e o prazo vem do fornecedor. Preservar as colunas antigas somente no histórico. Valores calculados com pelo menos oito casas na exportação; manter precisão interna e registrar tolerância da conferência.

### preferencias_clientes.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `cliente_id` | Texto | Chave estrangeira de `clientes.csv`. |
| `sku_id` | Texto | Chave estrangeira de `produtos.csv`. |
| `fator_preferencia` | Decimal | 0.5, 1.0 ou 1.5. |

PK composta: cliente_id, sku_id. Exatamente 270 pares, sem ausência ou duplicação. Fatores 0.5, 1.0 ou 1.5, preservados para os clientes selecionados. Pesos relativos não são probabilidades marginais de inclusão em pedido com vários SKUs.

### sazonalidade_sku_mes.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `sku_id` | Texto | Chave estrangeira de `produtos.csv`. |
| `mes` | Inteiro | 1 a 12. |
| `fator_sazonal` | Decimal | 0.8 a 1.2, com passo de 0.1. |

PK composta: sku_id, mes. Manter 180 linhas, mesmo com horizonte semestral, para preservar o cadastro mensal. Fatores positivos; demais 11 SKUs neutros. Os fatores dos quatro SKUs foram adotados no CSV final enviado e conferidos na validação; continuam hipóteses sintéticas. Somar 12 por SKU é uma convenção sintética, não validação de mercado.

### execucao.json — configuração vigente

O arquivo vigente é configuracoes/execucao.json, versão 0.3.1. Registra período, cenário, fuso, calendário, semente, parâmetros, sensibilidade e vínculos dos oito CSVs. Semente 42, segurança de três dias e idade de fabricação de 10%–30% da validade foram aceitas como hipóteses para teste. Cobertura inicial de 21 dias, desistência de 2% e avaria de 0,5% permanecem. executar_gerador=false, OTIF e sensibilidade automática desabilitados. Os campos completos constam do catálogo de campos desta versão. Não há necessidade de renumerar versões de regras ou configurações quando somente sua documentação muda.

## 3. Método da demanda de referência

Este método foi executado na etapa 3 e reproduzido na validação conjunta da etapa 4. Não usar vendas realizadas para dimensionar necessidade, pois estoque insuficiente censura as vendas.

1. Usar a segunda-feira 29/09/2025 como âncora. Para cada data d, semana = piso((d−âncora)/7). O cliente compra quando semana módulo intervalo = fase, no dia cadastrado e permitido. Não criar eventos antes do início ou após o fim.
2. Em cada pedido, K é uniforme inteira entre os limites do perfil. Selecionar K SKUs distintos sequencialmente, com peso w(c,s) = preferência(c,s) × popularidade(s), renormalizando entre os ainda disponíveis a cada escolha.
3. A quantidade base Q de um SKU selecionado é uniforme inteira na faixa do perfil. No mês m, ajustar por round_half_even(Q × fator(s,m)). A expectativa deve ser a média dos resultados arredondados, não o arredondamento da média. Quantidade zero exclui o item; as faixas atuais e fatores propostos não produzem zero.
4. Calcular a probabilidade de inclusão de cada SKU, para cada K, respeitando a seleção sem reposição. Usar cálculo determinístico dos subconjuntos alcançáveis: probabilidade do conjunto vazio = 1; a transição de S para S unido a s tem probabilidade w(s)/(soma dos pesos fora de S). Somar os caminhos e, em tamanho K, os conjuntos que incluem o SKU. São apenas 15 SKUs; não enumerar permutações. Não substituir por K × w/soma(w).
5. Tirar a média das probabilidades nos valores possíveis de K. Para cada cliente/data/SKU, demanda bruta esperada = probabilidade de inclusão × expectativa da quantidade ajustada. Somar os pedidos do calendário em cada mês e SKU.
6. Demanda elegível esperada = demanda bruta esperada × 0.98, antes de qualquer restrição de estoque. Isso usa a desistência independente de 2% por pedido; não exclui a demanda que futuramente será perdida por falta de estoque.
7. Dividir os totais do horizonte por 182 dias corridos. Guardar a demanda bruta e a elegível; usar a elegível em demanda_media_diaria_un. Guardar também totais mensais, contagem programada de pedidos, método, precisão e hashes das entradas.

Conferências do cálculo: probabilidades entre zero e um; para cada K, soma das probabilidades de inclusão = K; soma das probabilidades dos subconjuntos de tamanho K = 1, dentro de tolerância numérica documentada. A soma da demanda por SKU deve reconciliar com a expectativa total dos pedidos. A distribuição da demanda entre SKUs depende das preferências da carteira selecionada.

A referência é expectativa do modelo sintético, não previsão ajustada a vendas observadas nem média do mercado. Reposição e estoque inicial não retroagem para alterar essa demanda. A mesma definição é usada pelo gerador.

## 4. Estoque, lotes e reposição

### Inicialização

Quantidade inicial por SKU = demanda_media_diaria_un × cobertura_inicial_dias, arredondada para cima ao múltiplo da embalagem. Demanda zero implica quantidade zero e nenhum lote fictício de quantidade zero. Cobertura de 21 dias é hipótese aprovada, sem garantia de serviço.

Criar no máximo um lote inicial por SKU com quantidade positiva. Registrar como SALDO_INICIAL, sem compra ou recebimento dentro do horizonte para a mesma quantidade. P03, aceita como hipótese, define recebimento em 30/09/2025 e idade desde fabricação na abertura entre teto(0.10 × validade) e piso(0.30 × validade), uniforme inteira. Para novos recebimentos, usar a mesma faixa de idade na data de chegada. Fabricação precede recebimento; validade = fabricação + prazo do SKU. Idade desde fabricação não é tempo de permanência neste CD. P03 está aceita como hipótese para teste, sem comprovação empírica.

### Revisão periódica

Na revisão de segunda-feira t, obter a chegada r(t,L) contando L dias úteis de recebimento após t. Seja t2 a próxima revisão e h = r(t2,L). O período de proteção H é h−t, em dias corridos. Com calendário simplificado e prazos 1/2/3, H normalmente é 8/9/10 dias.

Hipótese P02 aceita: alvo em unidades = demanda_media_diaria_un × (H + 3 dias de segurança). Assim, os 21 dias do estoque inicial não são reutilizados como alvo obrigatório. Três dias de segurança são uma hipótese operacional simples, não nível de serviço estatístico calibrado.

Posição considerada = saldo disponível dos lotes com validade posterior a r(t,L) + compras abertas previstas até h. Não há reservas nem backorders nesta versão. O saldo que vencerá até a chegada r(t,L) é excluído dessa posição, mas permanece no estado real até sua venda ou vencimento, e deve ser apresentado separadamente no relatório da revisão. Cada parcela é contada uma única vez; compras recebidas saem das abertas antes da revisão.

Quantidade a comprar = máximo(0, alvo − posição considerada), arredondada para cima ao múltiplo da embalagem. No máximo uma emissão por SKU em cada revisão. Não impor limite de quatro lotes, não criar compras retroativas nem tratar compra aberta como estoque vendável. Compras ainda não recebidas no fim do horizonte permanecem abertas e ficam fora do denominador de recursos recebidos.

### Motor diário

Um estado de lotes e uma cronologia: vencimento → recebimento → inspeção → revisão de compras → pedidos/atendimento → fechamento. Nenhuma dessas funções será implementada nesta etapa.

Vencimento bloqueia no início da data de validade e baixa o saldo, inclusive em domingos. Na quinta, inspecionar cada lote elegível ainda não inspecionado, inclusive lotes iniciais e recebidos naquele dia. Sortear avaria binomial(n=saldo inteiro antes da inspeção, p=probabilidade do cenário). Registrar inspeção mesmo com resultado zero. Um lote sem saldo pode ser marcado como inspecionado com n=0; nunca aplicar novamente. Perdas positivas geram movimento; resultado zero não gera movimento fictício.

Venda aloca FEFO, com desempate por recebimento e ID do lote. Data de venda >= recebimento e < validade. Saldo nunca negativo. Registrar uma sequência de eventos que permita auditar a ordem intradiária. A ordem entre pedidos do mesmo dia deverá ser explícita, reprodutível e mantida ao comparar cenários; não depende da disponibilidade de estoque.

## 5. Pedidos e atendimento

Cada pedido mantém seus itens solicitados mesmo quando cancelado. Aplicar desistência uma vez por pedido, antes da alocação. Em desistência: atendimento zero e quantidade não atendida igual à solicitada; excluir esse pedido do KPI de atendimento.

Para os demais, alocar os saldos disponíveis. Status ATENDIDO_TOTAL somente se todas as quantidades forem atendidas; ATENDIDO_PARCIAL se a soma atendida for positiva e menor que a solicitada; CANCELADO/SEM_ESTOQUE se nada for atendido. Estoque positivo insuficiente em um único SKU também produz parcial. Não completar o saldo em data posterior e não substituir produtos.

Por item: solicitado = atendido + não atendido. Por item atendido, soma das quantidades das vendas por lote = quantidade atendida, com igualdade. Cancelados não têm venda, expedição ou entrega. Expedição, quando existente, acompanha a saída comercial; promessas e entregas não serão preenchidas arbitrariamente. OTIF permanece desabilitado até resolver A01.

## 6. Tabelas transacionais

As cinco tabelas históricas abaixo são preservadas em seus campos básicos; regras complementares desta seção prevalecem. Estes são esquemas documentados, sem arquivos transacionais gerados.

### pedidos.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `pedido_id` | Texto | Chave primária, formato `PED-NNNNNN`. |
| `cliente_id` | Texto | Chave estrangeira de `clientes.csv`. |
| `data_pedido` | Data | Data em que o pedido foi criado. |
| `status_pedido` | Texto | `ATENDIDO_TOTAL`, `ATENDIDO_PARCIAL` ou `CANCELADO`. |
| `motivo_cancelamento` | Texto | `DESISTENCIA_CLIENTE` ou `SEM_ESTOQUE`, vazio se não cancelado. |
| `data_expedicao` | Data | Data de expedição, vazia se cancelado. |
| `data_prometida_original` | Data | Data prometida antes de conhecer o resultado. |
| `data_entrega_efetiva` | Data | Data de entrega, vazia se cancelado. |

### itens_pedido.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `item_pedido_id` | Texto | Chave primária, formato `ITP-NNNNNNN`. |
| `pedido_id` | Texto | Chave estrangeira de `pedidos.csv`. |
| `sku_id` | Texto | Chave estrangeira de `produtos.csv`. |
| `quantidade_solicitada` | Inteiro | Quantidade pedida, após sazonalidade. |
| `quantidade_atendida` | Inteiro | Quantidade efetivamente vendida. |
| `quantidade_nao_atendida` | Inteiro | Quantidade pedida menos atendida. |

### lotes.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `lote_id` | Texto | Chave primária, formato `LOTE-NNNN`. |
| `sku_id` | Texto | Chave estrangeira de `produtos.csv`. |
| `fornecedor_id` | Texto | Chave estrangeira de `fornecedores.csv`. |
| `data_recebimento` | Data | Data de chegada do lote. |
| `data_fabricacao` | Data | Data de fabricação. |
| `data_validade` | Data | Data de validade. |
| `quantidade_recebida` | Inteiro | Quantidade recebida. |
| `quantidade_disponivel` | Inteiro | Saldo disponível. |
| `custo_unitario_lote` | Decimal | Custo por unidade do lote. |

### itens_venda.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `venda_item_id` | Texto | Chave primária, formato `VEN-NNNNNNN`. |
| `item_pedido_id` | Texto | Chave estrangeira de `itens_pedido.csv`. |
| `lote_id` | Texto | Chave estrangeira de `lotes.csv`. |
| `data_venda` | Data | Data da saída comercial. |
| `quantidade` | Inteiro | Quantidade vendida. |
| `preco_unitario_praticado` | Decimal | Preço praticado. |

### movimentos_estoque.csv

| Coluna | Tipo | Regra |
|---|---|---|
| `movimento_id` | Texto | Chave primária, formato `MOV-NNNNNNN`. |
| `data_hora_movimento` | Data/hora | Data e hora do movimento. |
| `lote_id` | Texto | Chave estrangeira de `lotes.csv`. |
| `tipo_movimento` | Texto | `SALDO_INICIAL`, `ENTRADA`, `VENDA` ou `PERDA`. |
| `quantidade` | Inteiro | Quantidade movimentada. |
| `motivo_perda` | Texto | `VENCIMENTO` ou `AVARIA`, apenas em `PERDA`. |
| `venda_item_id` | Texto | Chave estrangeira de `itens_venda.csv`, obrigatório em `VENDA`. |

### Complementos obrigatórios dos esquemas

| Tabela | Complemento e interpretação |
|---|---|
| pedidos | Acrescentar ordem_processamento_dia (inteiro positivo). Data prometida pode ser nula enquanto OTIF estiver desabilitado; não alegar entrega simulada. Motivo nulo em não cancelados e obrigatório em cancelados. |
| itens_pedido | PK item_pedido_id; unicidade adicional pedido_id + sku_id. Quantidades não negativas, solicitada positiva. |
| lotes | Acrescentar origem_lote (INICIAL/COMPRA), compra_id (FK, nulo em inicial). quantidade_recebida representa a quantidade de origem do lote, inclusive inicial, mas sua classificação contábil depende de origem_lote; não somar iniciais como recebimentos do período. quantidade_disponivel é saldo no corte exportado, não estado independente para processamento. |
| itens_venda | PK venda_item_id; uma linha por alocação item–lote. Quantidade positiva, preço preservado da referência nesta versão. |
| movimentos_estoque | Quantidade positiva; SALDO_INICIAL e ENTRADA somam, VENDA e PERDA subtraem. VENDA exige venda_item_id; outros tipos não preenchem esse vínculo. PERDA exige motivo. Acrescentar ordem_evento (inteiro único) e inspecao_id (FK somente para perda por avaria). |

### Novas tabelas necessárias para rastreabilidade

| Tabela e granularidade | Campos mínimos e tipos | Regras |
|---|---|---|
| compras.csv — uma compra de um SKU por revisão | compra_id texto PK; sku_id e fornecedor_id FKs; data_emissao, data_recebimento_prevista e data_recebimento_efetiva datas; quantidade inteiro; custo_unitario decimal; status_compra ABERTA/RECEBIDA | Quantidade positiva múltipla da embalagem. Recebimento efetivo nulo enquanto aberta; ao receber, criar um lote com compra_id único. Nenhuma compra cancelada neste modelo básico. |
| inspecoes_lotes.csv — uma inspeção por lote | inspecao_id texto PK; lote_id FK único; data_inspecao data; saldo_inspecionado e quantidade_avariada inteiros; probabilidade_avaria decimal | 0 <= avariada <= saldo; data válida; avaria positiva reconcilia com movimento. |
| estoques_diarios.csv — data e lote | data_referencia data + lote_id FK como PK; saldo_abertura, entradas, vendas, perdas_avaria, perdas_vencimento, saldo_fechamento inteiros | Fechamento = abertura + entradas − vendas − perdas. Na primeira data, abertura já contém o estoque inicial; entradas contém apenas compras recebidas, sem duplicar SALDO_INICIAL. Nos dias seguintes, abertura = fechamento anterior. Lote não recebido não aparece como saldo disponível. |

Lotes esgotados permanecem no cadastro e no razão. Snapshots diários podem manter zeros, desde que a regra seja estável; nunca apagar eventos de venda ou perda para diminuir a base. Custos e validade do snapshot são recuperados por relação com lote, sem multiplicar linhas.

## 7. Contratos dos indicadores

### KPI 1 — taxa de perdas a custo

Numerador: soma da quantidade perdida por vencimento/avaria × custo unitário do lote, dentro do período. Denominador: valor a custo do estoque de abertura do mesmo período + valor dos recebimentos de compras no período. Taxa = 100 × numerador/denominador. Estoque inicial entra uma vez; compras ainda abertas não entram.

Para outubro, abertura é o estoque inicial; para meses seguintes, fechamento do mês anterior. Para o semestre, estoque inicial + todos os recebimentos do semestre. Não somar denominadores mensais para construir o semestral: isso contaria o estoque carregado entre meses várias vezes. Não usar média simples das taxas mensais.

### KPI 2 — exposição ao vencimento

Data de referência d = fechamento do dia. Estoque válido possui saldo positivo e validade > d. Numerador: valor a custo desse saldo com d < validade <= d + janela, em dias corridos. A janela vem de indicadores.exposicao_vencimento_janela_dias_corridos em execucao.json (30 dias no cenário oficial). Denominador: todo estoque válido disponível no mesmo fechamento. Taxa = 100 × numerador/denominador. Compras abertas não entram; lote que vence no próprio dia já foi baixado.

Mostrar fechamento mensal e final do horizonte. Não somar percentuais ou saldos expostos de datas diferentes como se fossem perdas realizadas. A janela pode ultrapassar 31/03/2026: a validade é conhecida, mesmo sem simular vendas futuras.

### KPI 3 — atendimento em unidades

Numerador: unidades atendidas dos pedidos elegíveis criados no período. Denominador: unidades solicitadas dos mesmos pedidos, após sazonalidade. Elegíveis = todos exceto DESISTENCIA_CLIENTE; incluir SEM_ESTOQUE e parciais. Taxa = 100 × numerador/denominador. Razão semestral dos totais, nunca média mensal. Reconciliar com itens_venda sem multiplicar a solicitação pelo número de lotes.

### Regras comuns e secundários

Denominador zero: resultado nulo/não aplicável, com numerador e denominador exibidos; nunca converter para zero por conveniência. Não usar médias simples entre SKUs para obter taxa agregada. Perdas e recursos são valorados a custo; receita utiliza preço de venda.

- Perdas em reais, composição por motivo e participação do Top 3 usam os mesmos eventos do KPI 1. Top 3 é por custo perdido; desempate por SKU; total zero implica participação não aplicável.
- Cobertura por SKU = saldo válido/demanda de referência diária elegível. Demanda zero implica não aplicável; não dividir por vendas censuradas.
- Margem bruta = receita − custo das unidades vendidas; margem percentual = margem bruta/receita × 100. Perdas não são deduzidas novamente do custo vendido. Não chamar de lucro líquido.
- Perdas a custo/receita é medida auxiliar econômica e não substitui o KPI 1 ou uma definição externa de perdas de varejo.
- Cancelamentos: informar contagens por motivo e denominador total de pedidos; manter separado do atendimento em unidades.
- OTIF: A01 aberto; nenhum percentual será publicado enquanto promessa, entrega, coorte e denominador não estiverem definidos. Isso não impede os KPIs principais.

## 8. ETL, visão analítica e validações

Preservar referência íntegra, brutos e tratados. As imperfeições são inseridas em exportações separadas, com semente, regras e contagens documentadas. A limpeza deve ser código efetivamente executado no notebook; não editar brutos manualmente.

Normalizar espaços/caixa em códigos; converter números conforme formato declarado de origem; interpretar datas por formato conhecido; remover apenas duplicatas de exportação com chave e conteúdo idênticos. Mesma chave com conteúdos divergentes vai para revisão. Categoria ausente só pode ser recuperada de cadastro de produtos confiável identificado, não de suposição. Datas ambíguas e valores críticos inválidos devem ser separados, sem imputação arbitrária. CSV já armazena texto: demonstrar conversão numérica com formatos distintos identificáveis, não alegar defeito apenas pelo tipo textual do arquivo.

Não excluir vendas legítimas do mesmo item em lotes diferentes, pedidos com perdas ou parciais. Relatório de limpeza informa entradas, saídas, duplicatas, correções e quarentena. Comparar campos recuperáveis à referência para verificar o ETL, sem usar a referência como preenchimento oculto de valores críticos.

O ETL gera tratados/base-de-dados.csv com uma linha por item_pedido_id. As alocações de venda são agregadas por item antes da junção, preservando itens sem venda. Perdas, compras e saldos permanecem nas tabelas relacionais usadas pelos KPIs.

Verificações de qualidade: PKs e FKs; domínios/datas; cobertura das 270 preferências; origens dos custos; estoque inicial + compras recebidas − vendas − perdas = saldo final por lote; inspeção única; atendimento = vendas = movimentos de venda; cancelados sem vendas/datas indevidas; ausência de saldo negativo e venda inválida; compras abertas indisponíveis; reprodução com mesmas entradas/semente/dependências. Registrar versões e hashes no manifesto. Horário real de execução pode mudar sem mudar os dados reproduzidos.

## 9. Situação vigente e limites

O marco de dicionário, decisões e configurações foi consolidado. A validação conjunta executou 63 verificações sem falhas e reproduziu as médias diárias: bruta 57,31786919 unidades e elegível 56,17151180 unidades, com 215 oportunidades de pedido no horizonte. São expectativas sintéticas, não vendas observadas. Os resultados e o código de conferência acompanham o pacote.

P01 (semente 42), P02 (segurança de três dias) e P03 (idade de fabricação de 10%–30% da validade) foram aceitas expressamente. O CSV sazonal final foi adotado e conferido; seus fatores continuam hipóteses. O primeiro cliente é Café Bruma, CLI-001; os IDs foram renumerados de modo consistente com as preferências. Para versões anteriores, não inferir identidade apenas pelo código.

A01 (OTIF), A03 (adaptação acadêmica de PO) e A04 (verificação dinâmica e plausibilidade do motor) permanecem abertas. O trecho de TAP já compartilhado é suficiente para orientar esta criação e poderá ser ajustado: o TAP completo não é bloqueio.

O gerador produz as transações simuladas, e o ETL trata as exportações e publica a visão analítica. Feriados não são modelados. A aceitação das hipóteses não comprova adequação ao mercado nem garante nível de serviço.

O Markdown é a referência editável. O XLSX é sua representação para consulta e entrega, gerada da mesma versão e conferida campo a campo. A aba Regras reúne um extrato do Markdown; a aba Campos indexa os campos vigentes, os campos da visão analítica e os esquemas planejados. Não manter uma especificação diferente na planilha.

## 10. Catálogo unificado de campos

A obrigatoriedade é condicional nos campos explicitados; exemplos são valores ilustrativos ou o primeiro registro vigente. As regras das seções anteriores e as chaves compostas continuam aplicáveis.

| Arquivo | Campo | Tipo | Obrigatório | Regra e chave | Exemplo | Situação |
|---|---|---|---|---|---|---|
| produtos.csv | sku_id | Texto | Sim | Chave primária, formato ORG-XXX-NNN. | ORG-GRA-001 | Vigente |
| produtos.csv | descricao_produto | Texto | Sim | Nome e apresentação do produto. | Arroz Integral Orgânico 1 kg | Vigente |
| produtos.csv | categoria | Texto | Sim | Uma de: Grãos e básicos, Bebidas e infusões, Cereais e farináceos, Mercearia premium, Temperos funcionais. | Grãos e básicos | Vigente |
| produtos.csv | unidade_estoque | Texto | Sim | Sempre UN. | UN | Vigente |
| produtos.csv | embalagem_compra | Texto | Sim | Fardo ou Caixa. | Fardo | Vigente |
| produtos.csv | unidades_por_embalagem | Inteiro | Sim | Quantidade de unidades por embalagem de compra. | 10 | Vigente |
| produtos.csv | custo_unitario_referencia | Decimal | Sim | Custo de referência por unidade, em reais, com ponto decimal. | 9.5 | Vigente |
| produtos.csv | preco_venda_referencia | Decimal | Sim | Preço de venda de referência por unidade, em reais, com ponto decimal. | 13.25 | Vigente |
| produtos.csv | prazo_validade_dias | Inteiro | Sim | Prazo de validade em dias. | 365 | Vigente |
| produtos.csv | fornecedor_principal_id | Texto | Sim | Chave estrangeira de fornecedores.csv. | FORN-003 | Vigente |
| fornecedores.csv | fornecedor_id | Texto | Sim | Chave primária, formato FORN-NNN. | FORN-001 | Vigente |
| fornecedores.csv | nome_fantasia | Texto | Sim | Nome fictício do fornecedor. | Raiz Nativa | Vigente |
| fornecedores.csv | municipio | Texto | Sim | Cidade do fornecedor. | São Paulo | Vigente |
| fornecedores.csv | uf | Texto | Sim | Sigla da unidade federativa. | SP | Vigente |
| fornecedores.csv | prazo_entrega_dias_uteis | Inteiro | Sim | Prazo de entrega em dias úteis. | 1 | Vigente |
| clientes.csv | cliente_id | Texto | Sim | Chave primária, formato CLI-NNN. | CLI-001 | Vigente |
| clientes.csv | nome_fantasia | Texto | Sim | Nome fictício coerente com o segmento. | Café Bruma | Vigente |
| clientes.csv | segmento | Texto | Sim | Uma das categorias listadas abaixo. | CAFETERIA | Vigente |
| clientes.csv | cnpj | Texto | Sim | CNPJ fictício, com máscara 00.000.000/0001-00 e dígitos verificadores válidos. | 86.379.402/0001-64 | Vigente |
| clientes.csv | perfil_compra | Texto | Sim | PEQUENO, MEDIO ou GRANDE. | PEQUENO | Vigente |
| clientes.csv | municipio | Texto | Sim | Cidade do cliente. | São Paulo | Vigente |
| clientes.csv | uf | Texto | Sim | Sempre SP. | SP | Vigente |
| clientes.csv | ativo | Booleano | Sim | Sempre True nesta configuração. | True | Vigente |
| clientes.csv | dia_semana_pedido | Texto | Sim | Dia preferencial de pedido, igual ao valor de dia_semana em calendario.csv. | quinta-feira | Vigente |
| clientes.csv | intervalo_compra_semanas | Inteiro | Sim | 4 para PEQUENO, 2 para MEDIO e 1 para GRANDE. | 4 | Vigente |
| clientes.csv | fase_ciclo_semanas | Inteiro | Sim | Semana do ciclo em que o cliente inicia as compras. | 0 | Vigente |
| clientes.csv | zona_entrega_id | Texto | Sim | R1, R2, R3 ou R4. | R3 | Vigente |
| calendario.csv | dia | Inteiro | Sim | 0 = domingo, 1 = segunda-feira, ..., 6 = sábado. | 0 | Vigente |
| calendario.csv | dia_semana | Texto | Sim | Nome do dia, sem acento. | domingo | Vigente |
| calendario.csv | dia_operacional | Booleano | Sim | Indica se a empresa opera no dia. | False | Vigente |
| calendario.csv | permite_pedido | Booleano | Sim | Indica se o cliente pode fazer pedido. | False | Vigente |
| calendario.csv | permite_recebimento | Booleano | Sim | Indica se a empresa recebe mercadoria do fornecedor. | False | Vigente |
| calendario.csv | revisao_compra | Booleano | Sim | Indica se há revisão de compra. | False | Vigente |
| calendario.csv | inspecao_avaria | Booleano | Sim | Indica se há inspeção de avaria. | False | Vigente |
| perfis_demanda.csv | perfil_compra | Texto | Sim | PEQUENO, MEDIO ou GRANDE. | PEQUENO | Vigente |
| perfis_demanda.csv | intervalo_compra_semanas | Inteiro | Sim | 4, 2 ou 1 semanas. | 4 | Vigente |
| perfis_demanda.csv | skus_por_pedido_min | Inteiro | Sim | Mínimo de SKUs por pedido. | 3 | Vigente |
| perfis_demanda.csv | skus_por_pedido_max | Inteiro | Sim | Máximo de SKUs por pedido. | 5 | Vigente |
| perfis_demanda.csv | quantidade_min_un | Inteiro | Sim | Mínimo de unidades por SKU do pedido. | 2 | Vigente |
| perfis_demanda.csv | quantidade_max_un | Inteiro | Sim | Máximo de unidades por SKU do pedido. | 6 | Vigente |
| perfis_demanda.csv | peso_carteira | Inteiro | Sim | Quantidade de clientes do perfil. | 9 | Vigente |
| parametros_produtos.csv | sku_id | Texto | Sim | PK e FK de produtos. | ORG-GRA-001 | Vigente |
| parametros_produtos.csv | demanda_media_diaria_un | Decimal | Sim | Demanda elegível esperada por dia corrido; calculada pelo método da seção 3, sem arredondar para inteiro. | 5.26345434 | Vigente |
| parametros_produtos.csv | demanda_bruta_media_diaria_un | Decimal | Sim | Demanda esperada antes das desistências e da restrição de estoque. | 5.37087177 | Vigente |
| parametros_produtos.csv | peso_popularidade | Inteiro | Sim | 1, 2 ou 3; preservar pesos históricos. | 3 | Vigente |
| preferencias_clientes.csv | cliente_id | Texto | Sim | Chave estrangeira de clientes.csv. | CLI-001 | Vigente |
| preferencias_clientes.csv | sku_id | Texto | Sim | Chave estrangeira de produtos.csv. | ORG-GRA-001 | Vigente |
| preferencias_clientes.csv | fator_preferencia | Decimal | Sim | 0.5, 1.0 ou 1.5. | 0.5 | Vigente |
| sazonalidade_sku_mes.csv | sku_id | Texto | Sim | Chave estrangeira de produtos.csv. | ORG-GRA-001 | Vigente |
| sazonalidade_sku_mes.csv | mes | Inteiro | Sim | 1 a 12. | 1 | Vigente |
| sazonalidade_sku_mes.csv | fator_sazonal | Decimal | Sim | 0.8 a 1.2, com passo de 0.1. | 1.0 | Vigente |
| pedidos.csv | pedido_id | Texto | Sim | Chave primária, formato PED-NNNNNN. | Não gerado | Planejado; não gerado |
| pedidos.csv | cliente_id | Texto | Sim | Chave estrangeira de clientes.csv. | Não gerado | Planejado; não gerado |
| pedidos.csv | data_pedido | Data | Sim | Data em que o pedido foi criado. | Não gerado | Planejado; não gerado |
| pedidos.csv | status_pedido | Texto | Sim | ATENDIDO_TOTAL, ATENDIDO_PARCIAL ou CANCELADO. | Não gerado | Planejado; não gerado |
| pedidos.csv | motivo_cancelamento | Texto | Condicional; ver regra | DESISTENCIA_CLIENTE ou SEM_ESTOQUE, vazio se não cancelado. | Não gerado | Planejado; não gerado |
| pedidos.csv | data_expedicao | Data | Condicional; ver regra | Data de expedição, vazia se cancelado. | Não gerado | Planejado; não gerado |
| pedidos.csv | data_prometida_original | Data | Condicional; ver regra | Data prometida antes de conhecer o resultado. Pode permanecer nula enquanto o modelo temporal de entrega/OTIF estiver desabilitado; não fabricar datas. | Não gerado | Planejado; não gerado |
| pedidos.csv | data_entrega_efetiva | Data | Condicional; ver regra | Data de entrega, vazia se cancelado. Pode permanecer nula enquanto o modelo temporal de entrega/OTIF estiver desabilitado; não fabricar datas. | Não gerado | Planejado; não gerado |
| itens_pedido.csv | item_pedido_id | Texto | Sim | Chave primária, formato ITP-NNNNNNN. | Não gerado | Planejado; não gerado |
| itens_pedido.csv | pedido_id | Texto | Sim | Chave estrangeira de pedidos.csv. | Não gerado | Planejado; não gerado |
| itens_pedido.csv | sku_id | Texto | Sim | Chave estrangeira de produtos.csv. | Não gerado | Planejado; não gerado |
| itens_pedido.csv | quantidade_solicitada | Inteiro | Sim | Quantidade pedida, após sazonalidade. | Não gerado | Planejado; não gerado |
| itens_pedido.csv | quantidade_atendida | Inteiro | Sim | Quantidade efetivamente vendida. | Não gerado | Planejado; não gerado |
| itens_pedido.csv | quantidade_nao_atendida | Inteiro | Sim | Quantidade pedida menos atendida. | Não gerado | Planejado; não gerado |
| lotes.csv | lote_id | Texto | Sim | Chave primária, formato LOTE-NNNN. | Não gerado | Planejado; não gerado |
| lotes.csv | sku_id | Texto | Sim | Chave estrangeira de produtos.csv. | Não gerado | Planejado; não gerado |
| lotes.csv | fornecedor_id | Texto | Sim | Chave estrangeira de fornecedores.csv. | Não gerado | Planejado; não gerado |
| lotes.csv | data_recebimento | Data | Sim | Data de chegada do lote. | Não gerado | Planejado; não gerado |
| lotes.csv | data_fabricacao | Data | Sim | Data de fabricação. | Não gerado | Planejado; não gerado |
| lotes.csv | data_validade | Data | Sim | Data de validade. | Não gerado | Planejado; não gerado |
| lotes.csv | quantidade_recebida | Inteiro | Sim | Quantidade de origem do lote; distinguir INICIAL de COMPRA para evitar dupla contagem. | Não gerado | Planejado; não gerado |
| lotes.csv | quantidade_disponivel | Inteiro | Sim | Saldo no corte exportado, não um segundo estado de processamento. | Não gerado | Planejado; não gerado |
| lotes.csv | custo_unitario_lote | Decimal | Sim | Custo por unidade do lote. | Não gerado | Planejado; não gerado |
| itens_venda.csv | venda_item_id | Texto | Condicional; ver regra | Chave primária, formato VEN-NNNNNNN. | Não gerado | Planejado; não gerado |
| itens_venda.csv | item_pedido_id | Texto | Sim | Chave estrangeira de itens_pedido.csv. | Não gerado | Planejado; não gerado |
| itens_venda.csv | lote_id | Texto | Sim | Chave estrangeira de lotes.csv. | Não gerado | Planejado; não gerado |
| itens_venda.csv | data_venda | Data | Sim | Data da saída comercial. | Não gerado | Planejado; não gerado |
| itens_venda.csv | quantidade | Inteiro | Sim | Quantidade vendida. | Não gerado | Planejado; não gerado |
| itens_venda.csv | preco_unitario_praticado | Decimal | Sim | Preço praticado. | Não gerado | Planejado; não gerado |
| movimentos_estoque.csv | movimento_id | Texto | Sim | Chave primária, formato MOV-NNNNNNN. | Não gerado | Planejado; não gerado |
| movimentos_estoque.csv | data_hora_movimento | Data/hora | Sim | Data e hora do movimento. | Não gerado | Planejado; não gerado |
| movimentos_estoque.csv | lote_id | Texto | Sim | Chave estrangeira de lotes.csv. | Não gerado | Planejado; não gerado |
| movimentos_estoque.csv | tipo_movimento | Texto | Sim | SALDO_INICIAL, ENTRADA, VENDA ou PERDA. | Não gerado | Planejado; não gerado |
| movimentos_estoque.csv | quantidade | Inteiro | Sim | Quantidade positiva; sinal derivado do tipo: inicial/entrada somam, venda/perda subtraem. | Não gerado | Planejado; não gerado |
| movimentos_estoque.csv | motivo_perda | Texto | Condicional; ver regra | VENCIMENTO ou AVARIA, apenas em PERDA. | Não gerado | Planejado; não gerado |
| movimentos_estoque.csv | venda_item_id | Texto | Condicional; ver regra | Chave estrangeira de itens_venda.csv, obrigatório em VENDA. | Não gerado | Planejado; não gerado |
| pedidos.csv | ordem_processamento_dia | Inteiro | Sim | Ordem positiva e reprodutível dos pedidos na data. | Não gerado | Planejado; não gerado |
| lotes.csv | origem_lote | Texto | Sim | INICIAL ou COMPRA; iniciais não contam como compras recebidas no período. | Não gerado | Planejado; não gerado |
| lotes.csv | compra_id | Texto | Condicional; ver regra | FK de compras, nula em lotes iniciais; única quando preenchida. | Não gerado | Planejado; não gerado |
| movimentos_estoque.csv | ordem_evento | Inteiro | Sim | Ordem única para auditar a sequência intradiária. | Não gerado | Planejado; não gerado |
| movimentos_estoque.csv | inspecao_id | Texto | Condicional; ver regra | FK preenchida somente na perda por avaria. | Não gerado | Planejado; não gerado |
| compras.csv | compra_id | Texto | Condicional; ver regra | PK; uma compra de um SKU por revisão. | Não gerado | Planejado; não gerado |
| compras.csv | sku_id | Texto | Sim | FK de produtos. | Não gerado | Planejado; não gerado |
| compras.csv | fornecedor_id | Texto | Sim | FK de fornecedores. | Não gerado | Planejado; não gerado |
| compras.csv | data_emissao | Data | Sim | Emissão na revisão de compra. | Não gerado | Planejado; não gerado |
| compras.csv | data_recebimento_prevista | Data | Sim | Prazo herdado do fornecedor e calendário de recebimento. | Não gerado | Planejado; não gerado |
| compras.csv | data_recebimento_efetiva | Data | Condicional; ver regra | Nula enquanto a compra estiver ABERTA. | Não gerado | Planejado; não gerado |
| compras.csv | quantidade | Inteiro | Sim | Positiva e múltipla da embalagem. | Não gerado | Planejado; não gerado |
| compras.csv | custo_unitario | Decimal | Sim | Custo de referência por unidade. | Não gerado | Planejado; não gerado |
| compras.csv | status_compra | Texto | Sim | ABERTA ou RECEBIDA. | Não gerado | Planejado; não gerado |
| inspecoes_lotes.csv | inspecao_id | Texto | Condicional; ver regra | PK. | Não gerado | Planejado; não gerado |
| inspecoes_lotes.csv | lote_id | Texto | Sim | FK de lotes; única, uma inspeção por lote. | Não gerado | Planejado; não gerado |
| inspecoes_lotes.csv | data_inspecao | Data | Sim | Dia permitido para inspeção após recebimento. | Não gerado | Planejado; não gerado |
| inspecoes_lotes.csv | saldo_inspecionado | Inteiro | Sim | Saldo antes da inspeção, inclusive zero. | Não gerado | Planejado; não gerado |
| inspecoes_lotes.csv | quantidade_avariada | Inteiro | Sim | Entre zero e saldo inspecionado; reconciliar com perda. | Não gerado | Planejado; não gerado |
| inspecoes_lotes.csv | probabilidade_avaria | Decimal | Sim | Probabilidade do cenário, base 0.005. | Não gerado | Planejado; não gerado |
| estoques_diarios.csv | data_referencia | Data | Sim | PK composta com lote_id; fechamento do dia. | Não gerado | Planejado; não gerado |
| estoques_diarios.csv | lote_id | Texto | Sim | PK composta e FK de lotes. | Não gerado | Planejado; não gerado |
| estoques_diarios.csv | saldo_abertura | Inteiro | Sim | No primeiro dia já contém saldo inicial; demais dias vêm do fechamento anterior. | Não gerado | Planejado; não gerado |
| estoques_diarios.csv | entradas | Inteiro | Sim | Somente compras recebidas, sem duplicar saldo inicial. | Não gerado | Planejado; não gerado |
| estoques_diarios.csv | vendas | Inteiro | Sim | Quantidade de saídas comerciais no dia. | Não gerado | Planejado; não gerado |
| estoques_diarios.csv | perdas_avaria | Inteiro | Sim | Quantidade perdida por avaria no dia. | Não gerado | Planejado; não gerado |
| estoques_diarios.csv | perdas_vencimento | Inteiro | Sim | Quantidade perdida por vencimento no dia. | Não gerado | Planejado; não gerado |
| estoques_diarios.csv | saldo_fechamento | Inteiro | Sim | Abertura + entradas - vendas - perdas; nunca negativo. | Não gerado | Planejado; não gerado |
| execucao.json | versao_configuracao | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 0.3.1 | Vigente |
| execucao.json | versao_regras | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 0.2.0 | Vigente |
| execucao.json | cenario_id | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | base | Vigente |
| execucao.json | natureza_dados | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | sinteticos | Vigente |
| execucao.json | periodo.data_inicio | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 2025-10-01 | Vigente |
| execucao.json | periodo.data_fim | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 2026-03-31 | Vigente |
| execucao.json | periodo.extremos_inclusivos | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | True | Vigente |
| execucao.json | periodo.fuso_horario | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | America/Sao_Paulo | Vigente |
| execucao.json | aleatoriedade.semente | Inteiro | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 42 | Vigente |
| execucao.json | aleatoriedade.gerador | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | numpy.random.default_rng | Vigente |
| execucao.json | aleatoriedade.status_semente | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | aprovada_pelo_usuario_P01 | Vigente |
| execucao.json | calendario.arquivo | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | calendario.csv | Vigente |
| execucao.json | calendario.ancora_semanal | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 2025-09-29 | Vigente |
| execucao.json | calendario.convencao_dia_semana | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | domingo_0_sabado_6 | Vigente |
| execucao.json | calendario.modelar_feriados | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | False | Vigente |
| execucao.json | calendario.prazo_fornecedor_exclui_dia_emissao | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | True | Vigente |
| execucao.json | calendario.unidade_cobertura | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | dias_corridos | Vigente |
| execucao.json | estoque.cobertura_inicial_dias | Inteiro | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 21 | Vigente |
| execucao.json | estoque.arredondamento_quantidade | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | para_cima_multiplo_embalagem | Vigente |
| execucao.json | estoque.alocacao | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | FEFO | Vigente |
| execucao.json | estoque.desempate_fefo | Lista | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | ["data_recebimento", "lote_id"] | Vigente |
| execucao.json | estoque.permitir_saldo_negativo | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | False | Vigente |
| execucao.json | estoque.bloquear_na_data_validade | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | True | Vigente |
| execucao.json | reposicao.revisao_definida_por | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | calendario.revisao_compra | Vigente |
| execucao.json | reposicao.prazo_definido_por | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | fornecedores.prazo_entrega_dias_uteis | Vigente |
| execucao.json | reposicao.politica | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | revisao_periodica_nivel_alvo | Vigente |
| execucao.json | reposicao.protecao_ate | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | recebimento_da_compra_emitida_na_proxima_revisao | Vigente |
| execucao.json | reposicao.seguranca_dias_corridos | Inteiro | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 3 | Vigente |
| execucao.json | reposicao.status_seguranca | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | aprovada_pelo_usuario_P02 | Vigente |
| execucao.json | reposicao.considerar_compras_abertas_ate_fim_protecao | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | True | Vigente |
| execucao.json | reposicao.excluir_da_posicao_saldo_que_vence_ate_proximo_recebimento | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | True | Vigente |
| execucao.json | reposicao.limite_artificial_lotes_por_sku | Nulo | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | nulo | Vigente |
| execucao.json | lotes.data_recebimento_iniciais | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 2025-09-30 | Vigente |
| execucao.json | lotes.idade_fabricacao_fracao_validade_min | Decimal | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 0.1 | Vigente |
| execucao.json | lotes.idade_fabricacao_fracao_validade_max | Decimal | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 0.3 | Vigente |
| execucao.json | lotes.distribuicao_idade | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | uniforme_inteira_entre_teto_min_e_piso_max | Vigente |
| execucao.json | lotes.aplicar_idade_em | Lista | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | ["lotes_iniciais", "recebimentos"] | Vigente |
| execucao.json | lotes.status_idade | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | aprovada_pelo_usuario_P03 | Vigente |
| execucao.json | avaria.probabilidade_por_unidade_inspecionada | Decimal | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 0.005 | Vigente |
| execucao.json | avaria.distribuicao | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | binomial | Vigente |
| execucao.json | avaria.aplicacoes_por_lote | Inteiro | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 1 | Vigente |
| execucao.json | avaria.inspecao_definida_por | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | calendario.inspecao_avaria | Vigente |
| execucao.json | avaria.incluir_recebidos_no_dia | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | True | Vigente |
| execucao.json | avaria.incluir_lotes_iniciais | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | True | Vigente |
| execucao.json | avaria.registrar_inspecao_com_perda_zero | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | True | Vigente |
| execucao.json | pedidos.probabilidade_desistencia | Decimal | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 0.02 | Vigente |
| execucao.json | pedidos.numero_skus_distribuicao | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | uniforme_inteira_limites_perfil | Vigente |
| execucao.json | pedidos.selecao_skus | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | sequencial_ponderada_sem_reposicao | Vigente |
| execucao.json | pedidos.peso_selecao | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | fator_preferencia * peso_popularidade | Vigente |
| execucao.json | pedidos.quantidade_base_distribuicao | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | uniforme_inteira_limites_perfil | Vigente |
| execucao.json | pedidos.arredondamento_sazonal | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | inteiro_mais_proximo_empate_para_par | Vigente |
| execucao.json | pedidos.permitir_backorder | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | False | Vigente |
| execucao.json | pedidos.permitir_substituicao | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | False | Vigente |
| execucao.json | demanda_referencia.arquivo | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | parametros_produtos.csv | Vigente |
| execucao.json | demanda_referencia.metodo | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | expectativa_calendario_e_inclusao_ponderada_sem_reposicao | Vigente |
| execucao.json | demanda_referencia.dias_denominador | Inteiro | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 182 | Vigente |
| execucao.json | demanda_referencia.coluna_dimensionamento | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | demanda_media_diaria_un | Vigente |
| execucao.json | demanda_referencia.coluna_bruta | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | demanda_bruta_media_diaria_un | Vigente |
| execucao.json | demanda_referencia.desistencia_descontada_na_coluna_dimensionamento | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | True | Vigente |
| execucao.json | demanda_referencia.descontar_desistencia_novamente_no_dimensionamento | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | False | Vigente |
| execucao.json | demanda_referencia.estoque_nao_limita_expectativa | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | True | Vigente |
| execucao.json | sazonalidade.arquivo | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | sazonalidade_sku_mes.csv | Vigente |
| execucao.json | sazonalidade.aplicacao | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | quantidade_base_por_sku_e_mes | Vigente |
| execucao.json | sazonalidade.natureza | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | hipotese_sintetica_sem_validacao_de_mercado | Vigente |
| execucao.json | sazonalidade.usar_arquivo_com_correcao_cha_informada_pelo_usuario | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | True | Vigente |
| execucao.json | indicadores.exposicao_vencimento_janela_dias_corridos | Inteiro | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 30 | Vigente |
| execucao.json | indicadores.denominador_zero | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | nao_aplicavel | Vigente |
| execucao.json | indicadores.otif_habilitado | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | False | Vigente |
| execucao.json | indicadores.motivo_otif_desabilitado | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | A01_contrato_temporal_de_entrega_pendente | Vigente |
| execucao.json | sensibilidade.executar_automaticamente | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | False | Vigente |
| execucao.json | sensibilidade.metodo | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | alterar_um_parametro_por_vez | Vigente |
| execucao.json | sensibilidade.cobertura_inicial_dias | Lista | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | [14, 21, 28] | Vigente |
| execucao.json | sensibilidade.probabilidade_avaria | Lista | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | [0.002, 0.005, 0.01] | Vigente |
| execucao.json | sensibilidade.avaria_estresse_opcional | Decimal | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 0.02 | Vigente |
| execucao.json | arquivos_configuracao.clientes | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | clientes.csv | Vigente |
| execucao.json | arquivos_configuracao.produtos | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | produtos.csv | Vigente |
| execucao.json | arquivos_configuracao.fornecedores | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | fornecedores.csv | Vigente |
| execucao.json | arquivos_configuracao.perfis_demanda | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | perfis_demanda.csv | Vigente |
| execucao.json | arquivos_configuracao.preferencias_clientes | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | preferencias_clientes.csv | Vigente |
| execucao.json | arquivos_configuracao.parametros_produtos | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | parametros_produtos.csv | Vigente |
| execucao.json | arquivos_configuracao.calendario | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | calendario.csv | Vigente |
| execucao.json | arquivos_configuracao.sazonalidade_sku_mes | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | sazonalidade_sku_mes.csv | Vigente |
| execucao.json | controle.executar_gerador | Booleano | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | False | Vigente |
| execucao.json | controle.status | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | configuracoes_validadas_hipoteses_aceitas | Vigente |
| execucao.json | controle.pendencias_hipoteses | Lista | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | [] | Vigente |
| execucao.json | controle.etl | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | especificar_imperfeicoes_e_formatos_das_origens_antes_da_exportacao_bruta | Vigente |
| execucao.json | controle.nota | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | P01, P02 e P03 aprovadas explicitamente pelo usuario nesta conversa. Validacao conjunta concluida. Isto nao autoriza implementar ou executar o gerador. Usar os oito CSVs deste pacote; nomes canonicos sem sufixos de download. | Vigente |
| execucao.json | controle.aceite_hipoteses.registro_em | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | 2026-11-18T02:35:56-03:00 | Vigente |
| execucao.json | controle.aceite_hipoteses.fonte | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | mensagem_usuario_nesta_conversa | Vigente |
| execucao.json | controle.aceite_hipoteses.itens | Lista | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | ["P01_semente_42", "P02_seguranca_3_dias_corridos", "P03_idade_lotes_10_a_30_porcento_validade"] | Vigente |
| execucao.json | controle.aceite_hipoteses.natureza | Texto | Sim; nulo permitido conforme valor | Parâmetro/metadado vigente do cenário; valor e status conforme configuracoes/execucao.json. | hipoteses_autorizadas_para_teste_nao_comprovadas | Vigente |
| base-de-dados.csv | item_pedido_id | Texto | Sim | Chave primária da visão. Uma linha por item solicitado. | ITP-0000001 | Gerado pelo ETL |
| base-de-dados.csv | pedido_id | Texto | Sim | Identificador do pedido em pedidos.csv. | PED-000001 | Gerado pelo ETL |
| base-de-dados.csv | data_pedido | Data | Sim | Data de criação do pedido no formato AAAA-MM-DD. | 2025-10-01 | Gerado pelo ETL |
| base-de-dados.csv | cliente_id | Texto | Sim | Identificador do cliente em clientes.csv. | CLI-005 | Gerado pelo ETL |
| base-de-dados.csv | sku_id | Texto | Sim | Identificador do produto em produtos.csv. | ORG-MER-002 | Gerado pelo ETL |
| base-de-dados.csv | descricao_produto | Texto | Sim | Nome e apresentação do produto no cadastro. | Cacau em Pó Orgânico 200 g | Gerado pelo ETL |
| base-de-dados.csv | categoria | Texto | Sim | Categoria do SKU após tratamento do cadastro de produtos. | Mercearia premium | Gerado pelo ETL |
| base-de-dados.csv | status_pedido | Texto | Sim | Situação do pedido associada ao item. | ATENDIDO_TOTAL | Gerado pelo ETL |
| base-de-dados.csv | motivo_cancelamento | Texto | Condicional | Motivo do cancelamento. Fica vazio quando não se aplica. | Vazio | Gerado pelo ETL |
| base-de-dados.csv | quantidade_solicitada | Inteiro | Sim | Unidades solicitadas no item. | 6 | Gerado pelo ETL |
| base-de-dados.csv | quantidade_atendida | Inteiro | Sim | Unidades atendidas no item. | 6 | Gerado pelo ETL |
| base-de-dados.csv | quantidade_nao_atendida | Inteiro | Sim | Unidades solicitadas menos unidades atendidas. | 0 | Gerado pelo ETL |
| base-de-dados.csv | receita | Decimal | Sim | Receita das alocações de venda do item, em reais. Zero sem venda. | 124.80 | Gerado pelo ETL |
| base-de-dados.csv | custo_vendido | Decimal | Sim | Custo das alocações de venda do item, em reais. Zero sem venda. | 87.00 | Gerado pelo ETL |
