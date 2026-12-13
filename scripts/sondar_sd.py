"""Sondas internas de segurança e observabilidade do cluster de demonstração."""

import json
import os
import socket
import sys
import time
from pathlib import Path

import httpx
from confluent_kafka import KafkaException
from confluent_kafka.admin import AdminClient
from pymongo import MongoClient
from pymongo.errors import OperationFailure

from sd.configuracao import Configuracao, opcoes_kafka


def intruso():
    resultados = {}
    for host, porta in [
        ("gateway", 8000),
        ("inferencia", 8000),
        ("mongodb", 27017),
        ("kafka", 9092),
        ("prometheus", 9090),
    ]:
        socket.getaddrinfo(host, porta)
        try:
            with socket.create_connection((host, porta), timeout=2):
                raise AssertionError("Tráfego indevido permitido: " + host)
        except (TimeoutError, ConnectionRefusedError, OSError) as erro:
            resultados[host] = type(erro).__name__
    print(
        json.dumps({"dns": "funcional", "conexoes_bloqueadas": resultados}), flush=True
    )


def autorizado():
    token = Path("/segredos/token-api").read_text().strip()
    headers = {"Authorization": "Bearer " + token}
    assert httpx.get("http://gateway:8000/health/ready").status_code == 200
    assert (
        httpx.post("http://inferencia:8000/v1/inferencias", json={}).status_code == 401
    )
    assert (
        httpx.post(
            "http://inferencia:8000/v1/inferencias", json={}, headers=headers
        ).status_code
        == 422
    )
    uri = os.environ["URI_MONGO"]
    mongo = MongoClient(uri, serverSelectionTimeoutMS=3000)
    assert mongo.acmetech_sd.lotes.count_documents({}) > 0
    try:
        mongo.admin.command({"usersInfo": 1})
        raise AssertionError("Usuário da aplicação acessou administração")
    except OperationFailure as erro:
        assert erro.code == 13
    anonimo = MongoClient("mongodb://mongodb:27017", serverSelectionTimeoutMS=3000)
    try:
        anonimo.acmetech_sd.lotes.find_one()
        raise AssertionError("MongoDB sem autenticação")
    except OperationFailure as erro:
        assert erro.code == 13
    config = Configuracao()
    admin = AdminClient(opcoes_kafka(config))
    meta = admin.list_topics(topic=config.topico, timeout=8)
    assert meta.topics[config.topico].error is None
    proibido = admin.list_topics(topic="acmetech.industrial.telemetria.v1", timeout=8)
    erro = proibido.topics["acmetech.industrial.telemetria.v1"].error
    assert erro is not None and erro.code() == 29, str(erro)
    invalido = {
        **opcoes_kafka(config),
        "sasl.password": "credencial-deliberadamente-invalida",
        "log_level": 0,
    }
    try:
        AdminClient(invalido).list_topics(timeout=4)
        raise AssertionError("Kafka aceitou senha inválida")
    except KafkaException:
        pass
    alvos = httpx.get("http://prometheus:9090/api/v1/targets", timeout=10).json()[
        "data"
    ]["activeTargets"]
    assert len(alvos) >= 6
    assert all(a["health"] == "up" for a in alvos), [
        (a["labels"], a["lastError"]) for a in alvos
    ]
    consulta = httpx.get(
        "http://prometheus:9090/api/v1/query",
        params={"query": 'sum(acmetech_http_requisicoes_total{status="200"})'},
        timeout=10,
    ).json()
    assert float(consulta["data"]["result"][0]["value"][1]) > 0
    try:
        Path("/app/escrita-proibida").write_text("não deve gravar")
        raise AssertionError("Filesystem da imagem gravável")
    except (PermissionError, OSError):
        pass
    assert os.getuid() != 0
    assert not Path("/var/run/secrets/kubernetes.io/serviceaccount/token").exists()
    print(
        json.dumps(
            {
                "uid": os.getuid(),
                "imagem_somente_leitura": True,
                "token_kubernetes_ausente": True,
                "mongodb_sem_credencial": 13,
                "mongodb_app_sem_administracao": 13,
                "kafka_senha_invalida": "recusada",
                "kafka_topico_industrial": erro.code(),
                "inferencia_direta_sem_token": 401,
                "alvos_prometheus": [
                    {
                        "servico": a["labels"]["servico"],
                        "pod": a["labels"]["pod"],
                        "saude": a["health"],
                    }
                    for a in alvos
                ],
                "http_200_observados": float(consulta["data"]["result"][0]["value"][1]),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    {"intruso": intruso, "autorizado": autorizado}[sys.argv[1]]()
