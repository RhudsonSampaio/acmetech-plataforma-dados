import hashlib
import json
from pathlib import Path
from contextlib import asynccontextmanager
from importlib.metadata import version

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from threadpoolctl import threadpool_limits

from comercial.modelo import carregar_pipeline, prever_probabilidade
from sd.cache import CachePredicoes
from sd.configuracao import Configuracao
from sd.observabilidade import instrumentar
from sd.contratos import Lote, Predicao, SolicitacaoInferencia
from sd.http import entrada_invalida


def criar_app(config=None):
    config = config or Configuracao()

    @asynccontextmanager
    async def lifespan(app):
        metadata = json.loads((config.modelo / "metadados.json").read_text())
        for pacote, esperado in metadata["dependencias"].items():
            if version(pacote) != esperado:
                raise RuntimeError(
                    f"Dependência incompatível: {pacote}; esperado {esperado}."
                )
        for nome, esperado in metadata["codigo_sha256"].items():
            caminho = Path(__file__).resolve().parents[1] / "comercial" / nome
            if hashlib.sha256(caminho.read_bytes()).hexdigest() != esperado:
                raise RuntimeError(f"Código comercial diverge dos metadados: {nome}.")
        app.state.pipeline = carregar_pipeline(config.modelo)
        if list(app.state.pipeline.feature_names_in_) != metadata["atributos"]:
            raise RuntimeError("Atributos do pipeline divergem dos metadados.")
        app.state.metadata = metadata
        app.state.cache = CachePredicoes(metadata["modelo_sha256"], app.state.telemetria)
        yield
        app.state.cache.close()

    app = FastAPI(title="AcmeTech — Inferência", version="1.0.0", lifespan=lifespan)

    app.add_exception_handler(RequestValidationError, entrada_invalida)

    def predizer(cotacoes, requisicao_id):
        try:
            with threadpool_limits(limits=1):
                p = app.state.cache.executar(cotacoes, lambda faltantes: prever_probabilidade(
                    app.state.pipeline, pd.DataFrame([c.atributos() for c in faltantes])
                ))
        except ValueError as erro:
            raise HTTPException(
                422, "Atributos incompatíveis com o contrato de predição."
            ) from erro
        meta = app.state.metadata
        return [
            Predicao(
                requisicao_id=requisicao_id,
                cotacao_id=c.cotacao_id,
                cliente_id=c.cliente_id,
                instancia_id=c.instancia_id,
                unidade_fabril_id=c.unidade_fabril_id,
                probabilidade_aceite=float(prob),
                modelo_id=meta["modelo_id"],
                modelo_sha256=meta["modelo_sha256"],
            )
            for c, prob in zip(cotacoes, p, strict=True)
        ]

    @app.get("/health/live")
    def live():
        return {"status": "vivo"}

    @app.get("/health/ready")
    def ready():
        return {"status": "pronto", "modelo_id": app.state.metadata["modelo_id"]}

    @app.post("/v1/inferencias", response_model=Predicao)
    def inferir(cotacao: SolicitacaoInferencia):
        return predizer([cotacao], cotacao.requisicao_id)[0]

    @app.post("/v1/inferencias/lote", response_model=list[Predicao])
    def inferir_lote(lote: Lote):
        return predizer(lote.cotacoes, lote.lote_id)

    instrumentar(app, "inferencia")
    return app


app = criar_app()
