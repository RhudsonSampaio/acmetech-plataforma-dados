import logging
import os
import signal
import time
from threading import Event

import httpx
from confluent_kafka import Consumer, KafkaException
from pydantic import ValidationError

from sd.configuracao import Configuracao, opcoes_kafka
from sd.observabilidade import Telemetria, contexto, configurar_logs, servir_trabalhador
from sd.contratos import EventoLote, Lote
from sd.http import ClienteInferencia
from sd.repositorio import Repositorio, agora

logger = logging.getLogger(__name__)
telemetria = Telemetria("consumidor")


class Retentativa(RuntimeError):
    pass


def processar_evento(repo, cliente, evento, config):
    original = repo.obter(evento.lote_id)
    if original is None or original["conteudo_sha256"] != evento.conteudo_sha256:
        raise ValueError("Lote ausente ou hash divergente do evento.")
    if original["status"] in ("concluido", "falhou"):
        telemetria.evento("reentrega_ignorada", lote_id=str(evento.lote_id))
        return
    registro = repo.assumir(evento, max(30, config.timeout * 2 + 10))
    if registro is None:
        raise Retentativa("Lote em processamento com posse vigente.")
    inicio = time.perf_counter()
    try:
        lote = Lote(lote_id=evento.lote_id, cotacoes=registro["cotacoes"])
        if lote.hash_conteudo() != evento.conteudo_sha256:
            raise ValueError("Conteúdo persistido diverge do hash do evento.")
        resultados = cliente.inferir_lote(lote)
    except Exception as erro:
        permanente = isinstance(erro, ValueError) or (
            isinstance(erro, httpx.HTTPStatusError) and erro.response.status_code == 422
        )
        definitivo = permanente or registro["tentativas"] >= config.max_tentativas
        repo.falhar(registro, type(erro).__name__, definitivo)
        if not definitivo:
            raise Retentativa("Inferência pendente de recuperação.") from erro
        return
    repo.concluir(registro, resultados, (time.perf_counter() - inicio) * 1000)
    telemetria.lote.labels("consumidor").observe(time.perf_counter() - inicio)
    telemetria.evento(
        "lote_persistido", lote_id=str(evento.lote_id), cotacoes=len(resultados)
    )


def _consumir_mensagem(consumer, mensagem, repo, cliente, config):
    try:
        evento = EventoLote.model_validate_json(mensagem.value())
        processar_evento(repo, cliente, evento, config)
    except (ValidationError, ValueError) as erro:
        chave = f"{mensagem.topic()}:{mensagem.partition()}:{mensagem.offset()}"
        repo.rejeitadas.update_one(
            {"_id": chave},
            {
                "$setOnInsert": {
                    "erro": type(erro).__name__,
                    "recebido_em": agora(),
                    "conteudo": (mensagem.value() or b"")[:2048].decode(
                        errors="replace"
                    ),
                }
            },
            upsert=True,
        )
    consumer.commit(message=mensagem, asynchronous=False)
    telemetria.evento(
        "offset_confirmado", particao=mensagem.partition(), offset=mensagem.offset()
    )


def consumir_mensagem(consumer, mensagem, repo, cliente, config):
    pares = getattr(mensagem, "headers", lambda: [])() or []
    if not isinstance(pares, (list, tuple)):
        pares = []
    headers = {
        k: (v.decode(errors="replace") if isinstance(v, bytes) else v) for k, v in pares
    }
    with contexto(headers):
        _consumir_mensagem(consumer, mensagem, repo, cliente, config)


def main():
    (
        configurar_logs()
        if os.getenv("SD_LOG_JSON") == "1"
        else logging.basicConfig(level=logging.INFO)
    )
    config = Configuracao()
    repo, cliente = Repositorio(config), ClienteInferencia(config)
    repo.preparar()
    consumer = Consumer(
        {
            **opcoes_kafka(config),
            "group.id": config.grupo,
            "enable.auto.commit": False,
            "enable.auto.offset.store": False,
            "auto.offset.reset": "earliest",
            "max.poll.interval.ms": 300000,
        }
    )
    porta = int(os.getenv("SD_PORTA_METRICAS", "9000"))
    servidor = servir_trabalhador(telemetria, porta)
    parada = Event()
    for sinal in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sinal, lambda *_: parada.set())
    consumer.subscribe([config.topico])
    try:
        while not parada.is_set():
            telemetria.ultima_atividade = time.monotonic()
            mensagem = consumer.poll(1)
            telemetria.pronto = bool(consumer.assignment())
            if mensagem is None:
                continue
            if mensagem.error():
                logger.warning("Kafka indisponível: %s", mensagem.error().code())
                continue
            while not parada.is_set():
                try:
                    consumir_mensagem(consumer, mensagem, repo, cliente, config)
                    break
                except KafkaException as erro:
                    logger.warning(
                        "Falha de commit; nova consulta ao Kafka: %s",
                        type(erro).__name__,
                    )
                    break
                except Exception as erro:
                    telemetria.evento("retentativa", tipo_erro=type(erro).__name__)
                    logger.warning(
                        "Mensagem sem confirmação; nova tentativa: %s",
                        type(erro).__name__,
                    )
                    parada.wait(config.intervalo)
    finally:
        servidor.shutdown()
        consumer.close()
        cliente.close()
        repo.client.close()


if __name__ == "__main__":
    main()
