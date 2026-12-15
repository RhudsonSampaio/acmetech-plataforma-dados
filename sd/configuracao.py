import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Configuracao:
    uri_mongo: str = os.getenv(
        "URI_MONGO", "mongodb://acmetech:acmetech123@localhost:27017/?authSource=admin"
    )
    banco: str = os.getenv("BANCO_SD", "acmetech_sd")
    kafka: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092")
    topico: str = "acmetech.comercial.inferencia.lotes.v1"
    grupo: str = "acmetech-comercial-inferencia-v1"
    inferencia: str = os.getenv("URL_INFERENCIA", "http://inferencia:8000")
    pedidos: str = os.getenv("URL_PEDIDOS", "http://pedidos:8000")
    modelo: Path = Path(os.getenv("DIRETORIO_MODELO", "modelos/aceite-v1"))
    timeout: float = float(os.getenv("TIMEOUT_INFERENCIA", "10"))
    intervalo: float = float(os.getenv("INTERVALO_RETENTATIVA", "2"))
    max_tentativas: int = int(os.getenv("MAX_TENTATIVAS", "15"))

    def __post_init__(self):
        if min(self.timeout, self.intervalo, self.max_tentativas) <= 0:
            raise ValueError("Timeout, intervalo e tentativas devem ser positivos.")


def opcoes_kafka(config):
    opcoes = {"bootstrap.servers": config.kafka}
    caminho = os.getenv("SD_KAFKA_CREDENCIAIS_ARQUIVO")
    if caminho:
        import json

        segredo = json.loads(Path(caminho).read_text())
        opcoes.update(
            {
                "security.protocol": "SASL_PLAINTEXT",
                "sasl.mechanism": "PLAIN",
                "sasl.username": segredo["usuario"],
                "sasl.password": segredo["senha"],
            }
        )
    return opcoes
