"""Exporta fontes sintéticas, trata suas imperfeições e valida a referência semestral."""
import argparse
import csv
import hashlib
import json
import platform
import random
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from src.diagnosticar_semestre import diagnosticar
from src.gerar_dados import Simulador, TABELAS, carregar_configuracoes, validar_resultado

SEMENTE_ETL = 2402
REFERENCIA = "semestre-2025-10-01_a_2026-03-31-semente-42"
PRODUTOS = (
    "sku_id descricao_produto categoria unidade_estoque embalagem_compra unidades_por_embalagem "
    "custo_unitario_referencia preco_venda_referencia prazo_validade_dias fornecedor_principal_id"
)
ESQUEMAS = {tabela: campos.split() for tabela, campos in {**TABELAS, "produtos": PRODUTOS}.items()}
CHAVES = {tabela: (campos[0],) for tabela, campos in ESQUEMAS.items()}
CHAVES["estoques_diarios"] = ("data_referencia", "lote_id")
DATAS_DMY = {"pedidos", "lotes", "compras"}
MOEDA = {
    "custo_unitario", "custo_unitario_lote", "preco_unitario_praticado",
    "custo_unitario_referencia", "preco_venda_referencia",
}
OPCIONAIS = {
    "motivo_cancelamento", "data_expedicao", "data_prometida_original", "data_entrega_efetiva",
    "compra_id", "motivo_perda", "venda_item_id", "inspecao_id", "data_recebimento_efetiva",
}
DOMINIOS = {
    "status_pedido": {"ATENDIDO_TOTAL", "ATENDIDO_PARCIAL", "CANCELADO"},
    "motivo_cancelamento": {"DESISTENCIA_CLIENTE", "SEM_ESTOQUE"},
    "origem_lote": {"INICIAL", "COMPRA"},
    "tipo_movimento": {"SALDO_INICIAL", "ENTRADA", "VENDA", "PERDA"},
    "motivo_perda": {"AVARIA", "VENCIMENTO"},
    "status_compra": {"ABERTA", "RECEBIDA"},
}
PREFIXOS = {
    "pedido_id": ("PED", 6), "cliente_id": ("CLI", 3), "item_pedido_id": ("ITP", 7),
    "lote_id": ("LOTE", 4), "fornecedor_id": ("FORN", 3), "fornecedor_principal_id": ("FORN", 3),
    "compra_id": ("COM", 7), "venda_item_id": ("VEN", 7), "movimento_id": ("MOV", 7),
    "inspecao_id": ("INS", 7),
}
COLUNAS_VISAO = (
    "item_pedido_id pedido_id data_pedido cliente_id sku_id descricao_produto categoria status_pedido "
    "motivo_cancelamento quantidade_solicitada quantidade_atendida quantidade_nao_atendida "
    "receita custo_vendido"
).split()


def sha(pasta, nomes):
    return {nome: hashlib.sha256((pasta / nome).read_bytes()).hexdigest() for nome in nomes}


