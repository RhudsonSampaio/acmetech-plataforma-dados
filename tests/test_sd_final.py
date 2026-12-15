import json
import logging
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from sd.autenticacao import emitir
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

from sd.configuracao import Configuracao, opcoes_kafka
from sd.observabilidade import (
    FormatoJSON,
    cabecalhos_rastro,
    cabecalhos_servico,
    contexto,
    instrumentar,
    token_servico,
)


@pytest.fixture
def protegido(monkeypatch, tmp_path):
    token = tmp_path / "token"
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    publica = tmp_path / "publica.pem"
    publica.write_bytes(chave.public_key().public_bytes(serialization.Encoding.PEM,
                                                       serialization.PublicFormat.SubjectPublicKeyInfo))
    monkeypatch.setenv("SD_CHAVE_PUBLICA_ARQUIVO", str(publica))
    token.write_text(emitir(chave, "teste", "acmetech-api", ["comercial"]))
    monkeypatch.setenv("SD_TOKEN_ARQUIVO", str(token))
    monkeypatch.setenv("SD_EXIGIR_TOKEN", "1")
    monkeypatch.setenv("SD_HOSTS_PERMITIDOS", "testserver")
    app = FastAPI()

    @app.post("/v1/recurso/{identificador}")
    def recurso(identificador: str):
        return {"id": identificador, "rastro": cabecalhos_rastro()}

    @app.get("/health/live")
    def vivo():
        return {"status": "vivo"}

    instrumentar(app, "teste")
    client = TestClient(app)
    client.token = token.read_text()
    return client


def test_credencial_obrigatoria_falha_fechada(monkeypatch, tmp_path):
    monkeypatch.delenv("SD_TOKEN_ARQUIVO", raising=False)
    monkeypatch.setenv("SD_EXIGIR_TOKEN", "1")
    with pytest.raises(RuntimeError, match="obrigatória"):
        token_servico()
    token = tmp_path / "token"
    token.write_text("curto")
    monkeypatch.setenv("SD_TOKEN_ARQUIVO", str(token))
    with pytest.raises(RuntimeError, match="32"):
        token_servico()


@pytest.mark.parametrize("credencial", [None, "Bearer incorreto", "Basic abc"])
def test_autenticacao_sem_mudar_contrato(protegido, credencial):
    headers = {"Authorization": credencial} if credencial else {}
    r = protegido.post("/v1/recurso/1", headers=headers)
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"
    assert "traceparent" in r.headers
    assert protegido.get("/health/live").status_code == 200


def test_host_trace_e_swagger(protegido):
    headers = {
        "Authorization": "Bearer " + protegido.token,
        "traceparent": "00-" + "b" * 32 + "-" + "c" * 16 + "-01",
        "x-request-id": "validacao-1",
    }
    r = protegido.post("/v1/recurso/1", headers=headers)
    assert r.status_code == 200
    assert r.headers["traceparent"].split("-")[1] == "b" * 32
    assert r.headers["x-request-id"] == "validacao-1"
    assert r.json()["rastro"]["traceparent"] == r.headers["traceparent"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert (
        protegido.post(
            "/v1/recurso/1", headers={**headers, "host": "malicioso"}
        ).status_code
        == 400
    )
    schema = protegido.get("/openapi.json").json()
    assert schema["paths"]["/v1/recurso/{identificador}"]["post"]["security"] == [
        {"TokenSD": []}
    ]


def test_metricas_sem_cardinalidade_por_id(protegido):
    headers = {"Authorization": "Bearer " + protegido.token}
    for identificador in ("segredo-id-1", "segredo-id-2"):
        assert (
            protegido.post("/v1/recurso/" + identificador, headers=headers).status_code
            == 200
        )
    metricas = protegido.get("/metrics").text
    assert 'rota="/v1/recurso/{identificador}"' in metricas
    assert "segredo-id" not in metricas
    assert "Bearer" not in metricas


def test_contextos_isolados_e_propagacao(protegido):
    with contexto({"traceparent": "inválido", "x-request-id": "quebra\nlinha"}) as pai:
        assert len(pai["trace_id"]) == 32
        assert "\n" not in pai["request_id"]
        with contexto(cabecalhos_rastro()) as filho:
            assert filho["trace_id"] == pai["trace_id"]
            assert filho["parent_span_id"] == pai["span_id"]
            assert filho["span_id"] != pai["span_id"]
            assert cabecalhos_servico()["Authorization"] == "Bearer " + protegido.token
        assert cabecalhos_rastro()["traceparent"].split("-")[2] == pai["span_id"]
    assert cabecalhos_rastro() == {}
    with contexto({"traceparent": None, "x-request-id": None}) as invalido:
        assert len(invalido["trace_id"]) == 32
    with contexto({"traceparent": "00-" + "0" * 32 + "-" + "0" * 16 + "-01"}) as novo:
        assert int(novo["trace_id"], 16) != 0


def test_logs_ocultam_credenciais():
    registro = logging.LogRecord(
        "sd",
        logging.ERROR,
        "",
        0,
        "mongodb://usuario:senha@mongo/db Bearer abc123",
        (),
        None,
    )
    dados = json.loads(FormatoJSON().format(registro))
    assert "senha" not in dados["evento"]
    assert "abc123" not in dados["evento"]
    assert dados["nivel"] == "ERROR"


def test_kafka_sem_alterar_padrao_compose(monkeypatch, tmp_path):
    monkeypatch.delenv("SD_KAFKA_CREDENCIAIS_ARQUIVO", raising=False)
    config = Configuracao()
    assert "security.protocol" not in opcoes_kafka(config)
    arquivo = tmp_path / "kafka.json"
    arquivo.write_text(json.dumps({"usuario": "aplicacao", "senha": "local"}))
    monkeypatch.setenv("SD_KAFKA_CREDENCIAIS_ARQUIVO", str(arquivo))
    opcoes = opcoes_kafka(config)
    assert opcoes["security.protocol"] == "SASL_PLAINTEXT"
    assert opcoes["sasl.username"] == "aplicacao"
