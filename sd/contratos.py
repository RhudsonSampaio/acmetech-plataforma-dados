import hashlib
import json
import math
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from comercial.configuracao import carregar_configuracao

Texto = Annotated[str, Field(min_length=1, max_length=100, pattern=r".*\S.*")]
Positivo = Annotated[float, Field(gt=0, allow_inf_nan=False)]
ELEGIBILIDADE = carregar_configuracao()["elegibilidade"]


class Cotacao(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    cotacao_id: Texto
    cliente_id: Texto
    instancia_id: Annotated[int, Field(ge=0, strict=True)] = 0
    sku: Literal["SKU-100", "SKU-200", "SKU-300"]
    unidade_fabril_id: Literal["MATRIZ", "FILIAL-01", "FILIAL-02"]
    quantidade: Annotated[int, Field(gt=0, le=1_000_000_000, strict=True)]
    preco_candidato: Positivo
    preco_referencia: Positivo
    segmento: Texto
    historico_aceite: Annotated[float | None, Field(ge=0, le=1, allow_inf_nan=False)]
    key_account: bool = False

    @model_validator(mode="after")
    def validar_contexto(self):
        if self.sku not in ELEGIBILIDADE[self.unidade_fabril_id]:
            raise ValueError("SKU inelegível para a fábrica previamente atribuída.")
        if (
            not math.isfinite(self.preco_candidato / self.preco_referencia)
            or self.preco_candidato / self.preco_referencia <= 0
        ):
            raise ValueError("Preço relativo deve ser finito.")
        return self

    def atributos(self):
        return {
            "sku": self.sku,
            "quantidade": self.quantidade,
            "preco_relativo": self.preco_candidato / self.preco_referencia,
            "segmento": self.segmento,
            "historico_aceite": self.historico_aceite,
            "key_account": self.key_account,
        }


class SolicitacaoInferencia(Cotacao):
    requisicao_id: UUID = Field(default_factory=uuid4)


class Lote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lote_id: UUID = Field(default_factory=uuid4)
    cotacoes: Annotated[list[Cotacao], Field(min_length=1, max_length=100)]

    @model_validator(mode="after")
    def validar_correlacao(self):
        ids = [(c.instancia_id, c.cotacao_id) for c in self.cotacoes]
        if len(set(ids)) != len(ids):
            raise ValueError("Cotação duplicada na mesma instância do lote.")
        return self

    def hash_conteudo(self):
        dados = [c.model_dump(mode="json") for c in self.cotacoes]
        return hashlib.sha256(
            json.dumps(dados, sort_keys=True, allow_nan=False).encode()
        ).hexdigest()


class EventoLote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    versao_esquema: Literal[1] = 1
    lote_id: UUID
    conteudo_sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class Predicao(BaseModel):
    requisicao_id: UUID
    cotacao_id: str
    cliente_id: str
    instancia_id: int
    unidade_fabril_id: str
    probabilidade_aceite: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    modelo_id: str
    modelo_sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class ResultadoLote(BaseModel):
    lote_id: UUID
    status: Literal[
        "pendente_publicacao",
        "na_fila",
        "processando",
        "aguardando_retentativa",
        "concluido",
        "falhou",
    ]
    resultados: list[Predicao]
    tentativas: int
    processamentos_concluidos: int
    criado_em: str
    atualizado_em: str
    erro: str | None = None
    processamento_ms: float | None = None