def ler(pasta, tabela):
    with (pasta / f"{tabela}.csv").open(encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        if leitor.fieldnames != ESQUEMAS[tabela]:
            raise ValueError(f"Cabeçalho inesperado em {tabela}.csv")
        linhas = list(leitor)
        if any(None in linha or None in linha.values() for linha in linhas):
            raise ValueError(f"Colunas excedentes ou faltantes em {tabela}.csv")
        return linhas


def gravar_csv(caminho, campos, linhas):
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(linhas)


def gravar_json(caminho, dados):
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def exportar_brutos(referencia, brutos, regras):
    rng = random.Random(regras["semente"])
    ocorrencias = {}
    for tabela in ESQUEMAS:
        pasta = referencia / "configuracoes" if tabela == "produtos" else referencia
        linhas = ler(pasta, tabela)
        formato_data = regras["formatos_data"][tabela]
        detalhes = Counter()
        for linha in linhas:
            for campo, valor in linha.items():
                if valor and campo.startswith("data_") and campo != "data_hora_movimento" and formato_data != "ISO":
                    linha[campo] = date.fromisoformat(valor).strftime("%d/%m/%Y")
                    detalhes["datas_dmy"] += 1
                if valor and campo in MOEDA:
                    valor_pt = format(Decimal(valor), ",.2f").translate(str.maketrans(",.", ".,"))
                    # O projeto usa centavos. Uma origem com mais precisão deve falhar em vez de arredondar.
                    if Decimal(valor_pt.replace(".", "").replace(",", ".")) != Decimal(valor):
                        raise ValueError(f"Valor com precisão superior a centavos em {tabela}.{campo}")
                    linha[campo] = valor_pt
                    detalhes["moeda_pt_br"] += 1
        codigo = next(campo for campo in ESQUEMAS[tabela] if campo.endswith("_id"))
        for i in rng.sample(range(len(linhas)), regras["linhas_codigo_irregular_por_tabela"]):
            linhas[i][codigo] = f" {linhas[i][codigo].lower()} "
            detalhes["codigos_com_espacos_e_minusculas"] += 1
        if tabela == "produtos":
            for i in rng.sample(range(len(linhas)), regras["categorias_vazias"]):
                linhas[i]["categoria"] = ""
                detalhes["categorias_vazias"] += 1
        original = linhas[0].copy()
        for i in rng.sample(range(len(linhas)), regras["copias_exatas_por_tabela"]):
            linhas.append(linhas[i].copy())
            detalhes["copias_exatas"] += 1
        if tabela == "pedidos":
            pedagogicos = [
                dict(original, pedido_id="PED-990001", data_pedido="03-04-26"),
                dict(original, pedido_id="PED-990002", ordem_processamento_dia="indefinido"),
                dict(original, pedido_id="PED-990003"),
                dict(original, pedido_id="PED-990003", ordem_processamento_dia="999"),
            ]
            if {linha["pedido_id"].strip().upper() for linha in linhas} & {r["pedido_id"] for r in pedagogicos}:
                raise ValueError("Chave pedagógica colide com a referência.")
            linhas.extend(pedagogicos)
            detalhes["registros_exclusivos_do_exercicio_de_quarentena"] = len(pedagogicos)
        gravar_csv(brutos / f"{tabela}.csv", ESQUEMAS[tabela], linhas)
        ocorrencias[tabela] = dict(detalhes)
    return ocorrencias


def interpretar(campo, valor, formato_data, bruto, opcional):
    valor = valor.strip()
    if not valor:
        if opcional:
            return None
        raise ValueError("campo obrigatório vazio")
    if campo.endswith("_id"):
        codigo = valor.upper()
        if campo == "sku_id":
            padrao = r"ORG-[A-Z]{3}-[0-9]{3}"
        else:
            prefixo, tamanho = PREFIXOS[campo]
            padrao = rf"{prefixo}-[0-9]{{{tamanho}}}"
        if not re.fullmatch(padrao, codigo):
            raise ValueError("código fora do padrão")
        return codigo
    if campo in DOMINIOS:
        if valor not in DOMINIOS[campo]:
            raise ValueError("valor fora do domínio")
        return valor
    if campo == "data_hora_movimento":
        instante = datetime.fromisoformat(valor)
        if instante.utcoffset() is None:
            raise ValueError("data/hora precisa de fuso")
        return instante.isoformat()
    if campo.startswith("data_"):
        if formato_data == "DD/MM/AAAA":
            if not re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", valor):
                raise ValueError("data fora do formato DD/MM/AAAA declarado")
            return datetime.strptime(valor, "%d/%m/%Y").date()
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", valor):
            raise ValueError("data fora do formato AAAA-MM-DD declarado")
        return date.fromisoformat(valor)
    if campo in MOEDA:
        padrao = r"(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+),[0-9]{2}" if bruto else r"[0-9]+(?:\.[0-9]{1,2})?"
        if not re.fullmatch(padrao, valor):
            raise ValueError("valor monetário fora do formato declarado")
        return Decimal(valor.replace(".", "").replace(",", ".") if bruto else valor)
    if campo == "probabilidade_avaria":
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", valor) or not 0 <= Decimal(valor) <= 1:
            raise ValueError("probabilidade inválida")
        return Decimal(valor)
    if campo.startswith(("quantidade", "saldo_", "ordem_", "perdas_")) or campo in {
        "entradas", "vendas", "unidades_por_embalagem", "prazo_validade_dias",
    }:
        if not re.fullmatch(r"[0-9]+", valor):
            raise ValueError("esperado um inteiro não negativo")
        numero = int(valor)
        if numero == 0 and campo in {
            "quantidade", "quantidade_recebida", "quantidade_solicitada", "ordem_evento",
            "ordem_processamento_dia", "unidades_por_embalagem", "prazo_validade_dias",
        }:
            raise ValueError("esperado um inteiro positivo")
        return numero
    return valor


def converter(tabela, linha, formato="ISO", bruto=False):
    resultado = {}
    for campo, valor in linha.items():
        opcional = campo in OPCIONAIS and campo not in CHAVES[tabela]
        opcional = opcional or (bruto and campo == "categoria")
        try:
            resultado[campo] = interpretar(campo, valor, formato, bruto, opcional)
        except ValueError as erro:
            raise ValueError(f"{campo}: {erro}") from erro
    return resultado


def tratar(tabela, linhas, formato, categorias):
    contagem = Counter()
    quarentena = []
    grupos = defaultdict(list)
    for numero, original in enumerate(linhas, start=2):
        evidencia = dict(linha_csv=numero, **original)
        try:
            # Agrupa pela chave antes de aceitar o conteúdo; um conflito bloqueia a chave inteira.
            partes = [
                interpretar(campo, original[campo], formato, True, False)
                for campo in CHAVES[tabela]
            ]
            grupos[tuple(partes)].append(evidencia)
        except ValueError as erro:
            quarentena.append(dict(motivo=f"chave inválida: {erro}", **evidencia))

    validos = []
    for grupo in grupos.values():
        originais = [{campo: linha[campo] for campo in ESQUEMAS[tabela]} for linha in grupo]
        if any(linha != originais[0] for linha in originais[1:]):
            quarentena.extend(dict(motivo="chave com conteúdos divergentes", **linha) for linha in grupo)
            continue
        original = originais[0]
        evidencia = grupo[0]
        contagem["copias_exatas_removidas"] += len(grupo) - 1
        try:
            tratado = converter(tabela, original, formato, bruto=True)
            if tabela == "produtos" and tratado["categoria"] is None:
                categoria = categorias.get(tratado["sku_id"])
                if not categoria:
                    raise ValueError("categoria ausente no cadastro mestre")
                tratado["categoria"] = categoria
                contagem["categorias_recuperadas"] += 1
        except ValueError as erro:
            quarentena.append(dict(motivo=str(erro), **evidencia))
            continue
        contagem["codigos_normalizados"] += sum(
            original[campo] != valor for campo, valor in tratado.items()
            if campo.endswith("_id") and valor is not None
        )
        contagem["datas_convertidas"] += sum(
            isinstance(valor, date) and formato != "ISO" for valor in tratado.values()
        )
        contagem["valores_monetarios_convertidos"] += sum(campo in MOEDA for campo in tratado)
        validos.append(tratado)
    if len(linhas) != len(validos) + len(quarentena) + contagem["copias_exatas_removidas"]:
        raise ValueError(f"As contagens do tratamento não fecham em {tabela}.")
    return validos, quarentena, dict(
        linhas_brutas=len(linhas), linhas_tratadas=len(validos), linhas_quarentena=len(quarentena),
        **{campo: contagem[campo] for campo in (
            "copias_exatas_removidas", "codigos_normalizados", "datas_convertidas",
            "valores_monetarios_convertidos", "categorias_recuperadas",
        )},
    )


def indexar(tabela, linhas):
    chaves = CHAVES[tabela]
    indice = {tuple(linha[campo] for campo in chaves): linha for linha in linhas}
    if len(indice) != len(linhas):
        raise ValueError(f"Chave não única em {tabela}.")
    return indice


def validar_tratados(dados, config, cadastros):
    sim = Simulador(config, cadastros)
    sim.dados = {nome: dados[nome] for nome in TABELAS}
    sim.produtos = {r["sku_id"]: r for r in dados["produtos"]}
    sim.lotes = sim.dados["lotes"]
    sim.inspecionados = {r["lote_id"] for r in sim.dados["inspecoes_lotes"]}
    for tabela, campo in (("produtos", "fornecedor_principal_id"), ("lotes", "fornecedor_id"), ("compras", "fornecedor_id")):
        if any(r[campo] not in sim.fornecedores for r in dados[tabela]):
            raise ValueError(f"Fornecedor sem vínculo em {tabela}.")
    for tabela in ("lotes", "compras"):
        if any(r["sku_id"] not in sim.produtos for r in dados[tabela]):
            raise ValueError(f"Produto sem vínculo em {tabela}.")
    validar_resultado(sim)
    resumo, *_ = diagnosticar(sim)
    lotes = {lote["lote_id"]: lote for lote in sim.lotes}
    valores = Counter()
    for movimento in sim.dados["movimentos_estoque"]:
        lote = lotes[movimento["lote_id"]]
        tipo = movimento["motivo_perda"] or movimento["tipo_movimento"]
        valores[tipo] += movimento["quantidade"] * lote["custo_unitario_lote"]
    saldo_final = sum(
        lote["quantidade_disponivel"] * lote["custo_unitario_lote"] for lote in sim.lotes
    )
    saldo_calculado = (
        valores["SALDO_INICIAL"] + valores["ENTRADA"] - valores["VENDA"]
        - valores["AVARIA"] - valores["VENCIMENTO"]
    )
    if saldo_final != saldo_calculado:
        raise ValueError("O balanço de estoque a custo não fecha.")
    return dict(
        **resumo["total"],
        **{campo: Decimal(valor).quantize(Decimal("0.01")) for campo, valor in (
            ("valor_estoque_inicial", valores["SALDO_INICIAL"]),
            ("valor_recebimentos", valores["ENTRADA"]),
            ("valor_vendas_a_custo", valores["VENDA"]),
            ("valor_perdas_avaria", valores["AVARIA"]),
            ("valor_perdas_vencimento", valores["VENCIMENTO"]),
            ("valor_estoque_final", saldo_final),
        )},
    )


def construir_visao(dados):
    pedidos = indexar("pedidos", dados["pedidos"])
    lotes = indexar("lotes", dados["lotes"])
    produtos = indexar("produtos", dados["produtos"])
    agregadas = defaultdict(Counter)
    alocacoes = Counter()
    for venda in dados["itens_venda"]:
        iid = venda["item_pedido_id"]
        qtd = venda["quantidade"]
        custo = lotes[(venda["lote_id"],)]["custo_unitario_lote"]
        agregadas[iid].update(quantidade=qtd, receita=qtd * venda["preco_unitario_praticado"], custo=qtd * custo)
        alocacoes[iid] += 1
    visao = []
    for item in dados["itens_pedido"]:
        iid = item["item_pedido_id"]
        p = pedidos[(item["pedido_id"],)]
        produto = produtos[(item["sku_id"],)]
        valor = agregadas[iid]
        if item["quantidade_atendida"] != valor["quantidade"]:
            raise ValueError(f"Quantidade atendida diverge das alocações: {iid}.")
        visao.append(dict(
            **item, data_pedido=p["data_pedido"], cliente_id=p["cliente_id"],
            descricao_produto=produto["descricao_produto"], categoria=produto["categoria"],
            status_pedido=p["status_pedido"], motivo_cancelamento=p["motivo_cancelamento"],
            receita=Decimal(valor["receita"]).quantize(Decimal("0.01")),
            custo_vendido=Decimal(valor["custo"]).quantize(Decimal("0.01")),
        ))
    medidas = dict(
        pedidos=len(pedidos), itens=len(visao), alocacoes_venda=alocacoes.total(),
        itens_com_multiplas_alocacoes=sum(n > 1 for n in alocacoes.values()),
        itens_sem_venda=sum(not r["quantidade_atendida"] for r in visao),
        quantidade_solicitada_elegivel=sum(
            r["quantidade_solicitada"] for r in visao
            if r["motivo_cancelamento"] != "DESISTENCIA_CLIENTE"
        ),
        quantidade_faltante_elegivel=sum(
            r["quantidade_nao_atendida"] for r in visao
            if r["motivo_cancelamento"] != "DESISTENCIA_CLIENTE"
        ),
        **{campo: sum(r[campo] for r in visao) for campo in (
            "quantidade_solicitada", "quantidade_atendida", "quantidade_nao_atendida", "receita", "custo_vendido",
        )},
    )
    return visao, medidas


def executar_etl(referencia, destino):
    referencia = Path(referencia).resolve()
    destino = Path(destino).resolve()
    if destino.exists() or destino.is_relative_to(referencia):
        raise ValueError("Escolha uma pasta nova, fora da referência.")
    manifesto_referencia = json.loads((referencia / "manifesto.json").read_text(encoding="utf-8"))
    if sha(referencia, manifesto_referencia["saidas_sha256"]) != manifesto_referencia["saidas_sha256"]:
        raise ValueError("O conteúdo da referência diverge do manifesto.")
    pasta_cadastros = referencia / "configuracoes"
    if sha(pasta_cadastros, manifesto_referencia["entradas_sha256"]) != manifesto_referencia["entradas_sha256"]:
        raise ValueError("Os cadastros da referência divergem do manifesto.")
    config, cadastros = carregar_configuracoes(pasta_cadastros)
    categorias = {r["sku_id"]: r["categoria"] for r in cadastros["produtos"]}
    regras = dict(
        semente=SEMENTE_ETL,
        formatos_data={tabela: "DD/MM/AAAA" if tabela in DATAS_DMY else "ISO" for tabela in ESQUEMAS},
        formato_data_hora="ISO 8601 com fuso; data_hora_movimento",
        formato_moeda="pt-BR com duas casas, vírgula decimal e ponto opcional de milhar",
        formato_probabilidade="decimal com ponto",
        linhas_codigo_irregular_por_tabela=7, copias_exatas_por_tabela=2, categorias_vazias=3,
        quarentena_controlada={
            "PED-990001": "data ambígua fora do formato da origem",
            "PED-990002": "ordem de processamento inválida",
            "PED-990003": "duas linhas com a mesma chave e conteúdo divergente",
        },
    )
    destino.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destino.parent) as temporaria:
        gerada = Path(temporaria) / "saida"
        pastas = {nome: gerada / nome for nome in ("brutos", "tratados", "quarentena")}
        for pasta in pastas.values():
            pasta.mkdir(parents=True)
        gravar_json(gerada / "especificacao-etl.json", regras)
        imperfeicoes = exportar_brutos(referencia, pastas["brutos"], regras)
        relatorio = []
        for tabela, campos in ESQUEMAS.items():
            brutas = ler(pastas["brutos"], tabela)
            tratadas, rejeitadas, contagens = tratar(tabela, brutas, regras["formatos_data"][tabela], categorias)
            gravar_csv(pastas["tratados"] / f"{tabela}.csv", campos, tratadas)
            if rejeitadas:
                gravar_csv(pastas["quarentena"] / f"{tabela}.csv", ["motivo", "linha_csv", *campos], rejeitadas)
            relatorio.append(dict(tabela=tabela, **contagens))
        # Reabre os arquivos gravados e só então compara os campos com a referência.
        dados = {t: [converter(t, r) for r in ler(pastas["tratados"], t)] for t in ESQUEMAS}
        originais = {
            t: [converter(t, r) for r in ler(pasta_cadastros if t == "produtos" else referencia, t)]
            for t in ESQUEMAS
        }
        for tabela in ESQUEMAS:
            if indexar(tabela, dados[tabela]) != indexar(tabela, originais[tabela]):
                raise ValueError(f"A referência e a tabela tratada divergem em {tabela}.")
        estoque_tratado = validar_tratados(dados, config, cadastros)
        estoque_referencia = validar_tratados(originais, config, cadastros)
        visao, medidas = construir_visao(dados)
        _, medidas_referencia = construir_visao(originais)
        if (
            estoque_tratado != estoque_referencia or medidas != medidas_referencia
            or medidas["custo_vendido"] != estoque_tratado["valor_vendas_a_custo"]
        ):
            raise ValueError("Os totais de referência e tratados divergem.")
        gravar_csv(pastas["tratados"] / "base-de-dados.csv", COLUNAS_VISAO, visao)
        gravar_csv(gerada / "relatorio-limpeza.csv", list(relatorio[0]), relatorio)
        resumo = dict(
            situacao="aprovado", escopo="oito tabelas operacionais e cadastro de produtos",
            reconciliacao="todos os campos recuperáveis iguais à referência por chave",
            conversoes_injetadas=imperfeicoes, tabelas=relatorio,
            medidas_referencia=medidas_referencia, medidas_tratadas=medidas,
            estoque_referencia=estoque_referencia, estoque_tratado=estoque_tratado,
            categorias_origem="configuracoes/produtos.csv do manifesto da referência",
            teste_quarentena="quatro linhas adicionais controladas, com três chaves fora da referência",
        )
        gravar_json(gerada / "resumo-etl.json", resumo)
        nomes = sorted(p.relative_to(gerada).as_posix() for p in gerada.rglob("*") if p.is_file())
        gravar_json(gerada / "manifesto-etl.json", dict(
            referencia=referencia.name, semente_etl=SEMENTE_ETL, python=platform.python_version(),
            fonte_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            manifesto_referencia_sha256=sha(referencia, ["manifesto.json"])["manifesto.json"],
            arquivos_sha256=sha(gerada, nomes),
        ))
        gerada.rename(destino)
    return resumo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--referencia", type=Path, required=True)
    parser.add_argument("--saida", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(executar_etl(args.referencia, args.saida), ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
