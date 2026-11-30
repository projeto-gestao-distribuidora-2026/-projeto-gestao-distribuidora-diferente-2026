"""Conferências por lote e evidência de validade para uma execução de referência."""

import csv
import json
from collections import Counter, defaultdict

FLUXOS = {
    "SALDO_INICIAL": "estoque_inicial",
    "ENTRADA": "recebimentos",
    "VENDA": "vendas",
    "AVARIA": "perdas_avaria",
    "VENCIMENTO": "perdas_vencimento",
}


def diagnosticar(sim):
    """Retorna o diagnóstico somente se cada lote conciliar com os registros."""
    dados = sim.dados
    janela = sim.config["indicadores"]["exposicao_vencimento_janela_dias_corridos"]
    lotes = {lote["lote_id"]: lote for lote in dados["lotes"]}
    fluxos = defaultdict(Counter)
    vendas = Counter()
    snapshots = defaultdict(list)
    for movimento in dados["movimentos_estoque"]:
        tipo = movimento["motivo_perda"] or movimento["tipo_movimento"]
        fluxos[movimento["lote_id"]][FLUXOS[tipo]] += movimento["quantidade"]
    for venda in dados["itens_venda"]:
        vendas[venda["lote_id"]] += venda["quantidade"]
    for linha in dados["estoques_diarios"]:
        snapshots[linha["lote_id"]].append(linha)
    if set(lotes) != set(fluxos) or set(lotes) != set(snapshots):
        raise ValueError("O cadastro, o razão e os snapshots precisam cobrir os mesmos lotes.")

    conciliacao = []
    divergencias = []
    totais = Counter()
    for lid, lote in lotes.items():
        fluxo = {campo: fluxos[lid][campo] for campo in FLUXOS.values()}
        saldo = fluxo["estoque_inicial"] + fluxo["recebimentos"] - fluxo["vendas"]
        saldo -= fluxo["perdas_avaria"] + fluxo["perdas_vencimento"]
        serie = snapshots[lid]
        inicio_lote = max(sim.inicio, lote["data_recebimento"])
        dias_esperados = (sim.fim - inicio_lote).days + 1
        dias_validos = all(
            (linha["data_referencia"] - inicio_lote).days == indice
            for indice, linha in enumerate(serie)
        )
        saldo_cadastro = lote["quantidade_disponivel"]
        saldo_snapshot = serie[-1]["saldo_fechamento"]
        confere = (
            saldo == saldo_cadastro == saldo_snapshot
            and fluxo["vendas"] == vendas[lid]
            and fluxo["estoque_inicial"] == serie[0]["saldo_abertura"]
            and len(serie) == dias_esperados and dias_validos
        )
        if not confere:
            divergencias.append(lid)
        conciliacao.append(dict(
            lote_id=lid, sku_id=lote["sku_id"], **fluxo, saldo_final_calculado=saldo,
            saldo_final_cadastro=saldo_cadastro, saldo_final_snapshot=saldo_snapshot,
            conciliado=confere,
        ))
        totais.update(fluxo)
        totais["estoque_final"] += saldo
    if divergencias:
        raise ValueError("Investigue os lotes com divergência: " + ", ".join(divergencias))

    validade_por_lote = []
    exposicao_por_dia = defaultdict(Counter)
    for lid, lote in lotes.items():
        validade = lote["data_validade"]
        serie = snapshots[lid]
        positivos = []
        expostos = []
        saldo_antes = None
        for linha in serie:
            dia = linha["data_referencia"]
            restante = (validade - dia).days
            saldo = linha["saldo_fechamento"]
            indicador = exposicao_por_dia[dia]
            if restante == 1:
                saldo_antes = saldo
            if saldo > 0 and restante > 0:
                positivos.append((dia, restante, saldo))
                custo = saldo * lote["custo_unitario_lote"]
                indicador["saldo_valido_a_custo"] += custo
                if restante <= janela:
                    expostos.append((dia, restante, saldo))
                    indicador["saldo_exposto_a_custo"] += custo
                    indicador["unidades_expostas"] += saldo
                    indicador["lotes_expostos"] += 1
        validade_por_lote.append(dict(
            lote_id=lid, sku_id=lote["sku_id"], origem=lote["origem_lote"],
            data_recebimento=lote["data_recebimento"], data_validade=validade,
            validade_no_horizonte=sim.inicio <= validade <= sim.fim,
            dias_validade_no_recebimento=(validade - lote["data_recebimento"]).days,
            dias_com_saldo_exposto=len(expostos),
            primeira_data_exposta=expostos[0][0] if expostos else None,
            saldo_na_primeira_exposicao=expostos[0][2] if expostos else None,
            menor_validade_restante_com_saldo=min((r[1] for r in positivos), default=None),
            ultimo_dia_com_saldo=positivos[-1][0] if positivos else None,
            saldo_no_dia_anterior_ao_vencimento=saldo_antes,
            unidades_vendidas=vendas[lid],
            unidades_perdidas_avaria=fluxos[lid]["perdas_avaria"],
            unidades_perdidas_vencimento=fluxos[lid]["perdas_vencimento"],
            saldo_final=lote["quantidade_disponivel"],
        ))

    exposicao = [
        dict(
            data=dia, lotes_expostos=info["lotes_expostos"],
            unidades_expostas=info["unidades_expostas"],
            saldo_exposto_a_custo=info["saldo_exposto_a_custo"],
            saldo_valido_a_custo=info["saldo_valido_a_custo"],
        )
        for dia, info in sorted(exposicao_por_dia.items())
    ]
    venciveis = [linha for linha in validade_por_lote if linha["validade_no_horizonte"]]
    expostos = [linha for linha in validade_por_lote if linha["dias_com_saldo_exposto"]]
    com_saldo_final = [linha for linha in validade_por_lote if linha["saldo_final"] > 0]
    resumo = dict(
        inicio=sim.inicio, fim=sim.fim, dias=(sim.fim - sim.inicio).days + 1,
        lotes_conciliados=len(conciliacao), total=totais,
        lotes_com_validade_no_periodo=len(venciveis),
        lotes_com_validade_no_periodo_por_sku=dict(Counter(r["sku_id"] for r in venciveis)),
        vendas_lotes_com_validade_no_periodo=sum(r["unidades_vendidas"] for r in venciveis),
        avarias_lotes_com_validade_no_periodo=sum(r["unidades_perdidas_avaria"] for r in venciveis),
        lotes_com_validade_no_periodo_com_saldo_na_vespera=sum(
            bool(r["saldo_no_dia_anterior_ao_vencimento"]) for r in venciveis
        ),
        lotes_expostos_em_algum_dia=len(expostos),
        menor_validade_restante_com_saldo=min(
            (r["menor_validade_restante_com_saldo"] for r in validade_por_lote
             if r["menor_validade_restante_com_saldo"] is not None), default=None
        ),
        primeira_validade_entre_lotes=min((r["data_validade"] for r in validade_por_lote), default=None),
        primeira_validade_entre_lotes_com_saldo_final=min(
            (r["data_validade"] for r in com_saldo_final), default=None
        ),
        dias_com_exposicao=sum(bool(r["saldo_exposto_a_custo"]) for r in exposicao),
        exposicao_ultimo_dia=exposicao[-1],
    )
    return resumo, conciliacao, validade_por_lote, exposicao


def salvar_diagnostico(destino, resumo, conciliacao, validade_por_lote, exposicao):
    destino.mkdir(exist_ok=False)
    for nome, linhas in (
        ("conciliacao-lotes", conciliacao),
        ("validade-lotes", validade_por_lote),
        ("exposicao-diaria", exposicao),
    ):
        with (destino / f"{nome}.csv").open("w", encoding="utf-8", newline="") as arquivo:
            escritor = csv.DictWriter(arquivo, fieldnames=list(linhas[0]))
            escritor.writeheader()
            escritor.writerows(linhas)
    (destino / "resumo.json").write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
