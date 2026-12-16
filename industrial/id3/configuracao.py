import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def carregar():
    config = json.loads((RAIZ / "configs/streaming-industrial-v1.json").read_text())
    config["kafka"] = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    config["estado"] = Path(os.getenv("ESTADO_ID3", "/estado"))
    config["consulta_id"] = os.getenv("CONSULTA_ID3", config["consulta_id"])
    return config
