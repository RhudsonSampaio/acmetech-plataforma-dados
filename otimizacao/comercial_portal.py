"""Contexto comercial conhecido no corte e projeções do problema preservado."""

import hashlib
import io
import json
from uuid import uuid4

import numpy as np
import pandas as pd
from scipy.special import expit
from pydantic import BaseModel, ConfigDict, Field

from industrial.armazenamento import Lakehouse
from industrial.configuracao import instante
from otimizacao.algoritmos import referencia_markup
from otimizacao.modelagem import Problema


class ItemComercial(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cotacao_id: str = Field(min_length=1, max_length=100)
    cliente_id: str
    sku: str
    unidade_fabril_id: str
    maquina_id: str
    quantidade: int = Field(strict=True, ge=1, le=5000)
    preco_proposto: float = Field(gt=0, allow_inf_nan=False)


class PedidoComercial(BaseModel):
    model_config = ConfigDict(extra="forbid")
    itens: list[ItemComercial] = Field(min_length=1, max_length=100)
    metodo: str = Field(default="gradiente", pattern="^(gradiente|annealing)$")
    semente: int = Field(default=20261206, ge=0, le=2**32 - 1)


def carregar_clientes(snapshot, lake=None):
    lake = lake or Lakehouse()
    tabelas = {}
    for origem in snapshot["origens_comerciais"]:
        dados = lake.ler(origem["chave"])
        if hashlib.sha256(dados).hexdigest() != origem["sha256"]:
            raise ValueError("Base comercial diverge da origem congelada.")
        tabelas[origem["chave"].rsplit("/", 1)[-1]] = pd.read_parquet(io.BytesIO(dados))
    cotacoes = tabelas["cotacoes.parquet"]
    if not (cotacoes["instancia_id"] == 0).all():
        raise ValueError("Histórico comercial mistura instâncias sintéticas.")
    corte = pd.Timestamp(instante(snapshot["manifesto"]["instante_decisao"]))
    conhecidos = cotacoes[
        cotacoes["aceite"].notna() & (cotacoes["data_desfecho"] < corte)
    ]
    historico = conhecidos.groupby("cliente_id").agg(
        historico_aceite=("aceite", "mean"),
        ultimo_desfecho_historico=("data_desfecho", "max"),
    )
    clientes = tabelas["clientes.parquet"].merge(historico, on="cliente_id", how="left")
    return json.loads(
        clientes.to_json(orient="records", date_format="iso", double_precision=15)
    )


class ContextoComercial:
    def __init__(self, snapshot, preditor, clientes):
        self.snapshot, self.preditor = snapshot, preditor
        self.clientes = {c["cliente_id"]: c for c in clientes}

    def catalogo(self, busca="", limite=40):
        s = self.snapshot
        busca = busca.casefold().strip()
        encontrados = [
            c
            for c in self.clientes.values()
            if busca in (c["cliente_id"] + " " + c["nome"]).casefold()
        ]
        return {
            "clientes": encontrados[:limite],
            "encontrados": len(encontrados),
            "total_clientes": len(self.clientes),
            "recursos": s["contratos"]["custos"],
            "capacidade": s["contratos"]["capacidade"],
            "referencias": s["referencias"],
            "instante_decisao": s["manifesto"]["instante_decisao"],
            "horizonte_inicio": s["manifesto"]["horizonte_inicio"],
            "horizonte_fim": s["manifesto"]["horizonte_fim"],
            "dataset_gold": s["manifesto"]["dataset_id"],
            "modelo_id": s["modelo_id"],
        }

    def carteira(self, pedido):
        s = self.snapshot
        cotacoes = []
        for item in pedido.itens:
            c = self.clientes.get(item.cliente_id)
            if c is None:
                raise ValueError("Cliente não encontrado na base sintética versionada.")
            cotacoes.append(
                {
                    "cotacao_id": item.cotacao_id,
                    "cliente_id": c["cliente_id"],
                    "sku": item.sku,
                    "maquina_id": item.maquina_id,
                    "unidade_fabril_id": item.unidade_fabril_id,
                    "quantidade": item.quantidade,
                    "preco_candidato": item.preco_proposto,
                    "preco_referencia": s["referencias"].get(item.sku, 0),
                    "segmento": c["segmento"],
                    "key_account": c["key_account"],
                    "historico_aceite": c["historico_aceite"],
                    "ultimo_desfecho_historico": c["ultimo_desfecho_historico"],
                    "contexto_disponivel_em": s["contexto_disponivel_em"],
                    "referencia_disponivel_em": s["referencia_disponivel_em"],
                }
            )
        return {
            "carteira_id": "portal-" + uuid4().hex,
            "cenario": "interativo",
            "semente": pedido.semente,
            "dataset_gold": s["manifesto"]["dataset_id"],
            **{
                k: s["manifesto"][k]
                for k in ["instante_decisao", "horizonte_inicio", "horizonte_fim"]
            },
            "cotacoes": cotacoes,
        }

    def problema(self, pedido):
        return Problema(
            self.carteira(pedido),
            self.snapshot,
            self.preditor,
            self.snapshot["configuracao"],
        )


def resumo_simulacao(problema, precos):
    precos = np.asarray(precos)
    avaliacao = problema.avaliar(precos)
    tradicional = referencia_markup(problema)
    linhas = []
    for i, c in enumerate(problema.carteira.cotacoes):
        custo = problema.custos[c.maquina_id]
        capacidade = next(
            r for r in problema.capacidades if r.maquina_id == c.maquina_id
        )
        grade = np.linspace(problema.inferior[i], problema.superior[i], 81)
        prob = expit(problema.a[i] + problema.b[i] * grade)
        p, prob_atual = float(precos[i]), avaliacao["probabilidades"][i]
        linhas.append(
            {
                "cotacao_id": c.cotacao_id,
                "cliente_id": c.cliente_id,
                "segmento": c.segmento,
                "historico_aceite": c.historico_aceite,
                "ultimo_desfecho_historico": c.ultimo_desfecho_historico,
                "composicao": custo.model_dump(),
                "capacidade": capacidade.model_dump(),
                "cpv": float(problema.cpv[i]),
                "incremental": float(problema.c[i]),
                "margem_minima": float(problema.margens[i]),
                "preco_minimo": float(problema.inferior[i]),
                "preco_maximo": float(problema.superior[i]),
                "preco_referencia": float(problema.ref[i]),
                "preco_tradicional": float(tradicional[i]),
                "preco_simulado": p,
                "probabilidade": prob_atual,
                "margem": float((p - problema.cpv[i]) / p),
                "faturamento_esperado": float(problema.q[i] * p * prob_atual),
                "contribuicao_esperada": float(
                    problema.q[i] * (p - problema.c[i]) * prob_atual
                ),
                "carga_esperada_h": float(
                    capacidade.horas_por_unidade * problema.q[i] * prob_atual
                ),
                "curva": [
                    {
                        "preco": float(x),
                        "probabilidade": float(y),
                        "contribuicao": float(problema.q[i] * (x - problema.c[i]) * y),
                    }
                    for x, y in zip(grade, prob, strict=True)
                ],
            }
        )
    return {
        "avaliacao": avaliacao,
        "itens": linhas,
        "diagnostico": problema.diagnosticar(),
        "venda_executada": False,
    }
