"""Telemetria de transporte, independente dos contratos comerciais e do modelo."""

import contextvars
import hmac
import json
import logging
import os
import re
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from uuid import uuid4

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Histogram,
    ProcessCollector,
    generate_latest,
)
from starlette.responses import JSONResponse, Response

RASTRO = contextvars.ContextVar("rastro_sd", default=None)
PADRAO_TRACE = re.compile(r"^00-([0-9a-f]{32})-([0-9a-f]{16})-0[01]$")
PADRAO_ID = re.compile(r"^[a-zA-Z0-9_-]{1,100}$")


def contexto_atual():
    return RASTRO.get()


def cabecalhos_rastro():
    r = contexto_atual()
    return (
        {}
        if not r
        else {
            "traceparent": f"00-{r['trace_id']}-{r['span_id']}-01",
            "x-request-id": r["request_id"],
        }
    )


@contextmanager
def contexto(cabecalhos=None):
    cabecalhos = cabecalhos or {}
    traceparent = cabecalhos.get("traceparent", "")
    pai = PADRAO_TRACE.fullmatch(traceparent) if isinstance(traceparent, str) else None
    if pai and (int(pai[1], 16) == 0 or int(pai[2], 16) == 0):
        pai = None
    identificacao = cabecalhos.get("x-request-id", "") or ""
    if not isinstance(identificacao, str):
        identificacao = ""
    r = {
        "trace_id": pai[1] if pai else uuid4().hex,
        "span_id": uuid4().hex[:16],
        "parent_span_id": pai[2] if pai else None,
        "request_id": (
            identificacao if PADRAO_ID.fullmatch(identificacao) else uuid4().hex
        ),
    }
    token = RASTRO.set(r)
    try:
        yield r
    finally:
        RASTRO.reset(token)


class FormatoJSON(logging.Formatter):
    def format(self, registro):
        mensagem = registro.getMessage()
        mensagem = re.sub(r"(mongodb(?:\+srv)?://)[^@\s]+@", r"\1[oculto]@", mensagem)
        mensagem = re.sub(r"Bearer\s+\S+", "Bearer [oculto]", mensagem, flags=re.I)
        dados = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "nivel": registro.levelname,
            "servico": os.getenv("SD_SERVICO", registro.name),
            "evento": mensagem,
            **(contexto_atual() or {}),
            **getattr(registro, "campos", {}),
        }
        if registro.exc_info:
            dados["tipo_erro"] = registro.exc_info[0].__name__
        return json.dumps(dados, ensure_ascii=False, allow_nan=False)


def configurar_logs():
    handler = logging.StreamHandler()
    handler.setFormatter(FormatoJSON())
    logger = logging.getLogger()
    logger.handlers[:] = [handler]
    logger.setLevel(logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)


class Telemetria:
    def __init__(self, servico):
        self.servico = servico
        self.registro = CollectorRegistry()
        ProcessCollector(registry=self.registro)
        self.http = Counter(
            "acmetech_http_requisicoes_total",
            "Requisições HTTP concluídas",
            ["servico", "metodo", "rota", "status"],
            registry=self.registro,
        )
        self.duracao = Histogram(
            "acmetech_http_duracao_segundos",
            "Duração de requisições HTTP",
            ["servico", "rota"],
            buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30),
            registry=self.registro,
        )
        self.eventos = Counter(
            "acmetech_eventos_total",
            "Eventos de processamento",
            ["servico", "tipo"],
            registry=self.registro,
        )
        self.lote = Histogram(
            "acmetech_lote_duracao_segundos",
            "Tempo da tentativa de processamento",
            ["servico"],
            registry=self.registro,
        )
        self.ultima_atividade = time.monotonic()
        self.pronto = False

    def evento(self, nome, **campos):
        self.eventos.labels(self.servico, nome).inc()
        logging.getLogger("sd").info(nome, extra={"campos": campos})

    def resposta(self):
        return Response(
            generate_latest(self.registro), media_type="text/plain; version=0.0.4"
        )


def token_servico():
    caminho = os.getenv("SD_TOKEN_ARQUIVO", "")
    if not caminho:
        if os.getenv("SD_EXIGIR_TOKEN") == "1":
            raise RuntimeError("Autenticação obrigatória sem arquivo de token.")
        return None
    token = Path(caminho).read_text().strip()
    if len(token) < 32:
        raise RuntimeError("Token de serviço deve conter pelo menos 32 caracteres.")
    return token


