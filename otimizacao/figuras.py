from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def gerar_figuras(pasta):
    pasta = Path(pasta)
    figuras = pasta / "figuras"
    figuras.mkdir(exist_ok=True)
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "pdf.fonttype": 42,
        }
    )
    cenarios = ["ociosa", "limite", "gargalo"]

    def salvar(fig, nome):
        fig.tight_layout()
        for extensao in ["pdf", "svg"]:
            fig.savefig(figuras / f"{nome}.{extensao}", bbox_inches="tight")
        plt.close(fig)

    fig, eixos = plt.subplots(1, 3, figsize=(10, 2.8))
    for ax, cenario in zip(eixos, cenarios, strict=True):
        for metodo, cor in [("gradiente", "#386e85"), ("annealing", "#a56535")]:
            d = pd.read_csv(pasta / f"convergencia-{cenario}-{metodo}.csv")
            ax.plot(d.iteracao, d.melhor_viavel_brl, label=metodo, color=cor)
        ax.set(
            title=cenario,
            xlabel="Iterações ou tentativas",
            ylabel="Melhor contribuição viável (BRL)",
        )
    eixos[0].legend(fontsize=8)
    salvar(fig, "convergencia")
    dados = pd.read_csv(pasta / "resultados.csv")
    fig, eixos = plt.subplots(1, 3, figsize=(10, 2.8))
    metodos = ["markup", "markup_viavel", "individual", "gradiente", "annealing"]
    for ax, cenario in zip(eixos, cenarios, strict=True):
        d = dados[dados.cenario == cenario]
        medias, desvios, cores = [], [], []
        for m in metodos:
            s = d[d.metodo == m]
            medias.append(s.contribuicao_esperada_brl.mean())
            desvios.append(s.contribuicao_esperada_brl.std())
            cores.append("#a55c42" if not s.viavel.all() else "#477c7b")
        barras = ax.bar(
            np.arange(len(metodos)), medias, yerr=desvios, color=cores, capsize=2
        )
        for barra, m in zip(barras, metodos, strict=True):
            if not d[d.metodo == m].viavel.all():
                barra.set_hatch("///")
                barra.set_edgecolor("#4f332b")
                barra.set_linewidth(0.7)
        ax.set(
            title=cenario,
            ylabel="Contribuição esperada (BRL)",
            xticks=np.arange(len(metodos)),
            xticklabels=["Markup", "M. viável", "Individual", "Gradiente", "SA"],
        )
        ax.tick_params(axis="x", labelrotation=45)
    fig.text(
        0.5,
        -0.03,
        "Hachura: estratégia com violações em pelo menos uma carteira. Barras de erro: desvio padrão entre carteiras.",
        ha="center",
        fontsize=8,
    )
    salvar(fig, "contribuicao")
    fig, ax = plt.subplots(figsize=(5.3, 2.8))
    for metodo, deslocamento, cor in [
        ("gradiente", -0.18, "#386e85"),
        ("annealing", 0.18, "#a56535"),
    ]:
        grupos = [
            dados[(dados.cenario == c) & (dados.metodo == metodo)].tempo_s
            for c in cenarios
        ]
        ax.bar(
            np.arange(3) + deslocamento,
            [g.mean() for g in grupos],
            width=0.36,
            yerr=[g.std() for g in grupos],
            label=metodo,
            color=cor,
            capsize=3,
        )
    ax.set(xticks=np.arange(3), xticklabels=cenarios, ylabel="Tempo do algoritmo (s)")
    ax.legend()
    salvar(fig, "tempo")
    recursos = pd.read_csv(pasta / "recursos.csv")
    fig, eixos = plt.subplots(1, 3, figsize=(10, 2.8), sharey=True)
    maquinas = sorted(recursos.maquina_id.unique())
    for ax, cenario in zip(eixos, cenarios, strict=True):
        for metodo, estilo in [
            ("markup", ":"),
            ("gradiente", "-"),
            ("annealing", "--"),
        ]:
            s = (
                recursos[(recursos.cenario == cenario) & (recursos.metodo == metodo)]
                .groupby("maquina_id")
                .utilizacao_residual.mean()
                .reindex(maquinas)
            )
            ax.plot(maquinas, s, estilo, marker=".", label=metodo)
        ax.axhline(1, color="#555555", linewidth=0.8)
        ax.set(title=cenario, ylabel="Utilização residual esperada")
        ax.tick_params(axis="x", labelrotation=45)
    eixos[0].legend(fontsize=8)
    salvar(fig, "utilizacao")
