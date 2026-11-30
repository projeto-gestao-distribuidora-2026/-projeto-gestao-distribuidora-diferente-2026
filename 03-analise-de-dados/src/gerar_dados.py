"""Simulação diária da Distribuidora Diferente; sem ETL ou modelo de entrega."""

import argparse
import csv
import hashlib
import json
import platform
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_EVEN
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

VERSAO = '0.5.0'
TABELAS = {
    'pedidos': 'pedido_id cliente_id data_pedido status_pedido motivo_cancelamento data_expedicao data_prometida_original data_entrega_efetiva ordem_processamento_dia',
    'itens_pedido': 'item_pedido_id pedido_id sku_id quantidade_solicitada quantidade_atendida quantidade_nao_atendida',
    'lotes': 'lote_id sku_id fornecedor_id data_recebimento data_fabricacao data_validade quantidade_recebida quantidade_disponivel custo_unitario_lote origem_lote compra_id',
    'itens_venda': 'venda_item_id item_pedido_id lote_id data_venda quantidade preco_unitario_praticado',
    'movimentos_estoque': 'movimento_id data_hora_movimento lote_id tipo_movimento quantidade motivo_perda venda_item_id ordem_evento inspecao_id',
    'compras': 'compra_id sku_id fornecedor_id data_emissao data_recebimento_prevista data_recebimento_efetiva quantidade custo_unitario status_compra',
    'inspecoes_lotes': 'inspecao_id lote_id data_inspecao saldo_inspecionado quantidade_avariada probabilidade_avaria',
    'estoques_diarios': 'data_referencia lote_id saldo_abertura entradas vendas perdas_avaria perdas_vencimento saldo_fechamento',
}


def carregar_configuracoes(pasta):
    pasta = Path(pasta)
    config = json.loads((pasta / 'execucao.json').read_text(encoding='utf-8'))
    tabelas = {}
    for nome, arquivo in config['arquivos_configuracao'].items():
        caminho = (pasta / arquivo).resolve()
        if caminho.parent != pasta.resolve():
            raise ValueError('Os CSVs devem estar na pasta de configurações.')
        with caminho.open(encoding='utf-8-sig', newline='') as f:
            tabelas[nome] = list(csv.DictReader(f))
    return config, tabelas


def multiplo_acima(valor, embalagem):
    return int((Decimal(valor) / embalagem).to_integral_value(rounding=ROUND_CEILING)) * embalagem


