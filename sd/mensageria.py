import logging

from confluent_kafka import Producer

from sd.contratos import EventoLote
from sd.repositorio import agora

logger = logging.getLogger(__name__)


class Publicador:
    def __init__(self, config):
        self.config = config
        self.producer = Producer(
            {
                "bootstrap.servers": config.kafka,
                "enable.idempotence": True,
                "acks": "all",
                "message.timeout.ms": 5000,
                "socket.timeout.ms": 3000,
            }
        )

    def publicar(self, evento):
        erros, entregas = [], []

        def confirmar(erro, mensagem):
            if erro:
                erros.append(str(erro.code()))
            else:
                entregas.append((mensagem.partition(), mensagem.offset()))

        self.producer.produce(
            self.config.topico,
            key=str(evento.lote_id),
            value=evento.model_dump_json(),
            on_delivery=confirmar,
        )
        restantes = self.producer.flush(6)
        if restantes or erros or not entregas:
            raise RuntimeError("Kafka não confirmou a publicação.")
        return entregas[0]

    def pronto(self):
        metadata = self.producer.list_topics(self.config.topico, timeout=2)
        topico = metadata.topics.get(self.config.topico)
        return bool(topico and topico.error is None and topico.partitions)


def despachar_pendentes(repo, publicador):
    for registro in repo.lotes.find(
        {"publicado": False, "status": {"$nin": ["concluido", "falhou"]}}
    ).limit(20):
        evento = EventoLote(
            lote_id=registro["_id"], conteudo_sha256=registro["conteudo_sha256"]
        )
        publicador.publicar(evento)
        repo.lotes.update_one({"_id": registro["_id"]}, {"$set": {"publicado": True}})
        repo.lotes.update_one(
            {"_id": registro["_id"], "status": "pendente_publicacao"},
            {
                "$set": {"status": "na_fila", "atualizado_em": agora()},
            },
        )


def executar_outbox(repo, publicador, parada, intervalo):
    while not parada.is_set():
        try:
            despachar_pendentes(repo, publicador)
        except Exception as erro:
            logger.warning(
                "Publicação pendente; retentativa automática: %s", type(erro).__name__
            )
        parada.wait(intervalo)
