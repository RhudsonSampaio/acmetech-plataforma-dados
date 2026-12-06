import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

import httpx
import pandas as pd
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from otimizacao.auditoria import Auditorias, etapas, instancias
from otimizacao.comercial_portal import (
    ContextoComercial,
    PedidoComercial,
    carregar_clientes,
    resumo_simulacao,
)
from otimizacao.modelagem import Problema
from otimizacao.integracao import identificador


class PedidoAuditoria(BaseModel):
    model_config = ConfigDict(extra="forbid")
    instancia: Literal["grade", "ativa", "selecionada"] = "ativa"
    pedido: PedidoComercial | None = None
    metodo: Literal["gradiente", "annealing"] = "gradiente"
    semente: int = Field(default=20261206, ge=0, le=2**32 - 1)


def registrar(
    app,
    obter_snapshot,
    conferir,
    recomendar,
    solicitacao,
    clientes=None,
    auditorias=None,
    pasta=None,
):
    auditorias = auditorias or Auditorias()
    pasta = Path(pasta or Path(__file__).resolve().parents[1] / "docs/resultados/os-v1")

    @lru_cache(maxsize=1)
    def contexto():
        s = obter_snapshot()
        return ContextoComercial(
            s,
            app.state.preditor,
            clientes if clientes is not None else carregar_clientes(s),
        )

    def executar(funcao):
        try:
            return funcao()
        except FileNotFoundError as erro:
            raise HTTPException(404, str(erro)) from erro
        except (ValueError, KeyError) as erro:
            raise HTTPException(422, str(erro)) from erro
        except (OSError, httpx.HTTPError, BotoCoreError, ClientError) as erro:
            raise HTTPException(
                503,
                "Dados ou inferência indisponíveis. Consulte os serviços de OS e SD.",
            ) from erro

    @app.get("/v1/comercial/catalogo")
    def catalogo(q: str = Query(default="", max_length=120)):
        return executar(lambda: contexto().catalogo(q))

    @app.post("/v1/comercial/simular")
    def simular(entrada: PedidoComercial):
        def calcular():
            p = contexto().problema(entrada)
            precos = [c.preco_candidato for c in p.carteira.cotacoes]
            verificacao = conferir(p, precos)
            return {
                **resumo_simulacao(p, precos),
                "verificacao_inferencia": verificacao,
            }

        return executar(calcular)

    @app.post("/v1/comercial/recomendar")
    def comercial(entrada: PedidoComercial):
        return executar(
            lambda: recomendar(
                solicitacao(
                    carteira=contexto().carteira(entrada),
                    metodo=entrada.metodo,
                    semente=entrada.semente,
                )
            )
        )

    @app.get("/v1/laboratorio")
    def laboratorio():
        def ler():
            return {
                "natureza": "evidencia_cientifica_versionada",
                "novas_execucoes": False,
                "protocolo": json.loads((pasta / "protocolo.json").read_text()),
                "resumo": json.loads(
                    pd.read_csv(pasta / "resumo.csv").to_json(orient="records")
                ),
                "demonstracoes": json.loads((pasta / "demonstracoes.json").read_text()),
                "referencia_pequena": json.loads(
                    (pasta / "referencia-pequena.json").read_text()
                ),
            }

        return executar(ler)

    @app.get("/v1/auditorias")
    def listar():
        return auditorias.listar()

    @app.post("/v1/auditorias", status_code=202)
    def iniciar(entrada: PedidoAuditoria):
        def construir():
            s = obter_snapshot()
            if entrada.instancia == "selecionada":
                if entrada.pedido is None:
                    raise ValueError(
                        "Selecione uma cotação ou duas cotações da carteira."
                    )
                p = contexto().problema(entrada.pedido)
            else:
                carteira = instancias(s, app.state.preditor, pasta)[entrada.instancia]
                p = Problema(carteira, s, app.state.preditor, s["configuracao"])
            return auditorias.iniciar(
                p,
                entrada.metodo,
                entrada.semente,
                conferir,
                origens={
                    "entradas_sha256": identificador(s),
                    "manifesto_gold_sha256": s["manifesto_sha256"],
                    "instancia": entrada.instancia,
                },
            )

        try:
            return executar(construir)
        except RuntimeError as erro:
            raise HTTPException(429, str(erro)) from erro

    @app.get("/v1/auditorias/{identificacao}")
    def consultar(identificacao: str):
        return executar(lambda: auditorias.consultar(identificacao))

    @app.get("/v1/auditorias/{identificacao}/eventos")
    def eventos(
        identificacao: str,
        inicio: int = Query(default=0, ge=0),
        limite: int = Query(default=200, ge=1, le=500),
    ):
        return executar(
            lambda: {
                "eventos": auditorias.eventos(identificacao, inicio, limite),
                "status": auditorias.consultar(identificacao)["status"],
            }
        )

    @app.get("/v1/auditorias/{identificacao}/etapas/{sequencia}")
    def quadros(identificacao: str, sequencia: int):
        if sequencia < 0:
            raise HTTPException(422, "Sequência inválida.")

        def ler():
            eventos = auditorias.eventos(identificacao, sequencia, 1)
            if not eventos:
                raise FileNotFoundError("Evento não encontrado.")
            return {
                "evento": eventos[0],
                "quadros": etapas(
                    eventos[0], auditorias.consultar(identificacao)["parametros"]
                ),
            }

        return executar(ler)

    @app.get("/v1/auditorias/{identificacao}/exportar")
    def exportar(identificacao: str, formato: Literal["json", "csv"] = "json"):
        def ler():
            if formato == "csv":
                return Response(
                    auditorias.csv(identificacao),
                    media_type="text/csv",
                    headers={
                        "Content-Disposition": f'attachment; filename="auditoria-{identificacao}.csv"'
                    },
                )
            dados = auditorias.consultar(identificacao)
            with auditorias.lock, (
                auditorias.caminho(identificacao) / "eventos.jsonl"
            ).open() as f:
                dados["historico_matematico"] = [json.loads(linha) for linha in f]
            return Response(
                json.dumps(dados, ensure_ascii=False, allow_nan=False),
                media_type="application/json",
                headers={
                    "Content-Disposition": f'attachment; filename="auditoria-{identificacao}.json"'
                },
            )

        return executar(ler)
