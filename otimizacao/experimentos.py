import json
import platform
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from otimizacao.algoritmos import (
    busca_grade,
    gradiente_penalidades,
    otimizar_individual,
    referencia_markup,
    referencia_slsqp,
    reparar_para_teto,
    resultado,
    simulated_annealing,
)
from otimizacao.carteiras import gerar_carteira
from otimizacao.integracao import identificador, serializar
from otimizacao.modelagem import Problema


def simular_sobrecarga(problema, precos, uniformes):
    prob = problema.probabilidades(np.asarray(precos))
    carga = (uniformes < prob) @ problema.A.T
    excesso = np.maximum(carga - problema.B, 0)
    return {
        "sobrecarga_frequencia": float(np.mean(np.any(excesso > 1e-10, axis=1))),
        "sobrecarga_por_recurso": np.mean(excesso > 1e-10, axis=0).tolist(),
        "excesso_medio_h": float(np.mean(excesso.sum(axis=1))),
    }


def comparar(problema, semente, incluir_referencia=True):
    inicio = perf_counter()
    tradicional = referencia_markup(problema)
    diagnostico = problema.diagnosticar()
    if diagnostico:
        return {"status": "inviavel", "diagnostico": diagnostico, "estrategias": []}
    inicial = reparar_para_teto(problema, tradicional)
    resultados = [
        resultado(
            problema,
            "markup",
            tradicional,
            perf_counter(),
            status="politica_cpv_mais_35_porcento",
        ),
        resultado(
            problema,
            "markup_viavel",
            inicial,
            perf_counter(),
            status="markup_com_reparo_explicito_ate_teto",
        ),
        otimizar_individual(problema),
        gradiente_penalidades(problema, inicial),
        simulated_annealing(problema, semente, inicial),
    ]
    if incluir_referencia:
        resultados.append(referencia_slsqp(problema))
    rng = np.random.default_rng(np.random.SeedSequence([semente, 3]))
    uniformes = rng.random((problema.config["simulacoes_aceite"], len(problema.q)))
    for r in resultados:
        r.update(simular_sobrecarga(problema, r["precos"], uniformes))
    return {
        "status": "concluido",
        "carteira": problema.carteira.model_dump(),
        "estrategias": resultados,
        "tempo_total_s": perf_counter() - inicio,
    }


