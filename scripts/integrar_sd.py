import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx

from scripts.demonstrar_sd import COTACAO, demonstrar, esperar_lote
from sd.configuracao import Configuracao
from sd.contratos import EventoLote
from sd.mensageria import Publicador
from sd.repositorio import Repositorio


def main():
    config = Configuracao()
    repo = Repositorio(config)
    publisher = Publicador(config)
    with httpx.Client(
        base_url=os.getenv("URL_GATEWAY", "http://localhost:8080"), timeout=15
    ) as client:
        assert client.get("/health/ready").status_code == 200
        resultado = demonstrar(client)
        lote_id = resultado["lote_id"]
        original = repo.obter(lote_id)
        evento = EventoLote(
            lote_id=lote_id, conteudo_sha256=original["conteudo_sha256"]
        )
        particao, offset = publisher.publicar(evento)
        from confluent_kafka import Consumer, TopicPartition

        observador = Consumer(
            {
                "bootstrap.servers": config.kafka,
                "group.id": config.grupo,
                "enable.auto.commit": False,
            }
        )
        anterior = repo.obter(lote_id)
        limite = time.monotonic() + 30
        try:
            while True:
                confirmado = observador.committed(
                    [TopicPartition(config.topico, particao)], timeout=5
                )[0].offset
                if confirmado > offset:
                    break
                if time.monotonic() > limite:
                    raise TimeoutError("Reentrega não confirmada pelo consumidor.")
                time.sleep(0.2)
        finally:
            observador.close()
        entregas_nulas = []
        publisher.producer.produce(
            config.topico,
            key="teste-quarentena",
            value=None,
            on_delivery=lambda erro, msg: entregas_nulas.append(
                (erro, msg.partition(), msg.offset())
            ),
        )
        assert publisher.producer.flush(6) == 0
        assert entregas_nulas and entregas_nulas[0][0] is None
        _, particao_nula, offset_nulo = entregas_nulas[0]
        chave_quarentena = f"{config.topico}:{particao_nula}:{offset_nulo}"
        limite = time.monotonic() + 30
        while repo.rejeitadas.find_one({"_id": chave_quarentena}) is None:
            if time.monotonic() > limite:
                raise TimeoutError("Mensagem nula não foi persistida em quarentena.")
            time.sleep(0.2)
        atual = repo.obter(lote_id)
        assert atual["resultados"] == anterior["resultados"]
        assert atual["processamentos_concluidos"] == 1
        assert repo.lotes.count_documents({"_id": lote_id}) == 1
        repetida = client.post(
            "/v1/lotes", json={"lote_id": lote_id, "cotacoes": original["cotacoes"]}
        )
        assert (
            repetida.status_code == 202
            and repetida.json()["processamentos_concluidos"] == 1
        )
        alteradas = [
            {**c, "quantidade": c["quantidade"] + 1} for c in original["cotacoes"]
        ]
        assert (
            client.post(
                "/v1/lotes", json={"lote_id": lote_id, "cotacoes": alteradas}
            ).status_code
            == 409
        )
        assert client.get("/v1/lotes/" + str(uuid4())).status_code == 404
        assert client.get("/docs").status_code == 200
        assert client.get("/estaticos/swagger/swagger-ui-bundle.js").status_code == 200
        assert client.get("/openapi.json").json()["openapi"].startswith("3.1")
    interfaces = {}
    for nome, url in {
        "mongo_express": "http://mongo-express:8081",
        "seaweedfs_filer": "http://seaweedfs:8888",
        "seaweedfs_master": "http://seaweedfs:9333",
        "kafka_ui": "http://kafka-ui:8080",
    }.items():
        r = httpx.get(url, timeout=15, follow_redirects=True)
        assert r.status_code == 200, (nome, r.status_code)
        interfaces[nome] = r.status_code
    resultado.update(
        {
            "executado_em": datetime.now(timezone.utc).isoformat(),
            "interfaces_http": interfaces,
            "reentrega_sem_duplicacao": True,
            "mensagem_nula_em_quarentena": True,
            "offset_reentrega": offset,
            "offset_confirmado": confirmado,
            "conflito_lote_http": 409,
            "lote_inexistente_http": 404,
        }
    )
    destino = Path("/evidencias/integracao-sd.json")
    destino.write_text(json.dumps(resultado, indent=2) + "\n")
    repo.client.close()
    print(json.dumps(resultado, indent=2))


if __name__ == "__main__":
    main()
