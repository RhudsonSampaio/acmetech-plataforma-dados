from contextlib import asynccontextmanager
from threading import Event, Thread
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError
from sd.swagger import DIRETORIO as swagger_ui_path

from sd.configuracao import Configuracao
from sd.contratos import Lote, Predicao, ResultadoLote, SolicitacaoInferencia
from sd.http import ClienteInferencia, entrada_invalida
from sd.mensageria import Publicador, executar_outbox
from sd.repositorio import ConflitoLote, Repositorio


def criar_app(config=None, repositorio=None, publicador=None, cliente=None):
    config = config or Configuracao()

    @asynccontextmanager
    async def lifespan(app):
        app.state.repo = repositorio or Repositorio(config)
        app.state.repo.preparar()
        app.state.publicador = publicador or Publicador(config)
        app.state.cliente = cliente or ClienteInferencia(config)
        parada = Event()
        thread = Thread(
            target=executar_outbox,
            args=(app.state.repo, app.state.publicador, parada, config.intervalo),
            daemon=True,
        )
        thread.start()
        yield
        parada.set()
        thread.join(timeout=8)
        app.state.cliente.close()
        app.state.repo.client.close()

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
        return get_swagger_ui_html(
            openapi_url="/openapi.json",
            title="AcmeTech — Swagger UI",
            swagger_js_url="/estaticos/swagger/swagger-ui-bundle.js",
            swagger_css_url="/estaticos/swagger/swagger-ui.css",
            swagger_favicon_url="/estaticos/swagger/favicon-32x32.png",
        )

    @app.get("/health/live")
    def live():
        return {"status": "vivo"}

    @app.get("/health/ready")
    def ready():
        try:
            app.state.repo.client.admin.command("ping")
            if not app.state.cliente.pronto() or not app.state.publicador.pronto():
                raise RuntimeError("Dependência indisponível.")
        except Exception as erro:
            raise HTTPException(503, "Dependências de SD indisponíveis.") from erro
        return {"status": "pronto"}

    @app.post("/v1/inferencias", response_model=Predicao)
    def inferir(cotacao: SolicitacaoInferencia):
        try:
            return app.state.cliente.inferir(cotacao)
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
        except PyMongoError as erro:
            raise HTTPException(503, "Persistência de lotes indisponível.") from erro

    @app.get("/v1/lotes/{lote_id}", response_model=ResultadoLote)
    def consultar(lote_id: UUID):
        try:
            registro = app.state.repo.obter(lote_id)
        except PyMongoError as erro:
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
        except PyMongoError as erro:
            raise HTTPException(503, "Persistência de lotes indisponível.") from erro
        if registro is None:
            raise HTTPException(404, "Lote não encontrado.")
        return app.state.repo.apresentar(registro)

    return app


app = criar_app()
