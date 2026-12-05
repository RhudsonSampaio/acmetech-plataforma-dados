import numpy as np

from otimizacao.algoritmos import referencia_markup
from otimizacao.modelagem import Problema


def gerar_carteira(snapshot, preditor, config, cenario, semente):
    if cenario not in config["cenarios"]:
        raise ValueError("Cenário desconhecido.")
    rng = np.random.default_rng(semente)
    manifesto = snapshot["manifesto"]
    cotacoes = []
    for recurso in sorted(
        snapshot["contratos"]["capacidade"], key=lambda r: r["maquina_id"]
    ):
        for _ in range(config["cotacoes_por_recurso"]):
            contexto = (
                snapshot["contextos"][0]
                if not cotacoes
                else snapshot["contextos"][
                    int(rng.integers(1, len(snapshot["contextos"])))
                ]
            )
            referencia = snapshot["referencias"][recurso["sku"]] * rng.uniform(
                0.98, 1.02
            )
            cotacoes.append(
                {
                    **contexto,
                    "contexto_disponivel_em": snapshot["contexto_disponivel_em"],
                    "referencia_disponivel_em": snapshot["referencia_disponivel_em"],
                    "cotacao_id": f"OS-{semente}-{len(cotacoes):03d}",
                    "sku": recurso["sku"],
                    "unidade_fabril_id": recurso["unidade_fabril_id"],
                    "maquina_id": recurso["maquina_id"],
                    "quantidade": int(rng.integers(60, 140)),
                    "preco_referencia": referencia,
                    "preco_candidato": referencia,
                }
            )
    carteira = {
        "carteira_id": f"{cenario}-{semente}",
        "cenario": cenario,
        "semente": semente,
        "dataset_gold": manifesto["dataset_id"],
        **{
            c: manifesto[c]
            for c in ["instante_decisao", "horizonte_inicio", "horizonte_fim"]
        },
        "cotacoes": cotacoes,
    }
    base = Problema(carteira, snapshot, preditor, config)
    for j, recurso in enumerate(base.capacidades):
        indices = [
            i for i, c in enumerate(cotacoes) if c["maquina_id"] == recurso.maquina_id
        ]
        originais = np.array([cotacoes[i]["quantidade"] for i in indices])
        alvo = config["cenarios"][cenario] * recurso.capacidade_residual_h
        # Calibra somente a quantidade da nova carteira, sem alterar Gold ou probabilidades.
        limite_quantidade = preditor.metadados["configuracao"]["quantidade"]["maximo"]
        baixo, alto = 0.01, min(100.0, limite_quantidade / originais.max())
        for _ in range(32):
            fator = (baixo + alto) / 2
            for i, q in zip(indices, originais, strict=True):
                cotacoes[i]["quantidade"] = max(1, int(round(q * fator)))
            p = Problema(carteira, snapshot, preditor, config)
            carga = (p.A @ p.probabilidades(referencia_markup(p)))[j]
            if carga < alvo:
                baixo = fator
            else:
                alto = fator
        for i, q in zip(indices, originais, strict=True):
            cotacoes[i]["quantidade"] = max(1, int(round(q * alto)))
        if max(cotacoes[i]["quantidade"] for i in indices) > limite_quantidade:
            raise ValueError("Quantidade fora do domínio do gerador comercial v1.")
    return carteira