class Simulador:
    """Concentra o estado mutável; lotes é a única fonte dos saldos disponíveis."""

    def __init__(self, config, tabelas):
        self.config = config
        self.produtos = {r['sku_id']: r for r in tabelas['produtos']}
        self.fornecedores = {r['fornecedor_id']: r for r in tabelas['fornecedores']}
        self.parametros = {r['sku_id']: r for r in tabelas['parametros_produtos']}
        self.clientes = sorted(tabelas['clientes'], key=lambda r: r['cliente_id'])
        self.perfis = {r['perfil_compra']: r for r in tabelas['perfis_demanda']}
        self.calendario = {int(r['dia']): r for r in tabelas['calendario']}
        self.preferencias = {(r['cliente_id'], r['sku_id']): Decimal(r['fator_preferencia']) for r in tabelas['preferencias_clientes']}
        self.sazonalidade = {(r['sku_id'], int(r['mes'])): Decimal(r['fator_sazonal']) for r in tabelas['sazonalidade_sku_mes']}
        self.inicio = date.fromisoformat(config['periodo']['data_inicio'])
        self.fim = date.fromisoformat(config['periodo']['data_fim'])
        self.ancora = date.fromisoformat(config['calendario']['ancora_semanal'])
        self.dia = self.inicio
        self.fase = 0
        self.sequencia_dia = 0
        self.dados = {nome: [] for nome in TABELAS}
        self.lotes = self.dados['lotes']
        self.inspecionados = set()
        self.executado = False
        # A reposição/avaria não pode alterar os sorteios da demanda.
        sementes = np.random.SeedSequence(config['aleatoriedade']['semente']).spawn(4)
        self.rng_pedidos, self.rng_desistencia, self.rng_idade, self.rng_avaria = [np.random.default_rng(s) for s in sementes]
        self.conferir_entradas(tabelas)

    def conferir_entradas(self, tabelas):
        if self.fim < self.inicio or set(self.calendario) != set(range(7)):
            raise ValueError('Período ou calendário inválido.')
        if self.config['indicadores']['otif_habilitado']:
            raise ValueError('OTIF ainda não implementado.')
        for campo, prob in [('avaria', self.config['avaria']['probabilidade_por_unidade_inspecionada']), ('desistência', self.config['pedidos']['probabilidade_desistencia'])]:
            if not 0 <= prob <= 1:
                raise ValueError(f'Probabilidade de {campo} fora de [0, 1].')
        if self.config['estoque']['cobertura_inicial_dias'] < 0 or self.config['reposicao']['seguranca_dias_corridos'] < 0:
            raise ValueError('Cobertura e segurança devem ser não negativas.')
        amin = self.config['lotes']['idade_fabricacao_fracao_validade_min']
        amax = self.config['lotes']['idade_fabricacao_fracao_validade_max']
        if not 0 < amin <= amax < 1:
            raise ValueError('Faixa de idade deve estar entre zero e um.')
        for nome, campo in [('produtos', 'sku_id'), ('clientes', 'cliente_id'), ('fornecedores', 'fornecedor_id'), ('parametros_produtos', 'sku_id')]:
            ids = [r[campo] for r in tabelas[nome]]
            if len(ids) != len(set(ids)):
                raise ValueError(f'Chave duplicada em {nome}.')
        if set(self.produtos) != set(self.parametros):
            raise ValueError('Parâmetros não cobrem o catálogo.')
        for sku, p in self.produtos.items():
            if p['fornecedor_principal_id'] not in self.fornecedores or int(p['unidades_por_embalagem']) <= 0 or Decimal(self.parametros[sku]['demanda_media_diaria_un']) < 0:
                raise ValueError(f'Cadastro inválido: {sku}.')
        for cliente in self.clientes:
            perfil = self.perfis[cliente['perfil_compra']]
            if not 0 <= int(cliente['fase_ciclo_semanas']) < int(cliente['intervalo_compra_semanas']):
                raise ValueError('Fase do cliente inválida.')
            if not 1 <= int(perfil['skus_por_pedido_min']) <= int(perfil['skus_por_pedido_max']) <= len(self.produtos):
                raise ValueError('Quantidade de SKUs por pedido inválida.')
            for sku in self.produtos:
                if self.preferencias.get((cliente['cliente_id'], sku), 0) <= 0:
                    raise ValueError('Preferência ausente ou não positiva.')
        for sku in self.produtos:
            for mes in range(1, 13):
                if self.sazonalidade.get((sku, mes), 0) <= 0:
                    raise ValueError('Sazonalidade ausente ou não positiva.')
        if not any(r['permite_recebimento'] == 'True' for r in self.calendario.values()) or not any(r['revisao_compra'] == 'True' for r in self.calendario.values()):
            raise ValueError('Calendário sem recebimento ou revisão.')
        if any(int(r['prazo_entrega_dias_uteis']) <= 0 for r in self.fornecedores.values()):
            raise ValueError('Prazo de recebimento deve ser positivo.')

    def permitido(self, dia, campo):
        return self.calendario[(dia.weekday() + 1) % 7][campo] == 'True'

    def chegada(self, emissao, prazo):
        dia = emissao
        while prazo:
            dia += timedelta(days=1)
            if self.permitido(dia, 'permite_recebimento'):
                prazo -= 1
        return dia

    def movimento(self, lote, tipo, quantidade, motivo=None, venda=None, inspecao=None):
        if quantidade <= 0:
            raise ValueError('Movimentos exigem quantidade positiva.')
        self.sequencia_dia += 1
        if self.sequencia_dia >= 10800:
            raise ValueError('Eventos excedem a janela intradiária sintética.')
        ordem = len(self.dados['movimentos_estoque']) + 1
        horario = datetime.combine(self.dia, time(), ZoneInfo('America/Sao_Paulo')) + timedelta(hours=3 * self.fase, seconds=self.sequencia_dia)
        self.dados['movimentos_estoque'].append(dict(movimento_id=f'MOV-{ordem:07}', data_hora_movimento=horario.isoformat(), lote_id=lote['lote_id'], tipo_movimento=tipo, quantidade=quantidade, motivo_perda=motivo, venda_item_id=venda, ordem_evento=ordem, inspecao_id=inspecao))

    def criar_lote(self, sku, quantidade, compra=None):
        p = self.produtos[sku]
        validade = int(p['prazo_validade_dias'])
        regra = self.config['lotes']
        idade_min = int((Decimal(str(regra['idade_fabricacao_fracao_validade_min'])) * validade).to_integral_value(rounding=ROUND_CEILING))
        idade_max = int(Decimal(str(regra['idade_fabricacao_fracao_validade_max'])) * validade)
        if idade_min > idade_max:
            raise ValueError('Faixa de idade sem inteiro admissível para este produto.')
        idade = int(self.rng_idade.integers(idade_min, idade_max + 1))
        fabricacao = self.dia - timedelta(days=idade)
        recebimento = self.dia if compra else date.fromisoformat(regra['data_recebimento_iniciais'])
        if fabricacao > recebimento or recebimento > self.dia:
            raise ValueError('Fabricação/recebimento do lote inicial incompatível com sua idade.')
        lote = dict(lote_id=f'LOTE-{len(self.lotes)+1:04}', sku_id=sku, fornecedor_id=p['fornecedor_principal_id'], data_recebimento=recebimento, data_fabricacao=fabricacao, data_validade=fabricacao + timedelta(days=validade), quantidade_recebida=quantidade, quantidade_disponivel=quantidade, custo_unitario_lote=Decimal(p['custo_unitario_referencia']), origem_lote='COMPRA' if compra else 'INICIAL', compra_id=compra['compra_id'] if compra else None)
        self.lotes.append(lote)
        self.movimento(lote, 'ENTRADA' if compra else 'SALDO_INICIAL', quantidade)
        return lote

    def inicializar(self):
        for sku in sorted(self.produtos):
            qtd = multiplo_acima(Decimal(self.parametros[sku]['demanda_media_diaria_un']) * self.config['estoque']['cobertura_inicial_dias'], int(self.produtos[sku]['unidades_por_embalagem']))
            if qtd:
                self.criar_lote(sku, qtd)

    def vencer(self):
        for lote in self.lotes:
            if lote['data_validade'] <= self.dia and lote['quantidade_disponivel']:
                self.movimento(lote, 'PERDA', lote['quantidade_disponivel'], 'VENCIMENTO')
                lote['quantidade_disponivel'] = 0

    def receber(self):
        for compra in self.dados['compras']:
            if compra['status_compra'] == 'ABERTA' and compra['data_recebimento_prevista'] == self.dia:
                self.criar_lote(compra['sku_id'], compra['quantidade'], compra)
                compra['status_compra'] = 'RECEBIDA'
                compra['data_recebimento_efetiva'] = self.dia

    def inspecionar(self):
        if not self.permitido(self.dia, 'inspecao_avaria'):
            return
        prob = self.config['avaria']['probabilidade_por_unidade_inspecionada']
        for lote in self.lotes:
            if lote['lote_id'] in self.inspecionados:
                continue
            saldo = lote['quantidade_disponivel']
            perda = int(self.rng_avaria.binomial(saldo, prob))
            iid = f'INS-{len(self.dados["inspecoes_lotes"])+1:07}'
            self.dados['inspecoes_lotes'].append(dict(inspecao_id=iid, lote_id=lote['lote_id'], data_inspecao=self.dia, saldo_inspecionado=saldo, quantidade_avariada=perda, probabilidade_avaria=prob))
            self.inspecionados.add(lote['lote_id'])
            if perda:
                lote['quantidade_disponivel'] -= perda
                self.movimento(lote, 'PERDA', perda, 'AVARIA', inspecao=iid)

    def revisar_compras(self):
        if not self.permitido(self.dia, 'revisao_compra'):
            return
        proxima = self.dia + timedelta(days=1)
        while not self.permitido(proxima, 'revisao_compra'):
            proxima += timedelta(days=1)
        for sku in sorted(self.produtos):
            p = self.produtos[sku]
            prazo = int(self.fornecedores[p['fornecedor_principal_id']]['prazo_entrega_dias_uteis'])
            chegada = self.chegada(self.dia, prazo)
            horizonte = self.chegada(proxima, prazo)
            dias = (horizonte - self.dia).days + self.config['reposicao']['seguranca_dias_corridos']
            alvo = Decimal(self.parametros[sku]['demanda_media_diaria_un']) * dias
            posicao = sum(l['quantidade_disponivel'] for l in self.lotes if l['sku_id'] == sku and l['data_validade'] > chegada)
            posicao += sum(c['quantidade'] for c in self.dados['compras'] if c['sku_id'] == sku and c['status_compra'] == 'ABERTA' and c['data_recebimento_prevista'] <= horizonte)
            qtd = multiplo_acima(max(Decimal(0), alvo - posicao), int(p['unidades_por_embalagem']))
            if qtd:
                self.dados['compras'].append(dict(compra_id=f'COM-{len(self.dados["compras"])+1:07}', sku_id=sku, fornecedor_id=p['fornecedor_principal_id'], data_emissao=self.dia, data_recebimento_prevista=chegada, data_recebimento_efetiva=None, quantidade=qtd, custo_unitario=Decimal(p['custo_unitario_referencia']), status_compra='ABERTA'))

    def atender(self, cliente_id, solicitacoes, ordem):
        pid = f'PED-{len(self.dados["pedidos"])+1:06}'
        desistiu = self.rng_desistencia.random() < self.config['pedidos']['probabilidade_desistencia']
        pedido = dict(pedido_id=pid, cliente_id=cliente_id, data_pedido=self.dia, status_pedido=None, motivo_cancelamento=None, data_expedicao=None, data_prometida_original=None, data_entrega_efetiva=None, ordem_processamento_dia=ordem)
        total = 0
        for sku, qtd in solicitacoes.items():
            item = dict(item_pedido_id=f'ITP-{len(self.dados["itens_pedido"])+1:07}', pedido_id=pid, sku_id=sku, quantidade_solicitada=qtd, quantidade_atendida=0, quantidade_nao_atendida=qtd)
            if not desistiu:
                candidatos = sorted((l for l in self.lotes if l['sku_id'] == sku and l['data_recebimento'] <= self.dia < l['data_validade']), key=lambda l: (l['data_validade'], l['data_recebimento'], l['lote_id']))
                for lote in candidatos:
                    venda = min(item['quantidade_nao_atendida'], lote['quantidade_disponivel'])
                    if not venda:
                        continue
                    vid = f'VEN-{len(self.dados["itens_venda"])+1:07}'
                    self.dados['itens_venda'].append(dict(venda_item_id=vid, item_pedido_id=item['item_pedido_id'], lote_id=lote['lote_id'], data_venda=self.dia, quantidade=venda, preco_unitario_praticado=Decimal(self.produtos[sku]['preco_venda_referencia'])))
                    lote['quantidade_disponivel'] -= venda
                    item['quantidade_atendida'] += venda
                    item['quantidade_nao_atendida'] -= venda
                    self.movimento(lote, 'VENDA', venda, venda=vid)
            self.dados['itens_pedido'].append(item)
            total += item['quantidade_atendida']
        if desistiu or total == 0:
            pedido['status_pedido'] = 'CANCELADO'
            pedido['motivo_cancelamento'] = 'DESISTENCIA_CLIENTE' if desistiu else 'SEM_ESTOQUE'
        else:
            pedido['status_pedido'] = 'ATENDIDO_TOTAL' if total == sum(solicitacoes.values()) else 'ATENDIDO_PARCIAL'
            pedido['data_expedicao'] = self.dia
        self.dados['pedidos'].append(pedido)

    def gerar_pedidos(self):
        if not self.permitido(self.dia, 'permite_pedido'):
            return
        semana = (self.dia - self.ancora).days // 7
        ordem = 0
        nomes = ['domingo', 'segunda-feira', 'terca-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sabado']
        skus = sorted(self.produtos)
        for cliente in self.clientes:
            if cliente['ativo'] != 'True' or cliente['dia_semana_pedido'] != nomes[(self.dia.weekday() + 1) % 7] or semana % int(cliente['intervalo_compra_semanas']) != int(cliente['fase_ciclo_semanas']):
                continue
            perfil = self.perfis[cliente['perfil_compra']]
            k = int(self.rng_pedidos.integers(int(perfil['skus_por_pedido_min']), int(perfil['skus_por_pedido_max']) + 1))
            disponiveis = skus.copy()
            pedidos = {}
            for _ in range(k):
                pesos = np.array([float(self.preferencias[cliente['cliente_id'], s]) * int(self.parametros[s]['peso_popularidade']) for s in disponiveis])
                escolhido = int(self.rng_pedidos.choice(len(disponiveis), p=pesos / pesos.sum()))
                sku = disponiveis.pop(escolhido)
                qtd = int(self.rng_pedidos.integers(int(perfil['quantidade_min_un']), int(perfil['quantidade_max_un']) + 1))
                ajustada = int((Decimal(qtd) * self.sazonalidade[sku, self.dia.month]).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
                if ajustada:
                    pedidos[sku] = ajustada
            if pedidos:
                ordem += 1
                self.atender(cliente['cliente_id'], pedidos, ordem)

    def executar(self):
        if self.executado or self.lotes or any(self.dados.values()):
            raise ValueError('Use uma nova instância para cada execução.')
        self.executado = True
        self.inicializar()
        while self.dia <= self.fim:
            abertura = {l['lote_id']: l['quantidade_disponivel'] for l in self.lotes}
            primeiro = len(self.dados['movimentos_estoque'])
            for fase, funcao in enumerate([self.vencer, self.receber, self.inspecionar, self.revisar_compras, self.gerar_pedidos], 1):
                self.fase = fase
                self.sequencia_dia = 0
                funcao()
            fluxos = defaultdict(Counter)
            for m in self.dados['movimentos_estoque'][primeiro:]:
                chave = m['motivo_perda'] if m['tipo_movimento'] == 'PERDA' else m['tipo_movimento']
                fluxos[m['lote_id']][chave] += m['quantidade']
            for lote in self.lotes:
                lid = lote['lote_id']
                f = fluxos[lid]
                self.dados['estoques_diarios'].append(dict(data_referencia=self.dia, lote_id=lid, saldo_abertura=abertura.get(lid, 0), entradas=f['ENTRADA'], vendas=f['VENDA'], perdas_avaria=f['AVARIA'], perdas_vencimento=f['VENCIMENTO'], saldo_fechamento=lote['quantidade_disponivel']))
            self.dia += timedelta(days=1)
        validar_resultado(self)
        return self.dados



def validar_resultado(sim):
    """Confere o razão e seus vínculos; falha em vez de corrigir registros."""
    def exigir(condicao, mensagem):
        if not condicao:
            raise ValueError(mensagem)

    d = sim.dados
    for nome, colunas in TABELAS.items():
        if nome == 'estoques_diarios':
            chaves = [(r['data_referencia'], r['lote_id']) for r in d[nome]]
        else:
            chave = colunas.split()[0]
            chaves = [r[chave] for r in d[nome]]
        exigir(len(chaves) == len(set(chaves)), f'Chave duplicada: {nome}.')
    lotes = {r['lote_id']: r for r in sim.lotes}
    pedidos = {r['pedido_id']: r for r in d['pedidos']}
    itens = {r['item_pedido_id']: r for r in d['itens_pedido']}
    vendas = {r['venda_item_id']: r for r in d['itens_venda']}
    compras = {r['compra_id']: r for r in d['compras']}
    inspecoes = {r['inspecao_id']: r for r in d['inspecoes_lotes']}
    saldo = Counter()
    movimentos_venda = Counter()
    perdas_inspecao = Counter()
    anterior = ''
    for ordem, m in enumerate(d['movimentos_estoque'], 1):
        exigir(m['lote_id'] in lotes and m['quantidade'] > 0, 'Movimento inválido.')
        exigir(m['ordem_evento'] == ordem and m['data_hora_movimento'] >= anterior, 'Cronologia inválida.')
        anterior = m['data_hora_movimento']
        exigir(m['tipo_movimento'] in ['SALDO_INICIAL', 'ENTRADA', 'VENDA', 'PERDA'], 'Tipo de movimento inválido.')
        exigir((m['tipo_movimento'] == 'PERDA') == (m['motivo_perda'] in ['AVARIA', 'VENCIMENTO']), 'Motivo de perda inválido.')
        sinal = 1 if m['tipo_movimento'] in ['ENTRADA', 'SALDO_INICIAL'] else -1
        saldo[m['lote_id']] += sinal * m['quantidade']
        exigir(saldo[m['lote_id']] >= 0, 'Saldo negativo no razão.')
        if m['tipo_movimento'] == 'VENDA':
            exigir(m['venda_item_id'] in vendas, 'Movimento sem venda.')
            v = vendas[m['venda_item_id']]
            exigir(v['lote_id'] == m['lote_id'] and v['data_venda'].isoformat() == m['data_hora_movimento'][:10], 'Movimento diverge da venda.')
            movimentos_venda[v['venda_item_id']] += m['quantidade']
        if m['motivo_perda'] == 'AVARIA':
            exigir(m['inspecao_id'] in inspecoes, 'Perda sem inspeção.')
            perdas_inspecao[m['inspecao_id']] += m['quantidade']
    for lid, lote in lotes.items():
        exigir(saldo[lid] == lote['quantidade_disponivel'], 'Saldo final não concilia.')
        entradas = [m for m in d['movimentos_estoque'] if m['lote_id'] == lid and m['tipo_movimento'] in ['ENTRADA', 'SALDO_INICIAL']]
        exigir(len(entradas) == 1 and entradas[0]['quantidade'] == lote['quantidade_recebida'], 'Origem do lote não concilia.')
        exigir(entradas[0]['tipo_movimento'] == ('ENTRADA' if lote['origem_lote'] == 'COMPRA' else 'SALDO_INICIAL'), 'Origem do lote incompatível com entrada.')
        exigir(lote['data_fabricacao'] <= lote['data_recebimento'] < lote['data_validade'], 'Datas de lote inválidas.')
        if lote['origem_lote'] == 'COMPRA':
            exigir(lote['compra_id'] in compras, 'Lote sem compra.')
    por_item = Counter()
    for v in vendas.values():
        exigir(v['item_pedido_id'] in itens and v['lote_id'] in lotes, 'Venda sem vínculo.')
        l = lotes[v['lote_id']]
        exigir(l['data_recebimento'] <= v['data_venda'] < l['data_validade'], 'Venda fora da validade ou antes do recebimento.')
        exigir(l['sku_id'] == itens[v['item_pedido_id']]['sku_id'] and movimentos_venda[v['venda_item_id']] == v['quantidade'], 'Venda não concilia.')
        por_item[v['item_pedido_id']] += v['quantidade']
    por_pedido = defaultdict(list)
    for item in itens.values():
        exigir(item['sku_id'] in sim.produtos and item['quantidade_solicitada'] > 0 and item['quantidade_atendida'] >= 0 and item['quantidade_nao_atendida'] >= 0, 'Quantidade de item inválida.')
        exigir(item['pedido_id'] in pedidos and item['quantidade_solicitada'] == item['quantidade_atendida'] + item['quantidade_nao_atendida'], 'Item não concilia.')
        exigir(por_item[item['item_pedido_id']] == item['quantidade_atendida'], 'Atendimento diverge das vendas.')
        por_pedido[item['pedido_id']].append(item)
    for pid, pedido in pedidos.items():
        exigir(pedido['cliente_id'] in {c['cliente_id'] for c in sim.clientes}, 'Cliente do pedido não cadastrado.')
        linhas = por_pedido[pid]
        exigir(bool(linhas), 'Pedido sem itens.')
        atendido = sum(i['quantidade_atendida'] for i in linhas)
        solicitado = sum(i['quantidade_solicitada'] for i in linhas)
        if pedido['status_pedido'] == 'CANCELADO':
            exigir(atendido == 0 and not pedido['data_expedicao'] and not pedido['data_entrega_efetiva'], 'Cancelamento com venda ou entrega.')
        else:
            esperado = 'ATENDIDO_TOTAL' if atendido == solicitado else 'ATENDIDO_PARCIAL'
            exigir(atendido > 0 and pedido['status_pedido'] == esperado, 'Status incorreto.')
    exigir(len(sim.inspecionados) == len(inspecoes), 'Inspeção repetida.')
    exigir(len({i['lote_id'] for i in inspecoes.values()}) == len(inspecoes), 'Lote inspecionado duas vezes.')
    for i in inspecoes.values():
        exigir(i['lote_id'] in lotes and 0 <= i['quantidade_avariada'] <= i['saldo_inspecionado'] and perdas_inspecao[i['inspecao_id']] == i['quantidade_avariada'], 'Inspeção não concilia.')
    diario = defaultdict(Counter)
    for m in d['movimentos_estoque']:
        if m['tipo_movimento'] != 'SALDO_INICIAL':
            chave = m['motivo_perda'] if m['tipo_movimento'] == 'PERDA' else m['tipo_movimento']
            diario[(m['data_hora_movimento'][:10], m['lote_id'])][chave] += m['quantidade']
    anteriores = {}
    for r in d['estoques_diarios']:
        lid = r['lote_id']
        fluxo = diario[(r['data_referencia'].isoformat(), lid)]
        exigir((r['entradas'], r['vendas'], r['perdas_avaria'], r['perdas_vencimento']) == (fluxo['ENTRADA'], fluxo['VENDA'], fluxo['AVARIA'], fluxo['VENCIMENTO']), 'Fluxo diário diverge dos movimentos.')
        exigir(r['saldo_fechamento'] == r['saldo_abertura'] + r['entradas'] - r['vendas'] - r['perdas_avaria'] - r['perdas_vencimento'], 'Fechamento diário não concilia.')
        if lid in anteriores:
            exigir(r['saldo_abertura'] == anteriores[lid], 'Abertura diária divergente.')
        anteriores[lid] = r['saldo_fechamento']
    for c in compras.values():
        vinculados = [l for l in sim.lotes if l['compra_id'] == c['compra_id']]
        if c['status_compra'] == 'ABERTA':
            exigir(not vinculados and c['data_recebimento_efetiva'] is None, 'Compra aberta contabilizada como recebida.')
        else:
            exigir(c['data_recebimento_efetiva'] == c['data_recebimento_prevista'] and sim.permitido(c['data_recebimento_efetiva'], 'permite_recebimento'), 'Recebimento fora do calendário previsto.')
            exigir(len(vinculados) == 1 and vinculados[0]['sku_id'] == c['sku_id'] and vinculados[0]['quantidade_recebida'] == c['quantidade'] and vinculados[0]['data_recebimento'] == c['data_recebimento_efetiva'], 'Recebimento não concilia.')


def exportar(sim, destino, pasta_configuracoes):
    validar_resultado(sim)
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=False)
    for nome, campos in TABELAS.items():
        with (destino / f'{nome}.csv').open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=campos.split())
            writer.writeheader()
            writer.writerows(sim.dados[nome])
    pasta = Path(pasta_configuracoes)
    fontes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(pasta.iterdir()) if p.is_file()}
    configuracoes = destino / 'configuracoes'
    configuracoes.mkdir()
    for nome in fontes:
        (configuracoes / nome).write_bytes((pasta / nome).read_bytes())
    manifesto = dict(versao_gerador=VERSAO, instante_execucao=datetime.now(ZoneInfo('America/Sao_Paulo')).isoformat(), configuracao_efetiva=sim.config, semente=sim.config['aleatoriedade']['semente'], python=platform.python_version(), numpy=np.__version__, entradas_sha256=fontes, codigo_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), contagens={n: len(v) for n, v in sim.dados.items()}, validacao='aprovada', saidas_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(destino.glob('*.csv'))})
    (destino / 'manifesto.json').write_text(json.dumps(manifesto, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--configuracoes', type=Path, default=Path(__file__).resolve().parents[1] / 'configuracoes')
    parser.add_argument('--saida', type=Path, required=True)
    parser.add_argument('--executar', action='store_true', help='Habilita esta chamada explicitamente, sem modificar execucao.json.')
    args = parser.parse_args()
    config, tabelas = carregar_configuracoes(args.configuracoes)
    if not args.executar:
        parser.error('Execução desabilitada. Forneça --executar somente para uma execução autorizada.')
    if args.saida.exists():
        parser.error('A saída já existe; execuções preservadas não são sobrescritas.')
    sim = Simulador(config, tabelas)
    sim.executar()
    exportar(sim, args.saida, args.configuracoes)
    print(json.dumps({n: len(v) for n, v in sim.dados.items()}, ensure_ascii=False))


if __name__ == '__main__':
    main()
