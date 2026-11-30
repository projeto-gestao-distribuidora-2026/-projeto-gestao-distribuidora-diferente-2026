"""Figuras para a análise semestral da Distribuidora Diferente."""

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

TINTA = "#172B40"
AZUL = "#235E91"
VERDE = "#16786E"
LARANJA = "#A34D1A"
CINZA = "#65778A"
GRADE = "#DAE4EC"
MESES = ["Out", "Nov", "Dez", "Jan", "Fev", "Mar"]
FONTE = "Fonte: Distribuidora Diferente · semestre sintético · dados tratados (ETL)"


def preparar(ax, eixo="y"):
    ax.set_axisbelow(True)
    ax.grid(axis=eixo, color=GRADE, linewidth=0.8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRADE)
    ax.tick_params(length=0, pad=6)


def salvar(fig, pasta, nome, titulo, subtitulo):
    fig.text(0.13, 0.99, titulo, va="top", fontweight="bold", size=16, color=TINTA)
    fig.text(0.13, 0.929, subtitulo, va="top", size=10, color=CINZA)
    fig.text(0.13, 0.025, FONTE, size=8, color=CINZA)
    fig.savefig(pasta / nome, dpi=170, facecolor="white", metadata={"Software": "DiferenteOps"})
    plt.close(fig)


def atendimento(t, pasta):
    dados = t["kpis-oficiais"].iloc[:-1]
    fig, (ax, baixo) = plt.subplots(2, 1, figsize=(9.0, 5.9), sharex=True, height_ratios=[1.25, 1])
    fig.subplots_adjust(top=.83, bottom=.13, left=.13, right=.94, hspace=.35)
    preparar(ax)
    preparar(baixo)
    x = np.arange(len(dados))
    ax.plot(x, dados["atendimento_pct"], color=AZUL, marker="o", linewidth=2.3)
    ax.set(ylim=(94, 100.7), ylabel="Atendimento")
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    for i, v in enumerate(dados["atendimento_pct"]):
        ax.text(i, v + .36, f"{v:.2f}%".replace(".", ","), color=TINTA, ha="center", size=9)
    cores = [LARANJA if p == "2025-12" else AZUL for p in dados["periodo"]]
    baixo.bar(x, dados["faltantes"], color=cores, width=.5)
    baixo.set(ylim=(0, 96), ylabel="Faltantes (un.)", xticks=x, xticklabels=MESES)
    for i, v in enumerate(dados["faltantes"]):
        baixo.text(i, v + 3, f"{v}", ha="center", size=9, color=TINTA)
    salvar(fig, pasta, "01-atendimento-mensal.png", "Dezembro teve o menor atendimento",
           "Unidades atendidas sobre a demanda elegível e unidades faltantes por mês")


def pareto(t, pasta):
    dados = t["sku-atendimento-cobertura"]
    fig, ax = plt.subplots(figsize=(10.6, 5.8))
    fig.subplots_adjust(top=.81, bottom=.23, left=.13, right=.87)
    preparar(ax)
    x = np.arange(len(dados))
    ax.bar(x, dados["quantidade_nao_atendida"], color=AZUL, width=.61)
    ax.set(ylabel="Unidades faltantes", ylim=(0, 39), xticks=x,
           xticklabels=dados["sku_id"])
    plt.setp(ax.get_xticklabels(), rotation=47, ha="right", size=8)
    for i, v in enumerate(dados["quantidade_nao_atendida"]):
        if v:
            ax.text(i, v + 0.7, f"{v}", ha="center", size=8, color=AZUL)
    direita = ax.twinx()
    direita.plot(x, dados["faltas_acumuladas_pct"], color=LARANJA, marker="o", ms=3, lw=1.8)
    direita.set(ylim=(0, 108), ylabel="Participação acumulada")
    direita.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    direita.spines[["top", "right", "left", "bottom"]].set_visible(False)
    direita.tick_params(length=0, pad=6, colors=LARANJA)
    direita.yaxis.label.set_color(LARANJA)
    salvar(fig, pasta, "02-pareto-faltas-sku.png", "As faltas se espalharam pelo catálogo",
           "Pareto das 274 unidades faltantes · barras em unidades e linha de participação acumulada")


def cafe(t, pasta):
    d = t["caso-cafe"]
    fig, ax = plt.subplots(figsize=(10.3, 5.6))
    fig.subplots_adjust(top=.78, bottom=.16, left=.13, right=.96)
    preparar(ax)
    ax.plot(d["data"], d["saldo_antes_pedidos"], color=AZUL, marker="o", ms=4.5, label="Estoque antes dos pedidos")
    ax.bar(d["data"], d["quantidade_solicitada"], color="#A7BDD1", width=.54, label="Demanda elegível")
    entradas = d.loc[d["entradas"].gt(0)]
    ax.scatter(entradas["data"], entradas["entradas"], marker="D", s=65, color=VERDE, zorder=5, label="Recebimento")
    faltas = d.loc[d["quantidade_nao_atendida"].gt(0)]
    ax.scatter(faltas["data"], faltas["quantidade_solicitada"], s=53, color=LARANJA, zorder=6, label="Dia com falta")
    for r in faltas.itertuples():
        ax.annotate(f"Faltaram {r.quantidade_nao_atendida}", (r.data, r.quantidade_solicitada),
                    xytext=(0, 11), textcoords="offset points", ha="center", color=LARANJA, size=9)
    ax.set(ylabel="Unidades de café", ylim=(0, 72))
    ax.set_xticks(d["data"])
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.015), frameon=False, ncol=4, fontsize=9, columnspacing=1.4)
    salvar(fig, pasta, "03-cafe-dezembro.png", "O café esgotou antes da próxima chegada",
           "Entre 30 e 31 de dezembro faltaram 26 unidades · a próxima entrada ocorreu em 1º de janeiro")


