import os
from contextlib import asynccontextmanager
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from otimizacao.experimentos import comparar
from otimizacao.carteiras import gerar_carteira
from otimizacao.integracao import configuracao, conferir_inferencia, ler_snapshot
from otimizacao.modelagem import Carteira, Problema
from otimizacao.preditor import Preditor
from otimizacao.rotas_portal import registrar


class Solicitacao(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cenario: Literal["ociosa", "limite", "gargalo"] = "gargalo"
    semente: int = Field(default=20261206, ge=0, le=2**32 - 1)
    metodo: Literal["gradiente", "annealing"] = "gradiente"
    carteira: Carteira | None = None


def criar_app(
    preditor=None, snapshot=None, conferir=None, clientes=None, auditorias=None
):
    @asynccontextmanager
    async def lifespan(app):
        app.state.preditor = preditor or Preditor()
        yield

    app = FastAPI(
        title="AcmeTech: recomendação de preços", version="1.0.0", lifespan=lifespan
    )

    @app.get("/health/live")
    def live():
        return {"status": "vivo"}

    @app.get("/health/ready")
    def ready():
        try:
            s = snapshot or ler_snapshot(
                os.getenv("PASTA_ENTRADAS_OS", "docs/resultados/os-v1")
            )
            if s["modelo_sha256"] != app.state.preditor.metadados["modelo_sha256"]:
                raise ValueError("Modelo incompatível.")
        except (OSError, ValueError) as erro:
            raise HTTPException(
                503, "Entradas de OS indisponíveis ou incompatíveis."
            ) from erro
        return {
            "status": "pronto",
            "modelo_id": app.state.preditor.metadados["modelo_id"],
        }

    @app.post("/v1/recomendacoes")
    def recomendar(entrada: Solicitacao):
        try:
            s = snapshot or ler_snapshot(
                os.getenv("PASTA_ENTRADAS_OS", "docs/resultados/os-v1")
            )
            cfg = s["configuracao"]
            carteira = (
                entrada.carteira.model_dump()
                if entrada.carteira
                else gerar_carteira(
                    s, app.state.preditor, cfg, entrada.cenario, entrada.semente
                )
            )
            problema = Problema(carteira, s, app.state.preditor, cfg)
            comparacao = comparar(problema, entrada.semente, incluir_referencia=False)
        except FileNotFoundError as erro:
            raise HTTPException(
                503, "Snapshot de OS indisponível. Consulte make congelar-os."
            ) from erro
        except ValueError as erro:
            raise HTTPException(422, str(erro)) from erro
        versoes = {
            "dataset_gold": s["manifesto"]["dataset_id"],
            "manifesto_sha256": s["manifesto_sha256"],
            "modelo_id": s["modelo_id"],
            "modelo_sha256": s["modelo_sha256"],
            "instante_decisao": carteira["instante_decisao"],
            "horizonte_inicio": carteira["horizonte_inicio"],
            "horizonte_fim": carteira["horizonte_fim"],
            "natureza": "experimento_sintetico_retrospectivo",
        }
        if comparacao["status"] == "inviavel":
            return {
                **comparacao,
                "versoes": versoes,
                "cotacoes": [],
                "capacidade": [],
                "venda_executada": False,
            }
        escolhido = next(
            r for r in comparacao["estrategias"] if r["metodo"] == entrada.metodo
        )
        if not escolhido["viavel"]:
            raise HTTPException(422, "Nenhuma recomendação viável produzida.")
        try:
            verificacao = (conferir or conferir_inferencia)(
                problema, escolhido["precos"]
            )
        except (httpx.HTTPError, ValueError) as erro:
            raise HTTPException(
                503,
                "Inferência indisponível ou incompatível. Recomendação não liberada.",
            ) from erro
        tradicional = next(
            r for r in comparacao["estrategias"] if r["metodo"] == "markup"
        )
        linhas = []
        for i, c in enumerate(problema.carteira.cotacoes):
            p, prob = escolhido["precos"][i], escolhido["probabilidades"][i]
            linhas.append(
                {
                    "cotacao_id": c.cotacao_id,
                    "cliente_id": c.cliente_id,
                    "key_account": c.key_account,
                    "sku": c.sku,
                    "maquina_id": c.maquina_id,
                    "unidade_fabril_id": c.unidade_fabril_id,
                    "quantidade": c.quantidade,
                    "cpv_brl_un": float(problema.cpv[i]),
                    "incremental_brl_un": float(problema.c[i]),
                    "preco_tradicional": tradicional["precos"][i],
                    "preco_recomendado": p,
                    "preco_minimo": float(problema.inferior[i]),
                    "preco_maximo": float(problema.superior[i]),
                    "probabilidade_aceite": prob,
                    "margem_sobre_receita": (p - problema.cpv[i]) / p,
                    "contribuicao_esperada_brl": c.quantidade
                    * (p - problema.c[i])
                    * prob,
                }
            )
        capacidade = [
            {
                "maquina_id": r.maquina_id,
                "unidade_fabril_id": r.unidade_fabril_id,
                "residual_h": float(problema.B[j]),
                "carga_carteira_h": escolhido["carga_h"][j],
                "utilizacao_residual": escolhido["utilizacao_residual"][j],
                "carga_regular_h": r.carga_regular_h,
            }
            for j, r in enumerate(problema.capacidades)
        ]
        return {
            "status": "recomendacao_viavel",
            "metodo": entrada.metodo,
            "versoes": versoes,
            "carteira": carteira,
            "cotacoes": linhas,
            "capacidade": capacidade,
            "estrategias": [
                {k: v for k, v in r.items() if k != "historico"}
                for r in comparacao["estrategias"]
            ],
            "verificacao_inferencia": verificacao,
            "venda_executada": False,
        }

    registrar(
        app,
        lambda: snapshot
        or ler_snapshot(os.getenv("PASTA_ENTRADAS_OS", "docs/resultados/os-v1")),
        conferir or conferir_inferencia,
        recomendar,
        Solicitacao,
        clientes=clientes,
        auditorias=auditorias,
        pasta=os.getenv("PASTA_ENTRADAS_OS", "docs/resultados/os-v1"),
    )
    return app


app = criar_app()
