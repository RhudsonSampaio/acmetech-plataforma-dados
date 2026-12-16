import json
import math
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from industrial.gerar import CAMPOS


class Leitura(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    evento_id: str = Field(min_length=1, max_length=100)
    execucao_id: str = Field(min_length=1, max_length=100)
    dataset_id: str = Field(pattern="^[a-f0-9]{64}$")
    maquina_id: str = Field(min_length=1, max_length=20)
    unidade_fabril_id: str
    sku: str
    origem: str = Field(min_length=1, max_length=150)
    versao_esquema: Literal["industrial-1.0.0"]
    timestamp_evento: datetime
    temp_c: float
    vibracao_mms: float
    pressao_bar: float
    consumo_kw: float

    @field_validator(
        "temp_c", "vibracao_mms", "pressao_bar", "consumo_kw", mode="before"
    )
    @classmethod
    def numero(cls, valor):
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            raise ValueError("Medida exige número JSON finito, sem coerção de texto.")
        if not math.isfinite(valor):
            raise ValueError("Medida não finita.")
        return valor

    @field_validator("timestamp_evento")
    @classmethod
    def utc(cls, valor):
        if valor.tzinfo is None:
            raise ValueError("Timestamp sem fuso horário.")
        return valor.astimezone(timezone.utc)


def validar(conteudo, chave, cadastro, recebido_em):
    try:
        evento = Leitura.model_validate_json(conteudo)
    except ValidationError as erro:
        return None, sorted(
            {
                (str(e["loc"][0]) if e["loc"] else "json") + ":" + e["type"]
                for e in erro.errors()
            }
        )
    maquina = cadastro.get(evento.maquina_id)
    motivos = []
    if maquina is None:
        motivos.append("maquina_inexistente")
    elif (evento.unidade_fabril_id, evento.sku, evento.dataset_id) != (
        maquina["unidade_fabril_id"],
        maquina["sku"],
        maquina["dataset_id"],
    ):
        motivos.append("referencia_cadastral_divergente")
    if chave != evento.maquina_id:
        motivos.append("chave_kafka_divergente")
    if (evento.timestamp_evento - recebido_em).total_seconds() > 5:
        motivos.append("evento_no_futuro")
    return evento, motivos


def avaliar_sensores(evento, maquina, recebido_em):
    """A regra não recebe o gabarito; anomalia física não é erro de schema."""
    linhas = []
    for sensor in maquina["sensores"]:
        campo = CAMPOS[sensor["tipo"]]
        valor = getattr(evento, campo)
        linhas.append(
            {
                "evento_id": evento.evento_id,
                "execucao_id": evento.execucao_id,
                "maquina_id": evento.maquina_id,
                "unidade_fabril_id": evento.unidade_fabril_id,
                "sku": evento.sku,
                "sensor_id": sensor["sensor_id"],
                "campo": campo,
                "valor": valor,
                "unidade": sensor["unidade"],
                "limite_minimo": sensor["min_valido"],
                "limite_maximo": sensor["max_valido"],
                "fora_faixa": not sensor["min_valido"] <= valor <= sensor["max_valido"],
                "timestamp_evento": evento.timestamp_evento.isoformat(),
                "recebido_em": recebido_em.isoformat(),
            }
        )
    return linhas
