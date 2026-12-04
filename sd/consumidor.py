import logging
import signal
import time
from threading import Event

import httpx
from confluent_kafka import Consumer, KafkaException
from pydantic import ValidationError

from sd.configuracao import Configuracao
from sd.contratos import EventoLote, Lote
from sd.http import ClienteInferencia
from sd.repositorio import Repositorio, agora

logger = logging.getLogger(__name__)


class Retentativa(RuntimeError):
    pass


def processar_evento(repo, cliente, evento, config):
    original = repo.obter(evento.lote_id)
    if original is None or original["conteudo_sha256"] != evento.conteudo_sha256:
        raise ValueError("Lote ausente ou hash divergente do evento.")
    if original["status"] in ("concluido", "falhou"):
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


def consumir_mensagem(consumer, mensagem, repo, cliente, config):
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


def main():
    logging.basicConfig(level=logging.INFO)
    config = Configuracao()
    repo, cliente = Repositorio(config), ClienteInferencia(config)
    repo.preparar()
    consumer = Consumer(
        {
            "bootstrap.servers": config.kafka,
            "group.id": config.grupo,
            "enable.auto.commit": False,
            "enable.auto.offset.store": False,
            "auto.offset.reset": "earliest",
            "max.poll.interval.ms": 300000,
        }
    )
    parada = Event()
    for sinal in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sinal, lambda *_: parada.set())
    consumer.subscribe([config.topico])
    try:
        while not parada.is_set():
            mensagem = consumer.poll(1)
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
                    logger.warning(
                        "Mensagem sem confirmação; nova tentativa: %s",
                        type(erro).__name__,
                    )
                    parada.wait(config.intervalo)
    finally:
        consumer.close()
        cliente.close()
        repo.client.close()


if __name__ == "__main__":
    main()
