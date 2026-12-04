import copy
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path

from pipelines.popular_catalogo import CUSTOS_SKU, MAQUINAS

PADRAO = Path(__file__).resolve().parents[1] / "configs/industrial-v1.json"
ELEGIBILIDADE = {
    "MATRIZ": {"SKU-100", "SKU-200", "SKU-300"},
    "FILIAL-01": {"SKU-100", "SKU-200"},
    "FILIAL-02": {"SKU-200", "SKU-300"},
}


def instante(texto):
    valor = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    if valor.tzinfo is None:
        raise ValueError("Instantes industriais devem informar fuso horário.")
    return valor


def identificador(dados):
    return hashlib.sha256(
        json.dumps(dados, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    ).hexdigest()


def carregar(caminho=PADRAO):
    config = json.loads(Path(caminho).read_text(encoding="utf-8"))
    for nome in ["taxa_anomalias", "taxa_lacunas", "taxa_duplicatas"]:
        if not 0 <= config[nome] <= 1:
            raise ValueError(f"{nome} deve estar entre zero e um.")
    if config["dias_observados"] <= 0 or config["intervalo_minutos"] <= 0:
        raise ValueError("Duração e intervalo devem ser positivos.")
    corte = instante(config["instante_decisao"])
    if (
        not instante(config["catalogo_disponivel_em"])
        < instante(config["inicio_observacao"])
        < corte
        < instante(config["horizonte_inicio"])
        < instante(config["horizonte_fim"])
    ):
        raise ValueError("Ordenação temporal inválida.")
    if instante(config["demanda_disponivel_em"]) > corte:
        raise ValueError("Demanda indisponível no instante da decisão.")
    ids = [r["maquina_id"] for r in config["recursos"]]
    if len(ids) != len(set(ids)) or not {"M-01", "M-02", "M-03"} <= set(ids):
        raise ValueError("Identificadores industriais inválidos.")
    pares = set()
    for r in config["recursos"]:
        if r["sku"] not in ELEGIBILIDADE[r["unidade_fabril_id"]]:
            raise ValueError("SKU inelegível para a fábrica.")
        par = (r["unidade_fabril_id"], r["sku"])
        if par in pares:
            raise ValueError("O contrato v1 utiliza recurso dedicado por SKU/fábrica.")
        pares.add(par)
        for chave in [
            "produtividade_unid_h",
            "horas_programadas",
            "horas_normais_equivalentes",
            "tarifa_brl_kwh",
            "material_base_brl_un",
            "mod_brl_un",
            "cif_fixo_brl",
        ]:
            if not math.isfinite(r[chave]) or r[chave] <= 0:
                raise ValueError(f"Parâmetro industrial inválido: {chave}.")
        for chave in [
            "eficiencia",
            "fracao_importada",
            "fracao_mod_evitavel",
            "ocupacao_regular",
            "fracao_cativa_regular",
        ]:
            if not math.isfinite(r[chave]) or not 0 <= r[chave] <= 1:
                raise ValueError(f"Fração industrial inválida: {chave}.")
        if (
            r["eficiencia"] <= 0
            or not 0 < r["horas_programadas"] <= 24
            or r["horas_normais_equivalentes"] > r["horas_programadas"]
        ):
            raise ValueError("Horas e eficiência incoerentes.")
    for original, custo in zip(MAQUINAS, CUSTOS_SKU):
        r = next(
            r for r in config["recursos"] if r["maquina_id"] == original["maquina_id"]
        )
        if (
            r["unidade_fabril_id"],
            r["sku"],
            r["produtividade_unid_h"],
            r["tarifa_brl_kwh"],
            r["material_base_brl_un"],
            r["mod_brl_un"],
        ) != (
            "MATRIZ",
            custo["sku"],
            original["capacidade_unid_hora"],
            original["tarifa_energia_brl_kwh"],
            custo["custo_material_brl"],
            custo["mao_obra_direta_brl"],
        ):
            raise ValueError(
                "Os parâmetros originais da Fundação devem ser preservados."
            )
    for chave in ["cambio_base_brl_usd", "cambio_cenario_brl_usd"]:
        if not math.isfinite(config[chave]) or config[chave] <= 0:
            raise ValueError("Câmbio deve ser positivo e finito.")
    if not 0 < config["cobertura_minima_energia"] <= 1:
        raise ValueError("Cobertura energética inválida.")
    return config


def catalogo(config):
    versao = identificador(config)
    comuns = {
        "dataset_id": versao,
        "disponivel_em": config["catalogo_disponivel_em"],
        "hipotese_sintetica": True,
    }
    maquinas, custos, roteiros = [], [], []
    for r in config["recursos"]:
        modelo = copy.deepcopy(
            next(
                (m for m in MAQUINAS if m["maquina_id"] == r["maquina_id"]),
                MAQUINAS[int(r["sku"][-3:]) // 100 - 1],
            )
        )
        modelo.update(
            maquina_id=r["maquina_id"], unidade_fabril_id=r["unidade_fabril_id"]
        )
        if r["maquina_id"] not in {m["maquina_id"] for m in MAQUINAS}:
            modelo.update(
                nome=f"Recurso sintético {r['maquina_id']}",
                capacidade_unid_hora=r["produtividade_unid_h"],
                tarifa_energia_brl_kwh=r["tarifa_brl_kwh"],
            )
            for s in modelo["sensores"]:
                s["sensor_id"] = s["sensor_id"].replace(
                    s["sensor_id"].split("-")[1], r["maquina_id"][-2:], 1
                )
        maquinas.append({**modelo, **comuns})
        custos.append({**r, **comuns})
        roteiros.append(
            {
                "sku": r["sku"],
                "unidade_fabril_id": r["unidade_fabril_id"],
                "maquina_id": r["maquina_id"],
                "horas_por_unidade": 1 / r["produtividade_unid_h"],
                **comuns,
            }
        )
    return {
        "produtos": [
            {
                "sku": p["sku"],
                "descricao": p["descricao"],
                "margem_minima_pct": p["margem_minima_pct"],
                **comuns,
            }
            for p in CUSTOS_SKU
        ],
        "fabricas": [
            {"unidade_fabril_id": f, "skus_elegiveis": sorted(s), **comuns}
            for f, s in ELEGIBILIDADE.items()
        ],
        "maquinas": maquinas,
        "roteiros": roteiros,
        "custos": custos,
        "clientes": [
            {
                "cliente_id": "CLI-00000",
                "nome": "ACME Corporation",
                "key_account": True,
                "cativo_intragrupo": True,
                "fornecedor_exclusivo": "AcmeTech",
                "aceite_cotacoes_obrigatorio": False,
                **comuns,
            }
        ],
    }