def cabecalhos_servico():
    token = token_servico()
    return {
        **cabecalhos_rastro(),
        **({"Authorization": "Bearer " + token} if token else {}),
    }


class MiddlewareSD:
    def __init__(self, app, telemetria):
        self.app, self.telemetria = app, telemetria
        self.token = token_servico()
        self.hosts = {
            h.strip()
            for h in os.getenv("SD_HOSTS_PERMITIDOS", "").split(",")
            if h.strip()
        }

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {
            k.decode("latin-1").lower(): v.decode("latin-1")
            for k, v in scope["headers"]
        }
        with contexto(headers) as r:
            inicio, status = time.perf_counter(), 500

            async def responder(mensagem):
                nonlocal status
                if mensagem["type"] == "http.response.start":
                    status = mensagem["status"]
                    mensagem.setdefault("headers", []).extend(
                        [
                            (b"x-request-id", r["request_id"].encode()),
                            (
                                b"traceparent",
                                f"00-{r['trace_id']}-{r['span_id']}-01".encode(),
                            ),
                            (b"x-content-type-options", b"nosniff"),
                            (b"x-frame-options", b"DENY"),
                        ]
                    )
                await send(mensagem)

            try:
                host = headers.get("host", "").split(":")[0]
                if (
                    self.hosts
                    and not scope["path"].startswith(("/health/", "/metrics"))
                    and host not in self.hosts
                ):
                    return await JSONResponse(
                        {"detail": "Host não permitido."}, status_code=400
                    )(scope, receive, responder)
                if self.token and scope["path"].startswith("/v1/"):
                    fornecido = headers.get("authorization", "")
                    if not hmac.compare_digest(
                        fornecido.encode(), ("Bearer " + self.token).encode()
                    ):
                        return await JSONResponse(
                            {"detail": "Credencial de serviço inválida ou ausente."},
                            status_code=401,
                            headers={"WWW-Authenticate": "Bearer"},
                        )(scope, receive, responder)
                return await self.app(scope, receive, responder)
            finally:
                rota = getattr(scope.get("route"), "path", "__outra__")
                if rota != "/metrics":
                    self.telemetria.http.labels(
                        self.telemetria.servico, scope["method"], rota, str(status)
                    ).inc()
                    self.telemetria.duracao.labels(
                        self.telemetria.servico, rota
                    ).observe(time.perf_counter() - inicio)
                    logging.getLogger("sd").info(
                        "http_concluido",
                        extra={
                            "campos": {
                                "rota": rota,
                                "metodo": scope["method"],
                                "status": status,
                                "duracao_ms": (time.perf_counter() - inicio) * 1000,
                            }
                        },
                    )


def instrumentar(app, servico):
    if os.getenv("SD_LOG_JSON") == "1":
        configurar_logs()
    telemetria = Telemetria(servico)
    app.state.telemetria = telemetria
    app.add_middleware(MiddlewareSD, telemetria=telemetria)

    @app.get("/metrics", include_in_schema=False)
    def metricas():
        return telemetria.resposta()

    original = app.openapi

    def openapi():
        schema = original()
        if os.getenv("SD_TOKEN_ARQUIVO") or os.getenv("SD_EXIGIR_TOKEN") == "1":
            schema.setdefault("components", {}).setdefault("securitySchemes", {})[
                "TokenSD"
            ] = {"type": "http", "scheme": "bearer"}
            for caminho, metodos in schema.get("paths", {}).items():
                if caminho.startswith("/v1/"):
                    for operacao in metodos.values():
                        if isinstance(operacao, dict):
                            operacao["security"] = [{"TokenSD": []}]
        return schema

    app.openapi = openapi
    return telemetria


def servir_trabalhador(telemetria, porta):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/metrics":
                corpo, codigo = generate_latest(telemetria.registro), 200
                tipo = "text/plain; version=0.0.4"
            else:
                vivo = time.monotonic() - telemetria.ultima_atividade < 360
                codigo = (
                    200
                    if vivo and (self.path == "/health/live" or telemetria.pronto)
                    else 503
                )
                corpo, tipo = (
                    json.dumps(
                        {"status": "pronto" if codigo == 200 else "indisponivel"}
                    ).encode(),
                    "application/json",
                )
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.end_headers()
            self.wfile.write(corpo)

        def log_message(self, *_):
            pass

    servidor = ThreadingHTTPServer(("0.0.0.0", porta), Handler)
    Thread(target=servidor.serve_forever, daemon=True).start()
    return servidor