def validade(t, pasta):
    d = t["lotes-com-validade-no-semestre"]
    fig, ax = plt.subplots(figsize=(9.9, 5.1))
    fig.subplots_adjust(top=.79, bottom=.17, left=.28, right=.95)
    preparar(ax, "x")
    for i, r in enumerate(d.itertuples()):
        ax.plot([r.ultimo_fechamento_positivo, r.data_validade], [i, i], color=GRADE, lw=2.2)
        ax.scatter(r.ultimo_fechamento_positivo, i, color=VERDE, s=49, zorder=3)
        ax.scatter(r.data_validade, i, color=LARANJA, marker="D", s=44, zorder=3)
    gen = ["Aveia" if s == "ORG-CER-001" else "Granola" for s in d["sku_id"]]
    ax.set_yticks(range(len(d)), [f"{grupo} · {lid}" for grupo, lid in zip(gen, d["lote_id"])])
    ax.invert_yaxis()
    ax.set_xlim(pd.Timestamp("2025-10-01"), pd.Timestamp("2026-04-03"))
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%Y"))
    ax.legend(handles=[
        Line2D([], [], marker="o", color=VERDE, linestyle="None", label="Último fechamento com saldo"),
        Line2D([], [], marker="D", color=LARANJA, linestyle="None", label="Data de validade"),
    ], loc="lower left", bbox_to_anchor=(0, 1.015), ncol=2, fontsize=9, frameon=False)
    salvar(fig, pasta, "04-validade-aveia-granola.png", "O saldo zerou meses antes da validade",
           "Seis lotes com validade no semestre · as 276 unidades foram vendidas em outubro")


def distribuicao(t, resumo, pasta):
    d = t["sku-semana"].loc[lambda d: d["dias_observados"].eq(7)].dropna(
        subset=["cobertura_inicio_dias", "ruptura_pct"]
    )
    cobertura = t["estoque-e-demanda-diarios"]["cobertura_fechamento_dias"].dropna()
    fig, (ax, direita) = plt.subplots(1, 2, figsize=(11.1, 5.5))
    fig.subplots_adjust(top=.80, bottom=.17, left=.13, right=.96, wspace=.3)
    preparar(ax)
    ax.hist(cobertura, bins=np.arange(0, 31, 2), color=AZUL, edgecolor="white")
    mediana = cobertura.median()
    ax.axvline(mediana, color=LARANJA, linewidth=2)
    ax.text(.94, .95, f"Mediana {mediana:.1f} dias".replace(".", ","), ha="right", va="top",
            transform=ax.transAxes, color=LARANJA, size=9)
    ax.set(xlabel="Cobertura no fechamento (dias)", ylabel="Observações SKU-dia", title="Distribuição diária")
    preparar(direita)
    cores = np.where(d["ruptura_pct"].eq(0), "#8FABC4", LARANJA)
    direita.scatter(d["cobertura_inicio_dias"], d["ruptura_pct"], c=cores, s=16, alpha=.62, linewidths=0)
    direita.set(xlabel="Cobertura no início da semana (dias)", ylabel="Unidades faltantes / solicitadas",
                title="Cobertura e ruptura por SKU-semana")
    direita.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    a = resumo["associacao"]
    coef = f"{a['spearman_rho']:.2f}".replace(".", ",")
    direita.text(.96, .96, f"ρ = {coef}  ·  n = {a['n']}", ha="right", va="top",
                 transform=direita.transAxes, color=TINTA, size=9)
    salvar(fig, pasta, "05-cobertura-e-rupturas.png", "Menor cobertura coincidiu com mais faltas",
           "A associação é exploratória e descreve o semestre simulado")


def gerar_graficos(tabelas, resumo, destino):
    pasta = Path(destino)
    pasta.mkdir(parents=True, exist_ok=True)
    with plt.rc_context({
        "font.family": "DejaVu Sans", "font.size": 10, "text.color": TINTA,
        "axes.labelcolor": TINTA, "xtick.color": TINTA, "ytick.color": TINTA,
        "axes.titleweight": "bold", "axes.titlepad": 10,
    }):
        atendimento(tabelas, pasta)
        pareto(tabelas, pasta)
        cafe(tabelas, pasta)
        validade(tabelas, pasta)
        distribuicao(tabelas, resumo, pasta)
    return sorted(pasta.glob("*.png"))
