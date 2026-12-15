"""Proprietário exclusivo da persistência comercial e da outbox."""

from contextlib import asynccontextmanager
from threading import Event, Thread
from uuid import UUID

from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field
from pymongo.errors import PyMongoError
from starlette.responses import JSONResponse

from sd.configuracao import Configuracao
from sd.contratos import EventoLote, Lote, Predicao, SolicitacaoInferencia
from sd.mensageria import Publicador, executar_outbox
from sd.observabilidade import instrumentar
from sd.repositorio import ConflitoLote, Repositorio


class Posse(BaseModel):
    evento: EventoLote
    segundos: float = Field(gt=0, le=300)


class Conclusao(BaseModel):
    token: UUID
    resultados: list[Predicao] = Field(min_length=1, max_length=100)
    duracao: float = Field(ge=0, allow_inf_nan=False)


class Falha(BaseModel):
    token: UUID
    erro: str = Field(max_length=100)
    definitivo: bool


class Historico(BaseModel):
    cotacao: SolicitacaoInferencia
    predicao: Predicao


class Rejeicao(BaseModel):
    chave: str = Field(max_length=200)
    erro: str = Field(max_length=100)
    conteudo: str = Field(max_length=2048)


def criar_app(config=None, repositorio=None, publicador=None):
    config = config or Configuracao()

    @asynccontextmanager
    async def lifespan(app):
        app.state.repo = repositorio or Repositorio(config)
        app.state.repo.preparar()
        app.state.publicador = publicador or Publicador(config)
        app.state.publicador.telemetria = app.state.telemetria
        parada = Event()
        thread = Thread(target=executar_outbox,
                        args=(app.state.repo, app.state.publicador, parada, config.intervalo), daemon=True)
        thread.start()
        yield
        parada.set()
        thread.join(timeout=8)
        app.state.repo.client.close()

    app = FastAPI(title="AcmeTech — Pedidos", version="1.2.0", lifespan=lifespan)

    @app.exception_handler(PyMongoError)
    async def persistencia_indisponivel(request, erro):
        return JSONResponse({"detail": "Persistência comercial indisponível."}, status_code=503)

    @app.exception_handler(ConflitoLote)
    async def conflito(request, erro):
        return JSONResponse({"detail": str(erro)}, status_code=409)

    @app.get("/health/live")
    def live():
        return {"status": "vivo"}

    @app.get("/health/ready")
    def ready():
        app.state.repo.client.admin.command("ping")
        return {"status": "pronto"}

    @app.post("/interno/lotes", status_code=202)
    def criar(lote: Lote):
        return jsonable_encoder(app.state.repo.criar(lote))

    @app.get("/interno/lotes/{lote_id}")
    def obter(lote_id: UUID):
        return jsonable_encoder(app.state.repo.obter(lote_id))

    @app.post("/interno/lotes/{lote_id}/reprocessar")
    def reprocessar(lote_id: UUID):
        return jsonable_encoder(app.state.repo.reprocessar(lote_id))

    @app.post("/interno/posses")
    def assumir(posse: Posse):
        return jsonable_encoder(app.state.repo.assumir(posse.evento, posse.segundos))

    @app.post("/interno/lotes/{lote_id}/concluir")
    def concluir(lote_id: UUID, dados: Conclusao):
        try:
            app.state.repo.concluir({"_id": str(lote_id), "token": str(dados.token)},
                                   [p.model_dump(mode="json") for p in dados.resultados], dados.duracao)
        except RuntimeError as erro:
            raise HTTPException(409, str(erro)) from erro
        return {"status": "persistido"}

    @app.post("/interno/lotes/{lote_id}/falhar")
    def falhar(lote_id: UUID, dados: Falha):
        try:
            app.state.repo.falhar({"_id": str(lote_id), "token": str(dados.token)}, dados.erro, dados.definitivo)
        except RuntimeError as erro:
            raise HTTPException(409, str(erro)) from erro
        return {"status": "persistido"}

    @app.post("/interno/rejeitadas")
    def rejeitar(dados: Rejeicao):
        app.state.repo.registrar_rejeitada(dados.chave, dados.erro, dados.conteudo)
        return {"status": "persistido"}

    @app.post("/interno/historico")
    def gravar(dados: Historico):
        app.state.repo.registrar_inferencia(dados.cotacao, dados.predicao)
        return {"status": "persistido"}

    @app.get("/interno/historico/{requisicao_id}")
    def historico(requisicao_id: UUID):
        return jsonable_encoder(app.state.repo.historico(requisicao_id))

    instrumentar(app, "pedidos")
    return app


app = criar_app()
