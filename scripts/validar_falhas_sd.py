import json
import subprocess
import time
from pathlib import Path
from uuid import uuid4

import httpx

from scripts.demonstrar_sd import COTACAO, esperar_lote

COMPOSE = [
    "docker",
    "compose",
    "-f",
    "docker-compose.yml",
    "-f",
    "docker-compose.sd.yml",
]


def controlar(acao, servico):
    subprocess.run([*COMPOSE, acao, servico], check=True)


def aguardar(condicao, limite=90):
    inicio = time.monotonic()
    while time.monotonic() - inicio < limite:
        try:
            if condicao():
                return
        except httpx.RequestError:
            pass
        time.sleep(0.3)
    raise TimeoutError("Condição de recuperação não atendida.")


def submeter(client):
    lote_id = str(uuid4())
    r = client.post("/v1/lotes", json={"lote_id": lote_id, "cotacoes": [COTACAO]})
    assert r.status_code == 202, r.text
    return lote_id


def main():
    evidencias = {}
    with httpx.Client(base_url="http://localhost:8080", timeout=15) as client:
        assert client.get("/health/ready").status_code == 200
        try:
            controlar("stop", "inferencia")
            r = client.post("/v1/inferencias", json=COTACAO)
            assert r.status_code == 503, r.text
            lote_id = submeter(client)
            aguardar(
                lambda: client.get("/v1/lotes/" + lote_id).json()["status"]
                == "aguardando_retentativa"
            )
            instante = time.perf_counter()
            controlar("start", "inferencia")
            lote = esperar_lote(client, lote_id)
            assert lote["processamentos_concluidos"] == 1
            evidencias["inferencia"] = {
                "http_indisponivel": 503,
                "lote_id": lote_id,
                "tentativas": lote["tentativas"],
                "recuperacao_ms": (time.perf_counter() - instante) * 1000,
            }
            controlar("stop", "consumidor")
            lote_id = submeter(client)
            time.sleep(2.5)
            estado = client.get("/v1/lotes/" + lote_id).json()["status"]
            assert estado in ["pendente_publicacao", "na_fila"], estado
            controlar("start", "consumidor")
            lote = esperar_lote(client, lote_id)
            assert lote["processamentos_concluidos"] == 1
            evidencias["consumidor"] = {
                "estado_antes_retomada": estado,
                "lote_id": lote_id,
                "status_final": lote["status"],
            }
            controlar("stop", "kafka")
            lote_id = submeter(client)
            assert (
                client.get("/v1/lotes/" + lote_id).json()["status"]
                == "pendente_publicacao"
            )
            assert client.post("/v1/inferencias", json=COTACAO).status_code == 200
            controlar("start", "kafka")
            lote = esperar_lote(client, lote_id)
            assert lote["processamentos_concluidos"] == 1
            evidencias["kafka"] = {
                "outbox_persistida": True,
                "lote_id": lote_id,
                "status_final": lote["status"],
                "inferencia_sincrona_sem_kafka_http": 200,
            }
            controlar("stop", "mongodb")
            r = client.post("/v1/lotes", json={"cotacoes": [COTACAO]})
            assert r.status_code == 503, r.text
            assert client.post("/v1/inferencias", json=COTACAO).status_code == 200
            controlar("start", "mongodb")
            aguardar(lambda: client.get("/health/ready").status_code == 200)
            recuperado = client.get("/v1/lotes/" + lote_id).json()
            assert (
                recuperado["status"] == "concluido"
                and recuperado["processamentos_concluidos"] == 1
            )
            evidencias["mongodb"] = {
                "submissao_indisponivel_http": 503,
                "resultado_preservado": True,
                "inferencia_sincrona_sem_mongo_http": 200,
            }
        finally:
            subprocess.run(
                [*COMPOSE, "start", "mongodb", "kafka", "inferencia", "consumidor"],
                check=True,
            )
    Path("docs/entregas/falhas-sd.json").write_text(
        json.dumps(evidencias, indent=2) + "\n"
    )
    print(json.dumps(evidencias, indent=2))


if __name__ == "__main__":
    main()
