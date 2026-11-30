"""Indicadores e diagnósticos do semestre sobre as saídas tratadas do ETL."""

from hashlib import sha256
from pathlib import Path
import json
from datetime import timedelta
from decimal import Decimal

import numpy as np
import pandas as pd

from src.etl import REFERENCIA
from src.gerar_dados import Simulador, carregar_configuracoes, multiplo_acima

CAMPOS_DEMANDA = ["quantidade_solicitada", "quantidade_atendida", "quantidade_nao_atendida"]
SITUACOES = {
    "integral": "ATENDIDO_TOTAL", "parcial": "ATENDIDO_PARCIAL",
    "falta_estoque": "SEM_ESTOQUE", "desistencia": "DESISTENCIA_CLIENTE",
}


def ler_json(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def digest(caminho):
    return sha256(caminho.read_bytes()).hexdigest()


def centavos(valor):
    convertido = Decimal(valor) * 100
    if convertido != convertido.to_integral_value():
        raise ValueError(f"Valor monetário fora da precisão de centavos: {valor}")
    return int(convertido)


def reais(valor):
    return Decimal(int(valor)).scaleb(-2)


def taxa(numerador, denominador):
    return 100 * numerador / denominador if denominador else None


def conferir(condicao, mensagem):
    if not condicao:
        raise ValueError(mensagem)


def carregar(base, *, referencia=None, pasta_etl=None):
    etl = base / "etl/semestre-referencia" if pasta_etl is None else Path(pasta_etl)
    ref = base / "execucoes" / REFERENCIA if referencia is None else Path(referencia)
    manifesto = ler_json(etl / "manifesto-etl.json")
    for nome, esperado in manifesto["arquivos_sha256"].items():
        conferir(digest(etl / nome) == esperado, f"Arquivo de ETL divergente: {nome}.")
    conferir(
        digest(ref / "manifesto.json") == manifesto["manifesto_referencia_sha256"],
        "O ETL aponta para outra referência.",
    )
    configuracoes = ref / "configuracoes"
    for nome, esperado in ler_json(ref / "manifesto.json")["entradas_sha256"].items():
        conferir(digest(configuracoes / nome) == esperado, f"Configuração divergente: {nome}.")
    config, cadastros = carregar_configuracoes(configuracoes)
    esquemas = {
        "base-de-dados": (["data_pedido"], ["receita", "custo_vendido"]),
        "pedidos": (["data_pedido"], []),
        "lotes": (["data_recebimento", "data_validade"], ["custo_unitario_lote"]),
        "estoques_diarios": (["data_referencia"], []),
        "movimentos_estoque": ([], []),
        "compras": (["data_emissao", "data_recebimento_prevista", "data_recebimento_efetiva"], []),
        "produtos": ([], []),
        "itens_venda": ([], []),
    }
    dados = {}
    for tabela, (datas, dinheiro) in esquemas.items():
        frame = pd.read_csv(
            etl / "tratados" / f"{tabela}.csv", keep_default_na=False,
            converters={coluna: centavos for coluna in dinheiro},
        )
        for coluna in datas:
            frame[coluna] = pd.to_datetime(frame[coluna], format="%Y-%m-%d")
        frame.rename(columns={coluna: coluna + "_centavos" for coluna in dinheiro}, inplace=True)
        dados[tabela] = frame
    dados["config"] = config
    dados["cadastros"] = cadastros
    dados["resumo_etl"] = ler_json(etl / "resumo-etl.json")
    conferir(
        dados["base-de-dados"]["item_pedido_id"].is_unique
        and dados["pedidos"]["pedido_id"].is_unique
        and dados["lotes"]["lote_id"].is_unique,
        "A visão analítica, os pedidos e os lotes devem ter chaves únicas.",
    )
    return dados


def preparar(dados):
    itens = dados["base-de-dados"]
    elegiveis = itens.loc[itens["motivo_cancelamento"].ne("DESISTENCIA_CLIENTE")].copy()
    lotes = dados["lotes"][["lote_id", "sku_id", "data_validade", "custo_unitario_lote_centavos"]]
    estoques = dados["estoques_diarios"].merge(lotes, on="lote_id", validate="many_to_one")
    estoques["dias_restantes"] = (estoques["data_validade"] - estoques["data_referencia"]).dt.days
    conferir(
        not estoques["saldo_fechamento"].lt(0).any()
        and not (estoques["saldo_fechamento"].gt(0) & estoques["dias_restantes"].le(0)).any(),
        "Foi encontrado saldo negativo ou vencido no fechamento.",
    )
    estoques["saldo_centavos"] = estoques["saldo_fechamento"] * estoques["custo_unitario_lote_centavos"]
    janela = dados["config"]["indicadores"]["exposicao_vencimento_janela_dias_corridos"]
    estoques["exposto_centavos"] = estoques["saldo_centavos"].where(
        estoques["dias_restantes"].between(1, janela), 0,
    )
    # O motor realiza vencimento, recebimento e inspeção antes de processar pedidos.
    estoques["saldo_antes_pedidos"] = (
        estoques["saldo_abertura"] + estoques["entradas"]
        - estoques["perdas_avaria"] - estoques["perdas_vencimento"]
    )
    movimentos = dados["movimentos_estoque"].merge(
        lotes[["lote_id", "sku_id", "custo_unitario_lote_centavos"]], on="lote_id", validate="many_to_one"
    )
    movimentos["data"] = pd.to_datetime(movimentos["data_hora_movimento"].str[:10], format="%Y-%m-%d")
    movimentos["valor_centavos"] = movimentos["quantidade"] * movimentos["custo_unitario_lote_centavos"]
    return elegiveis, estoques, movimentos


def calcular_indicadores(dados, elegiveis, estoques, movimentos):
    periodo = dados["config"]["periodo"]
    dias = pd.date_range(periodo["data_inicio"], periodo["data_fim"])
    perdas = movimentos.loc[movimentos["tipo_movimento"].eq("PERDA")].copy()
    entradas = movimentos.loc[movimentos["tipo_movimento"].eq("ENTRADA")]
    abertura_inicial = movimentos.loc[
        movimentos["tipo_movimento"].eq("SALDO_INICIAL"), "valor_centavos"
    ].sum()
    saldos = estoques.groupby("data_referencia")[["saldo_centavos", "exposto_centavos"]].sum().reindex(dias)
    conferir(not saldos.isna().any().any(), "A série de estoque não cobre o semestre.")
    aberturas = saldos["saldo_centavos"].shift(fill_value=abertura_inicial)
    intervalos = [
        (str(mes), max(dias[0], mes.start_time), min(dias[-1], mes.end_time.normalize()))
        for mes in dias.to_period("M").unique()
    ]
    intervalos.append(("Semestre", dias[0], dias[-1]))
    principais, secundarios, situacoes = [], [], []
    for nome, primeiro, ultimo in intervalos:
        i = elegiveis.loc[elegiveis["data_pedido"].between(primeiro, ultimo)]
        demanda = i["quantidade_solicitada"].sum()
        atendimento = i["quantidade_atendida"].sum()
        perda = perdas.loc[perdas["data"].between(primeiro, ultimo), "valor_centavos"].sum()
        entrada = entradas.loc[entradas["data"].between(primeiro, ultimo), "valor_centavos"].sum()
        abertura = aberturas.loc[primeiro]
        valido, exposto = saldos.loc[ultimo, ["saldo_centavos", "exposto_centavos"]]
        principais.append(dict(
            periodo=nome, fechamento=ultimo, perdas_reais=reais(perda),
            abertura_reais=reais(abertura), recebimentos_reais=reais(entrada),
            recursos_reais=reais(abertura + entrada), perdas_pct=taxa(perda, abertura + entrada),
            estoque_exposto_reais=reais(exposto), estoque_valido_reais=reais(valido),
            exposicao_pct=taxa(exposto, valido), solicitadas_elegiveis=demanda,
            atendidas=atendimento, faltantes=demanda - atendimento, atendimento_pct=taxa(atendimento, demanda),
        ))
        v = dados["base-de-dados"].loc[dados["base-de-dados"]["data_pedido"].between(primeiro, ultimo)]
        receita, custo = v[["receita_centavos", "custo_vendido_centavos"]].sum()
        secundarios.append(dict(
            periodo=nome, receita_reais=reais(receita), custo_vendido_reais=reais(custo),
            margem_bruta_reais=reais(receita - custo), margem_bruta_pct=taxa(receita - custo, receita),
            perda_reais=reais(perda), perda_sobre_receita_pct=taxa(perda, receita),
        ))
        p = dados["pedidos"].loc[dados["pedidos"]["data_pedido"].between(primeiro, ultimo)]
        classificacao = p["motivo_cancelamento"].where(p["motivo_cancelamento"].ne(""), p["status_pedido"])
        contagens = classificacao.value_counts()
        conferir(set(contagens.index) <= set(SITUACOES.values()), "Situação de pedido desconhecida.")
        for situacao, codigo in SITUACOES.items():
            qtd = contagens.get(codigo, 0)
            situacoes.append(dict(periodo=nome, situacao=situacao, pedidos=qtd, total_pedidos=len(p), pct=taxa(qtd, len(p))))
    principal = pd.DataFrame(principais)
    controles = dados["resumo_etl"]
    semestre = principal.iloc[-1]
    medidas = controles["medidas_tratadas"]
    estoque = controles["estoque_tratado"]
    conferir(
        semestre["atendidas"] == medidas["quantidade_atendida"] == dados["itens_venda"]["quantidade"].sum()
        and semestre["solicitadas_elegiveis"] == medidas["quantidade_solicitada_elegivel"]
        and semestre["faltantes"] == medidas["quantidade_faltante_elegivel"]
        and semestre["perdas_reais"] == Decimal(estoque["valor_perdas_avaria"]) + Decimal(estoque["valor_perdas_vencimento"])
        and semestre["estoque_valido_reais"] == Decimal(estoque["valor_estoque_final"])
        and secundarios[-1]["receita_reais"] == Decimal(medidas["receita"])
        and secundarios[-1]["custo_vendido_reais"] == Decimal(medidas["custo_vendido"]),
        "Os indicadores calculados divergem dos controles do ETL.",
    )
    return principal, pd.DataFrame(secundarios), pd.DataFrame(situacoes), perdas


def indicadores_por_sku(dados, elegiveis, estoques, perdas):
    produtos = dados["produtos"][["sku_id", "descricao_produto", "categoria"]]
    demanda_ref = pd.DataFrame(dados["cadastros"]["parametros_produtos"])[["sku_id", "demanda_media_diaria_un"]]
    demanda_ref["demanda_media_diaria_un"] = demanda_ref["demanda_media_diaria_un"].astype(float)
    grade = pd.MultiIndex.from_product(
        [sorted(estoques["data_referencia"].unique()), produtos["sku_id"]],
        names=["data", "sku_id"],
    )
    diario = estoques.groupby(["data_referencia", "sku_id"])[["saldo_antes_pedidos", "saldo_fechamento", "entradas"]].sum()
    diario.index = diario.index.set_names(grade.names)
    pedidos_dia = elegiveis.groupby(["data_pedido", "sku_id"])[CAMPOS_DEMANDA].sum()
    pedidos_dia.index = pedidos_dia.index.set_names(grade.names)
    diario = (
        diario.reindex(grade, fill_value=0).join(pedidos_dia.reindex(grade, fill_value=0))
        .reset_index().merge(demanda_ref, on="sku_id", validate="many_to_one").sort_values(["data", "sku_id"])
    )
    referencia_positiva = diario["demanda_media_diaria_un"].where(diario["demanda_media_diaria_un"].gt(0))
    diario["cobertura_antes_pedidos_dias"] = diario["saldo_antes_pedidos"] / referencia_positiva
    diario["cobertura_fechamento_dias"] = diario["saldo_fechamento"] / referencia_positiva
    geral = diario.groupby("sku_id")[CAMPOS_DEMANDA].sum()
    dezembro = diario.loc[diario["data"].dt.month.eq(12)].groupby("sku_id")["quantidade_nao_atendida"].sum()
    geral["faltas_dezembro"] = dezembro
    geral["atendimento_pct"] = 100 * geral["quantidade_atendida"] / geral["quantidade_solicitada"].where(
        geral["quantidade_solicitada"].gt(0)
    )
    geral["faltas_pct"] = 100 * geral["quantidade_nao_atendida"] / geral["quantidade_solicitada"].where(
        geral["quantidade_solicitada"].gt(0)
    )
    geral["cobertura_mediana_dias"] = diario.groupby("sku_id")["cobertura_fechamento_dias"].median()
    geral["cobertura_final_dias"] = diario.loc[diario["data"].eq(diario["data"].max())].set_index("sku_id")["cobertura_fechamento_dias"]
    geral = geral.reset_index().merge(produtos, on="sku_id", validate="one_to_one")
    geral = geral.sort_values(["quantidade_nao_atendida", "sku_id"], ascending=[False, True])
    faltas_totais = geral["quantidade_nao_atendida"].sum()
    geral["participacao_faltas_pct"] = 100 * geral["quantidade_nao_atendida"] / faltas_totais if faltas_totais else np.nan
    geral["faltas_acumuladas_pct"] = geral["participacao_faltas_pct"].cumsum()

    composicao = perdas.groupby(["sku_id", "motivo_perda"])[["valor_centavos", "quantidade"]].sum().reset_index()
    composicao = composicao.merge(produtos, on="sku_id", validate="many_to_one")
    ranking = composicao.groupby("sku_id")[["valor_centavos", "quantidade"]].sum().reset_index()
    ranking = ranking.sort_values(["valor_centavos", "sku_id"], ascending=[False, True]).merge(
        produtos, on="sku_id", validate="one_to_one"
    )
    ranking["participacao_perdas_pct"] = [
        taxa(v, ranking["valor_centavos"].sum()) for v in ranking["valor_centavos"]
    ]
    ranking["perdas_reais"] = ranking.pop("valor_centavos").map(reais)
    composicao["perdas_reais"] = composicao.pop("valor_centavos").map(reais)
    return diario, geral, composicao, ranking


def descrever(diario, elegiveis):
    semanal = diario.assign(semana=lambda d: d["data"].dt.to_period("W-SUN").dt.start_time)
    semanal = semanal.groupby(["semana", "sku_id"]).agg(
        data_observada=("data", "first"),
        dias_observados=("data", "size"),
        cobertura_inicio_dias=("cobertura_antes_pedidos_dias", "first"),
        solicitadas=("quantidade_solicitada", "sum"),
        faltantes=("quantidade_nao_atendida", "sum"),
    ).reset_index()
    semanal["ruptura_pct"] = 100 * semanal["faltantes"] / semanal["solicitadas"].where(semanal["solicitadas"].gt(0))
    amostra = semanal.loc[semanal["dias_observados"].eq(7), ["cobertura_inicio_dias", "ruptura_pct"]].dropna()
    # Pearson sobre postos médios implementa Spearman com empates, sem testar significância.
    coeficiente = amostra.rank(method="average").corr().iloc[0, 1]
    estatistica = pd.DataFrame({
        "quantidade_solicitada_item_elegivel_un": elegiveis["quantidade_solicitada"],
    }).describe().T
    series = {
        "cobertura_diaria_por_sku_dias": diario["cobertura_fechamento_dias"],
        "faltas_por_sku_semana_completa_un": semanal.loc[semanal["dias_observados"].eq(7), "faltantes"],
    }
    estatistica = pd.concat([estatistica, pd.DataFrame({k: v.describe() for k, v in series.items()}).T])
    estatistica.index.name = "medida"
    estatistica = estatistica.reset_index().rename(columns={
        "count": "n", "mean": "media", "std": "desvio_padrao", "min": "minimo",
        "25%": "q1", "50%": "mediana", "75%": "q3", "max": "maximo",
    })
    associacao = dict(
        n=len(amostra), spearman_rho=float(coeficiente) if pd.notna(coeficiente) else None,
        observacoes_com_ruptura=int(amostra["ruptura_pct"].gt(0).sum()),
        semanas_completas=int(semanal.loc[semanal["dias_observados"].eq(7), "semana"].nunique()),
        observacoes_sem_demanda=int((semanal["dias_observados"].eq(7) & semanal["solicitadas"].eq(0)).sum()),
    )
    return semanal, estatistica, associacao


def identificar_outliers_faltas(semanal, produtos):
    semanas_completas = semanal.loc[semanal["dias_observados"].eq(7)]
    com_falta = semanas_completas.loc[semanas_completas["faltantes"].gt(0)]
    q1, q3 = com_falta["faltantes"].quantile([0.25, 0.75], interpolation="linear")
    intervalo = q3 - q1
    limite_superior = q3 + 1.5 * intervalo
    outliers = com_falta.loc[
        com_falta["faltantes"].gt(limite_superior),
        ["semana", "sku_id", "solicitadas", "faltantes", "ruptura_pct"],
    ].merge(produtos[["sku_id", "descricao_produto"]], on="sku_id", validate="many_to_one")
    outliers = outliers[["semana", "sku_id", "descricao_produto", "solicitadas", "faltantes", "ruptura_pct"]]
    outliers = outliers.sort_values(["faltantes", "semana", "sku_id"], ascending=[False, True, True])
    faltas_totais = int(semanas_completas["faltantes"].sum())
    faltas_outliers = int(outliers["faltantes"].sum())
    resumo = dict(
        combinacoes_completas=len(semanas_completas),
        combinacoes_sem_falta=int(semanas_completas["faltantes"].eq(0).sum()),
        combinacoes_com_falta=len(com_falta),
        q1=float(q1) if pd.notna(q1) else None,
        q3=float(q3) if pd.notna(q3) else None,
        intervalo_interquartil=float(intervalo) if pd.notna(intervalo) else None,
        limite_superior=float(limite_superior) if pd.notna(limite_superior) else None,
        episodios_outliers=len(outliers),
        faltas_outliers=faltas_outliers,
        faltas_semanas_completas=faltas_totais,
        participacao_pct=taxa(faltas_outliers, faltas_totais),
    )
    return outliers, resumo


def investigar_dezembro(dados, elegiveis, diario, estoques, geral):
    pedidos = dados["pedidos"][["pedido_id", "ordem_processamento_dia"]]
    dezembro = elegiveis.loc[elegiveis["data_pedido"].dt.month.eq(12)].merge(
        pedidos, on="pedido_id", validate="many_to_one"
    ).sort_values(["data_pedido", "sku_id", "ordem_processamento_dia"])
    agrupado = dezembro.groupby(["data_pedido", "sku_id"])
    dezembro["vendido_antes_do_item"] = agrupado["quantidade_atendida"].cumsum() - dezembro["quantidade_atendida"]
    dezembro = dezembro.merge(
        diario[["data", "sku_id", "saldo_antes_pedidos", "saldo_fechamento", "entradas"]],
        left_on=["data_pedido", "sku_id"], right_on=["data", "sku_id"], validate="many_to_one",
    )
    dezembro["saldo_disponivel_antes_do_item"] = dezembro["saldo_antes_pedidos"] - dezembro["vendido_antes_do_item"]
    faltas = dezembro.loc[dezembro["quantidade_nao_atendida"].gt(0)].copy()
    conferir(
        faltas["saldo_disponivel_antes_do_item"].eq(faltas["quantidade_atendida"]).all(),
        "Uma falta de dezembro não é explicada pelo saldo no processamento.",
    )
    recebidas = dados["compras"].loc[dados["compras"]["status_compra"].eq("RECEBIDA")]
    proximas = []
    for linha in faltas.itertuples():
        candidatas = recebidas.loc[
            recebidas["sku_id"].eq(linha.sku_id) & recebidas["data_recebimento_efetiva"].gt(linha.data_pedido)
        ].sort_values("data_recebimento_efetiva").head(1)
        proximas.append(candidatas.iloc[0].to_dict() if len(candidatas) else {})
    futuras = pd.DataFrame(proximas, index=faltas.index).reindex(columns=[
        "compra_id", "data_emissao", "data_recebimento_prevista", "data_recebimento_efetiva", "quantidade",
    ]).add_prefix("proxima_")
    faltas = faltas.join(futuras)
    foco = geral.sort_values(["faltas_dezembro", "sku_id"], ascending=[False, True]).iloc[0]["sku_id"]
    caso = diario.loc[diario["sku_id"].eq(foco) & diario["data"].between("2025-12-22", "2026-01-02")].copy()

    # Reconstitui a revisão de segunda-feira que precede o último episódio de dezembro.
    situacao = faltas.loc[faltas["sku_id"].eq(foco)].sort_values("data_pedido").iloc[-1]
    emissao_proxima = pd.Timestamp(situacao["proxima_data_emissao"])
    conferir(pd.notna(emissao_proxima), "Faltou a compra seguinte para reconstituir a revisão.")
    sim = Simulador(dados["config"], dados["cadastros"])
    cadastro = sim.produtos[foco]
    prazo = int(sim.fornecedores[cadastro["fornecedor_principal_id"]]["prazo_entrega_dias_uteis"])
    emissao = emissao_proxima.date()
    chegada = pd.Timestamp(sim.chegada(emissao, prazo))
    proxima_revisao = emissao + timedelta(days=1)
    while not sim.permitido(proxima_revisao, "revisao_compra"):
        proxima_revisao += timedelta(days=1)
    horizonte = pd.Timestamp(sim.chegada(proxima_revisao, prazo))
    protecao = (horizonte.date() - emissao).days + dados["config"]["reposicao"]["seguranca_dias_corridos"]
    alvo = Decimal(sim.parametros[foco]["demanda_media_diaria_un"]) * protecao
    saldo_elegivel = estoques.loc[
        estoques["sku_id"].eq(foco) & estoques["data_referencia"].eq(emissao_proxima)
        & estoques["data_validade"].gt(chegada), "saldo_antes_pedidos",
    ].sum()
    compras = dados["compras"]
    pendentes = compras.loc[
        compras["sku_id"].eq(foco) & compras["data_emissao"].lt(emissao_proxima)
        & compras["data_recebimento_prevista"].le(horizonte)
        & (compras["data_recebimento_efetiva"].isna() | compras["data_recebimento_efetiva"].gt(emissao_proxima)),
        "quantidade",
    ].sum()
    embalagem = int(cadastro["unidades_por_embalagem"])
    deficit_alvo = max(Decimal(0), alvo - int(saldo_elegivel + pendentes))
    pedido = multiplo_acima(deficit_alvo, embalagem)
    conferir(pedido == situacao["proxima_quantidade"], "O cálculo da revisão diverge da compra registrada.")
    revisao = dict(
        sku_id=foco, data_emissao=emissao.isoformat(), prazo_dias_recebimento=prazo,
        chegada_prevista=str(chegada.date()), horizonte_proxima_compra=str(horizonte.date()),
        dias_protecao=protecao, alvo_un=str(alvo), saldo_elegivel_un=int(saldo_elegivel),
        pendentes_un=int(pendentes), deficit_para_alvo_un=str(deficit_alvo),
        embalagem_un=embalagem, compra_reconstituida_un=pedido,
        compras_recebidas_no_prazo=int(recebidas["data_recebimento_prevista"].eq(recebidas["data_recebimento_efetiva"]).sum()),
        compras_recebidas=len(recebidas),
    )
    colunas = [
        "data_pedido", "pedido_id", "sku_id", "ordem_processamento_dia", *CAMPOS_DEMANDA,
        "saldo_disponivel_antes_do_item", "saldo_fechamento", *futuras.columns,
    ]
    return faltas[colunas], caso, revisao


def investigar_validade(dados, estoques):
    periodo = dados["config"]["periodo"]
    lotes = dados["lotes"]
    grupo = lotes.loc[lotes["data_validade"].between(periodo["data_inicio"], periodo["data_fim"])].copy()
    positivos = estoques.loc[estoques["saldo_fechamento"].gt(0)]
    ultimo = positivos.groupby("lote_id")["data_referencia"].max()
    vendas = dados["itens_venda"].groupby("lote_id")["quantidade"].sum()
    grupo["ultimo_fechamento_positivo"] = grupo["lote_id"].map(ultimo)
    grupo["unidades_vendidas"] = grupo["lote_id"].map(vendas).fillna(0).astype(int)
    grupo["saldo_na_vespera"] = grupo["lote_id"].map(
        estoques.loc[estoques["dias_restantes"].eq(1)].set_index("lote_id")["saldo_fechamento"]
    )
    grupo = grupo.merge(dados["produtos"][["sku_id", "descricao_produto"]], on="sku_id", validate="many_to_one")
    colunas = [
        "lote_id", "sku_id", "descricao_produto", "data_recebimento", "data_validade",
        "ultimo_fechamento_positivo", "quantidade_recebida", "unidades_vendidas", "saldo_na_vespera",
    ]
    janelas = []
    janela = dados["config"]["indicadores"]["exposicao_vencimento_janela_dias_corridos"]
    for dias in sorted({30, 60, 90, 120, janela}):
        exposicao = positivos.loc[positivos["dias_restantes"].between(1, dias)]
        janelas.append(dict(
            janela_dias=dias, fechamentos_com_exposicao=exposicao["data_referencia"].nunique(),
            lotes_com_exposicao=exposicao["lote_id"].nunique(),
            maior_saldo_exposto_reais=reais(exposicao.groupby("data_referencia")["saldo_centavos"].sum().max()) if len(exposicao) else reais(0),
        ))
    minimo = int(positivos["dias_restantes"].min()) if len(positivos) else None
    return grupo.sort_values("data_validade")[colunas], pd.DataFrame(janelas), minimo


def analisar(base, *, referencia=None, pasta_etl=None):
    dados = carregar(Path(base), referencia=referencia, pasta_etl=pasta_etl)
    elegiveis, estoques, movimentos = preparar(dados)
    principais, financeiros, pedidos, perdas = calcular_indicadores(dados, elegiveis, estoques, movimentos)
    diario, skus, perdas_sku, ranking_perdas = indicadores_por_sku(dados, elegiveis, estoques, perdas)
    semanal, descritiva, associacao = descrever(diario, elegiveis)
    outliers, resumo_outliers = identificar_outliers_faltas(semanal, dados["produtos"])
    dezembro, caso, revisao = investigar_dezembro(dados, elegiveis, diario, estoques, skus)
    validade, janelas, menor_prazo = investigar_validade(dados, estoques)
    perdas_motivo = perdas.groupby("motivo_perda")[["quantidade", "valor_centavos"]].sum().reindex(
        ["AVARIA", "VENCIMENTO"], fill_value=0
    ).reset_index()
    perdas_motivo["participacao_pct"] = [
        taxa(v, perdas_motivo["valor_centavos"].sum()) for v in perdas_motivo["valor_centavos"]
    ]
    perdas_motivo["perdas_reais"] = perdas_motivo.pop("valor_centavos").map(reais)
    top3 = ranking_perdas.head(3)["perdas_reais"].sum()
    total_perdas = ranking_perdas["perdas_reais"].sum()
    resumo = dict(
        associacao=associacao, outliers_faltas=resumo_outliers, revisao_cafe=revisao,
        menor_validade_restante_dias=menor_prazo,
        exposicao_vencimento_janela_dias_corridos=dados["config"]["indicadores"]["exposicao_vencimento_janela_dias_corridos"],
        top3_perdas_reais=str(top3), total_perdas_reais=str(total_perdas),
        top3_participacao_pct=float(taxa(top3, total_perdas)) if total_perdas else None,
    )
    tabelas = {
        "kpis-oficiais": principais, "financeiro": financeiros, "situacoes-pedidos": pedidos,
        "sku-atendimento-cobertura": skus, "perdas-por-motivo": perdas_motivo,
        "perdas-por-sku-e-motivo": perdas_sku, "perdas-ranking-sku": ranking_perdas,
        "estoque-e-demanda-diarios": diario, "sku-semana": semanal, "estatistica-descritiva": descritiva,
        "outliers-faltas-sku-semana": outliers,
        "rupturas-dezembro": dezembro, "caso-cafe": caso, "lotes-com-validade-no-semestre": validade,
        "exposicao-janelas": janelas,
    }
    return tabelas, resumo


def exportar(tabelas, resumo, pasta):
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, frame in tabelas.items():
        frame.to_csv(pasta / f"{nome}.csv", index=False, date_format="%Y-%m-%d", float_format="%.8f")
    (pasta / "resumo.json").write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8",
    )