def executar(snapshot, preditor, config, saida, repeticoes=None):
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    repeticoes = config["repeticoes"] if repeticoes is None else repeticoes
    linhas, recursos, carteiras, falhas, demonstracoes = [], [], [], [], {}
    for cenario in config["cenarios"]:
        for repeticao in range(repeticoes):
            semente = config["semente"] + repeticao
            carteira = gerar_carteira(snapshot, preditor, config, cenario, semente)
            carteiras.append(carteira)
            p = Problema(carteira, snapshot, preditor, config)
            inicio = perf_counter()
            try:
                comparacao = comparar(p, semente)
            except Exception as erro:
                falhas.append(
                    {"cenario": cenario, "repeticao": repeticao, "erro": str(erro)}
                )
                continue
            if comparacao["status"] != "concluido":
                falhas.append(
                    {"cenario": cenario, "repeticao": repeticao, **comparacao}
                )
                continue
            if repeticao == 0:
                demonstracoes[cenario] = comparacao
                for r in comparacao["estrategias"]:
                    if r.get("historico"):
                        pd.DataFrame(r["historico"]).to_csv(
                            saida / f"convergencia-{cenario}-{r['metodo']}.csv",
                            index=False,
                        )
            for r in comparacao["estrategias"]:
                linha = {
                    "cenario": cenario,
                    "repeticao": repeticao,
                    "semente": semente,
                    "carteira_id": carteira["carteira_id"],
                    "carteira_sha256": identificador(carteira),
                    "metodo": r["metodo"],
                }
                linha.update(
                    {
                        k: v
                        for k, v in r.items()
                        if isinstance(v, (str, int, float, bool))
                    }
                )
                linha["gap_slsqp_brl"] = (
                    next(
                        x["contribuicao_esperada_brl"]
                        for x in comparacao["estrategias"]
                        if x["metodo"] == "slsqp"
                    )
                    - r["contribuicao_esperada_brl"]
                )
                linhas.append(linha)
                for j, recurso in enumerate(p.capacidades):
                    recursos.append(
                        {
                            "cenario": cenario,
                            "repeticao": repeticao,
                            "metodo": r["metodo"],
                            "maquina_id": recurso.maquina_id,
                            "unidade_fabril_id": recurso.unidade_fabril_id,
                            "carga_h": r["carga_h"][j],
                            "residual_h": float(p.B[j]),
                            "utilizacao_residual": r["utilizacao_residual"][j],
                            "utilizacao_efetiva": (
                                recurso.carga_regular_h + r["carga_h"][j]
                            )
                            / recurso.capacidade_efetiva_h,
                            "sobrecarga_frequencia": r["sobrecarga_por_recurso"][j],
                        }
                    )
            print(
                f"{cenario}: repetição {repeticao + 1}/{repeticoes} em {perf_counter() - inicio:.3f} s",
                flush=True,
            )
    resultados = pd.DataFrame(linhas)
    if resultados.empty:
        raise RuntimeError(f"Nenhum experimento concluído: {falhas}")
    resultados.to_csv(saida / "resultados.csv", index=False)
    pd.DataFrame(recursos).to_csv(saida / "recursos.csv", index=False)
    medidas = [
        "contribuicao_esperada_brl",
        "faturamento_esperado_brl",
        "probabilidade_media",
        "tempo_s",
        "violacao_maxima_h",
        "sobrecarga_frequencia",
        "gap_slsqp_brl",
    ]
    resumo = resultados.groupby(["cenario", "metodo"])[medidas].agg(
        ["mean", "std", "min", "max"]
    )
    resumo.columns = ["_".join(c) for c in resumo.columns]
    resumo = resumo.reset_index()
    contagens = (
        resultados.groupby(["cenario", "metodo"])
        .agg(execucoes=("viavel", "size"), viaveis=("viavel", "sum"))
        .reset_index()
    )
    resumo = resumo.merge(contagens, on=["cenario", "metodo"])
    resumo.to_csv(saida / "resumo.csv", index=False)
    matriz = resumo[
        [
            "cenario",
            "metodo",
            "execucoes",
            "viaveis",
            "contribuicao_esperada_brl_mean",
            "contribuicao_esperada_brl_std",
            "tempo_s_mean",
            "sobrecarga_frequencia_mean",
        ]
    ]
    matriz = matriz.rename(
        columns={
            "cenario": "Cenário",
            "metodo": "Método",
            "execucoes": "Execuções",
            "viaveis": "Viáveis",
            "contribuicao_esperada_brl_mean": "Contribuição (BRL)",
            "contribuicao_esperada_brl_std": "Desvio (BRL)",
            "tempo_s_mean": "Tempo (s)",
            "sobrecarga_frequencia_mean": "Sobrecarga",
        }
    )
    matriz.to_latex(
        saida / "resultados.tex",
        index=False,
        float_format="%.4f",
        escape=True,
        caption="Comparação em carteiras sintéticas pareadas. Valores inviáveis são identificados na coluna de viabilidade.",
        label="tab:resultados-os",
    )
    (saida / "carteiras.json").write_bytes(serializar(carteiras))
    (saida / "demonstracoes.json").write_bytes(serializar(demonstracoes))
    pequena = dict(carteiras[-1])
    pequena["cotacoes"] = pequena["cotacoes"][:2]
    for c in pequena["cotacoes"]:
        c["quantidade"] = round(c["quantidade"] * 1.5)
    p = Problema(pequena, snapshot, preditor, config)
    verificacao = [
        gradiente_penalidades(p),
        simulated_annealing(p, config["semente"]),
        referencia_slsqp(p),
        busca_grade(p, 121),
    ]
    (saida / "referencia-pequena.json").write_bytes(
        serializar(
            {
                "carteira": pequena,
                "resultados": [
                    {k: v for k, v in r.items() if k != "historico"}
                    for r in verificacao
                ],
            }
        )
    )
    ambiente = {
        "versao": config["versao"],
        "repeticoes_por_cenario": repeticoes,
        "carteiras": len(carteiras),
        "comparacoes": len(resultados),
        "falhas": falhas,
        "entradas_sha256": identificador(snapshot),
        "configuracao": config,
        "modelo_sha256": preditor.metadados["modelo_sha256"],
        "dataset_gold": snapshot["manifesto"]["dataset_id"],
        "python": platform.python_version(),
        "plataforma": platform.platform(),
        "dependencias": {
            p: version(p)
            for p in ["numpy", "scipy", "scikit-learn", "pandas", "matplotlib"]
        },
        "independencia_aceites_simulada": True,
        "simulacoes_por_carteira": config["simulacoes_aceite"],
    }
    (saida / "protocolo.json").write_bytes(serializar(ambiente))
    return ambiente
