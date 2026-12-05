import math


def calcular_recurso(recurso, medicao, demanda, config):
    r = recurso
    cobertura = (
        medicao["horas_cobertas"] / medicao["horas_operacao"]
        if medicao and medicao["horas_operacao"] > 0
        else None
    )
    motivos = []
    if cobertura is None or cobertura < config["cobertura_minima_energia"]:
        motivos.append("cobertura_energetica_insuficiente")
    if (
        not medicao
        or medicao["quantidade_produzida"] <= 0
        or medicao["periodos"] != config["dias_observados"]
    ):
        motivos.append("producao_incompleta")
    normal = r["produtividade_unid_h"] * r["horas_normais_equivalentes"]
    if medicao and medicao["quantidade_produzida"] > normal * config["dias_observados"]:
        motivos.append("producao_acima_base_normal_requer_revisao_do_rateio")
    if medicao and any(
        not math.isfinite(float(medicao[k]))
        for k in [
            "horas_cobertas",
            "horas_operacao",
            "energia_kwh_integrada",
            "quantidade_produzida",
        ]
    ):
        raise ValueError("Medição não finita.")
    base = {
        "maquina_id": r["maquina_id"],
        "unidade_fabril_id": r["unidade_fabril_id"],
        "sku": r["sku"],
        "horizonte_inicio": config["horizonte_inicio"],
        "horizonte_fim": config["horizonte_fim"],
        "instante_decisao": config["instante_decisao"],
        "hipotese_sintetica": True,
        "moeda": "BRL",
        "unidade_produto": "un",
    }
    mp = r["material_base_brl_un"] * (
        (1 - r["fracao_importada"])
        + r["fracao_importada"]
        * config["cambio_cenario_brl_usd"]
        / config["cambio_base_brl_usd"]
    )
    cif = r["cif_fixo_brl"] / normal
    energia_total = (
        medicao["energia_kwh_integrada"] / cobertura if not motivos else None
    )
    energia_unitaria = (
        energia_total * r["tarifa_brl_kwh"] / medicao["quantidade_produzida"]
        if energia_total is not None
        else None
    )
    custo = {
        **base,
        "status_qualidade": "indisponivel" if motivos else "apto",
        "motivos_qualidade": motivos,
        "metodo_energia": "integracao_retencao_ordem_zero_e_extrapolacao_por_cobertura",
        "cif_base_rateio": "capacidade_normal",
        "material_brl_un": mp,
        "mod_brl_un": r["mod_brl_un"],
        "energia_brl_un": energia_unitaria,
        "cif_brl_un": cif,
        "cpv_brl_un": (
            mp + r["mod_brl_un"] + energia_unitaria + cif
            if energia_unitaria is not None
            else None
        ),
        "incremental_brl_un": (
            mp + r["mod_brl_un"] * r["fracao_mod_evitavel"] + energia_unitaria
            if energia_unitaria is not None
            else None
        ),
        "fracao_mod_evitavel": r["fracao_mod_evitavel"],
        "fracao_importada": r["fracao_importada"],
        "cambio_base_brl_usd": config["cambio_base_brl_usd"],
        "cambio_cenario_brl_usd": config["cambio_cenario_brl_usd"],
        "tarifa_brl_kwh": r["tarifa_brl_kwh"],
        "cif_fixo_brl_horizonte": r["cif_fixo_brl"],
        "energia_kwh_integrada": medicao["energia_kwh_integrada"] if medicao else None,
        "energia_kwh_estimada": energia_total,
        "cobertura_energia": cobertura,
        "quantidade_observada_un": medicao["quantidade_produzida"] if medicao else None,
        "horas_observadas": medicao["horas_operacao"] if medicao else None,
        "cif_nao_alocado_observacao_brl": (
            max(
                0,
                r["cif_fixo_brl"] * config["dias_observados"]
                - cif * medicao["quantidade_produzida"],
            )
            if medicao
            else None
        ),
    }
    efetiva = r["horas_programadas"] * r["eficiencia"]
    carga = (
        demanda["demanda_regular_un"] / r["produtividade_unid_h"] if demanda else None
    )
    capacidade = {
        **base,
        "status_qualidade": "indisponivel" if demanda is None else "apto",
        "motivos_qualidade": ["demanda_indisponivel"] if demanda is None else [],
        "produtividade_unid_h": r["produtividade_unid_h"],
        "eficiencia": r["eficiencia"],
        "horas_programadas": r["horas_programadas"],
        "horas_normais_equivalentes": r["horas_normais_equivalentes"],
        "capacidade_nominal_un": r["produtividade_unid_h"] * r["horas_programadas"],
        "capacidade_efetiva_un": r["produtividade_unid_h"] * efetiva,
        "capacidade_normal_un": normal,
        "capacidade_efetiva_h": efetiva,
        "carga_regular_h": carga,
        "capacidade_residual_h": efetiva - carga if carga is not None else None,
        "capacidade_residual_un": (
            (efetiva - carga) * r["produtividade_unid_h"] if carga is not None else None
        ),
        "demanda_regular_un": demanda["demanda_regular_un"] if demanda else None,
        "compromisso_acme_un": demanda["compromisso_acme_un"] if demanda else None,
        "demanda_concorrencial_un": (
            demanda["demanda_concorrencial_un"] if demanda else None
        ),
        "horas_por_unidade": 1 / r["produtividade_unid_h"],
        "carteira_excluida": True,
        "deficit_previo": carga > efetiva if carga is not None else None,
    }
    return custo, capacidade
