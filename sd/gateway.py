from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError
from sd.swagger import DIRETORIO as swagger_ui_path

from sd.configuracao import Configuracao
from sd.observabilidade import instrumentar
from sd.contratos import Lote, Predicao, ResultadoLote, SolicitacaoInferencia
from sd.http import ClienteInferencia, entrada_invalida
from sd.repositorio import ConflitoLote
from sd.cliente_pedidos import ClientePedidos


def criar_app(config=None, repositorio=None, publicador=None, cliente=None):
    config = config or Configuracao()

    @asynccontextmanager
    async def lifespan(app):
        app.state.repo = repositorio or ClientePedidos(config)
        app.state.repo.preparar()
        app.state.cliente = cliente or ClienteInferencia(config)
        yield
        app.state.cliente.close()
        app.state.repo.close()

    app = FastAPI(
        title="AcmeTech — API Gateway",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )
    app.add_exception_handler(RequestValidationError, entrada_invalida)
    app.mount(
        "/estaticos/swagger",
        StaticFiles(directory=swagger_ui_path, check_dir=False),
        name="swagger",
    )

    @app.get("/docs", include_in_schema=False)
    def docs():
        return HTMLResponse(
            Path(__file__).with_name("documentacao.html").read_text(encoding="utf-8")
        )

    @app.get("/health/live")
    def live():
        return {"status": "vivo"}

    @app.get("/health/ready")
    def ready():
        try:
            if not app.state.repo.pronto():
                raise RuntimeError("Dependência indisponível.")
        except Exception as erro:
            raise HTTPException(503, "Dependências de SD indisponíveis.") from erro
        return {"status": "pronto"}

    @app.post("/v1/inferencias", response_model=Predicao)
    def inferir(cotacao: SolicitacaoInferencia):
        try:
            predicao = app.state.cliente.inferir(cotacao)
            app.state.repo.registrar_inferencia(cotacao, predicao)
            return predicao
        except ConflitoLote as erro:
            raise HTTPException(409, str(erro)) from erro
        except httpx.TimeoutException as erro:
            raise HTTPException(504, "Tempo limite da inferência excedido.") from erro
        except httpx.HTTPStatusError as erro:
            codigo = 422 if erro.response.status_code == 422 else 503
            raise HTTPException(
                codigo, "Serviço de inferência recusou a requisição."
            ) from erro
        except httpx.RequestError as erro:
            raise HTTPException(503, "Serviço de inferência indisponível.") from erro
        except ValueError as erro:
            raise HTTPException(502, "Resposta inválida da inferência.") from erro

    @app.post("/v1/lotes", response_model=ResultadoLote, status_code=202)
    def submeter(lote: Lote):
        try:
            return app.state.repo.apresentar(app.state.repo.criar(lote))
        except ConflitoLote as erro:
            raise HTTPException(409, str(erro)) from erro
        except (PyMongoError, httpx.HTTPError) as erro:
            raise HTTPException(503, "Persistência de lotes indisponível.") from erro

    @app.get("/v1/lotes/{lote_id}", response_model=ResultadoLote)
    def consultar(lote_id: UUID):
        try:
            registro = app.state.repo.obter(lote_id)
        except (PyMongoError, httpx.HTTPError) as erro:
            raise HTTPException(503, "Persistência de lotes indisponível.") from erro
        if registro is None:
            raise HTTPException(404, "Lote não encontrado.")
        return app.state.repo.apresentar(registro)

    @app.post(
        "/v1/lotes/{lote_id}/reprocessar", response_model=ResultadoLote, status_code=202
    )
    def reprocessar(lote_id: UUID):
        try:
            registro = app.state.repo.reprocessar(lote_id)
        except (PyMongoError, httpx.HTTPError) as erro:
            raise HTTPException(503, "Persistência de lotes indisponível.") from erro
        if registro is None:
            raise HTTPException(404, "Lote não encontrado.")
        return app.state.repo.apresentar(registro)

    @app.get("/v1/historico/{requisicao_id}")
    def historico(requisicao_id: UUID):
        try:
            registro = app.state.repo.historico(requisicao_id)
        except httpx.HTTPError as erro:
            raise HTTPException(503, "Histórico indisponível.") from erro
        if registro is None:
            raise HTTPException(404, "Histórico não encontrado.")
        return registro

    instrumentar(app, "gateway")
    return app


app = criar_app()
